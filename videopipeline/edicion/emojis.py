"""Emojis a color como imagen."""
from PIL import Image, ImageDraw, ImageFont

FUENTE = "/System/Library/Fonts/Apple Color Emoji.ttc"  # fuente bitmap: solo renderiza a 160


def _render(emoji: str) -> Image.Image:
    f = ImageFont.truetype(FUENTE, 160)
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), emoji, font=f, embedded_color=True)
    return im


def disponible(emoji: str) -> bool:
    try:
        return _render(emoji).getbbox() is not None
    except Exception:
        return False


def imagen(emoji: str, tam: int) -> Image.Image:
    im = _render(emoji)
    return im.crop(im.getbbox()).resize((tam, tam), Image.LANCZOS)
