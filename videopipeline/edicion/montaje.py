"""El montaje: compone cada fotograma del short (cámara, transiciones, gráficos) y lo codifica.

`renderizar` deja en `montaje.json` lo que hay que montar, ya resuelto; `Escena` lo pinta en
cualquier instante, así que el vídeo se reparte en tramos que se codifican a la vez y la hoja
de muestra sale sin renderizarlo entero.
"""
from __future__ import annotations

import json
import logging
import math
import multiprocessing
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

from videopipeline.edicion import camara as cam
from videopipeline.edicion import estilos, personas, piezas
from videopipeline.edicion import fuente as fte
from videopipeline.edicion.componer import FFMPEG
from videopipeline.edicion.lienzo import H, W, acotar
from videopipeline.steps import filtro_ass

log = logging.getLogger(__name__)
ANTES, DESPUES = 0.2, 0.28  # s de una transición antes y después del corte
PROCESOS = min(4, max(1, (os.cpu_count() or 2) // 3))
MIN_TRAMO = 4.0  # s: por debajo no compensa arrancar otro proceso


def _crear_pieza(p: dict, estilo, camara: cam.Camara, zonas: dict, fps: float) -> piezas.Pieza | None:
    t, dur, q, pal = p["t"], p["dur"], p["params"], estilo.paleta
    sobrio = estilo.sobrio
    techo = (zonas.get("subtitulos") or [1500])[0]
    tope = (zonas.get("banner") or [H])[0]
    match p["clase"]:
        case "etiqueta":
            return piezas.Etiqueta(t, dur, pal, q["lineas"], min(techo, tope), sobrio)
        case "cartel":
            return piezas.Cartel(t, dur, pal, q["lineas"], min(techo, tope), sobrio, q.get("check", False))
        case "frase":
            return piezas.Frase(t, dur, pal, q["palabras"], q["tiempos"], q.get("resalta"), tope, sobrio)
        case "lista":
            return piezas.Lista(t, dur, pal, [tuple(x) for x in q["puntos"]], sobrio)
        case "dato":
            return piezas.Dato(t, dur, pal, q["valor"], q["texto"], q.get("unidad"), sobrio)
        case "comparar":
            return piezas.Comparar(t, dur, pal, q["izquierda"], q["derecha"], q.get("gana"), sobrio)
        case "broll":
            clase = piezas.BrollMitad if q["mitad"] else piezas.Broll
            return clase(t, dur, pal, Path(q["clip"]), q.get("texto"), min(30.0, fps), sobrio)
        case "emoji":
            return piezas.emoji(t, dur, pal, q["emoji"], sobrio)
        case "icono":
            return piezas.insignia(t, dur, pal, q["icono"], sobrio)
        case "error":
            return piezas.Cruz(t, dur, pal, sobrio)
        case "golpe":
            return piezas.Vineta(t, dur, pal, sobrio)
        case "senalar":
            return piezas.Marca(t, dur, pal, q["forma"], _seguidor(camara, t, q["cajas"], q["fps"]), sobrio)
        case "cta":
            return piezas.Cta(t, dur, pal, q["tipo"], q["texto"])
    raise ValueError(f"pieza desconocida: {p['clase']!r}")


def _seguidor(camara: cam.Camara, t: float, cajas: list, fps: float):
    """La caja (x, y, ancho, alto) en el lienzo de un texto cuyas cajas son de la fuente."""
    def caja_en(ts: float):
        c = cajas[min(len(cajas) - 1, int(ts * fps))]
        if c is None:
            return None
        e = camara.en(t + ts)
        x, y = e.a_lienzo(c[0], c[1])
        return x, y, c[2] * e.escala, c[3] * e.escala
    return caja_en


class Escena:
    def __init__(self, trabajo: Path):
        trabajo = Path(trabajo)
        self.datos = json.loads((trabajo / "trabajo.json").read_text("utf-8"))
        m = json.loads((trabajo / "montaje.json").read_text("utf-8"))
        self.f = fte.abrir(trabajo, self.datos)
        estilo = estilos.cargar(self.datos["estilo"])
        elenco = personas.Elenco(personas.cargar(trabajo / "personas.json"), self.f.dur)
        self.camara = cam.Camara(self.f, elenco, [cam.Plano(**{**p, "caja": tuple(p["caja"]) if p["caja"] else None})
                                                  for p in m["planos"]])
        self.transiciones = [(t, tipo) for t, tipo in m["transiciones"]]
        self.golpes = m["golpes"]
        self.margen = piezas.color_margen(estilo.paleta)
        self.siluetas = self.f.limpia and personas.disponible()
        self.piezas = []
        for p in m["piezas"]:
            pieza = _crear_pieza(p, estilo, self.camara, self.datos["zonas"], self.f.cadencia)
            # la cabeza de un instante fijo: el sitio no depende de por dónde se empiece a pintar
            self.piezas.append((pieza, self.camara.cara_lienzo(min(p["t"] + 0.4, self.f.dur))))

    # ---------- vídeo ----------

    def _encuadre(self, t: float) -> cam.Encuadre:
        e = self.camara.en(t)
        for g in self.golpes:
            d = t - g
            if 0 <= d < 0.7 and self.f.limpia:  # acercamiento seco y temblor que se apaga
                k = math.exp(-6 * d)
                e = replace(e, escala=e.escala * (1 + 0.2 * k), cx=e.cx + 20 * k * math.sin(d * 75) / e.escala,
                            cy=e.cy + 14 * k * math.cos(d * 63) / e.escala)
                e = cam.dentro(e, cam.util(self.f, self.camara.elenco, t))
        return e

    def _video(self, img: np.ndarray, e: cam.Encuadre, panel: bool = False) -> np.ndarray:
        if not self.f.limpia and (img.shape[1], img.shape[0]) == (W, H):
            return img.copy()
        x, y, w, h = round(e.x), round(e.y), round(e.w), round(e.h)
        m = np.array([[e.escala, 0, e.w / 2 - e.cx * e.escala], [0, e.escala, e.h / 2 - e.cy * e.escala]])
        modo = cv2.INTER_CUBIC if e.escala > 1.1 else cv2.INTER_LINEAR
        imagen = cv2.warpAffine(img, m, (w, h), flags=modo, borderMode=cv2.BORDER_REPLICATE)
        if w >= W and h >= H:
            return imagen
        lienzo = self._fondo(img, e) if w >= W or not panel else np.full((H, W, 3), self.margen, np.uint8)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        dentro = imagen[y0 - y:y1 - y, x0 - x:x1 - x]
        if panel and w < W:  # una tarjeta: esquinas de abajo redondeadas (las de arriba las tapa el panel)
            m = np.zeros((h, w), np.uint8)
            cv2.rectangle(m, (0, 0), (w, h - 48), 255, -1)
            cv2.rectangle(m, (48, 0), (w - 48, h), 255, -1)
            for cx in (48, w - 49):
                cv2.circle(m, (cx, h - 49), 48, 255, -1, cv2.LINE_AA)
            cv2.copyTo(dentro, m[y0 - y:y1 - y, x0 - x:x1 - x], lienzo[y0:y1, x0:x1])
        else:
            lienzo[y0:y1, x0:x1] = dentro
        return lienzo

    def _fondo(self, img: np.ndarray, e: cam.Encuadre) -> np.ndarray:
        """Lo que se ve, ampliado hasta llenar la pantalla, desenfocado y algo más oscuro."""
        alto = min(self.f.alto, e.h / e.escala)
        ancho = min(self.f.ancho, alto * W / H)
        x, y = int(max(0, min(e.cx - ancho / 2, self.f.ancho - ancho))), int(max(0, e.cy - alto / 2))
        mini = cv2.resize(img[y:y + int(alto), x:x + int(ancho)], (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        mini = cv2.convertScaleAbs(cv2.GaussianBlur(mini, (0, 0), 4), alpha=0.62)
        return cv2.resize(mini, (W, H), interpolation=cv2.INTER_CUBIC)

    def _recortar(self, img: np.ndarray, e: cam.Encuadre, y0: int, y1: int) -> np.ndarray:
        """Opacidad (0-1) de la silueta de la persona en las filas [y0, y1) del lienzo."""
        mini = cv2.resize(img, (960, round(960 * self.f.alto / self.f.ancho)) if self.f.ancho > self.f.alto
                          else (round(960 * self.f.ancho / self.f.alto), 960), interpolation=cv2.INTER_AREA)
        masc = personas.mascara(mini)
        kx, ky = masc.shape[1] / self.f.ancho, masc.shape[0] / self.f.alto
        m = np.array([[e.escala / kx, 0, e.x + e.w / 2 - e.cx * e.escala],
                      [0, e.escala / ky, e.y + e.h / 2 - e.cy * e.escala - y0]])
        fina = cv2.warpAffine(masc, m, (W, y1 - y0), flags=cv2.INTER_LINEAR)
        # se come un poco el borde, que trae un halo del fondo
        fina = cv2.GaussianBlur(fina, (0, 0), 2).astype(np.float32) / 255
        return np.clip((fina - 0.35) / 0.5, 0, 1)

    def _delante(self, lienzo: np.ndarray, video: np.ndarray, img: np.ndarray, e: cam.Encuadre,
                 y0: int, y1: int) -> None:
        """Vuelve a poner a la persona delante de lo ya pintado en las filas [y0, y1)."""
        try:
            a = self._recortar(img, e, y0, y1)[..., None]
        except Exception as error:  # noqa: BLE001 — Vision colgado o roto: se sigue sin recortar a nadie
            log.warning("Sin recorte de la persona: %s", error)
            self.siluetas = False
            return
        zona = lienzo[y0:y1]
        zona[:] = (zona * (1 - a) + video[y0:y1] * a).astype(np.uint8)

    # ---------- fotograma ----------

    def fotograma(self, img: np.ndarray, t: float) -> np.ndarray:
        e = self._encuadre(t)
        plano = self.camara.planos[self.camara.plano(t)]
        video = self._video(img, e, plano.modo == "panel")
        for tc, tipo in self.transiciones:
            if tc - ANTES < t < tc + DESPUES:
                video = _transicion(video, tipo, t - tc)
        vivas = [(p, c) for p, c in self.piezas if p.t <= t < p.t + p.dur]
        lienzo = video.copy()
        for pieza, cabeza in sorted(vivas, key=lambda x: not (x[0].panel or x[0].detras)):
            pieza.pintar(lienzo, t - pieza.t, cabeza)
            tapa = pieza.panel and plano.modo == "panel" and plano.persona is not None
            if (tapa or pieza.detras) and self.siluetas:
                y0, y1 = (max(0, round(e.y)), cam.JUNTA) if tapa else (0, H)
                if y1 > y0:
                    self._delante(lienzo, video, img, e, y0, y1)
        return lienzo

    def subtitulos(self, destino: Path) -> Path | None:
        """El .ass sin los subtítulos que caen durante una pieza que los aparta."""
        if self.f.subs is None:
            return None
        huecos = [(p.t, p.t + p.dur) for p, _ in self.piezas if p.oculta_subs]
        destino.write_text(quitar_dialogos(self.f.subs.read_text("utf-8"), huecos), "utf-8")
        return destino


def _segundos(s: str) -> float:
    h, m, seg = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(seg)


def _reloj(t: float) -> str:
    cs = round(t * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def quitar_dialogos(ass: str, huecos: list[tuple[float, float]]) -> str:
    """El .ass con cada `Dialogue:` recortado para no caer en ningún hueco (o sin él)."""
    lineas = []
    for linea in ass.splitlines():
        if linea.startswith("Dialogue:"):
            campos = linea.split(",", 9)
            a, b = _segundos(campos[1]), _segundos(campos[2])
            tramos = [(a, b)]
            for h0, h1 in huecos:
                tramos = [x for t0, t1 in tramos for x in ((t0, min(t1, h0)), (max(t0, h1), t1)) if x[1] - x[0] > 0.02]
            lineas += [",".join([campos[0], _reloj(t0), _reloj(t1), *campos[3:]]) for t0, t1 in tramos]
        else:
            lineas.append(linea)
    return "\n".join(lineas) + "\n"


# ---------- transiciones ----------

def _desplazar(img: np.ndarray, dx: float, desenfoque: int) -> np.ndarray:
    m = np.float32([[1, 0, dx], [0, 1, 0]])
    img = cv2.warpAffine(img, m, (W, H), borderMode=cv2.BORDER_REFLECT_101)
    return cv2.blur(img, (desenfoque | 1, 1)) if desenfoque > 2 else img


def _transicion(img: np.ndarray, tipo: str, d: float) -> np.ndarray:
    """La imagen a `d` segundos del corte (negativo: antes)."""
    k = acotar(1 + d / ANTES) if d < 0 else acotar(1 - d / DESPUES)  # 1 justo en el corte
    if tipo == "latigazo":
        fuerza = k ** 2.2
        return _desplazar(img, (-W if d < 0 else W) * 0.9 * fuerza, round(260 * fuerza))
    if tipo == "zoom":
        esc = 1 + (0.45 if d < 0 else 0.3) * k ** 2.2
        capas = [cv2.warpAffine(img, cv2.getRotationMatrix2D((W / 2, H * 0.45), 0, esc * (1 + j * 0.05 * k)), (W, H),
                                borderMode=cv2.BORDER_REFLECT_101) for j in range(4)]
        return cv2.addWeighted(cv2.addWeighted(capas[0], 0.5, capas[1], 0.5, 0), 0.5,
                               cv2.addWeighted(capas[2], 0.5, capas[3], 0.5, 0), 0.5, 0)
    if tipo == "destello":
        luz = np.full_like(img, (190, 232, 255))
        return cv2.addWeighted(cv2.convertScaleAbs(img, alpha=1 + 0.5 * k), 1 - 0.85 * k ** 1.6, luz, 0.85 * k ** 1.6, 0)
    # glitch: canales separados y franjas corridas, distintas cada 1/15 s
    azar = np.random.default_rng(int((d + 1) * 15))
    sep = round(34 * k)
    b, g, r = cv2.split(img)
    sal = cv2.merge([np.roll(b, -sep, 1), g, np.roll(r, sep, 1)])
    for _ in range(round(9 * k)):
        y, alto = int(azar.integers(0, H - 60)), int(azar.integers(18, 150))
        sal[y:y + alto] = np.roll(sal[y:y + alto], int(azar.integers(-190, 190) * k), 1)
    return sal


# ---------- salida ----------

def _filtro_final(escena: Escena, subs: Path | None, antes: str, despues: str) -> str:
    """Banner y subtítulos encima del montaje, y de RGB al color de la fuente."""
    c = escena.f.color
    pasos = [antes]
    if escena.f.banner:
        pasos.append(f"null[v];[v][1:v]overlay=0:{escena.f.banner[1]}:format=gbrp")
    if subs:
        pasos.append(filtro_ass(subs.name))
    pasos.append(despues or f"scale=out_color_matrix={fte.matriz_swscale(c)}:out_range=tv:flags={fte.EXACTO},format=yuv420p,"
                 f"setparams=range=tv:colorspace={c['matriz']}:color_primaries={c['primarias']}:color_trc={c['transferencia']}")
    return f"[0:v]{','.join(pasos)}[salida]"


def _entradas(escena: Escena, cadencia: str) -> list[str]:
    banner = ["-i", str(escena.f.banner[0])] if escena.f.banner else []
    return ["-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-framerate", cadencia, "-i", "-", *banner]


def _tramo(trabajo: Path, i0: int, i1: int, destino: Path, borrador: bool) -> Path:
    """Monta y codifica los fotogramas [i0, i1). Corre en su propio proceso."""
    cv2.setNumThreads(2)
    trabajo = Path(trabajo)
    escena = Escena(trabajo)
    f, cad = escena.f, escena.f.cadencia
    subs = escena.subtitulos(destino.with_suffix(".ass"))
    c = f.color
    filtro = _filtro_final(escena, subs, f"setpts=PTS+{i0 / cad:.6f}/TB", "")
    filtro = filtro.replace("[salida]", f"{',scale=720:-2' if borrador else ''},setpts=PTS-STARTPTS[salida]")
    cmd = [FFMPEG, "-y", "-v", "error", *_entradas(escena, f.fps), "-filter_complex", filtro, "-map", "[salida]",
           "-c:v", "libx264", "-preset", "veryfast" if borrador else "medium", "-crf", "26" if borrador else "17",
           "-colorspace", c["matriz"], "-color_primaries", c["primarias"], "-color_trc", c["transferencia"],
           "-color_range", "tv", str(destino)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, cwd=destino.parent) as p:
        try:
            img, lector = None, fte.fotogramas(f, i0 / cad, i1 / cad)
            for i in range(i0, i1):
                img = next(lector, img)  # si la fuente acaba un fotograma antes, se repite el último
                p.stdin.write(escena.fotograma(img, i / cad).data)
        except BrokenPipeError:
            pass  # ffmpeg ha muerto: su error se lee abajo
        _, error = p.communicate()
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg falló al montar: {error.decode(errors='replace')[-600:]}")
    return destino


def video(trabajo: Path, tmp: Path, borrador: bool = False) -> Path:
    """El montaje entero, sin sonido, en `tmp`/video.mp4."""
    trabajo, tmp = Path(trabajo).resolve(), Path(tmp).resolve()
    f = fte.abrir(trabajo, json.loads((trabajo / "trabajo.json").read_text("utf-8")))
    total = max(1, round(f.dur * f.cadencia))
    n = max(1, min(PROCESOS, int(f.dur / MIN_TRAMO)))
    cortes = [round(total * k / n) for k in range(n + 1)]
    tramos = [(trabajo, a, b, tmp / f"tramo_{k}.mp4", borrador) for k, (a, b) in enumerate(zip(cortes, cortes[1:]))]
    if n == 1:
        partes = [_tramo(*tramos[0])]
    else:
        with ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("spawn")) as procesos:
            partes = list(procesos.map(_tramo, *zip(*tramos)))
    lista = tmp / "tramos.txt"
    lista.write_text("".join(f"file '{p.name}'\n" for p in partes))
    destino = tmp / "video.mp4"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lista.name, "-c", "copy",
                    destino.name], check=True, capture_output=True, cwd=tmp)
    return destino


def imagenes(trabajo: Path, tiempos: list[float], tmp: Path) -> list[np.ndarray]:
    """Los fotogramas acabados (BGR 1080×1920) de esos instantes, sin renderizar el vídeo."""
    escena = Escena(trabajo)
    f = escena.f
    tiempos = [min(max(0.0, t), f.dur - 1.5 / f.cadencia) for t in tiempos]

    def leer(t: float) -> np.ndarray:
        return next(fte.fotogramas(f, t, t + 2 / f.cadencia))

    with ThreadPoolExecutor(6) as hilos:
        crudas = list(hilos.map(leer, tiempos))
    crudos = b"".join(escena.fotograma(img, t).tobytes() for img, t in zip(crudas, tiempos))
    subs = escena.subtitulos(tmp / "muestra.ass")
    reloj = "+".join(f"eq(N,{k})*{t:.3f}" for k, t in enumerate(tiempos))
    filtro = _filtro_final(escena, subs, f"setpts='({reloj})/TB'", "format=bgr24")
    sal = subprocess.run([FFMPEG, "-v", "error", *_entradas(escena, "1000"), "-filter_complex", filtro, "-map",
                          "[salida]", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         input=crudos, capture_output=True, check=True, cwd=tmp).stdout
    return list(np.frombuffer(sal, np.uint8).reshape(-1, H, W, 3))
