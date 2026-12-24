"""Dibujo sobre el fotograma: sprites con alfa premultiplicado que se pegan con
subpíxel (posición, escala, giro y opacidad), curvas de animación y texto.

Un sprite es un array BGRA uint8 ya premultiplicado; el lienzo, BGR uint8 1080×1920.
"""
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from videopipeline.steps import BASE_DIR

W, H = 1080, 1920
FUENTES = BASE_DIR / "videopipeline" / "fuentes"
RECURSOS = BASE_DIR / "lanzador" / "edicion" / "recursos"


# ---------- curvas ----------

def acotar(x: float) -> float:
    return max(0.0, min(1.0, x))


def suave(x: float) -> float:
    """Entrada y salida suaves (smoothstep)."""
    x = acotar(x)
    return x * x * (3 - 2 * x)


def frenada(x: float) -> float:
    return 1 - (1 - acotar(x)) ** 3


def muelle(t: float, dureza: float = 9.0, rebote: float = 15.0) -> float:
    """De 0 a 1 con un rebote corto, como un muelle amortiguado."""
    return 0.0 if t <= 0 else 1 - math.exp(-dureza * t) * math.cos(rebote * t)


# ---------- sprites ----------

def sprite(img: Image.Image) -> np.ndarray:
    rgba = np.asarray(img.convert("RGBA"))
    bgra = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)
    alfa = cv2.merge([bgra[..., 3]] * 3)
    bgra = bgra.copy()
    bgra[..., :3] = cv2.multiply(bgra[..., :3], alfa, scale=1 / 255)
    return bgra


def fundir(zona: np.ndarray, capa: np.ndarray, alfa: float = 1.0) -> None:
    """Pega `capa` (BGRA premultiplicado) sobre `zona`, del mismo tamaño."""
    if alfa < 1:
        capa = cv2.convertScaleAbs(capa, alpha=max(0.0, alfa))
    resto = cv2.bitwise_not(capa[..., 3])
    zona[:] = cv2.add(cv2.multiply(zona, cv2.merge([resto] * 3), scale=1 / 255), capa[..., :3])


def pegar(lienzo: np.ndarray, sp: np.ndarray, cx: float, cy: float, escala: float = 1.0,
          giro: float = 0.0, alfa: float = 1.0) -> None:
    """Pega `sp` centrado en (cx, cy); lo que se sale del lienzo se recorta."""
    if alfa <= 0.004 or escala <= 0.01:
        return
    h, w = sp.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), giro, escala)
    m[:, 2] += (cx - w / 2, cy - h / 2)
    esquinas = m @ np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], float)
    alto, ancho = lienzo.shape[:2]
    x0, y0 = max(0, math.floor(esquinas[0].min())), max(0, math.floor(esquinas[1].min()))
    x1, y1 = min(ancho, math.ceil(esquinas[0].max())), min(alto, math.ceil(esquinas[1].max()))
    if x1 <= x0 or y1 <= y0:
        return
    m[:, 2] -= (x0, y0)
    fundir(lienzo[y0:y1, x0:x1], cv2.warpAffine(sp, m, (x1 - x0, y1 - y0)), alfa)


def oscurecer(lienzo: np.ndarray, cuanto: float) -> None:
    """Baja el brillo de todo el lienzo: 0 no hace nada, 1 lo deja negro."""
    if cuanto > 0.004:
        lienzo[:] = cv2.convertScaleAbs(lienzo, alpha=1 - acotar(cuanto))


# ---------- texto y formas ----------

@lru_cache(maxsize=256)
def fuente(ruta: str, tam: int, indice: int = 0) -> ImageFont.FreeTypeFont:
    """Una ruta sin «/» es una fuente de la app (`videopipeline/fuentes`)."""
    return ImageFont.truetype(ruta if "/" in ruta else str(FUENTES / ruta), tam, index=indice)


@lru_cache(maxsize=64)
def fuente_iconos(tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(RECURSOS / "MaterialIcons-Regular.ttf"), tam)


@lru_cache(maxsize=1)
def codigos_iconos() -> dict[str, str]:
    lineas = (RECURSOS / "MaterialIcons-Regular.codepoints").read_text().splitlines()
    return {n: chr(int(c, 16)) for n, c in (l.split() for l in lineas if l.strip())}


def ancho_texto(texto: str, f: ImageFont.FreeTypeFont) -> float:
    return f.getlength(texto)


def ajustar(texto: str, familia: tuple[str, int], tam: int, ancho: float, minimo: int = 24):
    """La fuente más grande, hasta `tam`, con la que `texto` cabe en `ancho`."""
    f = fuente(familia[0], tam, familia[1])
    largo = ancho_texto(texto, f)
    if largo > ancho:
        f = fuente(familia[0], max(minimo, int(tam * ancho / largo)), familia[1])
    return f


def partir(texto: str, f: ImageFont.FreeTypeFont, ancho: float) -> list[str]:
    """Reparte las palabras en líneas que caben en `ancho`."""
    lineas: list[str] = []
    for palabra in texto.split():
        if lineas and ancho_texto(f"{lineas[-1]} {palabra}", f) <= ancho:
            lineas[-1] += f" {palabra}"
        else:
            lineas.append(palabra)
    return lineas


def con_sombra(img: Image.Image, radio: int = 18, dy: int = 10, opacidad: float = 0.55) -> Image.Image:
    """La imagen sobre su sombra difusa, con margen para que no se corte."""
    m = 2 * radio + dy
    lienzo = Image.new("RGBA", (img.width + 2 * m, img.height + 2 * m), (0, 0, 0, 0))
    alfa = Image.new("L", lienzo.size, 0)
    alfa.paste(img.getchannel("A").point(lambda v: int(v * opacidad)), (m, m + dy))
    lienzo.putalpha(alfa.filter(ImageFilter.GaussianBlur(radio)))
    lienzo.alpha_composite(img, (m, m))
    return lienzo


def img_texto(texto: str, f: ImageFont.FreeTypeFont, color, margen: int = 6, juntar: float = 0.025) -> Image.Image:
    """El texto en una caja de alto fijo por fuente (las palabras comparten línea base), con
    las letras `juntar` más apretadas: en negra grande, el espaciado normal queda suelto."""
    subida, bajada = f.getmetrics()
    paso = juntar * f.size
    ancho = ancho_texto(texto, f) - paso * max(0, len(texto) - 1)
    img = Image.new("RGBA", (math.ceil(ancho) + 2 * margen, subida + bajada), (0, 0, 0, 0))
    dib = ImageDraw.Draw(img)
    for i, letra in enumerate(texto):  # el largo del prefijo ya lleva el ajuste entre pares
        dib.text((margen + ancho_texto(texto[:i + 1], f) - ancho_texto(letra, f) - i * paso, subida), letra,
                 font=f, fill=(*color, 255), anchor="ls")
    return img


def degradado(ancho: int, alto: int, arriba, abajo) -> Image.Image:
    """Relleno vertical opaco entre dos colores."""
    y = np.linspace(0, 1, alto)[:, None, None]
    filas = np.array(arriba, float) * (1 - y) + np.array(abajo, float) * y
    return Image.fromarray(np.broadcast_to(filas, (alto, ancho, 3)).round().astype(np.uint8), "RGB")


def caja(ancho: int, alto: int, radio: int, arriba, abajo=None, borde=None, grosor: int = 3) -> Image.Image:
    """Rectángulo redondeado (bordes suavizados a 2×) con degradado y filo opcional."""
    mascara = Image.new("L", (2 * ancho, 2 * alto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, 2 * ancho - 1, 2 * alto - 1], 2 * radio, fill=255)
    img = degradado(ancho, alto, arriba, abajo or arriba).convert("RGBA")
    img.putalpha(mascara.resize((ancho, alto), Image.LANCZOS))
    if borde:
        filo = Image.new("RGBA", (2 * ancho, 2 * alto), (0, 0, 0, 0))
        ImageDraw.Draw(filo).rounded_rectangle([grosor, grosor, 2 * ancho - 1 - grosor, 2 * alto - 1 - grosor],
                                               2 * radio - grosor, outline=borde, width=2 * grosor)
        img.alpha_composite(filo.resize((ancho, alto), Image.LANCZOS))
    return img


def icono(nombre: str, tam: int, color) -> Image.Image:
    """Un glifo de Material Icons (nombre original) en un cuadrado de `tam`."""
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((tam / 2, tam / 2), codigos_iconos()[nombre], font=fuente_iconos(tam),
                             fill=(*color, 255), anchor="mm")
    return img
