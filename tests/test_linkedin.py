import pytest

from videopipeline.linkedin import (
    ESQUEMA, ESQUEMA_REDACTADO, MAX_CARACTERES, construir_mensajes, escribir, generar,
    leer, rutas,
)
from videopipeline.steps import PasoFallido


T = "Gancho claro. Idea principal. ¿Qué opinas?"


def _post(datos, t=T, **kw):
    return generar(t, "", "m", cliente=lambda *a: {"hashtags": ["#ia"]} | datos, **kw)[0]


def test_post_literal_con_hashtags():
    bloques = [{"desde": 0, "hasta": 0}, {"desde": 2, "hasta": 2}]
    assert _post({"bloques": bloques}) == "Gancho claro.\n\n¿Qué opinas?\n\n#ia"


def test_hashtags_como_mucho_cinco_y_sin_genericos():
    hs = ["#viral", "IA"] + [f"#t{i}" for i in range(8)]
    assert _post({"hashtags": hs}).rsplit("\n\n", 1)[1].split() == ["#ia", "#t0", "#t1", "#t2", "#t3"]


def test_cierre_tal_cual_antes_de_los_hashtags():
    assert _post({}, cierre="Escríbeme (enlace en bio).") == f"{T}\n\nEscríbeme (enlace en bio).\n\n#ia"


def test_video_de_una_frase_no_falla():
    assert _post({}, t="Hola.") == "Hola.\n\n#ia"


def test_el_texto_con_cierre_no_pasa_del_maximo():
    t = " ".join("Una frase de relleno." for _ in range(300))
    texto = _post({"bloques": [{"desde": 0, "hasta": 299}]}, t=t, cierre="Fin.")
    assert len(texto.rsplit("\n\n", 1)[0]) <= MAX_CARACTERES and texto.endswith("Fin.\n\n#ia")


def test_transcripcion_vacia_falla():
    with pytest.raises(PasoFallido):
        _post({}, t="  ")


def test_respuesta_invalida_falla():
    with pytest.raises(PasoFallido):
        _post({"hashtags": "ia"})


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_prompt_literal_pide_bloques_sobre_frases_numeradas(idioma):
    system, usuario = (m["content"] for m in
                       construir_mensajes(T, "marca X", idioma, literal=True))
    assert "bloques" in system and "marca X" in system
    assert "0. Gancho claro." in usuario


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_prompt_redactado_pide_post_con_las_palabras_del_video(idioma):
    system, usuario = (m["content"] for m in construir_mensajes(T, "marca X", idioma))
    assert '"post"' in system and "bloques" not in system and "marca X" in system
    assert usuario.endswith(T)


def test_rutas_junto_al_final(tmp_path):
    assert rutas(tmp_path / "x_limpio.mp4") == (tmp_path / "x_limpio.linkedin.md", tmp_path / "x_limpio.linkedin")


def test_escribir_y_leer_imagenes_ordenadas_sin_candidatos(tmp_path):
    final = tmp_path / "x_limpio.mp4"
    escribir("hola\n\n#a", final)
    md, carpeta = rutas(final)
    (carpeta / "candidatos").mkdir()
    (carpeta / "candidatos" / "c.png").write_bytes(b"")
    for n in ("b.jpg", "a.png", "notas.txt"):
        (carpeta / n).write_bytes(b"")
    texto, imgs = leer(final)
    assert texto == "hola\n\n#a"
    assert imgs == [carpeta / "a.png", carpeta / "b.jpg"]


def test_leer_sin_md_es_none(tmp_path):
    assert leer(tmp_path / "x_limpio.mp4") is None


def test_leer_md_que_no_es_utf8_es_none(tmp_path):
    final = tmp_path / "x_limpio.mp4"
    md, _carpeta = rutas(final)
    md.write_bytes(b"\xff\xfe no es UTF-8 \x80")
    assert leer(final) is None


def test_prompt_prohibe_inventos_en_las_ideas():
    es = construir_mensajes("hola", "", "es")[0]["content"]
    en = construir_mensajes("hola", "", "en")[0]["content"]
    assert "si la transcripción no lo nombra, no lo nombres" in es
    assert "if the transcript doesn't name it, don't name it" in en


def _ideas(ideas):
    return generar("t", "", "m", cliente=lambda *a: {"hashtags": [], "ideas": ideas})[1]


def test_ideas_se_limpian_y_descartan_las_que_no_caben_en_una_tarjeta():
    ideas = ["  «Los agentes cuestan lo que leen»  ", "Corta", "los agentes cuestan lo que leen",
             7, "Una idea con demasiadas palabras para caber en una tarjeta de LinkedIn sin verse diminuta",
             "Revisa quién supervisa a tus agentes de IA"]
    assert _ideas(ideas) == ["Los agentes cuestan lo que leen", "Revisa quién supervisa a tus agentes de IA"]


def test_ideas_como_mucho_tres():
    assert len(_ideas([f"Idea número {i} del vídeo" for i in range(5)])) == 3


def test_sin_ideas_el_post_sale_igual():
    texto, ideas = generar("t", "", "m", cliente=lambda *a: {"hashtags": []})
    assert ideas == [] and texto
    assert _ideas("no es una lista") == []


def test_prompt_y_esquema_piden_ideas():
    assert "ideas" in ESQUEMA["properties"] and "ideas" in ESQUEMA["required"]
    for idioma in ("es", "en"):
        assert '"ideas": [str]' in construir_mensajes("hola", "", idioma)[0]["content"]


def test_rutas_del_editado_son_las_de_su_original(tmp_path):
    from videopipeline.linkedin import rutas
    final = tmp_path / "x_limpio.mp4"
    editado = tmp_path / "x_limpio.editado.mp4"
    # Sin original al lado, el editado es un vídeo cualquiera.
    assert rutas(editado)[0].name == "x_limpio.editado.linkedin.md"
    final.write_bytes(b"MP4")
    assert rutas(editado) == rutas(final)
    assert rutas(final)[0].name == "x_limpio.linkedin.md"


MARCA_CON_FIJOS = "Evolve2Digital. Hashtags fijos: #evolve2digital #iaparapymes"


def test_quita_hashtags_de_la_marca_que_el_video_no_menciona():
    hs = ["#evolve2digital", "#podcast", "#iaparapymes", "#inversion"]
    texto, _ideas = generar("Podcast sobre inversión", MARCA_CON_FIJOS, "m",
                            cliente=lambda *a: {"hashtags": hs})
    assert texto.rsplit("\n\n", 1)[1] == "#podcast #inversion"


def test_prompt_pide_solo_los_hashtags_del_video():
    for idioma, instruccion in (("es", "aunque el contexto de marca los pida"),
                                ("en", "even if the brand context asks for them")):
        system = construir_mensajes("t", MARCA_CON_FIJOS, idioma)[0]["content"]
        assert instruccion in system and MARCA_CON_FIJOS in system


# --- redactado con revisión, y frases del vídeo si sigue sonando a IA ----------

VIDEO = (
    "Anthropic ha limitado Opus. Lo noté el martes, cuando una tarea que antes "
    "tardaba diez minutos se fue a la hora y media. Nada. Así que probé con "
    "otro modelo y fue como cambiar de coche."
)
BIEN = {"post": "Anthropic ha limitado Opus.\n\nLo noté el martes, cuando una "
                "tarea que antes tardaba diez minutos se fue a la hora y media.",
        "hashtags": ["#opus"], "ideas": []}
CON_TIC = BIEN | {"post": "Es importante destacar que Anthropic ha limitado Opus."}
LITERAL = {"bloques": [{"desde": 2, "hasta": 3}], "hashtags": ["#opus"], "ideas": []}


class Cliente:
    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.esquemas = []

    def __call__(self, modelo, mensajes, esquema):
        self.esquemas.append(esquema)
        return self.respuestas.pop(0)


def test_el_post_redactado_que_no_suena_a_ia_se_usa_con_cierre_y_hashtags():
    cliente = Cliente(BIEN)
    texto, _ideas = generar(VIDEO, "", "m", cliente=cliente, cierre="Sígueme.")
    assert texto == f"{BIEN['post']}\n\nSígueme.\n\n#opus"
    assert cliente.esquemas == [ESQUEMA_REDACTADO]


def test_si_suena_a_ia_reintenta_antes_de_rendirse():
    cliente = Cliente(CON_TIC, BIEN)
    assert generar(VIDEO, "", "m", cliente=cliente)[0].startswith("Anthropic ha")
    assert len(cliente.esquemas) == 2


def test_si_sigue_sonando_a_ia_el_post_son_frases_literales_del_video():
    cliente = Cliente(CON_TIC, CON_TIC, CON_TIC, LITERAL)
    texto, _ = generar(VIDEO, "", "m", cliente=cliente)
    assert texto == "Nada. Así que probé con otro modelo y fue como cambiar de coche.\n\n#opus"
    assert cliente.esquemas[-1] is ESQUEMA


def test_post_redactado_que_no_cabe_con_el_cierre_cuenta_como_fallo():
    largo = BIEN | {"post": "Anthropic ha limitado Opus. " * 90}
    cliente = Cliente(largo, largo, largo, LITERAL)
    texto, _ = generar(VIDEO, "", "m", cliente=cliente, cierre="x" * 200)
    assert cliente.esquemas[-1] is ESQUEMA and len(texto) <= MAX_CARACTERES
