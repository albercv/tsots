"""Del plan validado al short editado.

`derivar` es pura: traduce los momentos a piezas, planos de cámara, transiciones y sonidos.
`resolver` busca lo que hace falta (clips, seguimiento de textos, caras) y lo deja en
`montaje.json`; `renderizar` monta el vídeo y el sonido.
"""
import json
import logging
import shutil
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

from videopipeline import edicion
from videopipeline.edicion import (broll, camara, componer, estilos, fuente, montaje, musica, personas, rastreo,
                                   sonidos)
from videopipeline.edicion import pantalla as ocr
from videopipeline.edicion.camara import Plano
from videopipeline.edicion.cta import BURBUJA, DURACION_CTA
from videopipeline.edicion.cta import eventos as eventos_cta  # el parámetro `cta` de derivar tapa el módulo
from videopipeline.edicion.estilos import Estilo
from videopipeline.edicion.piezas import Panel
from videopipeline.edicion.plan import DURACION, DURACION_FINAL, Plan, fin_de, inicio_final, leer, tiempos_cta
from videopipeline.edicion.sonidos import EventoSfx
from videopipeline.subtitles import Palabra

log = logging.getLogger(__name__)

DUR_MIN = 0.2
# Primer sonido de la lista que tenga el estilo; ninguno si no tiene ninguno.
SFX = {"etiqueta": ("tick2", "tick", "pop"), "senalar": ("tap", "tick", "pop"), "lupa": ("whoosh_b", "tick"),
       "broll": ("whoosh_g", "whoosh_b", "pluck"), "icono": ("pop", "tick", "tap"), "emoji": ("tap", "pop"),
       "panel": ("whoosh_e", "whoosh_b"), "cifra": ("ding", "tick2", "pluck"), "vs": ("impact", "tick2", "pluck"),
       "latigazo": ("whoosh_a", "whoosh_b"), "zoom": ("whoosh_f", "whoosh_b"), "destello": ("whoosh_c", "whoosh_g"),
       "glitch": ("whoosh_d", "whoosh_b")}
FREQS_TAP = (650, 700, 750, 800, 850, 900)
PEGADA = 2.6  # s: si el siguiente punto de una lista llega antes, el panel no se va
FPS_RASTREO = 30


@dataclass
class Pieza:
    clase: str  # etiqueta | cartel | frase | lista | dato | comparar | broll | emoji | icono | error | golpe | senalar | cta
    t: float
    dur: float
    params: dict
    sfx: tuple[EventoSfx, ...] = ()  # sonidos propios: se descartan juntos si la pieza se omite


@dataclass
class Specs:
    piezas: list[Pieza]
    sfx: list[EventoSfx]
    planos: list[Plano]  # los que piden los momentos; el resto lo pone `camara.dirigir`
    transiciones: list[tuple[float, str]]
    golpes: list[float]
    musica: dict | None


def _lineas(texto) -> list[str]:
    return [texto] if isinstance(texto, str) else list(texto or [])


def derivar(plan: Plan, zonas: dict, estilo: Estilo, duracion: float,
            pantalla: list | None = None, semilla: int = 0, cta: bool = True,
            musica: bool = False) -> Specs:
    """`semilla` elige la primera transición: cada short empieza la rotación en otra.
    `cta` añade me gusta, comentar y seguir, y adelanta el final para dejar sitio a seguir.
    `musica` pone la de fondo del estilo; por defecto, ninguna."""
    piezas: list[Pieza] = []
    sfx: list[EventoSfx] = []
    firmes: list[Plano] = []  # planos que la pieza necesita
    blandos: list[Plano] = []  # planos que le vienen bien, si nadie pide otro
    transiciones, golpes = [], []

    def pieza(clase, t, dur, **params) -> bool:
        dur = min(dur, duracion - t)  # el plan no valida el fin: se recorta
        if dur < DUR_MIN:
            return False
        piezas.append(Pieza(clase, t, dur, params))
        return True

    def sonido(tipo, t, **kw):
        if tipo in estilo.sfx:
            sfx.append(EventoSfx(max(0.0, t), tipo, estilo.sfx[tipo], **kw))

    def suena(que, t, propio=False, n=1):
        """El primer sonido de SFX[que] que tenga el estilo; `propio`: se va con la última pieza."""
        cual = next((s for s in SFX[que] if s in estilo.sfx), None)
        if cual:
            # pop/pluck piden num y tap pide freq (los sintetizadores los exigen)
            sonido(cual, t, **{"pop": {"num": n}, "pluck": {"num": n},
                               "tap": {"freq": FREQS_TAP[n % len(FREQS_TAP)]}}.get(cual, {}))
            if propio:
                piezas[-1].sfx += (sfx[-1],)

    def plano(t, dur, modo, blando=False, **kw):
        (blandos if blando else firmes).append(Plano(t, min(duracion, t + dur), modo, **kw))

    def panel(t, dur):
        plano(t, dur - Panel.SUBE, "panel", desliza=True)

    sonido("boom", 0.05)
    momentos = sorted((m for m in plan.momentos if m.tipo not in ("comenta", "contador")),
                      key=lambda m: m.t0 if m.tipo == "zoom" else m.t)
    taps = 0
    for m in momentos:
        t, dur = m.t, fin_de(m) - m.t
        if m.tipo == "zoom":
            firmes.append(Plano(m.t0, min(m.t1, duracion), "cerca", 1.12))
        elif m.tipo == "etiqueta":
            if pieza("etiqueta", t, dur, lineas=_lineas(m.texto)):
                suena("etiqueta", t + 0.05)
                plano(t, dur, "medio", blando=True)
        elif m.tipo == "titulo":
            if pieza("cartel", t, dur, lineas=_lineas(m.texto)):
                sonido("riser", t - 1.07)
                sonido("impact", t)
                plano(t, dur, "normal")
        elif m.tipo == "frase":
            if pieza("frase", t, dur, palabras=m.texto.split(), tiempos=m.tiempos, resalta=m.resalta):
                for k, x in enumerate(m.tiempos):
                    sonido("tick" if k % 2 else "tick2", x)
                plano(t, dur, "frase")
        elif m.tipo == "transicion":
            tipo = estilo.transiciones[(semilla + len(transiciones)) % len(estilo.transiciones)]
            transiciones.append((t, tipo))
            suena(tipo, t - 0.2)
        elif m.tipo == "golpe":
            if pieza("golpe", t, dur):
                golpes.append(t)
                sonido("golpe", t)
        elif m.tipo == "error":
            if pieza("error", t, dur):
                golpes.append(t + 0.12)
                sonido("error", t)
        elif m.tipo in ("senalar", "lupa"):
            caja = ocr.buscar(pantalla, m.pantalla, t) if pantalla else None
            if caja is not None:  # un plan validado la encuentra; si no, se omite
                forma = m.forma or ("subrayado" if m.tipo == "lupa" else "circulo")
                if pieza("senalar", t, dur, pantalla=m.pantalla, caja=caja, forma=forma):
                    suena(m.tipo, t, propio=True)
                    if m.tipo == "lupa":
                        plano(t, dur, "foco", desliza=True, caja=tuple(caja.caja))
                    else:
                        plano(t, dur, "medio", blando=True)
        elif m.tipo == "broll":
            if pieza("broll", t, dur, buscar=m.buscar, texto=m.texto, mitad=bool(m.mitad)):
                suena("broll", t - 0.1, propio=True)
                if m.mitad:
                    panel(t, dur)
        elif m.tipo == "dato":
            if pieza("dato", t, dur, valor=m.valor, texto=_lineas(m.texto)[0], unidad=m.unidad):
                suena("panel", t - 0.05)
                suena("cifra", t + 1.0)
                panel(t, dur)
        elif m.tipo == "comparar":
            if pieza("comparar", t, dur, izquierda=m.izquierda, derecha=m.derecha, gana=m.gana):
                suena("panel", t - 0.05)
                suena("vs", t + 0.5)
                if m.gana:
                    suena("cifra", t + 1.45)
                panel(t, dur)
        elif m.tipo in ("emoji", "icono"):
            if pieza(m.tipo, t, dur, **{m.tipo: getattr(m, m.tipo)}):
                suena(m.tipo, t, n=taps)
                taps += 1
                plano(t, dur, "medio", blando=True)
    for t, dur, puntos in _listas(plan, duracion):
        if pieza("lista", t, dur, puntos=puntos):
            suena("panel", t - 0.05)
            for x, n, _ in puntos:
                if x >= t:
                    sonido("pop" if "pop" in estilo.sfx else "pluck", x + 0.05, num=n)
            panel(t, dur)
    if plan.final:
        t = max(0.0, inicio_final(duracion, cta))
        if pieza("cartel", t, DURACION_FINAL, lineas=_lineas(plan.final["texto"]), check=bool(plan.final.get("check"))):
            sonido("ding", t + (0.45 if plan.final.get("check") else 0))
            plano(t, DURACION_FINAL, "normal")
    if cta:
        pregunta = next((m.pregunta for m in plan.momentos if m.tipo == "comenta"), None)
        for tipo, t in tiempos_cta(plan, zonas, duracion).items():
            t = max(0.0, t)
            if pieza("cta", t, DURACION_CTA, tipo=tipo, texto=pregunta if tipo == "comenta" else BURBUJA[tipo]):
                piezas[-1].sfx = eventos_cta(tipo, t)
                sfx.extend(piezas[-1].sfx)
                plano(t, DURACION_CTA, "medio", blando=True)
    hasta = (zonas.get("titulo") or {}).get("hasta") or 0.0
    if hasta and not any(p.t0 < hasta for p in firmes):  # de cerca, el título caería sobre los ojos
        firmes += [Plano(0, hasta / 2, "normal"), Plano(hasta / 2, hasta, "normal", 1.1)]
    sfx.sort(key=lambda e: e.t)
    piezas.sort(key=lambda p: p.t)
    libres = [p for p in blandos if not any(q.t0 < p.t1 and p.t0 < q.t1 for q in firmes)]
    return Specs(piezas, sfx, sorted(firmes + libres, key=lambda p: p.t0), transiciones, golpes,
                 estilo.musica if musica else None)


def _listas(plan: Plan, duracion: float) -> list[tuple[float, float, list]]:
    """(inicio, duración, puntos) de cada panel de lista. Los puntos seguidos comparten panel;
    si entre dos pasa un rato, el panel se va y vuelve con los que ya se habían dicho."""
    res = []
    for lista in (1, 2):
        ms = sorted((m for m in plan.momentos if m.tipo == "contador" and m.lista == lista), key=lambda m: m.t)
        dichos: list = []
        grupos: list[list] = []
        for m in ms:
            dichos.append((m.t, m.num, _lineas(m.texto)[0]))
            if grupos and m.t - grupos[-1][1] <= PEGADA:
                grupos[-1][1:] = [m.t, list(dichos)]
            else:
                grupos.append([m.t, m.t, list(dichos)])
        for ini, ultimo, puntos in grupos:
            res.append((ini, min(duracion, ultimo + DURACION["contador"]) - ini, puntos))
    return res


def resolver(trabajo: Path) -> Specs:
    """Deja en `montaje.json` todo lo que `montaje.Escena` necesita. Lo que no se puede
    resolver (un clip que no baja, un texto que se pierde) se omite con su sonido."""
    trabajo = Path(trabajo)
    datos = json.loads((trabajo / "trabajo.json").read_text("utf-8"))
    estilo, zonas = estilos.cargar(datos["estilo"]), datos["zonas"]
    f = fuente.abrir(trabajo, datos)
    ruta_pantalla = trabajo / "pantalla.json"
    muestras = ocr.cargar(ruta_pantalla) if ruta_pantalla.exists() else None
    specs = derivar(leer(trabajo / "plan.validado.json"), zonas, estilo, f.dur, muestras,
                    zlib.crc32(trabajo.name.encode("utf-8")),
                    musica=bool(datos.get("musica")))  # un trabajo antiguo no trae la clave: sin música
    fallidas = []
    creditos, usados = [], set()
    clave = broll.leer_clave() if any(p.clase == "broll" for p in specs.piezas) else None

    def rastrear(p: Pieza) -> list:
        return rastreo.seguir(trabajo / "video.mp4", p.params["pantalla"], p.t, p.dur, FPS_RASTREO,
                              p.params["caja"], zonas)

    senales = [p for p in specs.piezas if p.clase == "senalar"]
    with ThreadPoolExecutor(3) as hilos:
        rastros = {id(p): hilos.submit(rastrear, p) for p in senales}
    for p in specs.piezas:
        try:
            if p.clase == "broll":
                clip = broll.obtener(p.params["buscar"], usados, trabajo / "broll", clave)
                if clip is None:
                    raise ValueError("sin clip")
                usados.add(clip.id)
                creditos.append({"autor": clip.autor, "url": clip.url, "buscar": p.params["buscar"], "t": p.t})
                p.params["clip"] = str(clip.archivo.resolve())
            elif p.clase == "senalar":
                cajas = rastros[id(p)].result()
                if sum(c is not None for c in cajas) < rastreo.VISIBLE_MIN * FPS_RASTREO:
                    raise ValueError("el texto se pierde enseguida")
                p.params["cajas"] = [_a_fuente(f, p.t + i / FPS_RASTREO, c) for i, c in enumerate(cajas)]
                p.params["fps"] = FPS_RASTREO
                del p.params["caja"]
        except Exception as e:  # noqa: BLE001 — OCR, red o clip malo: se omite y el resto sigue
            log.warning("Pieza %s en t=%.1f omitida: %s", p.clase, p.t, e if isinstance(e, ValueError) else type(e).__name__)
            fallidas.append(p)
    sin = [e for p in fallidas for e in p.sfx]
    specs.piezas = [p for p in specs.piezas if not any(p is x for x in fallidas)]
    specs.sfx = [e for e in specs.sfx if not any(e is o for o in sin)]  # sin imagen, sin sonido
    # el plano que pedía una pieza omitida tampoco se queda
    specs.planos = [q for q in specs.planos if not any(q.modo in ("foco", "panel") and q.t0 == p.t for p in fallidas)]
    _json(trabajo / "broll.json", creditos)
    elenco = personas.Elenco(analizar_personas(trabajo, f), f.dur)
    pedidos = [Plano(**{**asdict(q), "caja": _a_fuente(f, q.t0, q.caja) if q.caja else None}) for q in specs.planos]
    planos = camara.dirigir(pedidos, f, elenco, _frases(trabajo), estilo.ritmo, estilo.sobrio,
                            tuple(t for t, _ in specs.transiciones),
                            # el título quemado y lo que se enseñe junto a la persona necesitan la imagen entera
                            lambda a, b: a < ((zonas.get("titulo") or {}).get("hasta") or 0.0)
                            or bool(muestras and ocr.hay_texto(muestras, a, b)))
    _json(trabajo / "montaje.json", {
        "piezas": [{"clase": p.clase, "t": p.t, "dur": p.dur, "params": p.params} for p in specs.piezas],
        "planos": [asdict(p) for p in planos], "transiciones": specs.transiciones, "golpes": specs.golpes})
    return specs


def _json(ruta: Path, datos) -> None:
    if datos:
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), "utf-8")
    else:
        ruta.unlink(missing_ok=True)


def _a_fuente(f: fuente.Fuente, t: float, caja):
    """Una caja (x, y, ancho, alto) leída en el short, en píxeles de la fuente."""
    if caja is None:
        return None
    e = camara.base(f, t)
    x, y = camara.fuente_de(e, caja[0], caja[1])
    return x, y, caja[2] / e.escala, caja[3] / e.escala


def _frases(trabajo: Path) -> list[float]:
    """Dónde empieza cada frase o cada pausa: buenos sitios para cambiar de plano."""
    palabras = [Palabra(**p) for p in json.loads((trabajo / "palabras.json").read_text("utf-8"))]
    return [b.inicio for a, b in zip(palabras, palabras[1:])
            if a.texto.rstrip().endswith((".", "?", "!", ",", ":", ";")) or b.inicio - a.fin > 0.25]


def _sin_caras(_img) -> list:
    return []


def analizar_personas(trabajo: Path, f: fuente.Fuente) -> personas.Analisis:
    """Las caras del vídeo, de `personas.json` o recién buscadas."""
    ruta = Path(trabajo) / "personas.json"
    if not ruta.exists():
        try:
            personas.analizar(f, ruta, personas.leer_caras if personas.disponible() else _sin_caras)
        except RuntimeError as error:  # Vision colgado: sin caras se monta igual, con menos planos
            log.warning("Sin análisis de caras: %s", error)
            personas.analizar(f, ruta, _sin_caras)
    return personas.cargar(ruta)


def _pista_musica(m: dict | None, estilo_id: str, duracion: float, tmp: Path,
                  semilla: str) -> Path | None:
    """La música del short: una pista propia del estilo (en rotación) o, si no
    hay o falla, la sintetizada con una variante que depende del trabajo."""
    if not m:
        return None
    tmp.mkdir(parents=True, exist_ok=True)
    destino = tmp / "musica.wav"
    propia = musica.elegir_pista(estilo_id, edicion.DIR_MUSICA)
    if propia is not None:
        try:
            return musica.preparar_pista(propia, duracion, m["fade_out"], destino)
        except Exception as error:  # noqa: BLE001 — la sintetizada siempre vale
            log.warning("Música propia descartada: %s", error)
    return musica.pista(duracion, m["bpm"], m["progresion"], m["fade_out"], destino,
                        variante=zlib.crc32(semilla.encode("utf-8")))


def renderizar(trabajo: Path, borrador: bool = False) -> Path:
    trabajo = Path(trabajo).resolve()
    specs = resolver(trabajo)
    estilo_id = json.loads((trabajo / "trabajo.json").read_text("utf-8"))["estilo"]
    origen = trabajo / "video.mp4"
    duracion = float(componer._duracion(origen))
    tmp = trabajo / "tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    pista_sfx = sonidos.pista(specs.sfx, duracion, tmp / "sfx.wav")
    pista_musica = _pista_musica(specs.musica, estilo_id, duracion, tmp, trabajo.name)
    audio = componer.sonido(origen, tmp / "audio.m4a", [pista_sfx], pista_musica,
                            specs.musica["db"] if specs.musica else 0.0, borrador)
    return componer.unir(montaje.video(trabajo, tmp, borrador), audio, trabajo / "salida.mp4")


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--borrador"]
    if len(args) != 1:
        print("Uso: python -m videopipeline.edicion.renderizar <trabajo> [--borrador]", file=sys.stderr)
        return 1
    try:
        print(renderizar(Path(args[0]), "--borrador" in argv))
    except Exception as e:
        print(f"Error al renderizar: {e}"[:300].replace("\n", " "), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
