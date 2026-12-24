"""De dónde salen los fotogramas del montaje.

La app deja en `trabajo.json` → `montaje` la base sin subtítulos de la que se cortó
el short, con el tramo, el encuadre, los subtítulos en un `.ass` y el banner. Desde
ella se puede reencuadrar y poner los subtítulos encima de todo. Si no está (un
trabajo antiguo, o una base rehecha entretanto) se monta sobre el propio `video.mp4`,
con los subtítulos ya quemados y sin mover la imagen.
"""
from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from videopipeline.config import PipelineConfig
from videopipeline.edicion.componer import FFMPEG, _duracion
from videopipeline.subtitles import Palabra, agrupar, generar_ass
from videopipeline.titulo import lineas_titulo
from videopipeline.vertical import ALTO_VERTICAL, ANCHO_VERTICAL, banner_vertical

log = logging.getLogger(__name__)
# sin estas opciones swscale pierde un par de niveles al pasar a RGB
EXACTO = "area+accurate_rnd+full_chroma_int+full_chroma_inp"
HZ, PARECIDO = 4000, 0.7  # para comparar el sonido del short con el de la base
LADO_MAX = 2560  # px: una fuente 4K se lee reducida, que ya sobra para 1080×1920
FFPROBE = str(Path(FFMPEG).with_name("ffprobe"))


@dataclass(frozen=True)
class Fuente:
    ruta: Path
    inicio: float
    dur: float
    ancho: int
    alto: int
    fps: str  # fracción de ffprobe, p. ej. «30000/1001»
    limpia: bool  # sin subtítulos, título ni banner quemados
    encuadre: str = "central"
    cara: tuple[tuple[float, int], ...] = ()  # (t, x) de la ventana del encuadre «cara»
    subs: Path | None = None
    banner: tuple[Path, int] | None = None  # imagen a 1080 de ancho y su y
    color: dict = field(default_factory=lambda: _color({}))  # matriz, primarias y transferencia de la fuente

    @property
    def cadencia(self) -> float:
        n, _, d = self.fps.partition("/")
        return float(n) / float(d or 1)


@dataclass(frozen=True)
class Montaje:
    """De dónde sale un short y qué se le quemó encima, para poder rehacerlo."""
    base: Path
    inicio: float
    encuadre: str
    config: PipelineConfig  # el diseño de los subtítulos
    palabras: list[Palabra]  # vacía: sin subtítulos
    titulo: str
    cara: list[tuple[float, int]]
    banner: Path | None


def guardar(m: Montaje | None, trabajo: Path) -> dict | None:
    """Escribe en `trabajo` los subtítulos y el banner de `m` y devuelve la clave `montaje` de
    `trabajo.json`; None si no se puede, y entonces se montará sobre el short ya cortado."""
    if m is None:
        return None
    try:
        res = {"base": str(m.base), "firma": firma(m.base), "inicio": m.inicio, "encuadre": m.encuadre,
               "cara": m.cara, "subs": None, "banner": None}
        if m.palabras or m.titulo:
            tam = (ANCHO_VERTICAL, ALTO_VERTICAL)
            generar_ass(agrupar(m.palabras, m.config.diseno) if m.palabras else [], m.config.diseno,
                        m.config.posicion_subs, tam, trabajo / "subs.ass", tamano=m.config.tamano_subs,
                        extra=lineas_titulo(m.titulo, tam) if m.titulo else None)
            res["subs"] = "subs.ass"
        if m.banner:
            imagen, y = banner_vertical(m.banner, m.config.posicion_subs)
            imagen.save(trabajo / "banner.png")
            res["banner"] = ["banner.png", y]
        return res
    except (OSError, ValueError) as error:
        log.warning("Sin base para reencuadrar %s: %s", trabajo.name, error)
        return None


def firma(ruta: Path) -> dict:
    info = Path(ruta).stat()
    return {"tam": info.st_size, "mtime": info.st_mtime}


def _sonda(ruta: Path) -> dict:
    salida = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate,color_space,color_primaries,color_transfer", "-of", "json", str(ruta)],
        capture_output=True, text=True, check=True).stdout
    return json.loads(salida)["streams"][0]


def _sonido(ruta: Path, inicio: float, dur: float) -> np.ndarray:
    """Mono a 4 kHz: basta para reconocer una voz."""
    cmd = [FFMPEG, "-v", "error", "-ss", f"{inicio:.5f}", "-i", str(ruta), "-t", f"{dur:.5f}", "-vn", "-ac", "1",
           "-ar", str(HZ), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)


def _mismo_corte(corte: Path, base: Path, inicio: float, dur: float) -> bool:
    """El short suena como ese tramo de la base. Si el vídeo se volvió a procesar después de crear
    el short, sus segundos son otros y la imagen no iría con la voz."""
    a, b = _sonido(corte, 0, dur), _sonido(base, inicio, dur)
    n, margen, trozo = min(len(a), len(b)), HZ // 20, 2 * HZ
    if n < 2 * trozo:
        return False
    a, b = a[margen:n - margen], b[:n]
    desfase = max(range(2 * margen + 1), key=lambda d: float(a @ b[d:d + len(a)]))
    b = b[desfase:desfase + len(a)]
    k = len(a) // trozo
    a, b = a[:k * trozo].reshape(k, trozo), b[:k * trozo].reshape(k, trozo)
    ea, eb = (a * a).sum(1), (b * b).sum(1)
    con_voz = ea > 0.05 * ea.mean()
    return bool(((a * b).sum(1) > PARECIDO * np.sqrt(ea * eb))[con_voz].all() and con_voz.any())


def abrir(trabajo: Path, datos: dict) -> Fuente:
    trabajo = Path(trabajo)
    video = trabajo / "video.mp4"
    corte = _sonda(video)
    dur = float(_duracion(video))
    m = datos.get("montaje")
    if m:
        try:
            base = Path(m["base"])
            if firma(base) != m["firma"]:
                raise ValueError("la base ha cambiado desde que se encoló")
            if float(_duracion(base)) < m["inicio"] + dur - 0.3:
                raise ValueError("la base es más corta que el short")
            if not _mismo_corte(video, base, m["inicio"], dur):
                raise ValueError("el short no sale de ese tramo de la base")
            info = _sonda(base)
            k = min(1.0, LADO_MAX / max(info["width"], info["height"]))
            ancho, alto = (round(v * k / 2) * 2 for v in (info["width"], info["height"]))
            return Fuente(base, float(m["inicio"]), dur, ancho, alto, corte["r_frame_rate"],
                          True, m["encuadre"], tuple((float(t), round(x * k)) for t, x in m.get("cara") or ()),
                          trabajo / m["subs"] if m.get("subs") else None,
                          (trabajo / m["banner"][0], int(m["banner"][1])) if m.get("banner") else None, _color(info))
        except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as error:
            log.warning("Se monta sobre el short ya cortado: %s", error)
    return Fuente(video, 0.0, dur, corte["width"], corte["height"], corte["r_frame_rate"], False, color=_color(corte))


def _color(info: dict) -> dict:
    """Sin etiquetas de color, HD es bt709 (swscale supondría bt601 y cambiaría los tonos)."""
    def valor(clave):
        v = info.get(clave)
        return v if v and v not in ("unknown", "unspecified", "reserved", "gbr") else "bt709"
    return {"matriz": valor("color_space"), "primarias": valor("color_primaries"),
            "transferencia": valor("color_transfer")}


def matriz_swscale(color: dict) -> str:
    return {"bt2020nc": "bt2020", "bt2020c": "bt2020"}.get(color["matriz"], color["matriz"])


def fotogramas(f: Fuente, t0: float = 0.0, t1: float | None = None, ancho: int | None = None):
    """Fotogramas BGR del tramo [t0, t1) del short, a su cadencia; `ancho` los reduce."""
    # Un cuarto de fotograma antes, para que el redondeo del tiempo no se salte el primero, y
    # luego se descuenta: si no, todo iría un fotograma tarde respecto al sonido
    antes = 0.25 / f.cadencia
    t1 = f.dur if t1 is None else t1
    w, h = (f.ancho, f.alto) if ancho is None else (ancho, round(ancho * f.alto / f.ancho / 2) * 2)
    cmd = [FFMPEG, "-v", "error", "-ss", f"{max(0.0, f.inicio + t0 - antes):.5f}", "-i", str(f.ruta), "-t", f"{t1 - t0 + antes:.5f}",
           "-vf", f"setpts=PTS-{antes:.6f}/TB,fps={f.fps}:start_time=0,scale={w}:{h}:in_color_matrix={matriz_swscale(f.color)}:flags={EXACTO}",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=w * h * 3)
    try:
        while len(datos := p.stdout.read(w * h * 3)) == w * h * 3:
            yield np.frombuffer(datos, np.uint8).reshape(h, w, 3)
    finally:
        p.kill()
        p.wait()
