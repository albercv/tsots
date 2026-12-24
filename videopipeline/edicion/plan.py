"""Plan de edición (plan.json): esquema, lectura/escritura y validación.

Los mensajes de error los lee Claude: en español, con el índice del momento,
qué falla y qué se permite.
"""
import json
import math
import re
from dataclasses import asdict, dataclass, replace
from difflib import SequenceMatcher
from pathlib import Path

from videopipeline.edicion import broll, cta as cta_mod, emojis, iconos, numeros, pantalla as pant
from videopipeline.edicion.estilos import Estilo
from videopipeline.edicion.texto import glifos_validos, normalizar
from videopipeline.subtitles import Palabra

TIPOS = ("etiqueta", "titulo", "frase", "contador", "emoji", "golpe", "error", "transicion", "zoom",
         "senalar", "lupa", "broll", "icono", "dato", "comparar", "comenta")
# Duración (s) de cada tipo; la de `frase` depende de lo que se tarda en decirla (`fin_de`).
DURACION = {"etiqueta": 2.2, "titulo": 2.8, "contador": 2.6, "emoji": 1.6,
            "golpe": 0.9, "error": 0.9, "transicion": 0.5,
            "senalar": 2.0, "lupa": 2.8, "broll": broll.DURACION, "icono": 1.8, "dato": 3.0,
            "comparar": 3.6, "comenta": cta_mod.DURACION_CTA}
DURACION_FINAL = 3.7
TOLERANCIA_PALABRA = 0.4
MAX_LINEA = 26
MAX_CONTADOR = 22
MAX_COMPARAR = 18
MIN_FRASE, MAX_FRASE = 2, 8  # palabras
MAX_DUR_FRASE = 5.0
COLA_FRASE = 0.5  # s que la frase sigue en pantalla tras su última palabra
SEG_POR_BROLL = 10
HUECO_LARGO = 7.0  # s sin nada: se sugiere poner algo
# Los que se ven y no pueden coincidir entre sí, salvo las parejas de `_conviven`.
_VISUALES = ("etiqueta", "titulo", "frase", "contador", "emoji", "error", "final", "icono", "senalar", "lupa",
             "dato", "comparar", "broll", "comenta")
DE_BASE_LIMPIA = ("zoom", "lupa", "frase")  # mueven la imagen o apartan los subtítulos
_ADORNOS = ("emoji", "icono", "senalar")  # caben a la vez que una etiqueta o que otro adorno distinto
# Los que mandan sobre la cámara: ni un zoom ni una transición caen dentro.
_DE_CAMARA = ("titulo", "frase", "contador", "dato", "comparar", "broll", "lupa")
FORMAS = ("circulo", "flecha", "subrayado")
_BUSCAR = re.compile(r"^[A-Za-z][A-Za-z' -]*$")
# Lo que pide la cruz roja: «es un error», «está mal», «no se puede», «no funciona».
# Una negación sin más («no es…», «nunca») no es un error.
_ERROR = re.compile(r"\b(?:errore?s?|erroneo|erronea|fall[oa]\w*|mal[oa]?s?|incorrect[oa]s?|equivoc\w*"
                    r"|bugs?|prohibid[oa]s?|no (?:se )?puedes?|no se puede\w*|no funcion\w*|no (?:lo |la )?hagas"
                    r"|no (?:se )?debe\w*|wrong|mistakes?|broken|fail\w*|cannot)\b")
MARGEN_ERROR = 1.5  # s alrededor de t donde se busca de qué se habla


@dataclass
class Momento:
    tipo: str
    t: float = 0.0
    palabra: str | None = None
    texto: list[str] | None = None
    emoji: str | None = None
    lista: int | None = None
    num: int | None = None
    t0: float | None = None
    t1: float | None = None
    pantalla: str | None = None
    forma: str | None = None
    buscar: str | None = None
    icono: str | None = None
    valor: float | None = None
    unidad: str | None = None
    pregunta: str | None = None
    resalta: str | None = None
    mitad: bool | None = None
    izquierda: str | None = None
    derecha: str | None = None
    gana: str | None = None
    tiempos: list[float] | None = None  # lo rellena `validar`: cuándo se dice cada palabra de una frase


@dataclass
class Plan:
    momentos: list[Momento]
    final: dict | None = None


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def leer(ruta: Path) -> Plan:
    try:
        datos = json.loads(Path(ruta).read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"plan.json no es un JSON válido: {e}")
    if not isinstance(datos, dict) or set(datos) - {"momentos", "final"}:
        raise ValueError("plan.json debe ser un objeto con solo las claves 'momentos' y 'final'")
    crudos = datos.get("momentos", [])
    if not isinstance(crudos, list):
        raise ValueError("'momentos' debe ser una lista")
    campos = set(Momento.__dataclass_fields__)
    momentos = []
    for i, m in enumerate(crudos):
        if not isinstance(m, dict):
            raise ValueError(f"Momento {i}: debe ser un objeto")
        if m.get("tipo") not in TIPOS:
            raise ValueError(f"Momento {i}: tipo {m.get('tipo')!r} desconocido; tipos válidos: {', '.join(TIPOS)}")
        extra = set(m) - campos
        if extra:
            raise ValueError(f"Momento {i}: claves desconocidas {sorted(extra)}; permitidas: {sorted(campos)}")
        for k in ("t", "t0", "t1", "valor"):
            if k in m and m[k] is not None and not _num(m[k]):
                raise ValueError(f"Momento {i}: '{k}' debe ser un número (segundos)")
        for k in ("lista", "num"):
            if k in m and m[k] is not None and (not isinstance(m[k], int) or isinstance(m[k], bool)):
                raise ValueError(f"Momento {i}: '{k}' debe ser un entero")
        for k in ("palabra", "emoji", "pantalla", "forma", "buscar", "icono", "unidad", "pregunta",
                  "resalta", "izquierda", "derecha", "gana"):
            if k in m and m[k] is not None and not isinstance(m[k], str):
                raise ValueError(f"Momento {i}: '{k}' debe ser un texto")
        if m.get("mitad") is not None and not isinstance(m["mitad"], bool):
            raise ValueError(f"Momento {i}: 'mitad' debe ser true o false")
        tx = m.get("texto")
        if tx is not None and not (isinstance(tx, str) or (isinstance(tx, list) and all(isinstance(x, str) for x in tx))):
            raise ValueError(f"Momento {i}: 'texto' debe ser una lista de textos (o un texto en contador, dato, frase y broll)")
        momentos.append(Momento(**m))
    final = datos.get("final")
    if final is not None:
        if (not isinstance(final, dict) or set(final) - {"texto", "check"}
                or not isinstance(final.get("texto"), list)
                or not all(isinstance(x, str) for x in final["texto"])
                or not isinstance(final.get("check", False), bool)):
            raise ValueError("'final' debe ser {\"texto\": [líneas], \"check\": true|false}")
        final = {"texto": final["texto"], "check": final.get("check", False)}
    return Plan(momentos, final)


def guardar(plan: Plan, ruta: Path) -> None:
    ms = []
    for m in plan.momentos:
        d = {k: v for k, v in asdict(m).items() if v is not None}
        if m.tipo == "zoom":
            d.pop("t", None)
        ms.append(d)
    datos = {"momentos": ms}
    if plan.final is not None:
        datos["final"] = plan.final
    Path(ruta).write_text(json.dumps(datos, ensure_ascii=False, indent=2), "utf-8")


def _malos(texto: str, check: bool) -> str:
    return "".join(dict.fromkeys(c for c in texto if not glifos_validos(c, check)))


def _revisar_texto(texto, etq: str, maximo: int, campo: str = "texto") -> list[str]:
    """Una cadena corta, sin caracteres raros."""
    if not isinstance(texto, str) or not texto.strip():
        return [f"{etq}: '{campo}' debe ser una cadena no vacía"]
    if len(texto) > maximo:
        return [f"{etq}: '{campo}' tiene {len(texto)} caracteres; máximo {maximo}"]
    if _malos(texto, False):
        return [f"{etq}: {campo} {texto!r} contiene caracteres no permitidos ({_malos(texto, False)}); "
                "solo letras latinas, dígitos y puntuación básica"]
    return []


def _revisar_lineas(lineas, etq: str) -> list[str]:
    if not isinstance(lineas, list) or not 1 <= len(lineas) <= 2:
        return [f"{etq}: 'texto' debe ser una lista de 1 o 2 líneas no vacías, p. ej. \"texto\": [\"HOLA\"]"]
    return [e for l in lineas for e in _revisar_texto(l, etq, MAX_LINEA)]


def _coincidencias_txt(muestras, palabras, t: float) -> str:
    """Las 5 coincidencias más cercanas a t, en orden temporal."""
    cs = sorted(sorted(pant.coincidencias(muestras, palabras), key=lambda c: abs(c.t_palabra - t))[:5],
                key=lambda c: c.t_palabra)
    if not cs:
        return "ahora mismo no hay ninguna coincidencia entre lo dicho y lo visible"
    return "; ".join(f"{c.visible!r} visible en {c.t0:.1f}-{c.t1:.1f} s (palabra {c.palabra!r} en t={c.t_palabra:.2f})"
                     for c in cs)


def _revisar_pantalla(m, etq, pantalla, palabras) -> list[str]:
    if pantalla is None:
        return [f"{etq}: este vídeo no tiene lectura de pantalla; quita el momento"]
    if not m.pantalla or not m.pantalla.strip():
        return [f"{etq}: falta 'pantalla' (el texto que se ve en el vídeo en ese momento)"]
    if m.forma is not None and m.forma not in FORMAS:
        return [f"{etq}: forma {m.forma!r} no válida; permitidas: {', '.join(FORMAS)}"]
    d = pant.buscar(pantalla, m.pantalla, m.t)
    if d is None:
        return [f"{etq}: el texto {m.pantalla!r} no está visible en pantalla en t={m.t:g} (±0.5 s); "
                f"coincidencias disponibles: {_coincidencias_txt(pantalla, palabras, m.t)}"]
    return []


def _revisar_dato(m, etq, numeros_) -> list[str]:
    if not _num(m.valor):
        return [f"{etq}: un dato necesita 'valor' (un número dicho en el vídeo), 'texto' (etiqueta, máx. {MAX_CONTADOR}) "
                "y opcionalmente 'unidad': \"%\""]
    cerca = [n for n in numeros_ if abs(n[0] - m.t) <= 1.5]
    hit = next((n for n in cerca if abs(n[1] - m.valor) <= 1e-6), None)
    if hit is None:
        dichos = ", ".join(f"{n[1]:g} (t={n[0]:.2f})" for n in cerca) or "ninguno"
        return [f"{etq}: el valor {m.valor:g} no se dice en ±1.5 s de t={m.t:g}; números dichos ahí: {dichos}"]
    errs = _revisar_texto(m.texto, etq, MAX_CONTADOR)
    if m.unidad not in (None, "%"):
        errs.append(f"{etq}: unidad {m.unidad!r} no válida; solo se permite \"%\" o nada")
    elif m.unidad == "%" and not hit[3]:
        errs.append(f"{etq}: unidad \"%\" pero el número se dice sin porcentaje; quita 'unidad'")
    return errs


def _misma(dicha: str, escrita: str) -> bool:
    """La misma palabra, o un nombre propio que la transcripción trae mal escrito."""
    a, b = normalizar(dicha), normalizar(escrita)
    return a == b or (len(a) > 3 and SequenceMatcher(None, a, b).ratio() >= 0.7)


def _revisar_frase(m, etq, palabras, duracion: float) -> list[str]:
    """La frase tiene que decirse tal cual a partir de `t`; deja en `m.tiempos` el instante de
    cada palabra y en `m.t1` cuándo se va."""
    if not isinstance(m.texto, str) or not MIN_FRASE <= len(m.texto.split()) <= MAX_FRASE:
        return [f"{etq}: 'texto' debe ser una cadena con {MIN_FRASE} a {MAX_FRASE} palabras seguidas del transcript"]
    if _malos(m.texto, False):
        return [f"{etq}: el texto {m.texto!r} contiene caracteres no permitidos ({_malos(m.texto, False)})"]
    ini = next(i for i, p in enumerate(palabras) if abs(p.inicio - m.t) < 0.02 and normalizar(p.texto) == normalizar(m.palabra))
    pide = m.texto.split()
    dichas = palabras[ini:ini + len(pide)]
    if len(dichas) != len(pide) or not all(_misma(p.texto, x) for p, x in zip(dichas, pide)):
        return [f"{etq}: la frase debe copiar lo que se dice desde t={m.t:g}: "
                f"«{' '.join(p.texto for p in palabras[ini:ini + MAX_FRASE])}»; se pidió «{m.texto}»"]
    m.tiempos = [round(p.inicio, 2) for p in dichas]
    m.t1 = round(min(duracion, dichas[-1].fin + COLA_FRASE), 2)
    if m.t1 - m.t > MAX_DUR_FRASE:
        return [f"{etq}: la frase tarda {m.t1 - m.t:.1f} s; máximo {MAX_DUR_FRASE:g} s: usa menos palabras"]
    if m.resalta and not set(pant.palabras_norm(m.resalta)) <= {normalizar(x) for x in pide}:
        return [f"{etq}: 'resalta' ({m.resalta!r}) debe ser una o más palabras de la propia frase"]
    return []


def fin_de(m: Momento) -> float:
    if m.tipo == "frase" and m.t1 is not None:
        return m.t1
    return m.t + DURACION.get(m.tipo, 2.5)


def inicio_final(dur: float, cta_: bool = True) -> float:
    """El final acaba donde empieza el CTA de seguir (o al acabar el vídeo si no hay CTA)."""
    return dur - DURACION_FINAL - (cta_mod.DURACION_CTA if cta_ else 0.0)


def ventana_comenta(dur: float, zonas: dict) -> tuple[float, float]:
    """Dónde puede empezar comenta, contando por prudencia con un `final` aunque no lo haya."""
    return _desde(zonas), inicio_final(dur) - cta_mod.DURACION_CTA


def ocupados_superiores(momentos: list[Momento], final: dict | None, dur: float,
                        cta_: bool = True) -> list[tuple[float, float]]:
    """Intervalos de la zona superior: lo que el me gusta no puede pisar (los zooms no cuentan)."""
    occ = [(m.t, fin_de(m)) for m in momentos if m.tipo in _VISUALES and m.tipo != "senalar"]
    if final is not None:
        occ.append((max(0.0, inicio_final(dur, cta_)), inicio_final(dur, cta_) + DURACION_FINAL))
    if cta_:
        occ.append((dur - cta_mod.DURACION_CTA, dur))
    return occ


def _desde(zonas: dict) -> float:
    return (zonas.get("titulo") or {}).get("hasta") or 0.0


def tiempos_cta(plan: Plan, zonas: dict, dur: float) -> dict[str, float]:
    """Inicio de cada CTA; sin me gusta si el vídeo es corto o no hay hueco."""
    t = {"sigue": dur - cta_mod.DURACION_CTA}
    t.update({"comenta": m.t for m in plan.momentos if m.tipo == "comenta"})
    mg = cta_mod.hueco_megusta(ocupados_superiores(plan.momentos, plan.final, dur), dur, _desde(zonas))
    if mg is not None:
        t["megusta"] = mg
    return t


def _revisar_pregunta(p, etq) -> list[str]:
    if (not isinstance(p, str) or not p.startswith("¿") or not p.endswith("?")
            or len(p) > cta_mod.MAX_PREGUNTA or not glifos_validos(p, False)):
        return [f"{etq}: 'pregunta' debe empezar por «¿», acabar en «?», tener como mucho "
                f"{cta_mod.MAX_PREGUNTA} caracteres y sin emojis ni caracteres raros, p. ej. \"¿Tú qué opinas?\""]
    return []


def _conviven(a: str, b: str) -> bool:
    return a != b and (a in _ADORNOS or b in _ADORNOS) and {a, b} <= {"etiqueta", *_ADORNOS}


def validar(plan: Plan, palabras: list[Palabra], zonas: dict, estilo: Estilo,
            duracion: float, pantalla: list | None = None,
            broll_disponible: bool = False, cta: bool = True, camara: bool = True) -> tuple[Plan, list[str]]:
    """`camara`: hay una base sin subtítulos con la que reencuadrar (`fuente.Fuente.limpia`)."""
    errs: list[str] = []
    numeros_ = numeros.numeros_dichos(palabras)
    nuevos: list[Momento] = []
    busca = [(normalizar(p.texto), p) for p in palabras]
    hasta = (zonas.get("titulo") or {}).get("hasta")
    # cola reservada al final del vídeo: CTA de seguir y, si lo hay, el rótulo final
    cola = (cta_mod.DURACION_CTA if cta else 0.0) + (DURACION_FINAL if plan.final is not None else 0.0)
    a_com, b_com = ventana_comenta(duracion, zonas)
    cabe = b_com - a_com >= cta_mod.MIN_VENTANA_COMENTA
    permitidos = ", ".join(sorted({*estilo.tipos, "comenta"}))
    for i, m in enumerate(plan.momentos):
        etq = f"Momento {i} ({m.tipo})"
        m = replace(m)
        nuevos.append(m)
        if m.tipo not in estilo.tipos and m.tipo != "comenta":
            errs.append(f"{etq}: el estilo '{estilo.id}' no permite el tipo '{m.tipo}'; "
                        f"permitidos: {permitidos}")
            continue
        if not camara and m.tipo in DE_BASE_LIMPIA:
            errs.append(f"{etq}: este vídeo ya lleva los subtítulos quemados y la cámara no se puede mover; "
                        f"no uses {', '.join(DE_BASE_LIMPIA)}")
            continue
        if m.tipo == "zoom":
            if m.t0 is None or m.t1 is None:
                errs.append(f"{etq}: un zoom necesita 't0' y 't1'")
            elif not (0 <= m.t0 < m.t1 <= duracion):
                errs.append(f"{etq}: zoom con t0={m.t0}, t1={m.t1}; debe cumplirse 0 <= t0 < t1 <= {duracion:g}")
            elif not 1.0 <= m.t1 - m.t0 <= 6.0:
                errs.append(f"{etq}: el zoom dura {m.t1 - m.t0:.2f} s; debe durar entre 1 y 6 s")
            continue
        if not 0 <= m.t <= duracion:
            errs.append(f"{etq}: t={m.t} fuera del vídeo; debe estar entre 0 y {duracion:g} s")
            continue
        if m.tipo != "transicion":
            if not m.palabra:
                errs.append(f"{etq}: falta 'palabra' (la palabra del transcript donde cae el momento)")
                continue
            w = normalizar(m.palabra)
            cand = [p for n, p in busca if n == w and w]
            if not cand:
                errs.append(f"{etq}: la palabra {m.palabra!r} no aparece en el transcript")
                continue
            p = min(cand, key=lambda p: abs(p.inicio - m.t))
            if abs(p.inicio - m.t) > TOLERANCIA_PALABRA:
                errs.append(f"{etq}: la palabra {m.palabra!r} está en t={p.inicio:.2f} (la más cercana), "
                            f"no cerca de t={m.t}; ajusta t a ese valor o elige otra palabra")
                continue
            m.t = round(p.inicio, 2)
        if hasta is not None and m.t < hasta and m.tipo != "golpe":
            errs.append(f"{etq}: t={m.t} cae antes de {hasta:g} s, donde está el título del vídeo; "
                        "ahí solo se permiten 'zoom' y 'golpe'")
        if m.tipo in ("etiqueta", "titulo"):
            errs += _revisar_lineas(m.texto, etq)
        elif m.tipo == "frase":
            errs += _revisar_frase(m, etq, palabras, duracion)
        elif m.tipo == "comparar":
            errs += _revisar_texto(m.izquierda, etq, MAX_COMPARAR, "izquierda")
            errs += _revisar_texto(m.derecha, etq, MAX_COMPARAR, "derecha")
            if m.gana not in (None, "izquierda", "derecha"):
                errs.append(f"{etq}: 'gana' debe ser \"izquierda\", \"derecha\" o no estar")
        elif m.tipo == "contador":
            if m.lista not in (1, 2) or m.num is None or not isinstance(m.texto, str) or not m.texto.strip():
                errs.append(f"{etq}: un contador necesita 'lista' (1 o 2), 'num' y 'texto' (una cadena)")
            else:
                errs += _revisar_texto(m.texto, etq, MAX_CONTADOR)
        elif m.tipo == "error":
            cerca = [p.texto for p in palabras if abs(p.inicio - m.t) <= MARGEN_ERROR]
            if not _ERROR.search(" ".join(normalizar(x) for x in cerca)):
                errs.append(f"{etq}: en t={m.t:g} no se habla de un error ni de algo que está mal o no se puede "
                            f"hacer (se dice: «{' '.join(cerca)}»); una negación normal no lleva cruz: "
                            "quita el momento o usa otro tipo")
        elif m.tipo == "emoji":
            if not m.emoji or not emojis.disponible(m.emoji):
                errs.append(f"{etq}: el emoji {m.emoji!r} no está disponible; usa un emoji común")
        elif m.tipo in ("senalar", "lupa"):
            e = _revisar_pantalla(m, etq, pantalla, palabras)
            errs += e
            if not e:
                m.forma = m.forma or "circulo"
        elif m.tipo == "broll":
            if not broll_disponible:
                errs.append(f"{etq}: no hay clave de Pixabay configurada; quita el B-roll")
            elif (not m.buscar or not 2 <= len(m.buscar.split()) <= 6 or not _BUSCAR.match(m.buscar)):
                errs.append(f"{etq}: 'buscar' debe ser una búsqueda de 2 a 6 palabras en inglés (solo letras latinas), "
                            "p. ej. \"person typing laptop\"")
            if m.texto is not None:
                errs += _revisar_texto(m.texto, etq, MAX_LINEA)
            # sobre una demo, a pantalla completa se perdería: comparte pantalla
            m.mitad = bool(m.mitad) or bool(pantalla and pant.hay_texto(pantalla, m.t, fin_de(m)))
        elif m.tipo == "icono":
            if not m.icono or not m.icono in iconos.ICONOS:
                errs.append(f"{etq}: el icono {m.icono!r} no está disponible; parecidos: "
                            f"{', '.join(iconos.parecidos(m.icono or '')) or 'ninguno'}")
        elif m.tipo == "dato":
            errs += _revisar_dato(m, etq, numeros_)
        elif m.tipo == "comenta":
            errs += _revisar_pregunta(m.pregunta, etq)
            if m.t + cta_mod.DURACION_CTA > duracion - cola + 1e-9:
                errs.append(f"{etq}: el CTA de comentar dura {cta_mod.DURACION_CTA_TXT} s y debe acabar antes de "
                            f"{duracion - cola:g} s (los últimos " + f"{cola:g}".replace(".", ",")
                            + " s son para el final y el CTA de seguir)"
                            + ("; si no cabe, quita el momento comenta" if not cabe else ""))

    max_broll = math.ceil(duracion / SEG_POR_BROLL)
    n_broll = sum(1 for m in plan.momentos if m.tipo == "broll")
    if n_broll > max_broll:
        errs.append(f"Hay {n_broll} B-roll; en {duracion:g} s se permiten como máximo {max_broll}. Quita {n_broll - max_broll}")

    n_dens = sum(1 for m in plan.momentos if m.tipo not in ("zoom", "comenta"))
    maximo = math.ceil(estilo.densidad_max * duracion)
    if n_dens > maximo:
        errs.append(f"Hay {n_dens} momentos (sin contar zoom); el estilo '{estilo.id}' permite como máximo "
                    f"{maximo} en {duracion:g} s. Quita {n_dens - maximo}")

    if cta:
        n_com = sum(1 for m in plan.momentos if m.tipo == "comenta")
        if n_com > 1 or (n_com == 0 and cabe):
            errs.append(f"Hay {n_com} momentos 'comenta'; debe haber exactamente uno, al acabar la frase "
                        "más polémica, con una 'pregunta' para los comentarios")
        if duracion >= cta_mod.MIN_DUR_MEGUSTA and cta_mod.hueco_megusta(
                ocupados_superiores(nuevos, plan.final, duracion), duracion, _desde(zonas)) is None:
            a, b = max(_desde(zonas), cta_mod.VENTANA_MEGUSTA[0] * duracion), cta_mod.VENTANA_MEGUSTA[1] * duracion
            errs.append(f"No queda un hueco de {cta_mod.DURACION_CTA_TXT} s libre en la zona superior entre el segundo {a:g} y el {b:g} "
                        "para el CTA de me gusta; quita o mueve un momento de ese tramo")

    if plan.final is not None:
        etq = "Final"
        errs += _revisar_lineas(plan.final["texto"], etq)

    # solapes (solo momentos con tiempo ya válido)
    def ok(m): return m.tipo != "zoom" and 0 <= m.t <= duracion
    items = [(i, m.tipo, m.t, fin_de(m), m) for i, m in enumerate(nuevos) if ok(m)]
    items += [(i, "zoom", m.t0, m.t1, m) for i, m in enumerate(nuevos)
              if m.tipo == "zoom" and m.t0 is not None and m.t1 is not None]
    if plan.final is not None:
        ini = inicio_final(duracion, cta)
        items.append(("final", "final", max(0.0, ini), ini + DURACION_FINAL, None))
    if cta:  # el CTA de seguir choca con lo visual igual que comenta
        items.append(("sigue", "comenta", duracion - cta_mod.DURACION_CTA, duracion, None))
    for a in range(len(items)):
        for b in range(a + 1, len(items)):
            ia, ta, sa, ea, ma = items[a]
            ib, tb, sb, eb, mb = items[b]
            sol = min(ea, eb) - max(sa, sb)
            nom = lambda i, t: {"final": "el final", "sigue": f"el CTA de seguir (últimos {cta_mod.DURACION_CTA_TXT} s)"}.get(
                i, f"el momento {i} ({t})")
            if ta == tb == "transicion":
                if abs(sa - sb) < 1.0:
                    errs.append(f"Momentos {ia} y {ib}: dos transiciones a menos de 1 s; sepáralas")
                continue
            if sol <= 1e-9:
                continue
            if {ta, tb} & {"zoom", "transicion"}:
                otro = tb if ta in ("zoom", "transicion") else ta
                if otro in _DE_CAMARA or ta == tb == "zoom":
                    errs.append(f"{nom(ia, ta).capitalize()} y {nom(ib, tb)} coinciden ({sol:.2f} s de solape) y los "
                                "dos mueven la cámara; sepáralos en el tiempo")
                continue
            if ta not in _VISUALES or tb not in _VISUALES or _conviven(ta, tb):
                continue
            if ta == tb == "contador" and ma.lista == mb.lista:
                continue
            errs.append(f"{nom(ia, ta).capitalize()} y {nom(ib, tb)} coinciden en pantalla "
                        f"({sol:.2f} s de solape); sepáralos en el tiempo")

    # contadores consecutivos por lista
    for lista in (1, 2):
        cs = sorted((m for m in nuevos if m.tipo == "contador" and m.lista == lista and m.num is not None),
                    key=lambda m: m.t)
        nums = [m.num for m in cs]
        if nums and nums != list(range(1, len(nums) + 1)):
            errs.append(f"Lista {lista} de contadores: los números en orden temporal son {nums}; "
                        f"deben ser consecutivos desde 1 ({list(range(1, len(nums) + 1))})")
    return Plan(nuevos, plan.final), errs


_palabras = pant.palabras_norm


def _repite(a: list[str], b: list[str]) -> bool:
    """Una lista de palabras está dentro de la otra, con palabras enteras y al menos MIN_LETRAS letras."""
    corta, larga = sorted((a, b), key=len)
    return pant.posicion_palabras(larga, corta) >= 0


def sugerencias(plan: Plan, pantalla: list | None, zonas: dict | None = None, estilo: Estilo | None = None,
                dur: float = 0.0) -> list[str]:
    """Avisos que no bloquean: Claude puede aplicarlos o ignorarlos."""
    sug = []
    for i, m in enumerate(plan.momentos):
        if m.tipo != "etiqueta" or not pantalla or not isinstance(m.texto, list):
            continue
        lineas = [_palabras(l) for l in m.texto] + [_palabras(" ".join(m.texto))]
        ya = [normalizar(o.pantalla or "") for o in plan.momentos if o.tipo in ("senalar", "lupa")
              and o.t < fin_de(m) and m.t < fin_de(o)]  # ya señalado a la vez
        for ms in (x for x in pantalla if abs(x.t - m.t) <= 0.5):
            vis = next((d.texto for d in ms.detecciones for l in lineas if _repite(l, _palabras(d.texto))
                        and not any(s and s in normalizar(d.texto) for s in ya)), None)
            if vis:
                sug.append(f"Sugerencia: la etiqueta del momento {i} repite lo que ya se ve en pantalla ({vis!r}); "
                           f"considera un momento 'senalar' con \"pantalla\": {vis!r} en su lugar")
                break
    orden = sorted((m for m in plan.momentos if m.tipo not in ("zoom", "transicion", "contador")), key=lambda m: m.t)
    racha = 1
    for a, b in zip(orden, orden[1:]):
        racha = racha + 1 if a.tipo == b.tipo else 1
        if racha == 3:
            sug.append(f"Sugerencia: tres momentos '{b.tipo}' seguidos (el último en t={b.t:g}); "
                       "alterna con otros tipos para dar variedad")
    if dur and estilo and not estilo.sobrio:
        ini = _desde(zonas or {})
        for t0, t1 in _huecos(plan, ini, dur - cta_mod.DURACION_CTA):
            sug.append(f"Sugerencia: entre el segundo {t0:.1f} y el {t1:.1f} no pasa nada; "
                       "¿hay ahí una frase, un dato o una imagen que merezca un momento?")
    return sug


def _huecos(plan: Plan, desde: float, hasta: float) -> list[tuple[float, float]]:
    """Tramos de más de HUECO_LARGO s sin ningún momento."""
    res = []
    for a, b in sorted((m.t0, m.t1) if m.tipo == "zoom" else (m.t, fin_de(m)) for m in plan.momentos) + [(hasta, hasta)]:
        if a - desde > HUECO_LARGO:
            res.append((desde, a))
        desde = max(desde, b)
    return res
