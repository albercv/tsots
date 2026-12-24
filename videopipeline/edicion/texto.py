"""Utilidades de texto compartidas por el plan y la lectura de pantalla."""
import re
import unicodedata


def normalizar(s: str) -> str:
    """Minúsculas, sin acentos ni signos: para comparar lo dicho con lo escrito."""
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^\w]|_", "", "".join(c for c in s if not unicodedata.combining(c)))


_CHECK = "✓"
_PUNTUACION = set(" .,:;¿?¡!«»\"'·-%&()/")


def glifos_validos(texto: str, check: bool = False) -> bool:
    """Solo letras latinas (con acentos y Ñ), dígitos ASCII y puntuación básica; '✓' solo con check."""
    return all((c.isalpha() and ord(c) < 0x250 and c not in "ªº") or c in "0123456789" or c in _PUNTUACION
               or (check and c == _CHECK) for c in texto)
