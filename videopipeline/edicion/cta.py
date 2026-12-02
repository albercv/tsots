"""Llamadas a la acción (me gusta, comenta, sigue) de los shorts: fotogramas RGBA 1080x1920, hueco y sonidos."""
import math
from functools import lru_cache
from typing import Iterator

from PIL import Image, ImageDraw, ImageFilter

from videopipeline.edicion.emojis import _ease_out_back, _imagen
from videopipeline.edicion.estilos import Paleta
from videopipeline.edicion.graficos import _codepoints, _fuente_iconos
from videopipeline.edicion.rotulos import _ease_out_cubic, _fuente, _tam_texto
from videopipeline.edicion.sonidos import EventoSfx

W, H = 1080, 1920
TIPOS_CTA = ("megusta", "comenta", "sigue")
DURACION_CTA = 3.3
DURACION_CTA_TXT = f"{DURACION_CTA:g}".replace(".", ",")  # «3,3» en los mensajes
MIN_VENTANA_COMENTA = 2.0  # s: con menos ventana de inicio, comenta no es obligatorio
MAX_PREGUNTA = 45
MIN_DUR_MEGUSTA = 20.0
VENTANA_MEGUSTA = (0.25, 0.60)
PULSA = 0.9
BURBUJA = {"megusta": "¡Gracias!", "sigue": "Para más vídeos como este"}

CY = 450  # franja de gráficos (0-656): abajo lo tapan el texto del post y los botones de las apps
_PUNTA = CY - 68  # punta del pico de la burbuja: con una línea queda centrada en y ≈ 310
_ANCHO_TEXTO = 900
_BLANCO, _TINTA, _ROJO = (255, 255, 255), (20, 20, 20), (255, 48, 82)
# icono sin pulsar, icono pulsado, texto
_BOTON = {"megusta": ("favorite_border", "favorite", "Me gusta"),
          "comenta": ("chat_bubble_outline", "chat_bubble", "Comentar"),
          "sigue": ("person_add", "check", "Sígueme")}


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


@lru_cache(maxsize=1)
def _mano() -> Image.Image:
    return _imagen("👆", 150)


def _boton(tipo: str, pulsado: bool, paleta: Paleta) -> Image.Image:
    ico0, ico1, texto = _BOTON[tipo]
    color = _ROJO if tipo == "megusta" else paleta.acento
    fondo, tinta, tinta_icono = (color, _BLANCO, _BLANCO) if pulsado else (_BLANCO, _TINTA, color)
    f = _fuente(paleta, 64)
    ancho, alto = 180 + _tam_texto(f, texto)[0], 130
    capa = Image.new("RGBA", (ancho + 40, alto + 40), (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle([20, 28, 20 + ancho, 28 + alto], radius=34, fill=(0, 0, 0, 160))
    capa = capa.filter(ImageFilter.GaussianBlur(10))  # sombra
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle([20, 20, 20 + ancho, 20 + alto], radius=34, fill=(*fondo, 255))
    glifo = chr(int(_codepoints()[ico1 if pulsado else ico0], 16))
    d.text((90, 20 + alto / 2), glifo, font=_fuente_iconos(76), fill=(*tinta_icono, 255), anchor="mm")
    bb = f.getbbox(texto)
    d.text((140, 20 + alto / 2 - (bb[1] + bb[3]) / 2), texto, font=f, fill=(*tinta, 255))
    return capa


def _partir(texto: str) -> list[str]:
    """Dos líneas por el espacio más cercano al centro; sin espacios, por la mitad."""
    espacios = [i for i, c in enumerate(texto) if c == " "]
    if not espacios:  # una pregunta sin espacios no cabría ni a 30 px en una sola línea
        return [texto[:len(texto) // 2], texto[len(texto) // 2:]]
    i = min(espacios, key=lambda i: abs(i - len(texto) / 2))
    return [texto[:i], texto[i + 1:]]


def _ajustar(texto: str, paleta: Paleta):
    """Una línea si cabe; si no, dos; si aún no caben, baja la fuente de 50 a 30 px."""
    for tam in range(50, 29, -2):
        f = _fuente(paleta, tam)
        for lineas in ([texto], _partir(texto)):
            if max(_tam_texto(f, l)[0] for l in lineas) <= _ANCHO_TEXTO:
                return lineas, f
    return lineas, f  # con MAX_PREGUNTA caracteres no se llega aquí


def _burbuja(texto: str, paleta: Paleta) -> Image.Image:
    lineas, f = _ajustar(texto, paleta)
    alto_l = round(f.size * 1.2)
    ancho, alto = max(_tam_texto(f, l)[0] for l in lineas) + 60, len(lineas) * alto_l + 36
    capa = Image.new("RGBA", (ancho + 1, alto + 25), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    d.rounded_rectangle([0, 0, ancho, alto], radius=30, fill=paleta.fondo, outline=(*paleta.acento, 255), width=4)
    pico = [(ancho / 2 - 18, alto), (ancho / 2, alto + 22), (ancho / 2 + 18, alto)]
    d.polygon([(pico[0][0], alto - 4), *pico[1:2], (pico[2][0], alto - 4)], fill=paleta.fondo)
    d.line(pico, fill=(*paleta.acento, 255), width=4)
    for k, l in enumerate(lineas):
        d.text((ancho / 2, 18 + alto_l * (k + 0.5)), l, font=f, fill=(*paleta.texto, 255), anchor="mm")
    return capa


def _pegar(img: Image.Image, capa: Image.Image, escala: float, cx: float, cy: float, alpha: float):
    if escala != 1:  # sin remuestrear a escala 1: los colores de la paleta quedan exactos
        capa = capa.resize((max(1, int(capa.width * escala)), max(1, int(capa.height * escala))), Image.LANCZOS)
    if alpha < 1:
        capa = capa.copy()  # las capas se reutilizan entre fotogramas
        capa.putalpha(capa.getchannel("A").point(lambda a: int(a * alpha)))
    img.alpha_composite(capa, (int(cx - capa.width / 2), int(cy - capa.height / 2)))


def frames_cta(tipo: str, burbuja: str, dur: float, paleta: Paleta, fps: int) -> Iterator[Image.Image]:
    """Botón que baja, una mano lo pulsa en PULSA, aparece la burbuja y todo se desvanece al final."""
    botones = [_boton(tipo, p, paleta) for p in (False, True)]
    bur, mano = _burbuja(burbuja, paleta), _mano()
    for i in range(int(round(dur * fps))):
        ts = i / fps
        out = _clamp((dur - ts) / 0.25)
        cy = CY - int((1 - _ease_out_back(_clamp(ts / 0.4))) * 260)
        hundido = PULSA - 0.06 <= ts < PULSA + 0.1
        rebote = (ts - PULSA - 0.1) / 0.25
        escala = 0.92 if hundido else 1 + 0.08 * math.sin(math.pi * rebote) if 0 < rebote < 1 else 1  # se hunde y rebota
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _pegar(img, botones[ts >= PULSA], escala, 540, cy, _clamp(ts / 0.15) * out)
        if 0.3 <= ts <= PULSA + 0.6:  # la mano entra desde la derecha y abajo, pulsa y se va
            e = _ease_out_cubic(_clamp((ts - 0.3) / (PULSA - 0.35)))
            vuelta = _clamp((ts - PULSA - 0.15) / 0.45)
            mx = 1150 - (1150 - 640) * e + 200 * vuelta
            my = (CY + 330) - (CY + 330 - (cy + 40)) * e + 200 * vuelta
            m = mano
            if vuelta > 0:
                m = mano.copy()
                m.putalpha(m.getchannel("A").point(lambda v: int(v * (1 - vuelta))))
            img.alpha_composite(m, (int(mx - m.width / 2), int(my - 20 + (14 if hundido else 0))))
        if ts > PULSA + 0.1:
            _pegar(img, bur, _ease_out_back(_clamp((ts - PULSA - 0.1) / 0.3)), 540, _PUNTA - bur.height / 2, out)
        yield img


def hueco_megusta(ocupados: list[tuple[float, float]], dur: float, desde: float) -> float | None:
    """Primer instante de la ventana del me gusta en que cabe sin pisar otro gráfico de arriba."""
    if dur < MIN_DUR_MEGUSTA:
        return None
    inicio, fin = max(desde, VENTANA_MEGUSTA[0] * dur), VENTANA_MEGUSTA[1] * dur
    candidatos = sorted({inicio, *(b for _, b in ocupados if b > inicio)})  # fines anteriores caerían fuera
    return next((t for t in candidatos if t <= fin
                 and all(t + DURACION_CTA <= a or b <= t for a, b in ocupados)), None)


def eventos(tipo: str, t: float) -> tuple[EventoSfx, ...]:
    """Mismos sonidos en todos los estilos: entrada, pulsación y remate (ding al seguir)."""
    remate = (EventoSfx(t + PULSA + 0.05, "ding", -16) if tipo == "sigue"
              else EventoSfx(t + PULSA + 0.12, "pop", -16, num=4))
    return (EventoSfx(t, "whoosh_b", -18), EventoSfx(t + 0.08, "pop", -14, num=2),
            EventoSfx(t + PULSA, "tap", -12, freq=850), remate)
