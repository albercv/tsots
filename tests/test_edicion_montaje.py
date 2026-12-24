"""El compositor: subtítulos que se apartan, transiciones y vídeo final."""
import numpy as np
import pytest

from videopipeline.edicion import estilos, montaje
from videopipeline.edicion.lienzo import H, W

ASS = ("[Events]\n"
       "Dialogue: 0,0:00:01.00,0:00:03.00,A,,0,0,0,,hola, mundo\n"
       "Dialogue: 0,0:00:05.00,0:00:06.00,A,,0,0,0,,adiós\n")


def test_los_subtitulos_se_apartan_solo_en_el_hueco():
    d = [l for l in montaje.quitar_dialogos(ASS, [(1.5, 2.0), (4.9, 7.0)]).splitlines() if l.startswith("Dialogue")]
    assert d == ["Dialogue: 0,0:00:01.00,0:00:01.50,A,,0,0,0,,hola, mundo",
                 "Dialogue: 0,0:00:02.00,0:00:03.00,A,,0,0,0,,hola, mundo"]
    assert montaje.quitar_dialogos(ASS, []) == ASS


@pytest.mark.parametrize("tipo", sorted({t for i in estilos.IDS for t in estilos.cargar(i).transiciones}))
def test_transiciones(tipo):
    img = np.random.default_rng(0).integers(0, 255, (H, W, 3), np.uint8)
    for d in (-montaje.ANTES / 2, 0.0, montaje.DESPUES / 2):
        sal = montaje._transicion(img.copy(), tipo, d)
        assert sal.shape == img.shape and sal.dtype == np.uint8 and not np.array_equal(sal, img), d
