"""Texto compuesto con frases literales de la transcripción.

El modelo solo elige (bloques `desde`/`hasta` sobre las frases numeradas); el
texto lo arma este módulo, así que nada de lo que sale lo ha redactado él. Puro.
"""
from __future__ import annotations

import re
from typing import Callable

# Whisper a veces no puntúa: un trozo más largo se parte para que siga habiendo
# algo que elegir (y que quepa en el caption).
MAX_FRASE = 400

ESQUEMA_BLOQUES: dict = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"desde": {"type": "integer"}, "hasta": {"type": "integer"}},
        "required": ["desde", "hasta"],
    },
}

_FIN_DE_FRASE = re.compile(r"(?<=[.?!…])\s+")


def _trocear(frase: str) -> list[str]:
    """Trozos literales de como mucho `MAX_FRASE`, por comas y, si no, por palabras."""
    trozos = []
    while len(frase) > MAX_FRASE:
        corte = frase.rfind(", ", 0, MAX_FRASE)
        corte = corte + 1 if corte > 0 else frase.rfind(" ", 0, MAX_FRASE + 1)
        if corte <= 0:
            break
        trozos.append(frase[:corte])
        frase = frase[corte:].lstrip()
    return [*trozos, frase]


def partir(transcripcion: str, max_palabras: int) -> list[str]:
    palabras = transcripcion.split()
    frases = [f for f in _FIN_DE_FRASE.split(" ".join(palabras[:max_palabras])) if f]
    # Lo que corta el recorte por la mitad no se puede elegir.
    if len(palabras) > max_palabras and len(frases) > 1 and frases[-1][-1] not in ".?!…":
        frases.pop()
    return [trozo for frase in frases for trozo in _trocear(frase)]


def numerar(frases: list[str]) -> str:
    return "\n".join(f"{i}. {frase}" for i, frase in enumerate(frases))


def _parrafos(bloques: object, total: int) -> list[list[int]]:
    """Índices de cada bloque válido, en el orden del vídeo y sin repetir."""
    validos = []
    for bloque in bloques if isinstance(bloques, list) else []:
        if not isinstance(bloque, dict):
            continue
        desde, hasta = bloque.get("desde"), bloque.get("hasta")
        if type(desde) is int and type(hasta) is int and 0 <= desde <= hasta and desde < total:
            validos.append((desde, min(hasta, total - 1)))
    parrafos, siguiente = [], 0
    for desde, hasta in sorted(validos):
        indices = list(range(max(desde, siguiente), hasta + 1))
        if indices:
            parrafos.append(indices)
            siguiente = hasta + 1
    return parrafos


def _armar(frases: list[str], parrafos: list[list[int]], cabe: Callable[[str], bool]) -> str:
    """Cada bloque entra entero o no entra: saltarse una frase y seguir con las
    de después deja trozos sueltos. Del primero, si no cabe, las seguidas que quepan."""
    elegidos: list[str] = []
    for parrafo in parrafos:
        entero = " ".join(frases[i] for i in parrafo)
        if cabe("\n\n".join([*elegidos, entero])):
            elegidos.append(entero)
        elif not elegidos:
            actual = ""
            for i in parrafo:
                candidato = f"{actual} {frases[i]}" if actual else frases[i]
                if cabe(candidato):
                    actual = candidato
                elif actual:
                    break
            if actual:
                elegidos.append(actual)
    return "\n\n".join(elegidos)


def componer(frases: list[str], bloques: object, cabe: Callable[[str], bool]) -> str:
    """Las frases elegidas que caben; sin selección que valga, las primeras."""
    return (_armar(frases, _parrafos(bloques, len(frases)), cabe)
            or _armar(frases, [list(range(len(frases)))], cabe))
