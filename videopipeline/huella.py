"""Revisión de los textos que redacta el modelo: ¿suenan a IA?

Un detector (GPTZero y similares) puntúa lo predecible que es el texto. Aquí no
se mide eso; se buscan, con reglas fijas, los rasgos que más lo delatan: las
muletillas de plantilla, la simetría «no solo… sino», los gerundios de relleno,
el ritmo uniforme y, sobre todo, escribir con palabras que el vídeo no dice.
Si hay alguno, `redactar` se lo cuenta al modelo y le pide el texto otra vez.

Todo es puro salvo `redactar`, que recibe el cliente inyectado.
"""
from __future__ import annotations

import json
import re
import statistics
import unicodedata
from typing import Callable, NamedTuple

REINTENTOS = 2
# Mínimo de trigramas del texto que tienen que estar en el vídeo: lo que se
# copia de quien habla no lo ha escrito un modelo. shortcut: umbral fijado a ojo
# con tres vídeos reales; ajustar si un detector sigue marcando textos que pasan.
MIN_ANCLAJE = 0.3
# Variación del largo de las frases (desviación / media) por debajo de la cual
# el ritmo es de máquina.
MIN_VARIACION = 0.3
# Más largo que esto sin una línea en blanco es un muro de texto.
MAX_CARACTERES_SIN_PARRAFOS = 600
MIN_PALABRAS_JUICIO = 8
MIN_FRASES_RITMO = 4

_EMOJIS = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]")
_RAYA = re.compile(r"\s*(—| -- )\s*")
_BLANCOS = re.compile(r"[ \t\u00a0]+")
_FIN_FRASE = re.compile(r"(?<=[.?!…])\s+")

# Cada categoría: (patrones sobre el texto sin tildes ni signos, mensaje).
_TICS = {
    "es": [
        (r"es importante (destacar|senalar|mencionar|tener en cuenta|recordar)"
         r"|cabe (destacar|senalar|mencionar|resaltar)|vale la pena mencionar"
         r"|sin lugar a dudas|juega un papel|desempena un papel|a dia de hoy"
         r"|hoy en dia|en el mundo actual|en un mundo cada vez|en la era (de|digital)"
         r"|en definitiva|en conclusion|en resumen|ha llegado para quedarse"
         r"|marcar la diferencia|al siguiente nivel|el futuro es prometedor"
         r"|no te lo pierdas|aqui tienes|espero que te (sirva|ayude)",
         "muletilla de plantilla"),
        (r"\bno solo\b[^.?!]{0,80}\bsino\b|\bno se trata de\b",
         "simetría «no solo… sino» o «no se trata de»"),
        (r"solucion integral|valor anadido|potente|robust[oa]|innovador"
         r"|revolucionari[oa]|revoluciona|desbloquea|sumergete"
         r"|experiencia (unica|enriquecedora|inolvidable)|descubre como"
         r"|todo lo que necesitas",
         "marketing hueco"),
        (r",\s+(permitiendo|garantizando|logrando|facilitando|potenciando"
         r"|optimizando|impulsando|asegurando)\b",
         "gerundio de relleno"),
    ],
    "en": [
        (r"it s important to|it is important to|in today s|in the world of"
         r"|in an era|a game changer|dive into|delve|unlock|unleash|elevate"
         r"|leverage|seamless|in conclusion|in summary|here s the thing"
         r"|a testament to|ever evolving|at the end of the day|look no further"
         r"|here you go|i hope this helps|buckle up|to the next level"
         r"|make a difference|landscape of",
         "template filler"),
        (r"\bnot (just|only)\b[^.?!]{0,80}\bbut\b", "“not just… but” symmetry"),
        (r"powerful|robust|innovative|revolutionary|game changing|cutting edge"
         r"|all in one solution",
         "empty marketing"),
        (r",\s+(allowing|ensuring|enabling|empowering|streamlining)\b",
         "filler participle"),
    ],
}

_MENSAJES = {
    "es": {
        "vacio": "{campo}: está vacío o no es texto",
        "largo": "{campo}: tiene {n} caracteres y el máximo es {max}",
        "tic": "{campo}: suena a IA por «{frase}» ({tipo})",
        "hashtag": "{campo}: lleva hashtags dentro del texto; no debe llevarlos",
        "exclamaciones": "{campo}: demasiadas exclamaciones",
        "anclaje": "{campo}: casi nada sale del vídeo; reutiliza las frases y "
                   "palabras de quien habla",
        "parrafos": "{campo}: es un solo bloque de texto; sepáralo en párrafos "
                    "cortos con una línea en blanco",
        "ritmo": "{campo}: ritmo uniforme, todas las frases miden casi lo mismo; "
                 "mezcla frases muy cortas con otras largas",
        "pie": "Ese texto suena escrito por una IA. Problemas:\n{lista}\n"
               "Vuelve a escribirlo y devuelve el JSON completo. Usa las palabras "
               "del propio vídeo, frases cortas y concretas, y varía el largo de "
               "las frases.",
    },
    "en": {
        "vacio": "{campo}: it is empty or not text",
        "largo": "{campo}: it has {n} characters and the maximum is {max}",
        "tic": "{campo}: it sounds like AI because of “{frase}” ({tipo})",
        "hashtag": "{campo}: it has hashtags inside the text; it must not",
        "exclamaciones": "{campo}: too many exclamation marks",
        "anclaje": "{campo}: almost nothing comes from the video; reuse the "
                   "speaker's own sentences and words",
        "parrafos": "{campo}: it is a single block of text; split it into short "
                    "paragraphs with a blank line",
        "ritmo": "{campo}: uniform rhythm, every sentence is about the same "
                 "length; mix very short sentences with long ones",
        "pie": "That text sounds AI-written. Problems:\n{lista}\n"
               "Rewrite it and return the complete JSON. Use the video's own "
               "words, short concrete sentences, and vary sentence length.",
    },
}


class Campo(NamedTuple):
    nombre: str
    max_caracteres: int


def limpiar(texto: str) -> str:
    """Quita emojis y rayas (se reconocen a la legua) sin tocar los párrafos."""
    texto = _RAYA.sub(", ", _EMOJIS.sub("", texto))
    return _BLANCOS.sub(" ", texto).strip()


def _plano(texto: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                         if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w]+", " ", sin_tildes).split())


def _trigramas(plano: str) -> list[tuple[str, ...]]:
    palabras = plano.split()
    return list(zip(palabras, palabras[1:], palabras[2:]))


def problemas(texto: str, transcripcion: str, idioma: str = "es",
              campo: str = "texto") -> list[str]:
    """Rasgos de IA del texto. Una frase que el vídeo también dice no cuenta."""
    m = _MENSAJES.get(idioma, _MENSAJES["es"])
    plano, video = _plano(texto), _plano(transcripcion)
    encontrados = []
    for patron, tipo in _TICS.get(idioma, _TICS["es"]):
        for hallazgo in re.finditer(patron, plano):
            if hallazgo.group(0).strip(", ") not in video:
                encontrados.append(m["tic"].format(
                    campo=campo, frase=hallazgo.group(0).strip(", "), tipo=tipo))
    if "#" in texto:
        encontrados.append(m["hashtag"].format(campo=campo))
    if texto.count("!") > 2:
        encontrados.append(m["exclamaciones"].format(campo=campo))
    if len(plano.split()) >= MIN_PALABRAS_JUICIO:
        trigramas = _trigramas(plano)
        conocidos = set(_trigramas(video))
        if trigramas and sum(t in conocidos for t in trigramas) / len(trigramas) < MIN_ANCLAJE:
            encontrados.append(m["anclaje"].format(campo=campo))
    if len(texto) > MAX_CARACTERES_SIN_PARRAFOS and "\n\n" not in texto:
        encontrados.append(m["parrafos"].format(campo=campo))
    largos = [len(f.split()) for f in _FIN_FRASE.split(texto) if f.strip()]
    if (len(largos) >= MIN_FRASES_RITMO
            and statistics.pstdev(largos) / statistics.mean(largos) < MIN_VARIACION):
        encontrados.append(m["ritmo"].format(campo=campo))
    return encontrados


def revisar(datos: dict, campos: tuple[Campo, ...], transcripcion: str,
            idioma: str = "es") -> dict[str, list[str]]:
    """Problemas de cada campo; los que no tienen ninguno no salen."""
    m = _MENSAJES.get(idioma, _MENSAJES["es"])
    encontrados: dict[str, list[str]] = {}
    for campo in campos:
        valor = datos.get(campo.nombre)
        if not isinstance(valor, str) or not valor.strip():
            malos = [m["vacio"].format(campo=campo.nombre)]
        elif len(valor) > campo.max_caracteres:
            malos = [m["largo"].format(
                campo=campo.nombre, n=len(valor), max=campo.max_caracteres)]
        else:
            malos = problemas(valor, transcripcion, idioma, campo.nombre)
        if malos:
            encontrados[campo.nombre] = malos
    return encontrados


def redactar(cliente: Callable[[str, list[dict], dict], dict], modelo: str,
             mensajes: list[dict], esquema: dict, campos: tuple[Campo, ...],
             transcripcion: str, idioma: str = "es",
             reintentos: int = REINTENTOS) -> tuple[dict, dict[str, list[str]]]:
    """(respuesta del modelo, problemas que le quedan por campo). Si algo canta,
    se lo dice y vuelve a pedirlo; tras `reintentos` devuelve el intento que
    menos falla."""
    mejor: tuple[dict, dict[str, list[str]]] | None = None
    for _intento in range(reintentos + 1):
        datos = dict(cliente(modelo, mensajes, esquema))
        for campo in campos:
            if isinstance(datos.get(campo.nombre), str):
                datos[campo.nombre] = limpiar(datos[campo.nombre])
        encontrados = revisar(datos, campos, transcripcion, idioma)
        cuenta = sum(map(len, encontrados.values()))
        if mejor is None or cuenta < sum(map(len, mejor[1].values())):
            mejor = (datos, encontrados)
        if not encontrados:
            break
        lista = "\n".join(f"- {p}" for ps in encontrados.values() for p in ps)
        mensajes = [
            *mensajes,
            {"role": "assistant", "content": json.dumps(datos, ensure_ascii=False)},
            {"role": "user",
             "content": _MENSAJES.get(idioma, _MENSAJES["es"])["pie"].format(lista=lista)},
        ]
    assert mejor is not None
    return mejor
