import pytest

from videopipeline.edicion.estilos import IDS, cargar


def test_cargar_los_tres_estilos():
    for i in IDS:
        assert cargar(i).id == i


def test_estilo_inexistente():
    with pytest.raises(ValueError):
        cargar("neon")


def test_divertido_permite_emojis_y_formal_no():
    assert "emoji" in cargar("divertido").tipos
    assert "emoji" not in cargar("formal").tipos
    assert "golpe" not in cargar("academico").tipos


def test_densidades_de_la_tabla():
    assert cargar("divertido").densidad_max == 0.4
    assert cargar("formal").densidad_max == pytest.approx(1 / 6)
    assert cargar("academico").densidad_max == 0.2


def test_academico_musica_suave():
    e = cargar("academico")
    assert (e.musica["db"], e.musica["progresion"]) == (-24, "tranquila")


def test_los_sobrios_van_mas_despacio():
    assert [i for i in IDS if cargar(i).sobrio] == ["formal", "academico"]
    assert cargar("divertido").ritmo[1] < cargar("formal").ritmo[1] < cargar("academico").ritmo[1]


def test_todos_admiten_los_recursos_que_explican():
    for i in IDS:
        assert {"titulo", "frase", "etiqueta", "contador", "dato", "comparar", "zoom", "senalar", "lupa", "broll",
                "icono"} <= set(cargar(i).tipos)
