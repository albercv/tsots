"""Quién sale en el vídeo y dónde: caras, quién habla, cortes de plano y recorte de la persona.

Usa Vision (macOS). `analizar` recorre el short una vez y guarda `personas.json`; sin
Vision no hay caras y el montaje se queda en los planos que no las necesitan.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from videopipeline.edicion.fuente import Fuente, fotogramas
from videopipeline.edicion.pantalla import con_limite

log = logging.getLogger(__name__)

MUESTRAS_S = 8  # caras por segundo
ANCHO_ANALISIS = 640
ALTO_GRANDE = 0.26  # alto de la cara / alto del vídeo: por debajo es una ventanita, no un primer plano
SALTO = 0.14  # fracción del ancho: más lejos que esto entre muestras es otra persona
CORTE = 22.0  # diferencia media de gris entre fotogramas seguidos que delata un cambio de plano
VENTANA_HABLA = 1.0  # s a cada lado con los que se mide cuánto se mueve la boca
SUAVIZADO = 0.7  # s de la media con la que la cámara sigue una cara
OSCURO = 60  # nivel hasta el que una línea lisa cuenta como franja o como hueco entre ventanas
LISO = 8  # lo que puede variar el nivel a lo largo de esa línea
UTIL_MIN = 0.4  # menos superficie útil que esto no son franjas


@dataclass(frozen=True)
class Cara:
    x: float  # centro y tamaño, en fracción del ancho y el alto del vídeo
    y: float
    w: float
    h: float
    boca: float = 0.0  # apertura de la boca / alto de la cara
    ventana: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)  # x0, y0, x1, y1 de su recuadro en una videollamada


@dataclass(frozen=True)
class Analisis:
    cortes: tuple[float, ...]
    muestras: tuple[tuple[float, tuple[Cara, ...]], ...]
    bordes: tuple[tuple[float, float, float, float], ...] = ()  # por muestra: x0, y0, x1, y1 de lo que no es franja negra


def disponible() -> bool:
    try:
        import Quartz  # noqa: F401
        import Vision  # noqa: F401
        return True
    except Exception:  # noqa: BLE001 — sin pyobjc o sin macOS
        return False


def _imagen_cg(bgr: np.ndarray):
    import Quartz
    h, w = bgr.shape[:2]
    datos = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA).tobytes()
    proveedor = Quartz.CGDataProviderCreateWithCFData(Quartz.CFDataCreate(None, datos, len(datos)))
    return Quartz.CGImageCreate(w, h, 8, 32, 4 * w, Quartz.CGColorSpaceCreateDeviceRGB(),
                                Quartz.kCGImageAlphaNoneSkipFirst | Quartz.kCGBitmapByteOrder32Little,
                                proveedor, None, False, Quartz.kCGRenderingIntentDefault)


def _apertura(obs) -> float:
    marcas = obs.landmarks()
    labios = marcas.innerLips() if marcas else None
    if not labios or not labios.pointCount():
        return 0.0
    ys = [p.y for p in labios.normalizedPoints()[:labios.pointCount()]]
    return max(ys) - min(ys)


def leer_caras(bgr: np.ndarray) -> list[Cara]:
    return con_limite(_leer_caras, bgr)


def _leer_caras(bgr: np.ndarray) -> list[Cara]:
    import objc
    import Vision
    with objc.autorelease_pool():
        peticion = Vision.VNDetectFaceLandmarksRequest.alloc().init()
        Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            _imagen_cg(bgr), None).performRequests_error_([peticion], None)
        caras = []
        for obs in peticion.results() or []:
            c = obs.boundingBox()  # origen abajo a la izquierda
            caras.append(Cara(c.origin.x + c.size.width / 2, 1 - c.origin.y - c.size.height / 2,
                              c.size.width, c.size.height, _apertura(obs)))
        return caras


def mascara(bgr: np.ndarray) -> np.ndarray:
    """La silueta de las personas (0-255), del tamaño que devuelve Vision."""
    return con_limite(_mascara, bgr)


def _mascara(bgr: np.ndarray) -> np.ndarray:
    import objc
    import Quartz
    import Vision
    with objc.autorelease_pool():
        peticion = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
        peticion.setQualityLevel_(Vision.VNGeneratePersonSegmentationRequestQualityLevelAccurate)
        peticion.setOutputPixelFormat_(Quartz.kCVPixelFormatType_OneComponent8)
        Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            _imagen_cg(bgr), None).performRequests_error_([peticion], None)
        bufer = peticion.results()[0].pixelBuffer()
        Quartz.CVPixelBufferLockBaseAddress(bufer, 1)
        try:
            w, h = Quartz.CVPixelBufferGetWidth(bufer), Quartz.CVPixelBufferGetHeight(bufer)
            paso = Quartz.CVPixelBufferGetBytesPerRow(bufer)
            datos = Quartz.CVPixelBufferGetBaseAddress(bufer).as_buffer(paso * h)
            return np.frombuffer(datos, np.uint8).reshape(h, paso)[:, :w].copy()
        finally:
            Quartz.CVPixelBufferUnlockBaseAddress(bufer, 1)


def _lisas(luz: np.ndarray) -> np.ndarray:
    """Qué filas de `luz` son de un solo tono oscuro."""
    p3, p97 = np.percentile(luz, (3, 97), axis=1)
    return (p97 < OSCURO) & (p97 - p3 <= LISO)


def _borde(luz: np.ndarray) -> tuple[float, float, float, float]:
    """Dónde hay imagen (x0, y0, x1, y1 en fracción), sin las franjas lisas de los lados."""
    h, w = luz.shape
    xs, ys = np.flatnonzero(~_lisas(luz.T)), np.flatnonzero(~_lisas(luz))
    if not len(xs) or not len(ys):
        return 0.0, 0.0, 1.0, 1.0
    # un píxel menos en los lados con franja: el del borde viene mezclado con ella
    a, b, c, d = xs[0], ys[0], xs[-1] + 1, ys[-1] + 1
    return (a + 2 * (a > 0)) / w, (b + 2 * (b > 0)) / h, (c - 2 * (c < w)) / w, (d - 2 * (d < h)) / h


def _ventana(luz: np.ndarray, c: Cara) -> tuple[float, float, float, float]:
    """El recuadro de `c` si la imagen es una rejilla de ventanas: hasta la primera línea lisa
    en cada dirección que tenga algo detrás (otra ventana, los botones de la llamada)."""
    h, w = luz.shape

    def hasta(lineas: np.ndarray) -> int | None:
        lisas = np.flatnonzero(_lisas(lineas)) if len(lineas) else []
        return int(lisas[0]) if len(lisas) and not _lisas(lineas[lisas[0]:]).all() else None

    x0, x1 = (int(np.clip((c.x + k * c.w) * w, 0, w)) for k in (-1, 1))
    y0, y1 = (int(np.clip((c.y + k * c.h) * h, 0, h)) for k in (-0.6, 0.6))
    xa, xb = (int(np.clip((c.x + k * c.w) * w, 0, w)) for k in (-0.8, 0.8))
    ya, yb = (int(np.clip((c.y + k * c.h) * h, 0, h)) for k in (-0.9, 0.8))
    izq, der = hasta(luz[y0:y1, :xa].T[::-1]), hasta(luz[y0:y1, xb:].T)
    arr, aba = hasta(luz[:ya, x0:x1][::-1]), hasta(luz[yb:, x0:x1])
    return ((xa - izq + 1) / w if izq is not None else 0.0, (ya - arr + 1) / h if arr is not None else 0.0,
            (xb + der - 1) / w if der is not None else 1.0, (yb + aba - 1) / h if aba is not None else 1.0)


def _redondeo(valores) -> tuple[float, ...]:
    return tuple(round(float(v), 4) for v in valores)


def analizar(f: Fuente, destino: Path, leer=leer_caras) -> Analisis:
    cada = max(1, round(f.cadencia / MUESTRAS_S))
    cortes, muestras, bordes, previo = [], [], [], None
    for i, img in enumerate(fotogramas(f, ancho=min(ANCHO_ANALISIS, f.ancho))):
        gris = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (64, 64), interpolation=cv2.INTER_AREA)
        if previo is not None and float(cv2.absdiff(gris, previo).mean()) > CORTE:
            cortes.append(round(i / f.cadencia, 4))
        previo = gris
        if i % cada == 0:
            luz = img.max(axis=2)
            muestras.append((round(i / f.cadencia, 4), tuple(replace(c, ventana=_ventana(luz, c)) for c in leer(img))))
            bordes.append(_redondeo(_borde(luz)))
    an = Analisis(tuple(cortes), tuple(muestras), tuple(bordes))
    Path(destino).write_text(json.dumps({
        "version": 1, "cortes": an.cortes, "bordes": an.bordes,
        "muestras": [[t, [[*_redondeo((c.x, c.y, c.w, c.h, c.boca)), _redondeo(c.ventana)] for c in cs]]
                     for t, cs in an.muestras]}), "utf-8")
    return an


def cargar(ruta: Path) -> Analisis:
    d = json.loads(Path(ruta).read_text("utf-8"))
    return Analisis(tuple(d["cortes"]), tuple((t, tuple(Cara(*c[:5], tuple(c[5])) for c in cs)) for t, cs in d["muestras"]),
                    tuple(map(tuple, d["bordes"])))


class Elenco:
    """Las personas del vídeo en el tiempo: cada una es la pista de una cara grande."""

    def __init__(self, an: Analisis, dur: float):
        self.dur, self.cortes = dur, an.cortes
        limites = [0.0, *an.cortes, dur + 1]
        self._utiles = []  # (hasta, x0, y0, x1, y1) de cada plano de la fuente
        for a, b in zip(limites, limites[1:]):
            de = [r for (t, _), r in zip(an.muestras, an.bordes) if a <= t < b]
            x0, y0, x1, y1 = [f(v) for f, v in zip((min, min, max, max), zip(*de))] if de else (0.0, 0.0, 1.0, 1.0)
            if (x1 - x0) * (y1 - y0) < UTIL_MIN:  # una imagen oscura, no unas franjas
                x0, y0, x1, y1 = 0.0, 0.0, 1.0, 1.0
            self._utiles.append((b, x0, y0, x1, y1))
        self.pistas: list[list[tuple[float, Cara]]] = []
        activas: list[list[tuple[float, Cara]]] = []
        for t, caras in an.muestras:
            activas = [p for p in activas if t - p[-1][0] <= 1.0]
            for c in sorted((c for c in caras if c.h >= ALTO_GRANDE), key=lambda c: -c.h):
                cerca = [p for p in activas if p[-1][0] < t and abs(p[-1][1].x - c.x) < SALTO]
                if cerca:
                    min(cerca, key=lambda p: abs(p[-1][1].x - c.x)).append((t, c))
                else:
                    activas.append([(t, c)])
                    self.pistas.append(activas[-1])
        self.pistas = [p for p in self.pistas if p[-1][0] - p[0][0] >= 0.6]

    def util(self, t: float) -> tuple[float, float, float, float]:
        """La parte de la imagen sin franjas negras (x0, y0, x1, y1 en fracción) en el plano de `t`."""
        return next((tuple(u) for b, *u in self._utiles if t < b), (0.0, 0.0, 1.0, 1.0))

    def ventana(self, i: int, t: float) -> tuple[float, float, float, float]:
        """El recuadro de la pista `i` en una videollamada; si no lo es, lo útil de la imagen."""
        a = max([-1.0] + [c for c in self.cortes if c <= t])
        b = min([self.dur + 1] + [c for c in self.cortes if c > t])
        vs = [c.ventana for s, c in self.pistas[i] if a <= s < b] or [c.ventana for _, c in self.pistas[i]]
        x0, y0, x1, y1 = (median(v) for v in zip(*vs))
        u = self.util(t)
        x0, y0, x1, y1 = max(x0, u[0]), max(y0, u[1]), min(x1, u[2]), min(y1, u[3])
        c = self.cara(i, t)
        # más estrecho no es una ventana: es un fondo liso junto a la persona
        return (x0, y0, x1, y1) if x1 - x0 >= 1.8 * c.w and y1 - y0 >= 1.3 * c.h else u

    def _hasta(self, i: int) -> tuple[float, float]:
        """Tramo de la pista `i`, estirado hasta el corte de plano si acaba junto a él."""
        a, b = self.pistas[i][0][0], self.pistas[i][-1][0]
        antes = max([0.0] + [c for c in self.cortes if c <= a + 1e-6])
        despues = min([self.dur] + [c for c in self.cortes if c > b])
        return (antes if a - antes < 0.4 else a), (despues if despues - b < 0.4 else b)

    def presentes(self, t0: float, t1: float) -> list[int]:
        """Pistas que se ven durante todo [t0, t1], de izquierda a derecha."""
        ids = [i for i in range(len(self.pistas))
               if self._hasta(i)[0] <= t0 + 0.05 and self._hasta(i)[1] >= t1 - 0.05]
        return sorted(ids, key=lambda i: self.cara(i, (t0 + t1) / 2).x)

    def cara(self, i: int, t: float) -> Cara:
        """La cara de la pista en `t`, suavizada para que la cámara no tiemble. Solo con
        muestras del mismo plano: en un corte la cámara salta con la imagen."""
        a = max([-1.0] + [c for c in self.cortes if c <= t])
        b = min([self.dur + 1] + [c for c in self.cortes if c > t])
        pista = [p for p in self.pistas[i] if a <= p[0] < b] or self.pistas[i]
        cerca = [c for s, c in pista if abs(s - t) <= SUAVIZADO] or [min(pista, key=lambda p: abs(p[0] - t))[1]]
        n = len(cerca)
        return Cara(*(sum(getattr(c, k) for c in cerca) / n for k in ("x", "y", "w", "h")))

    def _habla(self, i: int, t: float) -> float:
        bocas = [c.boca for s, c in self.pistas[i] if abs(s - t) <= VENTANA_HABLA]
        return float(np.std(bocas)) if len(bocas) > 2 else 0.0

    def quien(self, t0: float, t1: float) -> int | None:
        """Quién habla en [t0, t1]: a quien más se le mueve la boca. None si no hay nadie."""
        ids = self.presentes(t0, t1)
        if len(ids) < 2:
            return ids[0] if ids else None
        pasos = np.linspace(t0, t1, max(2, round((t1 - t0) * 2)))
        return max(ids, key=lambda i: median(self._habla(i, t) for t in pasos))

    def tramos(self) -> list[tuple[float, float, int]]:
        """(t0, t1, cuántas personas en grande) de todo el vídeo; 0 es pantalla u otra imagen."""
        paso = 0.25
        res: list[tuple[float, float, int]] = []
        for k in range(int(self.dur / paso)):
            t = k * paso
            n = sum(a <= t < b for a, b in map(self._hasta, range(len(self.pistas))))
            if res and res[-1][2] == n:
                res[-1] = (res[-1][0], t + paso, n)
            else:
                res.append((t, t + paso, n))
        return [r for r in res if r[1] - r[0] >= 0.5]
