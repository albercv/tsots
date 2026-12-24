"""Revisión de textos redactados por el modelo: tics de IA, anclaje y reintento."""
from __future__ import annotations

import json

import pytest

from videopipeline import huella
from videopipeline.huella import Campo

# Habla de verdad: frases de largo muy distinto, sin ninguna muletilla de IA.
VIDEO = (
    "Anthropic ha limitado Opus. Lo noté el martes, cuando una tarea que antes "
    "tardaba diez minutos se fue a la hora y media. No es solo mi caso. Hay "
    "gente en Reddit con la misma queja. Yo lo dejé correr un día más, a ver si "
    "era cosa de la red. Nada. Así que probé con otro modelo y fue como cambiar "
    "de coche. Moraleja: mide antes de fiarte."
)


def test_limpiar_quita_rayas_y_emojis_y_deja_el_resto():
    assert huella.limpiar("Opus — el modelo 🚀 cambió.  Ya  no\u00a0va.") == \
        "Opus, el modelo cambió. Ya no va."


def test_limpiar_no_toca_los_saltos_de_parrafo():
    assert huella.limpiar("Uno.\n\nDos.") == "Uno.\n\nDos."


def test_texto_con_las_palabras_del_video_no_da_problemas():
    texto = ("Anthropic ha limitado Opus. Lo noté el martes, cuando una tarea "
             "que antes tardaba diez minutos se fue a la hora y media. Nada. "
             "Así que probé con otro modelo y fue como cambiar de coche.")
    assert huella.problemas(texto, VIDEO) == []


@pytest.mark.parametrize("frase", [
    "Es importante destacar que Opus ha cambiado.",
    "En el mundo actual, los modelos cambian rápido.",
    "Sin lugar a dudas, Opus ha cambiado.",
    "Opus no solo es más lento, sino que también es peor.",
    "No se trata de Opus, se trata de confiar.",
    "Una solución integral y potente para tus tareas.",
    "Opus ha cambiado, permitiendo menos trabajo.",
    "En definitiva, el futuro es prometedor.",
])
def test_detecta_tics_de_ia_en_espanol(frase):
    texto = f"Anthropic ha limitado Opus. {frase} Nada. Probé otro modelo."
    assert huella.problemas(texto, VIDEO), frase


@pytest.mark.parametrize("frase", [
    "It's important to note that Opus changed.",
    "In today's world, models change fast.",
    "Opus is not just slower, but also worse.",
    "Let's dive into what changed.",
    "A seamless, powerful solution.",
])
def test_detecta_tics_de_ia_en_ingles(frase):
    video = "Opus changed on Tuesday. A task took ten minutes. Now it takes an hour."
    texto = f"Opus changed on Tuesday. {frase} A task took ten minutes."
    assert huella.problemas(texto, video, "en"), frase


def test_ingles_no_confunde_con_espanol():
    # «no solo… sino» es de español; en inglés no es un tic.
    assert huella.problemas("Opus changed on Tuesday. A task took ten minutes.",
                            "Opus changed on Tuesday. A task took ten minutes.",
                            "en") == []


def test_detecta_hashtags_dentro_del_texto():
    assert huella.problemas("Anthropic ha limitado Opus. #ia", VIDEO)


def test_detecta_exclamaciones_de_relleno():
    texto = "¡Anthropic ha limitado Opus! ¡Increíble! ¡No te lo pierdas! Nada."
    assert huella.problemas(texto, VIDEO)


def test_detecta_texto_que_no_sale_del_video():
    texto = ("Los modelos de lenguaje evolucionan constantemente. Las empresas "
             "ajustan sus servicios según la demanda. Los usuarios perciben "
             "cambios graduales en la calidad. Conviene medir los resultados.")
    assert any("vídeo" in p for p in huella.problemas(texto, VIDEO))


def test_detecta_ritmo_uniforme():
    texto = ("Anthropic limitó Opus este martes. La tarea tardó una hora "
             "entera. Probé con otro modelo después. El resultado fue "
             "mucho mejor ahora. Mido todo antes de fiarme.")
    assert any("ritmo" in p for p in huella.problemas(texto, VIDEO))


def test_texto_corto_no_se_juzga_por_ritmo_ni_anclaje():
    assert huella.problemas("Hola a todos.", VIDEO) == []


def test_detecta_un_muro_de_texto_sin_parrafos():
    muro = " ".join(["Anthropic ha limitado Opus. Lo noté el martes, cuando una "
                     "tarea que antes tardaba diez minutos se fue a la hora y media."] * 6)
    assert any("párrafos" in p for p in huella.problemas(muro, VIDEO))
    assert not any("párrafos" in p for p in huella.problemas(
        muro.replace(". Anthropic", ".\n\nAnthropic"), VIDEO))


def test_revisar_agrupa_los_problemas_por_campo():
    campos = (Campo("caption", 100), Campo("post_x", 20), Campo("ok", 100))
    datos = {"caption": "", "post_x": "Anthropic ha limitado Opus este martes.",
             "ok": "Anthropic ha limitado Opus."}
    malos = huella.revisar(datos, campos, VIDEO)
    assert set(malos) == {"caption", "post_x"}
    assert "20" in malos["post_x"][0]
    assert set(huella.revisar({"caption": 3}, campos, VIDEO)) == {"caption", "post_x", "ok"}


# --- redactar: reintenta con las pistas --------------------------------------

BUENO = {"caption": "Anthropic ha limitado Opus. Lo noté el martes, cuando una "
                    "tarea que antes tardaba diez minutos se fue a la hora y "
                    "media. Nada."}
MALO = {"caption": "Es importante destacar que Anthropic ha limitado Opus. "
                   "Lo noté el martes, cuando una tarea que antes tardaba diez "
                   "minutos se fue a la hora y media. Nada."}
CAMPOS = (Campo("caption", 600),)


class Cliente:
    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.llamadas: list[list[dict]] = []

    def __call__(self, modelo, mensajes, esquema):
        self.llamadas.append(mensajes)
        return self.respuestas.pop(0)


def _redactar(cliente, **kw):
    return huella.redactar(cliente, "m", [{"role": "system", "content": "s"}],
                           {}, CAMPOS, VIDEO, **kw)


def test_redactar_devuelve_a_la_primera_si_no_hay_problemas():
    cliente = Cliente(BUENO)
    datos, problemas = _redactar(cliente)
    assert datos == BUENO and problemas == {} and len(cliente.llamadas) == 1


def test_redactar_reintenta_diciendo_que_fallo_y_devuelve_el_bueno():
    cliente = Cliente(MALO, BUENO)
    datos, problemas = _redactar(cliente)
    assert datos == BUENO and problemas == {}
    pistas = cliente.llamadas[1]
    assert pistas[-2] == {"role": "assistant",
                          "content": json.dumps(MALO, ensure_ascii=False)}
    assert pistas[-1]["role"] == "user" and "importante destacar" in pistas[-1]["content"]


def test_redactar_limpia_rayas_y_emojis_sin_gastar_un_reintento():
    cliente = Cliente({"caption": BUENO["caption"].replace("Nada.", "Nada 🚀 — fin.")})
    datos, problemas = _redactar(cliente)
    assert datos["caption"].endswith("Nada, fin.") and problemas == {}
    assert len(cliente.llamadas) == 1


def test_redactar_se_rinde_tras_los_reintentos_y_devuelve_los_problemas():
    cliente = Cliente(MALO, MALO, MALO)
    datos, problemas = _redactar(cliente)
    assert set(problemas) == {"caption"} and len(cliente.llamadas) == huella.REINTENTOS + 1
    assert datos["caption"].startswith("Es importante destacar")


def test_redactar_se_queda_con_el_intento_que_menos_falla():
    peor = {"caption": "Es importante destacar que, sin lugar a dudas, Opus cambió."}
    cliente = Cliente(peor, MALO, peor)
    datos, _ = _redactar(cliente)
    assert datos == MALO


def test_redactar_en_ingles_pide_la_correccion_en_ingles():
    cliente = Cliente({"caption": "It's important to note that Opus changed."}, BUENO)
    huella.redactar(cliente, "m", [], {}, CAMPOS, VIDEO, idioma="en")
    assert "Rewrite" in cliente.llamadas[1][-1]["content"]


def test_una_muletilla_que_dice_quien_habla_no_cuenta_como_tic_de_ia():
    video = ("Hoy en día casi nadie lee las condiciones. Yo tampoco, y me pasó "
             "factura el martes. Nada más que añadir.")
    assert huella.problemas("Hoy en día casi nadie lee las condiciones. Yo tampoco, "
                            "y me pasó factura el martes.", video) == []
    assert huella.problemas("Hoy en día casi nadie lee las condiciones. Yo tampoco, "
                            "y me pasó factura el martes.", "Otro vídeo distinto.")
