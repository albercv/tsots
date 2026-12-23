"""Título SEO, caption y hashtags a partir de la transcripción, vía LLM local.

El modelo redacta el caption y el post de X con las palabras del vídeo y
`huella` los revisa: si suenan a IA, se lo dice y los repite. Si tras los
reintentos siguen sonando a IA, el texto son frases literales del vídeo
(`frases`): el modelo solo las elige. Título, palabras clave y hashtags los
escribe siempre él.

Todo es puro salvo `generar`, que recibe el cliente inyectado (por defecto
`ollama.chat_json`) para poder testearse sin servidor.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import huella
from .frases import ESQUEMA_BLOQUES, componer, numerar, partir
from .huella import Campo
from .i18n import _
from .ollama import chat_json
from .steps import PasoFallido
from .subtitles import Palabra

MAX_PALABRAS = 3500
MAX_TITULO = 60
NUM_HASHTAGS = 5
MAX_PALABRAS_CAPTION = 200
# Post de X: deja sitio en sus 280 caracteres para «\n\n» y 1-2 hashtags.
MAX_POST_X = 250
# Unas 200 palabras.
MAX_CARACTERES_CAPTION = 1300
CAMPOS_REDACTADOS = (Campo("caption", MAX_CARACTERES_CAPTION),
                     Campo("post_x", MAX_POST_X))

# Etiquetas de relleno que no describen el vídeo: se descartan siempre.
HASHTAGS_GENERICOS = frozenset({
    "#viral", "#fyp", "#foryou", "#foryoupage", "#parati", "#paratii",
    "#trending", "#tendencia", "#explore", "#explorar", "#reels", "#reel",
    "#reelsinstagram", "#instagood", "#instagram", "#tiktok", "#shorts",
    "#youtubeshorts", "#video", "#videos", "#followme", "#like", "#love",
    "#xyzbca", "#fy", "#viralvideo", "#virales",
})

# Prompt del LLM: no es texto de interfaz (no se traduce con gettext). Hay una
# variante fija por idioma; `construir_mensajes` elige según `idioma`.
_SYSTEM_REDACTADO_ES = (
    "Eres un experto en SEO para vídeo corto (Instagram Reels, TikTok, YouTube "
    "Shorts) en español de España. Recibes la transcripción de un vídeo. Escribe "
    "como habla su autor, no como un redactor.\n"
    f"- titulo: máximo {MAX_TITULO} caracteres, con la palabra clave principal al "
    "inicio, concreto, sin clickbait vacío.\n"
    "- caption: hasta 200 palabras en 2 a 4 párrafos separados por una línea en "
    "blanco. El primero engancha con algo que dice el vídeo. Sin hashtags.\n"
    f"- post_x: hasta {MAX_POST_X} caracteres, sin hashtags, enlaces ni emojis, "
    "que se entienda solo.\n"
    "- palabras_clave: 5-8 términos de búsqueda en español que describan el "
    "tema concreto del vídeo.\n"
    f"- hashtags: exactamente {NUM_HASHTAGS}, ordenados del más al menos "
    "relevante. Cada uno debe nombrar algo que aparece en el vídeo: sácalos de "
    "las palabras_clave y de la transcripción. El primero, el tema principal; "
    "luego el nicho y los subtemas. En minúsculas, sin espacios, sin tildes, "
    "empezando por #. Prohibidos los de relleno que no describen el contenido "
    "(#viral, #fyp, #parati, #foryou, #reels, #trending, #explore). Solo sobre "
    "los temas de la transcripción: ni nombres de marca, canal o empresa ni "
    "hashtags fijos, aunque el contexto de marca los pida.\n"
    "Cómo escribir el caption y el post_x (obligatorio):\n"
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
    "No inventes datos que no estén en la transcripción. Responde solo JSON."
)

_SYSTEM_REDACTADO_EN = (
    "You are an SEO expert for short-form video (Instagram Reels, TikTok, "
    "YouTube Shorts) in English. You receive a video transcript. Write the way "
    "its author talks, not like a copywriter.\n"
    f"- titulo: at most {MAX_TITULO} characters, with the main keyword at the "
    "start, concrete, without empty clickbait.\n"
    "- caption: up to 200 words in 2 to 4 paragraphs separated by a blank line. "
    "The first one hooks with something the video says. No hashtags.\n"
    f"- post_x: up to {MAX_POST_X} characters, no hashtags, links or emojis, "
    "understandable on its own.\n"
    "- palabras_clave: 5-8 search keywords describing the video's specific "
    "topic.\n"
    f"- hashtags: exactly {NUM_HASHTAGS}, ordered from most to least "
    "relevant. Each one must name something that appears in the video: take "
    "them from palabras_clave and the transcript. First the main topic, then "
    "the niche and subtopics. Lowercase, no spaces, no accents, starting with "
    "#. Filler tags that don't describe the content are forbidden (#viral, "
    "#fyp, #parati, #foryou, #reels, #trending, #explore). Only about the "
    "topics of the transcript: no brand, channel or company names and no fixed "
    "hashtags, even if the brand context asks for them.\n"
    "How to write the caption and post_x (mandatory):\n"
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
    "Do not invent data that isn't in the transcript. Respond only with JSON."
)

_SYSTEM_LITERAL_ES = (
    "Eres un experto en SEO para vídeo corto (Instagram Reels, TikTok, YouTube "
    "Shorts) en español de España. Recibes la transcripción de un vídeo en "
    "frases numeradas. No redactas el texto de la publicación: eliges qué frases "
    "lo forman.\n"
    f"- titulo: máximo {MAX_TITULO} caracteres, con la palabra clave principal al "
    "inicio, concreto, sin clickbait vacío.\n"
    "- bloques_caption: de 2 a 4 bloques de frases consecutivas, cada uno como "
    "{desde, hasta} con los números de las frases. El primero engancha, los demás "
    "son las ideas clave y el último cierra. Cada bloque tiene que entenderse "
    "solo. Unas 8 frases en total.\n"
    "- bloques_x: un solo bloque de 1 o 2 frases que resuma el vídeo por sí "
    "solo.\n"
    "- palabras_clave: 5-8 términos de búsqueda en español que describan el "
    "tema concreto del vídeo.\n"
    f"- hashtags: exactamente {NUM_HASHTAGS}, ordenados del más al menos "
    "relevante. Cada uno debe nombrar algo que aparece en el vídeo: sácalos de "
    "las palabras_clave y de la transcripción. El primero, el tema principal; "
    "luego el nicho y los subtemas. En minúsculas, sin espacios, sin tildes, "
    "empezando por #. Prohibidos los de relleno que no describen el contenido "
    "(#viral, #fyp, #parati, #foryou, #reels, #trending, #explore). Solo sobre "
    "los temas de la transcripción: ni nombres de marca, canal o empresa ni "
    "hashtags fijos, aunque el contexto de marca los pida.\n"
    "No inventes datos que no estén en la transcripción. Responde solo JSON."
)

_SYSTEM_LITERAL_EN = (
    "You are an SEO expert for short-form video (Instagram Reels, TikTok, "
    "YouTube Shorts) in English. You receive a video transcript as numbered "
    "sentences. You do not write the post text: you choose which sentences make "
    "it up.\n"
    f"- titulo: at most {MAX_TITULO} characters, with the main keyword at the "
    "start, concrete, without empty clickbait.\n"
    "- bloques_caption: 2 to 4 blocks of consecutive sentences, each as "
    "{desde, hasta} with the sentence numbers. The first one hooks, the others "
    "are the key ideas and the last one closes. Each block must make sense on "
    "its own. About 8 sentences in total.\n"
    "- bloques_x: a single block of 1 or 2 sentences that sums up the video on "
    "its own.\n"
    "- palabras_clave: 5-8 search keywords describing the video's specific "
    "topic.\n"
    f"- hashtags: exactly {NUM_HASHTAGS}, ordered from most to least "
    "relevant. Each one must name something that appears in the video: take "
    "them from palabras_clave and the transcript. First the main topic, then "
    "the niche and subtopics. Lowercase, no spaces, no accents, starting with "
    "#. Filler tags that don't describe the content are forbidden (#viral, "
    "#fyp, #parati, #foryou, #reels, #trending, #explore). Only about the "
    "topics of the transcript: no brand, channel or company names and no fixed "
    "hashtags, even if the brand context asks for them.\n"
    "Do not invent data that isn't in the transcript. Respond only with JSON."
)

ESQUEMA: dict = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "bloques_caption": ESQUEMA_BLOQUES,
        "bloques_x": ESQUEMA_BLOQUES,
        # Orden importante: Ollama genera los campos en este orden, así los
        # hashtags salen después de las frases elegidas y las palabras clave.
        "palabras_clave": {"type": "array", "items": {"type": "string"},
                           "minItems": NUM_HASHTAGS + 1},
        "hashtags": {"type": "array", "items": {"type": "string"},
                     "minItems": NUM_HASHTAGS, "maxItems": NUM_HASHTAGS},
    },
    "required": ["titulo", "bloques_caption", "bloques_x", "hashtags", "palabras_clave"],
}


# Cuando el texto redactado sigue sonando a IA tras los reintentos.
ESQUEMA_REDACTADO: dict = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "caption": {"type": "string"},
        "post_x": {"type": "string"},
        "palabras_clave": ESQUEMA["properties"]["palabras_clave"],
        "hashtags": ESQUEMA["properties"]["hashtags"],
    },
    "required": ["titulo", "caption", "post_x", "hashtags", "palabras_clave"],
}


@dataclass
class Caption:
    titulo: str
    caption: str
    hashtags: list[str]
    palabras_clave: list[str]
    # Post de X (frases del vídeo, sin hashtags). Vacío en los .md antiguos.
    post_x: str = ""

    @property
    def hashtags_texto(self) -> str:
        return " ".join(self.hashtags)

    def texto_completo(self) -> str:
        return f"{self.titulo}\n\n{self.caption}\n\n{self.hashtags_texto}\n"


def texto_plano(palabras: list[Palabra]) -> str:
    return " ".join(p.texto for p in palabras)


def recortar(transcripcion: str, max_palabras: int = MAX_PALABRAS) -> str:
    palabras = transcripcion.split()
    if len(palabras) <= max_palabras:
        return transcripcion
    return " ".join(palabras[:max_palabras])


def construir_mensajes(transcripcion: str, contexto_marca: str,
                       idioma: str = "es",
                       terminos: tuple[str, ...] = (),
                       literal: bool = False) -> list[dict]:
    """`literal`: el modelo solo elige frases numeradas; si no, redacta."""
    ingles = idioma == "en"
    system = ((_SYSTEM_LITERAL_EN if ingles else _SYSTEM_LITERAL_ES) if literal
              else (_SYSTEM_REDACTADO_EN if ingles else _SYSTEM_REDACTADO_ES))
    if contexto_marca.strip():
        if ingles:
            system += (
                "\n\nBrand context (respect it in the tone and name used in "
                "the title; it does not decide the hashtags):\n"
                f"{contexto_marca.strip()}"
            )
        else:
            system += (
                "\n\nContexto de marca (respétalo en el tono y el nombre del "
                "título; no decide los hashtags):\n"
                f"{contexto_marca.strip()}"
            )
    if terminos:
        lista = ", ".join(terminos)
        if ingles:
            system += (
                "\n\nThe user's own terms. Spell them exactly like this in the "
                f"title, keywords and hashtags: {lista}."
            )
        else:
            system += (
                "\n\nTérminos propios del usuario. Escríbelos exactamente así en "
                f"título, palabras clave y hashtags: {lista}."
            )
    etiqueta = "Transcript" if ingles else "Transcripción"
    cuerpo = (numerar(partir(transcripcion, MAX_PALABRAS)) if literal
              else recortar(transcripcion))
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"{etiqueta}:\n{cuerpo}"},
    ]


def _sin_tildes(texto: str) -> str:
    """Quita tildes y diéresis pero conserva la ñ."""
    partes = []
    for c in texto:
        if c in "ñÑ":
            partes.append(c)
        else:
            partes.append("".join(
                d for d in unicodedata.normalize("NFD", c)
                if unicodedata.category(d) != "Mn"
            ))
    return "".join(partes)


def _normalizar_hashtag(texto: str) -> str:
    limpio = _sin_tildes(texto.strip().lstrip("#")).lower()
    limpio = re.sub(r"[^\w]", "", limpio)
    return f"#{limpio}" if limpio else ""


def _compacto(texto: str) -> str:
    return re.sub(r"[^\w]", "", _sin_tildes(texto).lower())


def es_de_la_marca(termino: str, contexto_marca: str, transcripcion: str) -> bool:
    """Sale en el contexto de marca y no en el vídeo: no describe el vídeo."""
    # shortcut: compara sin espacios por subcadena; un término corto («ia») pasa
    # casi siempre y uno que el vídeo dice con otras palabras se pierde.
    palabra = _compacto(termino)
    return (bool(palabra) and palabra in _compacto(contexto_marca)
            and palabra not in _compacto(transcripcion))


def _elegir_hashtags(propuestos: list, palabras_clave: list[str],
                     contexto_marca: str = "", transcripcion: str = "") -> list[str]:
    """Los `NUM_HASHTAGS` más relevantes, sin relleno, repetidos ni los de la
    marca que el vídeo no menciona.

    Si el modelo propone menos de los necesarios tras filtrar, se completan
    con las palabras clave convertidas en hashtag.
    """
    elegidos: list[str] = []
    for candidato in [*map(str, propuestos), *palabras_clave]:
        h = _normalizar_hashtag(candidato)
        if (h and h not in elegidos and h not in HASHTAGS_GENERICOS
                and not es_de_la_marca(h, contexto_marca, transcripcion)):
            elegidos.append(h)
        if len(elegidos) == NUM_HASHTAGS:
            break
    return elegidos


def _texto_literal(datos: dict, transcripcion: str) -> tuple[str, str]:
    """(caption, post_x) con las frases que eligen los bloques (y sin bloques
    que valgan, con las primeras)."""
    frases = partir(transcripcion, MAX_PALABRAS)
    return (componer(frases, datos.get("bloques_caption"),
                     lambda t: len(t.split()) <= MAX_PALABRAS_CAPTION),
            componer(frases, datos.get("bloques_x"),
                     lambda t: len(t) <= MAX_POST_X))


def _validar(datos: dict, contexto_marca: str = "", transcripcion: str = "",
             cierre: str = "", texto: tuple[str, str] | None = None) -> Caption:
    """`texto` = (caption, post_x); sin él, el literal de los bloques."""
    faltan = [c for c in ("titulo", "hashtags", "palabras_clave") if c not in datos]
    tipos_mal = (
        not isinstance(datos.get("titulo"), str)
        or not isinstance(datos.get("hashtags"), list)
        or not isinstance(datos.get("palabras_clave"), list)
    )
    if faltan or tipos_mal:
        raise PasoFallido(
            _("La respuesta del modelo no es válida: faltan campos o tipos "
              "incorrectos"),
            detalle=json.dumps(datos, ensure_ascii=False)[:2000],
        )
    palabras_clave = [
        " ".join(str(p).split()) for p in datos["palabras_clave"]
        if str(p).strip() and not es_de_la_marca(str(p), contexto_marca, transcripcion)
    ]
    if texto is None:
        texto = _texto_literal(datos, transcripcion)
    return Caption(
        titulo=" ".join(datos["titulo"].split())[:MAX_TITULO],
        caption="\n\n".join(p for p in (texto[0], cierre.strip()) if p),
        hashtags=_elegir_hashtags(datos["hashtags"], palabras_clave,
                                  contexto_marca, transcripcion),
        palabras_clave=palabras_clave,
        post_x=texto[1],
    )


def generar(
    transcripcion: str,
    contexto_marca: str,
    modelo: str,
    cliente: Callable[[str, list[dict], dict], dict] = chat_json,
    idioma: str = "es",
    terminos: tuple[str, ...] = (),
    cierre: str = "",
) -> Caption:
    """`cierre` se pega tal cual al final del caption."""
    if not transcripcion.strip():
        raise PasoFallido(
            _("La transcripción está vacía; no hay texto para el caption")
        )
    # Los términos del glosario cuentan como marca: sin el vídeo, no son hashtags.
    marca = "\n".join([contexto_marca, *terminos])
    datos, suenan_a_ia = huella.redactar(
        cliente, modelo,
        construir_mensajes(transcripcion, contexto_marca, idioma, terminos),
        ESQUEMA_REDACTADO, CAMPOS_REDACTADOS, transcripcion, idioma)
    if not suenan_a_ia:
        return _validar(datos, marca, transcripcion, cierre,
                        (datos["caption"], datos["post_x"]))
    # Lo que sigue sonando a IA pasa a ser frases del vídeo, que las dijo una
    # persona; lo que ya suena bien se queda como lo redactó el modelo.
    literal = cliente(
        modelo, construir_mensajes(transcripcion, contexto_marca, idioma, terminos,
                                   literal=True), ESQUEMA)
    caption, post_x = _texto_literal(literal, transcripcion)
    return _validar(literal, marca, transcripcion, cierre, (
        caption if "caption" in suenan_a_ia else datos["caption"],
        post_x if "post_x" in suenan_a_ia else datos["post_x"]))


def escribir_md(caption: Caption, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    lineas = [
        f"# {caption.titulo}", "",
        "## Caption", caption.caption, "",
        "## Hashtags", caption.hashtags_texto, "",
        "## Palabras clave",
        *[f"- {p}" for p in caption.palabras_clave], "",
    ]
    if caption.post_x.strip():
        lineas += ["## X", caption.post_x.strip(), ""]
    ruta.write_text("\n".join(lineas), encoding="utf-8")


def leer_md(ruta: Path) -> Caption | None:
    """Inverso de `escribir_md`. `None` si no existe o no tiene el formato.

    Se ancla el análisis desde el final porque las secciones posteriores nunca pueden
    contener líneas de encabezado: los hashtags son tokens sin espacios que empiezan
    con #, las palabras clave empiezan con "- ". Así se garantiza exactitud incluso
    si el caption contiene líneas como "## Nota".
    """
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None

    # Validar estructura mínima: línea 0 con "# ", línea 1 vacía, línea 2 exactamente "## Caption"
    if len(lineas) < 3 or not lineas[0].startswith("# ") or lineas[1] != "" or lineas[2] != "## Caption":
        return None

    titulo = lineas[0][2:].strip()

    # Encontrar la ÚLTIMA línea igual a "## Palabras clave"
    pos_pc = None
    for i in range(len(lineas) - 1, -1, -1):
        if lineas[i] == "## Palabras clave":
            pos_pc = i
            break

    if pos_pc is None or pos_pc <= 2:
        return None

    # Encontrar la ÚLTIMA línea igual a "## Hashtags" con índice < pos_pc
    pos_h = None
    for i in range(pos_pc - 1, -1, -1):
        if lineas[i] == "## Hashtags":
            pos_h = i
            break

    if pos_h is None or pos_h <= 2:
        return None

    # «## X» (opcional) va al final: solo se busca tras las palabras clave.
    pos_x = next((i for i in range(pos_pc + 1, len(lineas)) if lineas[i] == "## X"),
                 len(lineas))

    # Extraer secciones
    caption = "\n".join(lineas[3:pos_h]).strip()
    hashtags = "\n".join(lineas[pos_h + 1:pos_pc]).split()
    palabras_clave = [l[2:].strip() for l in lineas[pos_pc + 1:pos_x] if l.startswith("- ")]
    post_x = "\n".join(lineas[pos_x + 1:]).strip()

    return Caption(
        titulo=titulo,
        caption=caption,
        hashtags=hashtags,
        palabras_clave=palabras_clave,
        post_x=post_x,
    )
