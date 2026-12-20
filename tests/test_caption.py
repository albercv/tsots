from __future__ import annotations

import pytest

from videopipeline import caption as cap
from videopipeline.steps import PasoFallido
from videopipeline.subtitles import Palabra


def _respuesta_ok() -> dict:
    return {
        "titulo": "Chat GPT Ads: segundo día y validación",
        "bloques_caption": [{"desde": 0, "hasta": 0}],
        "bloques_x": [{"desde": 0, "hasta": 0}],
        "hashtags": ["#chatgptads", "#marketingdigital", "#ia", "#negocios",
                     "#emprender"],
        "palabras_clave": ["chat gpt ads", "validación perfil"],
    }


def _caption_ok() -> cap.Caption:
    r = _respuesta_ok()
    return cap.Caption(r["titulo"], "Hoy toca ser honestos.\n\n¿Y tú?", r["hashtags"],
                       r["palabras_clave"])


def test_texto_plano_une_palabras():
    palabras = [Palabra("Hola", 0, 0.2), Palabra("mundo", 0.2, 0.4)]
    assert cap.texto_plano(palabras) == "Hola mundo"


def test_recortar_a_max_palabras():
    texto = " ".join(f"p{i}" for i in range(4000))
    recortado = cap.recortar(texto)
    assert len(recortado.split()) == cap.MAX_PALABRAS
    assert recortado.startswith("p0 p1")
    assert cap.recortar("corto") == "corto"


def test_construir_mensajes_sin_marca():
    m = cap.construir_mensajes("blabla", "")
    assert [x["role"] for x in m] == ["system", "user"]
    assert "Contexto de marca" not in m[0]["content"]
    assert "blabla" in m[1]["content"]


def test_construir_mensajes_con_marca():
    m = cap.construir_mensajes("blabla", "Soy Alberto, tono cercano")
    assert "Contexto de marca" in m[0]["content"]
    assert "Soy Alberto, tono cercano" in m[0]["content"]


def test_construir_mensajes_idioma_ingles():
    m = cap.construir_mensajes("x", "", idioma="en")
    assert "hashtags" in m[0]["content"]
    assert "Respond only with JSON" in m[0]["content"]
    assert "Transcript:\n0. x" == m[1]["content"]


def test_construir_mensajes_idioma_ingles_con_marca():
    m = cap.construir_mensajes("x", "Soy Alberto", idioma="en")
    assert "Brand context" in m[0]["content"]
    assert "Soy Alberto" in m[0]["content"]


def test_construir_mensajes_idioma_desconocido_usa_espanol():
    m = cap.construir_mensajes("x", "", idioma="fr")
    assert "Transcripción:\n0. x" == m[1]["content"]


def test_esquema_pide_los_cinco_campos():
    assert set(cap.ESQUEMA["required"]) == {"titulo", "bloques_caption", "bloques_x",
                                            "hashtags", "palabras_clave"}


def test_generar_usa_cliente_y_devuelve_caption():
    llamadas = []

    def cliente(modelo, mensajes, esquema):
        llamadas.append((modelo, mensajes, esquema))
        return _respuesta_ok()

    c = cap.generar("transcripción", "marca", "qwen3.5:9b", cliente=cliente)
    assert isinstance(c, cap.Caption)
    assert c.titulo.startswith("Chat GPT Ads")
    assert llamadas[0][0] == "qwen3.5:9b"
    assert llamadas[0][2] is cap.ESQUEMA


def test_generar_normaliza_hashtags_y_titulo():
    r = _respuesta_ok()
    r["hashtags"] = ["MarketingDigital", "#ia", "#IA", "con espacio", "#seo"] + ["#x"] * 3
    r["titulo"] = "T" * 80

    c = cap.generar("t", "", "m", cliente=lambda *a: r)
    assert c.hashtags == ["#marketingdigital", "#ia", "#conespacio", "#seo", "#x"]
    assert len(c.titulo) == cap.MAX_TITULO


def test_generar_falla_si_faltan_campos():
    with pytest.raises(PasoFallido, match="respuesta del modelo no es válida") as info:
        cap.generar("t", "", "m", cliente=lambda *a: {"titulo": "solo"})
    assert "solo" in info.value.detalle


def test_generar_falla_si_transcripcion_vacia():
    with pytest.raises(PasoFallido, match="transcripción"):
        cap.generar("   ", "", "m", cliente=lambda *a: pytest.fail("no llamar"))


def test_md_ida_y_vuelta(tmp_path):
    c = _caption_ok()
    ruta = tmp_path / "v_limpio.md"
    cap.escribir_md(c, ruta)
    texto = ruta.read_text(encoding="utf-8")
    assert texto.startswith("# Chat GPT Ads")
    assert "## Caption" in texto and "## Hashtags" in texto and "## Palabras clave" in texto
    assert cap.leer_md(ruta) == c


def test_leer_md_inexistente_o_corrupto(tmp_path):
    assert cap.leer_md(tmp_path / "no.md") is None
    (tmp_path / "raro.md").write_text("sin secciones", encoding="utf-8")
    assert cap.leer_md(tmp_path / "raro.md") is None


def test_texto_completo_y_hashtags_texto():
    c = _caption_ok()
    assert c.hashtags_texto == " ".join(_respuesta_ok()["hashtags"])
    completo = c.texto_completo()
    assert completo.splitlines()[0] == c.titulo
    assert completo.rstrip().endswith(c.hashtags_texto)


def test_md_ida_y_vuelta_con_encabezados_dentro_del_caption(tmp_path):
    c = cap.Caption(
        titulo="Título",
        caption="Primera línea\n## Nota\nUna línea que empieza como encabezado\n# Otra",
        hashtags=["#a", "#b"],
        palabras_clave=["k1", "k2"],
    )
    ruta = tmp_path / "v_limpio.md"
    cap.escribir_md(c, ruta)
    assert cap.leer_md(ruta) == c


def test_leer_md_sin_alguna_seccion_devuelve_none(tmp_path):
    ruta = tmp_path / "v.md"
    ruta.write_text("# T\n\n## Caption\nx\n\n## Hashtags\n#a\n", encoding="utf-8")
    assert cap.leer_md(ruta) is None  # falta "## Palabras clave"


def test_generar_normaliza_saltos_de_linea_en_titulo_y_palabras_clave(tmp_path):
    r = _respuesta_ok()
    r["titulo"] = "Chat GPT Ads\nsegundo día"
    r["palabras_clave"] = ["a\nb"]

    def cliente(modelo, mensajes, esquema):
        return r

    c = cap.generar("t", "", "m", cliente=cliente)
    assert c.titulo == "Chat GPT Ads segundo día"
    assert c.palabras_clave == ["a b"]

    ruta = tmp_path / "v_limpio.md"
    cap.escribir_md(c, ruta)
    assert cap.leer_md(ruta) == c


def test_md_ida_y_vuelta_con_cabeceras_reales_dentro_del_caption(tmp_path):
    c = cap.Caption(
        titulo="Título",
        caption="Hola\n## Hashtags\n## Palabras clave\n## Caption\nAdiós",
        hashtags=["#a", "#b"],
        palabras_clave=["k1"],
    )
    ruta = tmp_path / "v_limpio.md"
    cap.escribir_md(c, ruta)
    assert cap.leer_md(ruta) == c


# --- hashtags: 5, relevantes, derivados de la descripción -------------------

def test_esquema_pide_exactamente_cinco_hashtags():
    h = cap.ESQUEMA["properties"]["hashtags"]
    assert cap.NUM_HASHTAGS == 5
    assert h["minItems"] == h["maxItems"] == 5


def test_hashtags_se_generan_despues_de_caption_y_palabras_clave():
    # Ollama genera en el orden del esquema: los hashtags deben salir cuando el
    # modelo ya ha escrito el caption y las palabras clave, para basarse en ellos.
    orden = list(cap.ESQUEMA["properties"])
    assert orden.index("hashtags") > orden.index("bloques_caption")
    assert orden.index("hashtags") > orden.index("palabras_clave")


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_prompt_pide_cinco_hashtags_relevantes_sin_genericos(idioma):
    system = cap.construir_mensajes("t", "", idioma)[0]["content"]
    assert "5" in system
    assert "#viral" in system and "#fyp" in system
    clave = "palabras_clave"
    assert clave in system.split("hashtags", 1)[1]


def test_generar_recorta_a_cinco_manteniendo_orden():
    r = _respuesta_ok()
    r["hashtags"] = ["#a1", "#a2", "#a3", "#a4", "#a5", "#a6", "#a7"]
    c = cap.generar("t", "", "m", cliente=lambda *a: r)
    assert c.hashtags == ["#a1", "#a2", "#a3", "#a4", "#a5"]


def test_generar_descarta_hashtags_genericos():
    r = _respuesta_ok()
    r["hashtags"] = ["#viral", "#FYP", "#chatgptads", "#parati", "#reels",
                     "#ia", "#foryou", "#trending", "#explore", "#negocios",
                     "#seo", "#ads"]
    c = cap.generar("t", "", "m", cliente=lambda *a: r)
    assert c.hashtags == ["#chatgptads", "#ia", "#negocios", "#seo", "#ads"]


def test_generar_completa_con_palabras_clave_si_faltan():
    r = _respuesta_ok()
    r["hashtags"] = ["#viral", "#chatgptads", "#fyp"]
    r["palabras_clave"] = ["chat gpt ads", "validación de perfil", "anuncios IA",
                           "meta ads", "presupuesto"]
    c = cap.generar("t", "", "m", cliente=lambda *a: r)
    assert c.hashtags == ["#chatgptads", "#validaciondeperfil", "#anunciosia",
                          "#metaads", "#presupuesto"]


def test_normaliza_puntuacion_y_acentos_pero_conserva_la_enie():
    r = _respuesta_ok()
    r["hashtags"] = ["#IA-Generativa!", "#Educación", "#España", "#año_2026", "#ok"]
    c = cap.generar("t", "", "m", cliente=lambda *a: r)
    assert c.hashtags == ["#iagenerativa", "#educacion", "#españa", "#año_2026", "#ok"]


# --- términos del glosario ---------------------------------------------------------

@pytest.mark.parametrize("idioma", ["es", "en"])
def test_prompt_incluye_terminos_del_glosario(idioma):
    system = cap.construir_mensajes("t", "", idioma,
                                    terminos=("Claude Code", "Anthropic"))[0]["content"]
    assert "Claude Code, Anthropic" in system


def test_prompt_sin_terminos_no_menciona_glosario():
    con = cap.construir_mensajes("t", "", "es", terminos=("Zebrix",))[0]["content"]
    sin = cap.construir_mensajes("t", "", "es")[0]["content"]
    assert len(con) > len(sin) and "Zebrix" not in sin


def test_generar_pasa_terminos_al_prompt():
    vistos = []

    def cliente(modelo, mensajes, esquema):
        vistos.append(mensajes[0]["content"])
        return _respuesta_ok()

    cap.generar("t", "", "m", cliente=cliente, terminos=("Claude Code",))
    assert "Claude Code" in vistos[0]


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_prompt_pide_bloques_y_no_redaccion(idioma):
    system = cap.construir_mensajes("x", "", idioma=idioma)[0]["content"]
    assert "bloques_caption" in system and "bloques_x" in system


def test_post_x_deja_sitio_a_un_hashtag_en_los_280_de_x():
    from videopipeline.redes.textos import MAX_TEXTO_X
    assert cap.MAX_POST_X <= MAX_TEXTO_X - len("\n\n#hashtag_largo")


# --- caption y post de X: solo frases del que habla ---------------------------

T = "Anthropic limita Opus. Ya pasaba desde junio. ¿Quién decide?"


def _gen(datos, transcripcion=T, **kw):
    base = {"titulo": "T", "palabras_clave": ["opus"], "hashtags": ["#opus"]}
    return cap.generar(transcripcion, "", "m", cliente=lambda *a: base | datos, **kw)


def test_caption_y_x_son_frases_literales():
    c = _gen({"bloques_caption": [{"desde": 0, "hasta": 0}, {"desde": 2, "hasta": 2}],
              "bloques_x": [{"desde": 1, "hasta": 1}]})
    assert c.caption == "Anthropic limita Opus.\n\n¿Quién decide?"
    assert c.post_x == "Ya pasaba desde junio."


def test_sin_bloques_usa_las_primeras_frases_y_no_falla():
    assert _gen({}).caption == T


def test_el_cierre_va_al_final_del_caption_y_no_en_x():
    c = _gen({}, cierre="  Sígueme (enlace en bio).  ")
    assert c.caption == f"{T}\n\nSígueme (enlace en bio)."
    assert "bio" not in c.post_x


def test_x_vacio_si_ninguna_frase_cabe():
    assert _gen({}, transcripcion="palabra " * 40 + "fin.").post_x == ""


def test_caption_no_pasa_de_200_palabras():
    t = " ".join("Una frase de cinco palabras." for _ in range(80))
    c = _gen({"bloques_caption": [{"desde": 0, "hasta": 79}]}, transcripcion=t)
    assert len(c.caption.split()) == 200


def test_video_de_una_sola_frase():
    assert _gen({}, transcripcion="Hola a todos.").caption == "Hola a todos."


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_el_modelo_recibe_las_frases_numeradas(idioma):
    usuario = cap.construir_mensajes(T, "", idioma)[1]["content"]
    assert "0. Anthropic limita Opus." in usuario and "2. ¿Quién decide?" in usuario


def test_md_ida_y_vuelta_con_post_x(tmp_path):
    c = cap.Caption("T", "Cuerpo", ["#a"], ["ia"],
                    post_x="Gancho.\n\n- idea con guion\n## X\n¿Y tú?")
    ruta = tmp_path / "v_limpio.md"
    cap.escribir_md(c, ruta)
    assert cap.leer_md(ruta) == c


def test_md_antiguo_sin_post_x_se_lee_igual(tmp_path):
    ruta = tmp_path / "v_limpio.md"
    ruta.write_text("# T\n\n## Caption\nCuerpo\n## X\n\n## Hashtags\n#a\n\n"
                    "## Palabras clave\n- ia\n", encoding="utf-8")
    c = cap.leer_md(ruta)
    assert (c.caption, c.palabras_clave, c.post_x) == ("Cuerpo\n## X", ["ia"], "")


# --- hashtags: solo del vídeo, nunca los fijos de la marca --------------------

MARCA_CON_FIJOS = ("Soy Alberto, consultor de IA para pymes (Evolve2Digital). "
                   "Hashtags fijos: #evolve2digital #iaparapymes #automatizacion")


def test_quita_hashtags_de_la_marca_que_el_video_no_menciona():
    r = _respuesta_ok()
    r["hashtags"] = ["#evolve2digital", "#podcast", "#iaparapymes", "#emprender",
                     "#automatizacion"]
    r["palabras_clave"] = ["Evolve2Digital", "entrevista", "inversión"]
    c = cap.generar("Hoy en el podcast hablamos de emprender e inversión.",
                    MARCA_CON_FIJOS, "m", cliente=lambda *a: r)
    assert c.hashtags == ["#podcast", "#emprender", "#entrevista", "#inversion"]
    # Las palabras clave (etiquetas de YouTube y del blog) siguen la misma regla.
    assert c.palabras_clave == ["entrevista", "inversión"]


def test_hashtag_de_la_marca_que_el_video_si_dice_se_queda():
    r = _respuesta_ok()
    r["hashtags"] = ["#iaparapymes", "#automatizacion", "#evolve2digital",
                     "#facturas", "#ia"]
    c = cap.generar("En Evolve2Digital ayudamos con IA para pymes: automatización "
                    "de facturas.", MARCA_CON_FIJOS, "m", cliente=lambda *a: r)
    assert c.hashtags == ["#iaparapymes", "#automatizacion", "#evolve2digital",
                          "#facturas", "#ia"]


def test_sin_marca_no_se_quita_nada():
    r = _respuesta_ok()
    c = cap.generar("otra cosa", "", "m", cliente=lambda *a: r)
    assert c.hashtags == r["hashtags"]


@pytest.mark.parametrize("idioma, instruccion, cabecera", [
    ("es", "aunque el contexto de marca los pida", "Contexto de marca"),
    ("en", "even if the brand context asks for them", "Brand context"),
])
def test_prompt_hashtags_solo_del_video_y_conserva_la_marca(idioma, instruccion, cabecera):
    system = cap.construir_mensajes("t", MARCA_CON_FIJOS, idioma)[0]["content"]
    assert instruccion in system.split("hashtags", 1)[1]
    assert cabecera in system and MARCA_CON_FIJOS in system


def test_terminos_del_glosario_que_el_video_no_dice_tampoco_son_hashtags():
    # El perfil de SIX Podcast no tiene marca, pero el glosario sí lleva Evolve2Digital.
    r = _respuesta_ok()
    r["hashtags"] = ["#evolve2digital", "#claude", "#binance", "#phishing", "#cripto"]
    c = cap.generar("Claude y el ataque a Binance por phishing.", "", "m",
                    cliente=lambda *a: r, terminos=("Evolve2Digital", "Claude"))
    assert c.hashtags[:4] == ["#claude", "#binance", "#phishing", "#cripto"]
    assert "#evolve2digital" not in c.hashtags


def test_esquema_pide_palabras_clave_de_sobra_para_completar_hashtags():
    # Con vídeos cortos el modelo repite o propone genéricos; las palabras clave
    # son el repuesto.
    assert cap.ESQUEMA["properties"]["palabras_clave"]["minItems"] == cap.NUM_HASHTAGS + 1
