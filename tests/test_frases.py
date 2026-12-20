import pytest

from videopipeline.frases import MAX_FRASE, componer, numerar, partir

F = ["Uno.", "¿Dos?", "¡Tres!", "Cuatro."]


def _todo(texto):
    return True


def test_parte_por_puntuacion_y_no_por_los_decimales():
    assert partir("Desde Fable 5.2 cambia. ¿Y tú? Sí", 100) == ["Desde Fable 5.2 cambia.", "¿Y tú?", "Sí"]


def test_el_recorte_no_deja_media_frase():
    assert partir("Uno dos. Tres cuatro cinco. Seis.", 4) == ["Uno dos."]


def test_sin_puntuacion_se_trocea_por_debajo_del_maximo():
    texto = " ".join(["palabra"] * 300)
    trozos = partir(texto, 1000)
    assert len(trozos) > 1 and all(len(t) <= MAX_FRASE and t in texto for t in trozos)


def test_sin_puntuacion_y_recortado_no_se_queda_vacio():
    assert partir("uno dos tres cuatro cinco", 3) == ["uno dos tres"]


def test_numerar():
    assert numerar(["a.", "b."]) == "0. a.\n1. b."


def test_cada_bloque_es_un_parrafo_en_el_orden_original():
    bloques = [{"desde": 2, "hasta": 3}, {"desde": 0, "hasta": 0}]
    assert componer(F, bloques, _todo) == "Uno.\n\n¡Tres! Cuatro."


def test_los_solapes_no_repiten_y_hasta_se_recorta():
    bloques = [{"desde": 0, "hasta": 1}, {"desde": 1, "hasta": 99}]
    assert componer(F, bloques, _todo) == "Uno. ¿Dos?\n\n¡Tres! Cuatro."


def test_el_primer_bloque_que_no_cabe_se_corta_sin_dejar_huecos():
    assert componer(["Corta.", "Muy muy larga.", "Fin."], [{"desde": 0, "hasta": 2}],
                    lambda t: len(t) <= 12) == "Corta."


@pytest.mark.parametrize("bloque", [{"desde": 1, "hasta": 2}, {"desde": 1, "hasta": 1}])
def test_eleccion_valida_que_no_cabe_no_deja_trozo_ni_saludo(bloque):
    frases = ["Hola.", "Una frase muy muy larga.", "¿Por qué?"]
    assert componer(frases, [bloque], lambda t: len(t) <= 12) == ""


def test_un_bloque_posterior_entra_entero_o_no_entra():
    frases = ["Uno.", "¿Cómo?", "Una respuesta muy larga.", "Fin."]
    bloques = [{"desde": 0, "hasta": 0}, {"desde": 1, "hasta": 2}, {"desde": 3, "hasta": 3}]
    assert componer(frases, bloques, lambda t: len(t) <= 20) == "Uno.\n\nFin."


@pytest.mark.parametrize("bloques", [
    None, "x", [], [1], [{"desde": "0", "hasta": 1}], [{"desde": True, "hasta": 1}],
    [{"desde": 3, "hasta": 1}], [{"desde": 9, "hasta": 12}], [{"desde": -2, "hasta": 0}]])
def test_seleccion_invalida_usa_las_primeras_frases(bloques):
    assert componer(F, bloques, lambda t: len(t) <= 10) == "Uno. ¿Dos?"


def test_si_no_cabe_ninguna_sale_vacio():
    assert componer(["Demasiado larga."], [], lambda t: False) == ""
