"""Los gráficos del montaje. Cada pieza sabe pintarse en cualquier instante de su tramo.

`pintar(lienzo, ts, cabeza)` dibuja sobre el fotograma ya encuadrado; `ts` son los segundos
desde que empieza la pieza y `cabeza`, (x, y, alto) de la cara en el lienzo o None. Las de
`Panel` ocupan la parte de arriba y dejan a la persona debajo; las que tienen `detras` se
dibujan tras la silueta de la persona.
"""
from __future__ import annotations

import math
from functools import cached_property

import cv2
import numpy as np
from PIL import Image, ImageDraw

from videopipeline.edicion import broll, cta, emojis
from videopipeline.edicion.camara import CABEZA_FUERA, JUNTA
from videopipeline.edicion.estilos import Paleta
from videopipeline.edicion.iconos import ICONOS
from videopipeline.edicion.lienzo import (H, W, acotar, ajustar, ancho_texto, caja, con_sombra, degradado, frenada,
                                          fuente, fundir, icono, img_texto, muelle, partir, pegar, sprite, suave)

BLANCO, NEGRO, ROJO = (255, 255, 255), (12, 12, 14), (255, 45, 70)
SALIDA = 0.2  # s que tarda una pieza en irse
ARRIBA = 230  # px de arriba que tapan los botones de las apps
ANCHO_UTIL = 940

SUELO = JUNTA - CABEZA_FUERA  # hasta aquí asoma la cabeza: el contenido del panel, por encima
CORONILLA = 1.0  # alturas de cara desde su centro hasta lo alto del pelo


def _claro(c, k: float):
    """`c` mezclado con blanco (k > 0) o con negro (k < 0)."""
    hacia = 255 if k > 0 else 0
    return tuple(round(v + (hacia - v) * abs(k)) for v in c[:3])


def _palabra(texto: str, f, color) -> np.ndarray:
    return sprite(con_sombra(img_texto(texto, f, color), radio=max(8, f.size // 9), dy=max(4, f.size // 22),
                             opacidad=0.6))


class Pieza:
    panel = False
    detras = False
    oculta_subs = False

    def __init__(self, t: float, dur: float, paleta: Paleta, sobrio: bool = False):
        self.t, self.dur, self.paleta, self.sobrio = t, dur, paleta, sobrio

    def _sale(self, ts: float) -> float:
        """1 mientras está; baja a 0 al acabar."""
        return acotar((self.dur - ts) / SALIDA)

    def _entra(self, ts: float) -> float:
        """Escala de entrada: con rebote o, en los estilos sobrios, sin él."""
        return frenada(ts / 0.35) if self.sobrio else muelle(ts)

    def pintar(self, lienzo: np.ndarray, ts: float, cabeza) -> None:
        raise NotImplementedError


# ---------- texto ----------

class Etiqueta(Pieza):
    """Una o dos líneas grandes; la última, sobre un bloque de acento que se despliega."""

    def __init__(self, t, dur, paleta, lineas: list[str], techo_subs: int, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.lineas, self.techo_subs = [l.upper() for l in lineas], techo_subs
        self.y = None

    @cached_property
    def _capas(self):
        filas = []
        for k, linea in enumerate(self.lineas):
            f = ajustar(linea, self.paleta.fuente, 124, ANCHO_UTIL - 90)
            fila = self.bloque = None
            if k == len(self.lineas) - 1:
                texto = img_texto(linea, f, _sobre(self.paleta.acento))
                alto = round(f.size * 1.3)
                bloque = caja(texto.width + 76, alto, 26, _claro(self.paleta.acento, 0.12), self.paleta.acento)
                x, y = (bloque.width - texto.width) // 2, round((alto - f.size * 0.73) / 2 - (f.getmetrics()[0] - f.size * 0.73))
                junto = bloque.copy()
                junto.alpha_composite(texto, (x, max(0, y)))
                fila = (sprite(con_sombra(junto)), alto)
            else:
                fila = (_palabra(linea, f, BLANCO), round(f.size * 1.04))
            filas.append(fila)
        return filas

    def pintar(self, lienzo, ts, cabeza):
        alto = sum(a for _, a in self._capas)
        if self.y is None:
            self.y = _hueco(alto, cabeza, self.techo_subs)
        y, fuera = self.y - alto / 2, self._sale(ts)
        for k, (sp, a) in enumerate(self._capas):
            e = self._entra(ts - 0.09 * k)
            giro = 0 if self.sobrio else 2.2 * (1 + 2 * (1 - acotar(ts / 0.3)))
            pegar(lienzo, sp, W / 2, y + a / 2 + 60 * (1 - min(1.0, e)), max(0.0, e) * (0.9 + 0.1 * fuera), giro,
                  acotar(ts / 0.1) * fuera)
            y += a


def _sobre(color) -> tuple[int, int, int]:
    """Blanco o casi negro, lo que mejor se lea sobre `color`."""
    r, g, b = color[:3]
    return NEGRO if 0.299 * r + 0.587 * g + 0.114 * b > 165 else BLANCO


def _hueco(alto: float, cabeza, techo_subs: int) -> float:
    """y del centro para un texto de `alto` sin tapar la cara: encima de la cabeza si cabe; si
    no, entre la barbilla y los subtítulos; y si tampoco, arriba."""
    arriba = ARRIBA + alto / 2 + 20
    if cabeza is None:
        return arriba + 60
    _, y, cara = cabeza
    coronilla, barbilla = y - CORONILLA * cara, y + 0.62 * cara
    if coronilla - ARRIBA >= alto + 30:
        return max(arriba, coronilla - alto / 2 - 40)
    if techo_subs - barbilla >= alto + 40:
        return techo_subs - 30 - alto / 2
    return arriba


class Cartel(Pieza):
    """El título o el cierre: líneas a todo el ancho que suben desde su base, con el vídeo
    oscurecido. Si hay sitio sobre la cabeza, va por detrás de la persona."""

    def __init__(self, t, dur, paleta, lineas: list[str], techo_subs: int, sobrio=False, check=False):
        super().__init__(t, dur, paleta, sobrio)
        self.lineas, self.check, self.techo_subs = [l.upper() for l in lineas], check, techo_subs
        self.y = None

    @cached_property
    def _capas(self):
        filas = []
        for k, linea in enumerate(self.lineas):
            f = ajustar(linea, self.paleta.fuente, 210, 980)
            color = self.paleta.acento if k == len(self.lineas) - 1 and len(self.lineas) > 1 else BLANCO
            filas.append((_palabra(linea, f, color), round(f.size * 0.92)))
        return filas

    @cached_property
    def _visto(self):
        base = caja(150, 150, 75, _claro(self.paleta.acento, 0.15), self.paleta.acento)
        base.alpha_composite(icono("check", 110, _sobre(self.paleta.acento)), (20, 20))
        return sprite(con_sombra(base))

    def _colocar(self, cabeza) -> None:
        """Fija `y` (arriba del bloque) y `talla`. Por detrás de la cabeza, que pisa un poco la
        última línea, si cabe aunque sea algo más pequeño; si no, delante, sobre los subtítulos."""
        alto = (180 if self.check else 0) + sum(a for _, a in self._capas)
        self.y, self.talla = 700.0 - alto / 2, 1.0
        if cabeza:
            suelo = cabeza[1] - CORONILLA * cabeza[2] + 0.15 * self._capas[-1][1]
            talla = acotar((suelo - ARRIBA) / alto)
            self.detras = talla >= 0.5
            if self.detras:
                self.talla = talla
                self.y = max(ARRIBA, suelo - alto * talla)
            else:
                self.y = self.techo_subs - 40 - alto

    def pintar(self, lienzo, ts, cabeza):
        if self.y is None:
            self._colocar(cabeza)
        fuera = self._sale(ts)
        fundir(lienzo, _velo(), 0.62 * acotar(ts / 0.2) * fuera)
        y, z = self.y, self.talla
        if self.check:
            pegar(lienzo, self._visto, W / 2, y + 75 * z, z * self._entra(ts - 0.45), 0, fuera)
            y += 180 * z
        for k, (sp, a) in enumerate(self._capas):
            e = frenada((ts - 0.1 * k) / 0.45)
            pegar(lienzo, sp, W / 2, y + a * z / 2 + 130 * (1 - e), z * (0.86 + 0.14 * e + 0.015 * ts), 0,
                  acotar((ts - 0.1 * k) / 0.15) * fuera)
            y += a * z


_VELO: list[np.ndarray] = []


def _velo() -> np.ndarray:
    """Negro a pantalla completa, para oscurecer con `fundir`."""
    if not _VELO:
        v = np.zeros((H, W, 4), np.uint8)
        v[..., 3] = 255
        _VELO.append(v)
    return _VELO[0]


class Frase(Pieza):
    """Tipografía cinética: cada palabra entra de golpe cuando se dice, en un bloque de líneas
    ajustadas al ancho, y los subtítulos se apartan."""
    oculta_subs = True
    ALTO_MAX = 720

    def __init__(self, t, dur, paleta, palabras: list[str], tiempos: list[float], resalta: str | None,
                 tope: int, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.palabras, self.tiempos, self.tope = [p.upper() for p in palabras], [x - t for x in tiempos], tope
        self.resalta = {p.strip(".,;:!?¡¿«»\"") for p in (resalta or "").upper().split()}
        if not self.resalta:
            self.resalta = {max(self.palabras, key=len).strip(".,;:!?¡¿«»\"")}
        self.y = None

    @cached_property
    def _bloque(self):
        lineas = _repartir(self.palabras)
        fuentes = [ajustar(" ".join(self.palabras[i] for i in l), self.paleta.fuente, 270, 960) for l in lineas]
        k = min(1.0, self.ALTO_MAX / sum(f.size * 0.94 for f in fuentes))
        fuentes = [fuente(self.paleta.fuente[0], int(f.size * k), self.paleta.fuente[1]) for f in fuentes]
        piezas, y = [], 0.0
        for l, f in zip(lineas, fuentes):
            hueco = 0.2 * f.size
            imgs = []
            for i in l:
                clave = self.palabras[i].strip(".,;:!?¡¿«»\"") in self.resalta
                imgs.append((i, img_texto(self.palabras[i], f, self.paleta.acento if clave else BLANCO)))
            ancho = sum(im.width for _, im in imgs) + hueco * (len(imgs) - 1)
            x = -ancho / 2
            for i, im in imgs:
                sp = sprite(con_sombra(im, radio=max(10, f.size // 8), dy=f.size // 20, opacidad=0.75))
                piezas.append((self.tiempos[i], sp, x + im.width / 2, y + 0.47 * f.size))
                x += im.width + hueco
            y += 0.94 * f.size
        return piezas, y

    def pintar(self, lienzo, ts, cabeza):
        piezas, alto = self._bloque
        if self.y is None:
            fondo = min(self.tope - 40, 1640)
            barbilla = cabeza[1] + 0.6 * cabeza[2] + 30 if cabeza else 0
            self.y = max(ARRIBA + alto / 2, min(fondo - alto / 2, max(1180.0 if cabeza else 960.0, barbilla + alto / 2)))
        fuera = self._sale(ts)
        fundir(lienzo, _velo_abajo(self.y), acotar(ts / 0.15) * fuera)
        for ini, sp, x, y in piezas:
            d = ts - ini
            if d < 0:
                continue
            escala = 1 + (0.25 if self.sobrio else 0.7) * (1 - frenada(d / 0.16))
            pegar(lienzo, sp, W / 2 + x * (1 + 0.012 * ts), self.y - alto / 2 + y, escala * (1 + 0.012 * ts), 0,
                  acotar(d / 0.07) * fuera)


def _velo_abajo(centro: float) -> np.ndarray:
    clave = round(centro / 40)
    if clave not in _VELOS:
        d = np.abs(np.arange(H) - centro) / 620
        a = (205 * np.clip(1.25 - d ** 2, 0.32, 1)).astype(np.uint8)
        v = np.zeros((H, W, 4), np.uint8)
        v[..., 3] = a[:, None]
        _VELOS[clave] = v
    return _VELOS[clave]


_VELOS: dict[int, np.ndarray] = {}


def _repartir(palabras: list[str]) -> list[list[int]]:
    """Índices por línea: líneas de largo parecido, unas 11 letras, para que cada una llene el ancho."""
    total = len(" ".join(palabras))
    n = max(1, min(len(palabras), round(total / 10)))
    objetivo = total / n
    lineas, largo = [[]], 0
    for i, p in enumerate(palabras):
        if lineas[-1] and largo + len(p) / 2 > objetivo and len(lineas) < n + 1:
            lineas.append([])
            largo = 0
        lineas[-1].append(i)
        largo += len(p) + 1
    return lineas


# ---------- panel de arriba ----------

class Panel(Pieza):
    """Fondo de la mitad de arriba; las clases hijas pintan su contenido en `dentro`."""
    panel = True
    BAJA, SUBE = 0.38, 0.28

    @cached_property
    def _fondo(self) -> np.ndarray:
        return _fondo_panel(self.paleta)

    def pintar(self, lienzo, ts, cabeza):
        k = frenada(ts / self.BAJA) * suave((self.dur - ts) / self.SUBE)
        alto = round(JUNTA * k)
        if alto < 2:
            return
        zona = lienzo[:alto]
        zona[:] = self._fondo[JUNTA - alto:]
        brillo = self._brillo
        pegar(zona, brillo, 260 + 130 * math.sin(ts * 0.9), alto - JUNTA + 190, 1.0, 0, 0.5)
        pegar(zona, brillo, 880 - 110 * math.sin(ts * 0.7), alto - JUNTA + 760, 1.2, 0, 0.35)
        self.dentro(zona, ts, alto - JUNTA)
        cv2.rectangle(lienzo, (0, alto - 7), (W, alto), self.paleta.acento[2::-1], -1)

    @cached_property
    def _brillo(self) -> np.ndarray:
        y, x = np.mgrid[-1:1:300j, -1:1:300j]
        a = np.clip(1 - np.hypot(x, y), 0, 1) ** 2
        sp = np.zeros((300, 300, 4), np.float32)
        sp[..., :3] = np.array(self.paleta.acento[2::-1], np.float32) * a[..., None] * 0.55
        sp[..., 3] = 90 * a
        return cv2.resize(sp, (900, 900), interpolation=cv2.INTER_CUBIC).clip(0, 255).astype(np.uint8)

    def dentro(self, zona: np.ndarray, ts: float, dy: float) -> None:
        """Contenido del panel; `dy` es lo que el panel está todavía subido."""
        raise NotImplementedError


def color_margen(paleta: Paleta) -> tuple[int, int, int]:
    """BGR del borde de abajo del panel: sigue a los lados de un vídeo vertical encogido."""
    return tuple(int(v) for v in _fondo_panel(paleta)[JUNTA - 10, 45])


def _fondo_panel(paleta: Paleta) -> np.ndarray:
    base = paleta.fondo[:3]
    claro = sum(base) > 380
    img = degradado(W, JUNTA, _claro(base, 0.5 if claro else 0.06), _claro(base, -0.06 if claro else 0.16))
    dib = ImageDraw.Draw(img, "RGBA")
    raya = (0, 0, 0, 12) if claro else (255, 255, 255, 11)
    for x in range(0, W, 90):
        dib.line([x, 0, x, JUNTA], fill=raya, width=2)
    for y in range(JUNTA % 90, JUNTA, 90):
        dib.line([0, y, W, y], fill=raya, width=2)
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


class Lista(Panel):
    """Los puntos de una enumeración, que se van sumando. `puntos`: (segundo, número, texto)."""
    VISIBLES, FILA = 4, 128

    def __init__(self, t, dur, paleta, puntos: list[tuple[float, int, str]], sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.puntos = [(x - t, n, texto) for x, n, texto in puntos]

    @cached_property
    def _filas(self):
        filas = []
        for _, n, texto in self.puntos:
            variantes = []
            for activa in (True, False):
                arriba, abajo = ((_claro(self.paleta.acento, 0.12), self.paleta.acento) if activa
                                 else (_claro(self.paleta.fondo, 0.2),) * 2)
                tinta = _sobre(abajo)
                img = caja(ANCHO_UTIL, 116, 30, arriba, abajo, None if activa else (*tinta, 34), 2)
                chapa = caja(84, 84, 24, _sobre(self.paleta.acento) if activa else self.paleta.acento)
                f = fuente(self.paleta.fuente[0], 54, self.paleta.fuente[1])
                ImageDraw.Draw(chapa).text((42, 42), str(n), font=f, anchor="mm",
                                           fill=(*(self.paleta.acento if activa else _sobre(self.paleta.acento)), 255))
                img.alpha_composite(chapa, (16, 16))
                f = ajustar(texto.upper(), self.paleta.fuente, 64, ANCHO_UTIL - 170)
                ImageDraw.Draw(img).text((128, 60), texto.upper(), font=f, anchor="lm", fill=(*tinta, 255))
                variantes.append(sprite(con_sombra(img, 14, 8, 0.4)))
            filas.append(variantes)
        return filas

    def dentro(self, zona, ts, dy):
        dichos = [i for i, (ini, *_) in enumerate(self.puntos) if ts >= ini]
        if not dichos:
            return
        # el bloque sube a medida que entra una fila, sin saltos
        n = sum(suave((ts - ini) / 0.3) for ini, *_ in self.puntos if ts >= ini)
        vista = min(n, self.VISIBLES)
        y0 = min(500 - vista * self.FILA / 2, SUELO - vista * self.FILA) - max(0.0, n - self.VISIBLES) * self.FILA
        for i in dichos:
            d = ts - self.puntos[i][0]
            activa = i == dichos[-1]
            y = y0 + (i + 0.5) * self.FILA
            alfa = acotar(d / 0.1) * acotar((y - 190) / 60)
            e = self._entra(d) if d < 1 else 1.0
            pegar(zona, self._filas[i][0 if activa else 1], W / 2 - 420 * (1 - min(1.0, e)), y + dy,
                  0.9 + 0.1 * e if activa else 0.96, 0, alfa * (1.0 if activa else 0.85))


def _formato(v: float) -> str:
    """Número en español: 3,5 · 1.200 · 40000 → 40.000."""
    if float(v).is_integer():
        s = f"{int(v):,}".replace(",", ".")
        return s if abs(v) >= 10000 else str(int(v))
    return f"{v:g}".replace(".", ",")


class Dato(Panel):
    """Un número enorme que cuenta hasta su valor, con su texto y, si es un porcentaje, su barra."""

    def __init__(self, t, dur, paleta, valor: float, texto: str, unidad: str | None, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.valor, self.texto, self.unidad = valor, texto.upper(), unidad or ""

    @cached_property
    def _tinta(self):
        return _sobre(_claro(self.paleta.fondo, 0.1))

    @cached_property
    def _f(self):
        return ajustar(_formato(self.valor) + self.unidad, self.paleta.fuente, 400, 900)

    @cached_property
    def _rotulo(self):
        f = ajustar(self.texto, self.paleta.fuente, 78, ANCHO_UTIL)
        return sprite(img_texto(self.texto, f, self._tinta))

    def _cifra(self, v: float) -> np.ndarray:
        if getattr(self, "_ultima", (None,))[0] != v:
            texto = _formato(v) + self.unidad
            forma = img_texto(texto, self._f, BLANCO, margen=14)
            relleno = degradado(*forma.size, _claro(self.paleta.acento, 0.35), self.paleta.acento)
            relleno.putalpha(forma.getchannel("A"))
            self._ultima = (v, sprite(relleno))
        return self._ultima[1]

    def dentro(self, zona, ts, dy):
        d = ts - 0.2
        if d < 0:
            return
        k = frenada(d / 0.9)
        v = self.valor * k
        v = round(v) if float(self.valor).is_integer() else round(v, 1)
        golpe = 0.09 * math.exp(-9 * (d - 0.8)) if d > 0.8 else 0.0  # late al llegar
        cy = 440 if self.unidad == "%" else 470
        f = self._f
        # la caja del texto lleva aire de sobra: se centra por la altura de las cifras
        centro = (sum(f.getmetrics()) / 2) - (f.getmetrics()[0] - 0.365 * f.size)
        pegar(zona, self._cifra(self.valor if d >= 0.9 else v), W / 2, cy + centro + dy,
              (0.6 + 0.4 * self._entra(d)) * (1 + golpe), 0, acotar(d / 0.12))
        pegar(zona, self._rotulo, W / 2, cy + 0.365 * f.size + 78 + dy + 40 * (1 - frenada((d - 0.15) / 0.4)), 1, 0,
              acotar((d - 0.15) / 0.2))
        if self.unidad == "%":
            y, x0, x1 = round(cy + 0.365 * f.size + 150 + dy), 130, W - 130
            if y > 20:
                alto = 34
                _barra(zona, x0, x1, y, alto, _claro(self.paleta.fondo, 0.28))
                fin = x0 + (x1 - x0) * min(self.valor, 100) / 100 * k
                if fin - x0 > alto:
                    _barra(zona, x0, fin, y, alto, self.paleta.acento)


def _barra(zona, x0: float, x1: float, y: int, alto: int, color) -> None:
    r = alto // 2
    for x in (x0 + r, x1 - r):
        cv2.circle(zona, (round(x), y), r, color[2::-1], -1, cv2.LINE_AA)
    cv2.rectangle(zona, (round(x0 + r), y - r), (round(x1 - r), y + r), color[2::-1], -1)


class Comparar(Panel):
    """Dos opciones frente a frente; si una gana, crece y la otra se apaga."""

    def __init__(self, t, dur, paleta, izquierda: str, derecha: str, gana: str | None, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.textos, self.gana = (izquierda.upper(), derecha.upper()), gana

    def _tarjeta(self, texto: str, acento: bool) -> np.ndarray:
        arriba, abajo = ((_claro(self.paleta.acento, 0.16), self.paleta.acento) if acento
                         else (_claro(self.paleta.fondo, 0.3), _claro(self.paleta.fondo, 0.18)))
        tinta = _sobre(abajo)
        img = caja(460, 380, 44, arriba, abajo, (*tinta, 40), 3)
        for tam in range(92, 30, -4):  # el «VS» pisa el borde de dentro
            f = fuente(self.paleta.fuente[0], tam, self.paleta.fuente[1])
            lineas = partir(texto, f, 330)
            if len(lineas) <= 3 and max(ancho_texto(l, f) for l in lineas) <= 330:
                break
        dib = ImageDraw.Draw(img)
        for k, l in enumerate(lineas):
            dib.text((230, 190 + (k - (len(lineas) - 1) / 2) * 1.05 * tam), l, font=f, anchor="mm", fill=(*tinta, 255))
        return sprite(con_sombra(img, 20, 14, 0.5))

    @cached_property
    def _capas(self):
        return [[self._tarjeta(x, a) for a in (False, True)] for x in self.textos]

    @cached_property
    def _vs(self):
        img = caja(132, 132, 66, BLANCO, (225, 225, 230))
        ImageDraw.Draw(img).text((66, 66), "VS", anchor="mm", fill=(*NEGRO, 255),
                                 font=fuente(self.paleta.fuente[0], 58, self.paleta.fuente[1]))
        return sprite(con_sombra(img, 14, 8, 0.6))

    @cached_property
    def _visto(self):
        img = caja(110, 110, 55, (46, 204, 113), (30, 170, 90))
        img.alpha_composite(icono("check", 84, BLANCO), (13, 13))
        return sprite(con_sombra(img, 12, 6, 0.5))

    def dentro(self, zona, ts, dy):
        fallo = acotar((ts - 1.4) / 0.25) if self.gana else 0.0
        orden = (0, 1) if self.gana != "izquierda" else (1, 0)  # la que gana, encima
        for i in orden:
            e = self._entra(ts - 0.15 - 0.12 * i)
            lado = -1 if i == 0 else 1
            gana = self.gana == ("izquierda", "derecha")[i]
            x = W / 2 + lado * (252 + 600 * (1 - e))
            if self.gana and not gana:
                pegar(zona, self._capas[i][0], x + lado * 16 * fallo, 470 + dy, 1 - 0.14 * fallo, 0, 1 - 0.55 * fallo)
            else:
                salto = 0.1 * muelle(ts - 1.4) if gana else 0.0
                pegar(zona, self._capas[i][1 if gana and fallo > 0 else 0], x, 470 + dy, 1 + salto)
                if gana:
                    pegar(zona, self._visto, x + lado * 190, 300 + dy, muelle(ts - 1.55))
        pegar(zona, self._vs, W / 2, 470 + dy, self._entra(ts - 0.5) * (1 - 0.35 * fallo))


# ---------- B-roll ----------

class Broll(Pieza):
    """Un clip a pantalla completa, con un acercamiento lento y un titular opcional."""

    def __init__(self, t, dur, paleta, clip, texto: str | None, fps: float, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.clip, self.fps = clip, fps
        self.titular = Etiqueta(t, dur, paleta, [texto], H, sobrio) if texto else None
        self._lector, self._i = None, -1
        self._tam = (W, H)

    def _cuadro(self, ts: float) -> np.ndarray:
        i = max(0, round(ts * self.fps))
        if self._lector is None or i < self._i or i > self._i + 12:
            self._lector = broll.decodificar(self.clip, *self._tam, self.dur + 0.5, self.fps, i / self.fps)
            self._i = i - 1
        while self._i < i:
            img = next(self._lector, None)
            if img is None:
                break
            self._img, self._i = img, self._i + 1
        return cv2.cvtColor(np.asarray(self._img), cv2.COLOR_RGB2BGR)

    def pintar(self, lienzo, ts, cabeza):
        k = 1.05 + 0.03 * ts + 0.22 * (1 - frenada(ts / 0.3))
        m = cv2.getRotationMatrix2D((W / 2, H / 2), 0, k)
        img = cv2.warpAffine(self._cuadro(ts), m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        alfa = min(acotar(ts / 0.12), self._sale(ts))
        lienzo[:] = cv2.addWeighted(img, alfa, lienzo, 1 - alfa, 0) if alfa < 1 else img
        fundir(lienzo, _sombra_bordes(), alfa)
        if self.titular:
            self.titular.pintar(lienzo, ts - 0.25, None)


def _sombra_bordes() -> np.ndarray:
    """Oscurece arriba y abajo: el titular y los subtítulos se leen sobre cualquier clip."""
    if not _SOMBRA:
        y = np.linspace(0, 1, H)
        a = 150 * np.clip((0.35 - y) / 0.35, 0, 1) ** 1.4 + 170 * np.clip((y - 0.5) / 0.5, 0, 1) ** 1.3
        v = np.zeros((H, W, 4), np.uint8)
        v[..., 3] = a.astype(np.uint8)[:, None]
        _SOMBRA.append(v)
    return _SOMBRA[0]


_SOMBRA: list[np.ndarray] = []


class BrollMitad(Panel):
    """El clip en el panel, con la persona hablando debajo."""

    def __init__(self, t, dur, paleta, clip, texto: str | None, fps: float, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.completo = Broll(t, dur, paleta, clip, None, fps, sobrio)
        self.completo._tam = (W, JUNTA)
        self.titular = Etiqueta(t, dur, paleta, [texto], H, sobrio) if texto else None

    def dentro(self, zona, ts, dy):
        img = self.completo._cuadro(ts)
        m = cv2.getRotationMatrix2D((W / 2, JUNTA / 2), 0, 1.03 + 0.025 * ts)
        img = cv2.warpAffine(img, m, (W, JUNTA), borderMode=cv2.BORDER_REPLICATE)
        zona[:] = img[-len(zona):]
        if self.titular:
            self.titular.y = 600
            self.titular.pintar(zona, ts - 0.25, None)


# ---------- adornos ----------

def _junto_a(cabeza, tam: float) -> tuple[float, float]:
    """Al lado de la cabeza que tenga más sitio, a la altura de la frente."""
    if cabeza is None:
        return 800.0, 430.0
    x, y, alto = cabeza
    lado = 1 if x <= W / 2 else -1
    return (min(max(x + lado * (0.62 * alto + tam * 0.45), tam * 0.75), W - tam * 0.75),
            min(max(y - 0.62 * alto, ARRIBA + tam * 0.6), 1100.0))


class Adorno(Pieza):
    """Un emoji o un icono que salta junto a la cabeza y suelta copias pequeñas (el emoji) o
    una onda (el icono)."""

    def __init__(self, t, dur, paleta, img: Image.Image, chispas: bool, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.sp, self.tam, self.chispas = sprite(con_sombra(img, 16, 10, 0.45)), img.width, chispas
        self.sitio = None

    def pintar(self, lienzo, ts, cabeza):
        if self.sitio is None:
            self.sitio = _junto_a(cabeza, self.tam)
        x, y = self.sitio
        fuera = self._sale(ts)
        if self.chispas and ts < 0.9:
            for k in range(6):
                ang = math.radians(60 * k + 20)
                lejos = 230 * frenada(ts / 0.8)
                pegar(lienzo, self.sp, x + math.cos(ang) * lejos, y + math.sin(ang) * lejos + 160 * ts * ts,
                      0.24 * (1 - 0.5 * ts), 60 * k + 90 * ts, 1 - acotar((ts - 0.35) / 0.5))
        elif not self.chispas and 0.05 < ts < 0.75:
            k = (ts - 0.05) / 0.7
            radio = round(self.tam * (0.5 + 0.55 * frenada(k)))
            cv2.circle(lienzo, (round(x), round(y)), radio, self.paleta.acento[2::-1], max(1, round(12 * (1 - k))),
                       cv2.LINE_AA)
        pegar(lienzo, self.sp, x, y + 7 * math.sin(ts * 4), max(0.0, self._entra(ts)) * (0.8 + 0.2 * fuera),
              0 if self.sobrio else 7 * math.sin(ts * 5.5), fuera)


def emoji(t, dur, paleta, cual: str, sobrio=False) -> Adorno:
    return Adorno(t, dur, paleta, emojis.imagen(cual, 270), True, sobrio)


def insignia(t, dur, paleta, nombre: str, sobrio=False) -> Adorno:
    img = caja(230, 230, 58, _claro(paleta.acento, 0.22), _claro(paleta.acento, -0.08), (255, 255, 255, 70), 4)
    img.alpha_composite(icono(ICONOS[nombre], 150, _sobre(paleta.acento)), (40, 40))
    return Adorno(t, dur, paleta, img, False, sobrio)


class Cruz(Pieza):
    """Una cruz roja que se traza en dos golpes."""

    def pintar(self, lienzo, ts, cabeza):
        cx, cy = W // 2, (round(cabeza[1]) if cabeza else 700)
        r, fuera = 210, self._sale(ts)
        capa = lienzo.copy() if fuera < 1 else lienzo
        for k, (sx, ini) in enumerate(((1, 0.0), (-1, 0.12))):
            p = frenada((ts - ini) / 0.13)
            if ts >= ini:
                a = (cx - sx * r, cy - r)
                b = (round(cx - sx * r + 2 * sx * r * p), round(cy - r + 2 * r * p))
                cv2.line(capa, a, b, (255, 255, 255), 84, cv2.LINE_AA)
                cv2.line(capa, a, b, ROJO[::-1], 60, cv2.LINE_AA)
        if fuera < 1:
            lienzo[:] = cv2.addWeighted(capa, fuera, lienzo, 1 - fuera, 0)


class Vineta(Pieza):
    """Los bordes se encienden en rojo y se apagan (el golpe)."""

    @cached_property
    def _sp(self):
        y, x = np.mgrid[-1:1:H * 1j, -1:1:W * 1j]
        a = (np.clip((np.hypot(x, y) - 0.6) / 0.65, 0, 1) ** 1.4 * 190).astype(np.uint8)
        v = np.zeros((H, W, 4), np.uint8)
        v[..., 2], v[..., 3] = (a * 0.8).astype(np.uint8), a
        return v

    def pintar(self, lienzo, ts, cabeza):
        fundir(lienzo, self._sp, acotar(ts / 0.05) * (1 - acotar((ts - 0.05) / (self.dur - 0.05))) ** 1.5)


class Marca(Pieza):
    """Señala un texto del vídeo. `caja_en(ts)` da su (x, y, ancho, alto) en el lienzo o None."""

    def __init__(self, t, dur, paleta, forma: str, caja_en, sobrio=False):
        super().__init__(t, dur, paleta, sobrio)
        self.forma, self.caja_en = forma, caja_en

    def pintar(self, lienzo, ts, cabeza):
        c = self.caja_en(ts)
        if c is None:
            return
        x, y, w, h = c
        p, color = frenada(ts / 0.4), self.paleta.acento[2::-1]
        fuera = self._sale(ts)
        capa = lienzo.copy()
        if self.forma == "subrayado":  # rotulador fluorescente sobre la línea
            cv2.rectangle(capa, (round(x - 10), round(y - 0.08 * h)), (round(x - 10 + (w + 20) * p), round(y + 1.08 * h)),
                          color, -1)
            lienzo[:] = cv2.addWeighted(capa, 0.45 * fuera, lienzo, 1 - 0.45 * fuera, 0)
            return
        if self.forma == "circulo":  # dos vueltas algo distintas, como a mano
            centro, ejes = (round(x + w / 2), round(y + h / 2)), (w / 2 + 34, h / 2 + 30)
            for k, ini in enumerate((0.0, 0.16)):
                q = frenada((ts - ini) / 0.4)
                if ts >= ini:
                    cv2.ellipse(capa, centro, (round(ejes[0] + 7 * k), round(ejes[1] - 5 * k)), -2 + 3 * k, -100,
                                -100 + 366 * q, color, 11 - 3 * k, cv2.LINE_AA)
        else:  # flecha que llega con impulso y late
            vaiven = 26 * abs(math.sin(ts * 5)) if ts > 0.4 else 0
            px, py = x + w / 2 - 40, y - 26 - vaiven - 260 * (1 - p)
            a, b = (round(px - 150), round(py - 190)), (round(px), round(py))
            for ancho, tinta in ((40, (255, 255, 255)), (24, color)):
                cv2.arrowedLine(capa, a, b, tinta, ancho, cv2.LINE_AA, tipLength=0.36)
        lienzo[:] = cv2.addWeighted(capa, fuera, lienzo, 1 - fuera, 0) if fuera < 1 else capa


class Cta(Pieza):
    """El botón de me gusta, comentar o seguir."""

    def __init__(self, t, dur, paleta, tipo: str, texto: str):
        super().__init__(t, dur, paleta)
        self._dibujo = cta.Dibujo(tipo, texto, dur, paleta)

    def pintar(self, lienzo, ts, cabeza):
        img = self._dibujo.en(ts)
        fundir(lienzo[:img.height], sprite(img))
