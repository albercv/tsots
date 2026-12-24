from videopipeline.edicion import numeros
from videopipeline.subtitles import Palabra


def test_valor_de_formas():
    v = numeros.valor_de
    assert (v("10"), v("1.000"), v("3,5"), v("20%")) == (10, 1000, 3.5, 20)
    assert (v("diez"), v("cien"), v("mil"), v("veintiuno"), v("treinta"), v("Diez,")) == (10, 100, 1000, 21, 30, 10)
    assert v("hola") is None


def test_numeros_dichos_porcentaje():
    ps = [Palabra("veinte", 1.0, 1.3), Palabra("por", 1.3, 1.4), Palabra("ciento", 1.4, 1.8),
          Palabra("casas", 2.0, 2.3), Palabra("5%", 3.0, 3.2)]
    assert numeros.numeros_dichos(ps) == [(1.0, 20, "veinte", True), (3.0, 5, "5%", True)]


def _dichos(frase, t0=1.0):
    ps = [Palabra(w, t0 + i * 0.3, t0 + i * 0.3 + 0.2) for i, w in enumerate(frase.split())]
    return numeros.numeros_dichos(ps)


def test_numeros_dichos_articulos_y_compuestos():
    assert _dichos("una vez") == [] and _dichos("una empresa") == []
    assert _dichos("uno %") == [(1.0, 1, "uno", True)]
    for frase, v in [("treinta y cinco", 35), ("ciento veinte", 120), ("doscientos", 200), ("tres mil", 3000),
                     ("dos mil euros", 2000), ("mil doscientos", 1200), ("tres mil quinientos", 3500),
                     ("veintiún", 21), ("1.000", 1000)]:
        assert _dichos(frase) == [(1.0, v, frase.split()[0], False)], frase
    assert _dichos("veinte por ciento") == [(1.0, 20, "veinte", True)]
    assert _dichos("treinta y cinco por ciento") == [(1.0, 35, "treinta", True)]
