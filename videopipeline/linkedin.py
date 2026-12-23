"""Texto de LinkedIn a partir de la transcripción, vía LLM local, y sus ficheros.

Junto al vídeo final `x_limpio.mp4` viven `x_limpio.linkedin.md` (el texto) y la
carpeta `x_limpio.linkedin/` (las fotos). `generar` recibe el cliente inyectado
para poder testearse sin servidor.

El modelo redacta el post con las palabras del vídeo y `huella` lo revisa: si
suena a IA, se lo dice y lo repite. Si tras los reintentos sigue sonando a IA,
el post son frases literales del vídeo (`frases`): el modelo solo las elige.
Los hashtags y los titulares de las tarjetas los escribe siempre él.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from .caption import (HASHTAGS_GENERICOS, MAX_PALABRAS, _normalizar_hashtag,
                      es_de_la_marca, recortar)
from . import huella
from .frases import ESQUEMA_BLOQUES, componer, numerar, partir
from .huella import Campo
from .i18n import _
from .ollama import chat_json
from .steps import PasoFallido

MAX_CARACTERES = 2500
MAX_HASHTAGS = 5
MAX_IDEAS = 3
PALABRAS_IDEA = (3, 12)  # menos no dice nada; más no cabe grande en la tarjeta

# Prompt del LLM: no es texto de interfaz (no se traduce con gettext).
_SYSTEM_REDACTADO_ES = (
    "Eres un experto en LinkedIn en español de España. Recibes la transcripción "
    "de un vídeo. Escribe el post como habla su autor, no como un redactor.\n"
    "- post: entre 600 y 1500 caracteres, de 3 a 6 párrafos cortos separados "
    "por una línea en blanco. El primero engancha con algo que dice el vídeo. "
    "Sin hashtags, emojis ni listas con flechas.\n"
    "- hashtags: entre 3 y 5, relevantes al tema, que irán al final del post. "
    "Solo sobre los temas de la transcripción: ni nombres de marca, canal o "
    "empresa ni hashtags fijos, aunque el contexto de marca los pida.\n"
    "- ideas: 3 ideas clave del vídeo, cada una un titular corto (de 4 a 10 "
    "palabras) que se entienda solo, sin leer el post, para ponerlo sobre una "
    "imagen. Sin hashtags ni emojis. No nombres productos, modelos, versiones, "
    "empresas ni cifras que no aparezcan literalmente en la transcripción: si la "
    "transcripción no lo nombra, no lo nombres.\n"
    "Cómo escribir el post (obligatorio):\n"
    "- Reutiliza las frases del vídeo casi tal cual: al menos la mitad del texto "
    "tiene que salir de lo que dice el autor, con sus mismas palabras y giros. "
    "Solo recorta o une para que se entienda.\n"
    "- Frases concretas, con los datos y ejemplos del vídeo. Mezcla frases muy "
    "cortas con otras largas.\n"
    "- Prohibido: rayas (—), emojis, «no solo… sino», «no se trata de», "
    "muletillas como «es importante destacar», «en el mundo actual», «hoy en "
    "día», «sin lugar a dudas» o «en definitiva», adjetivos vacíos (potente, "
    "innovador, revolucionario, integral), gerundios de relleno («…permitiendo…», "
    "«…garantizando…»), moralejas, cierres solemnes y más de una exclamación.\n"
    "No inventes datos que no estén en la transcripción. Responde solo JSON "
    'con el esquema {"post": str, "hashtags": [str], "ideas": [str]}.'
)

_SYSTEM_REDACTADO_EN = (
    "You are a LinkedIn expert. You receive a video transcript. Write the post "
    "the way its author talks, not like a copywriter.\n"
    "- post: 600 to 1500 characters, 3 to 6 short paragraphs separated by a "
    "blank line. The first one hooks with something the video says. No "
    "hashtags, emojis or arrow lists.\n"
    "- hashtags: 3 to 5, relevant to the topic, to be placed at the end. Only "
    "about the topics of the transcript: no brand, channel or company names "
    "and no fixed hashtags, even if the brand context asks for them.\n"
    "- ideas: 3 key ideas from the video, each a short headline (4 to 10 "
    "words) that stands on its own, without reading the post, to be placed on "
    "an image. No hashtags or emojis. Do not name products, models, versions, "
    "companies or figures that do not appear literally in the transcript: if "
    "the transcript doesn't name it, don't name it.\n"
    "How to write the post (mandatory):\n"
    "- Reuse the video's sentences almost as they are: at least half of the "
    "text must come from what the author says, in their own words and turns of "
    "phrase. Only trim or join them so it makes sense.\n"
    "- Concrete sentences, with the video's facts and examples. Mix very short "
    "sentences with long ones.\n"
    "- Forbidden: em dashes (—), emojis, \"not just… but\", filler like \"it's "
    "important to note\", \"in today's world\" or \"in conclusion\", empty "
    "adjectives (powerful, innovative, revolutionary, seamless), filler "
    "participles (\"…allowing…\", \"…ensuring…\"), morals, solemn closings and "
    "more than one exclamation mark.\n"
    "Do not invent data that isn't in the transcript. Respond only with JSON "
    'with the schema {"post": str, "hashtags": [str], "ideas": [str]}.'
)

_SYSTEM_LITERAL_ES = (
    "Eres un experto en LinkedIn en español de España. Recibes la transcripción "
    "de un vídeo en frases numeradas. No redactas el post: eliges qué frases lo "
    "forman.\n"
    "- bloques: bloques de frases consecutivas, cada uno como {desde, hasta} con "
    "los números de las frases; cada bloque es un párrafo. El primero engancha, "
    "los demás desarrollan las ideas y el último cierra. Cada bloque tiene que "
    "entenderse solo. Entre 3 y 6 bloques.\n"
    "- hashtags: entre 3 y 5, relevantes al tema, que irán al final del post. "
    "Solo sobre los temas de la transcripción: ni nombres de marca, canal o "
    "empresa ni hashtags fijos, aunque el contexto de marca los pida.\n"
    "- ideas: 3 ideas clave del vídeo, cada una un titular corto (de 4 a 10 "
    "palabras) que se entienda solo, sin leer el post, para ponerlo sobre una "
    "imagen. Sin hashtags ni emojis. No nombres productos, modelos, versiones, "
    "empresas ni cifras que no aparezcan literalmente en la transcripción: si la "
    "transcripción no lo nombra, no lo nombres.\n"
    "No inventes datos que no estén en la transcripción. Responde solo JSON "
    'con el esquema {"bloques": [{"desde": int, "hasta": int}], '
    '"hashtags": [str], "ideas": [str]}.'
)

_SYSTEM_LITERAL_EN = (
    "You are a LinkedIn expert. You receive a video transcript as numbered "
    "sentences. You do not write the post: you choose which sentences make it "
    "up.\n"
    "- bloques: blocks of consecutive sentences, each as {desde, hasta} with the "
    "sentence numbers; each block is a paragraph. The first one hooks, the "
    "others develop the ideas and the last one closes. Each block must make "
    "sense on its own. Between 3 and 6 blocks.\n"
    "- hashtags: 3 to 5, relevant to the topic, to be placed at the end. Only "
    "about the topics of the transcript: no brand, channel or company names "
    "and no fixed hashtags, even if the brand context asks for them.\n"
    "- ideas: 3 key ideas from the video, each a short headline (4 to 10 "
    "words) that stands on its own, without reading the post, to be placed on "
    "an image. No hashtags or emojis. Do not name products, models, versions, "
    "companies or figures that do not appear literally in the transcript: if "
    "the transcript doesn't name it, don't name it.\n"
    "Do not invent data that isn't in the transcript. Respond only with JSON "
    'with the schema {"bloques": [{"desde": int, "hasta": int}], '
    '"hashtags": [str], "ideas": [str]}.'
)

ESQUEMA: dict = {
    "type": "object",
    "properties": {
        "bloques": ESQUEMA_BLOQUES,
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "ideas": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["bloques", "hashtags", "ideas"],
}


# Cuando el post redactado sigue sonando a IA tras los reintentos.
ESQUEMA_REDACTADO: dict = {
    "type": "object",
    "properties": {
        "post": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "ideas": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["post", "hashtags", "ideas"],
}


def construir_mensajes(transcripcion: str, contexto_marca: str,
                       idioma: str, literal: bool = False) -> list[dict]:
    """`literal`: el modelo solo elige frases numeradas; si no, redacta."""
    ingles = idioma == "en"
    system = ((_SYSTEM_LITERAL_EN if ingles else _SYSTEM_LITERAL_ES) if literal
              else (_SYSTEM_REDACTADO_EN if ingles else _SYSTEM_REDACTADO_ES))
    if contexto_marca.strip():
        if ingles:
            system += ("\n\nBrand context (who is speaking; it does not decide "
                       f"the hashtags):\n{contexto_marca.strip()}")
        else:
            system += ("\n\nContexto de marca (quién habla; no decide los "
                       f"hashtags):\n{contexto_marca.strip()}")
    etiqueta = "Transcript" if ingles else "Transcripción"
    cuerpo = (numerar(partir(transcripcion, MAX_PALABRAS)) if literal
              else recortar(transcripcion))
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"{etiqueta}:\n{cuerpo}"},
    ]


def _ideas(crudas) -> list[str]:
    """Titulares para las tarjetas; sin ideas válidas el post sale igual."""
    elegidas: list[str] = []
    for idea in crudas if isinstance(crudas, list) else []:
        if not isinstance(idea, str):
            continue
        idea = " ".join(idea.split()).strip("«»\"“”'. ")
        if (PALABRAS_IDEA[0] <= len(idea.split()) <= PALABRAS_IDEA[1]
                and idea.lower() not in (e.lower() for e in elegidas)):
            elegidas.append(idea)
    return elegidas[:MAX_IDEAS]


def generar(transcripcion: str, contexto_marca: str, modelo: str,
            cliente: Callable[[str, list[dict], dict], dict] = chat_json,
            idioma: str = "es", cierre: str = "") -> tuple[str, list[str]]:
    """(texto del post con hashtags, ideas clave para las tarjetas). `cierre` se
    pega tal cual tras las frases."""
    if not partir(transcripcion, MAX_PALABRAS):
        raise PasoFallido(
            _("La transcripción está vacía; no hay texto para el caption")
        )
    cierre = cierre.strip()
    hueco = MAX_CARACTERES - (len(cierre) + 2 if cierre else 0)
    datos, suena_a_ia = huella.redactar(
        cliente, modelo, construir_mensajes(transcripcion, contexto_marca, idioma),
        ESQUEMA_REDACTADO, (Campo("post", hueco),), transcripcion, idioma)
    if suena_a_ia:
        # Sigue sonando a IA: el post son frases del vídeo, que las dijo una persona.
        datos = cliente(modelo, construir_mensajes(transcripcion, contexto_marca,
                                                   idioma, literal=True), ESQUEMA)
        cuerpo = componer(partir(transcripcion, MAX_PALABRAS), datos.get("bloques"),
                          lambda t: len(t) <= hueco)
    else:
        cuerpo = datos["post"]
    hashtags = datos.get("hashtags")
    if not isinstance(hashtags, list):
        raise PasoFallido(
            _("La respuesta del modelo no es válida: faltan campos o tipos "
              "incorrectos"),
            detalle=json.dumps(datos, ensure_ascii=False)[:2000],
        )
    elegidos: list[str] = []
    for h in map(_normalizar_hashtag, map(str, hashtags)):
        if (h and h not in elegidos and h not in HASHTAGS_GENERICOS
                and not es_de_la_marca(h, contexto_marca, transcripcion)):
            elegidos.append(h)
    texto = "\n\n".join(p for p in (cuerpo, cierre,
                                     " ".join(elegidos[:MAX_HASHTAGS])) if p)
    return texto, _ideas(datos.get("ideas"))


def rutas(final: Path) -> tuple[Path, Path]:
    """(texto .md, carpeta de fotos) junto al vídeo final."""
    # El editado usa el post de su original, solo si `<stem>.mp4` está al lado.
    if final.stem.endswith(".editado"):
        original = final.with_name(final.stem.removesuffix(".editado") + ".mp4")
        if original.exists():
            final = original
    return (final.with_suffix(".linkedin.md"), final.with_suffix(".linkedin"))


def escribir(texto: str, final: Path) -> None:
    md, carpeta = rutas(final)
    carpeta.mkdir(parents=True, exist_ok=True)
    md.write_text(texto, encoding="utf-8")


def leer(final: Path) -> tuple[str, list[Path]] | None:
    md, carpeta = rutas(final)
    try:
        texto = md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):  # ilegible: como si no hubiera post
        return None
    # glob no entra en subcarpetas, así que `candidatos/` queda fuera
    imagenes = sorted(p for p in carpeta.glob("*") if p.is_file()
                      and p.suffix.lower() in (".png", ".jpg"))
    return texto, imagenes
