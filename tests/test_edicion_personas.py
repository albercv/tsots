"""Quién sale: franjas negras, ventanas de una videollamada, pistas y quién habla."""
import numpy as np
import pytest

from videopipeline.edicion import fuente, pantalla, personas
from videopipeline.edicion.personas import Analisis, Cara, Elenco

IZQ, DER = Cara(0.25, 0.5, 0.15, 0.4), Cara(0.75, 0.5, 0.15, 0.4)
TODO = (0.0, 0.0, 1.0, 1.0)


def analisis(por_t, dur=10.0, cortes=(), bordes=None):
    ts = [k / 8 for k in range(int(dur * 8))]
    return Analisis(tuple(cortes), tuple((t, tuple(por_t(t))) for t in ts), tuple((bordes or (lambda t: TODO))(t) for t in ts))


def ruido(h, w):
    return np.random.default_rng(1).integers(80, 255, (h, w), np.uint8)


def test_borde_quita_las_franjas_negras():
    luz = np.full((360, 640), 6, np.uint8)
    luz[:, 80:560] = ruido(360, 480)
    x0, y0, x1, y1 = personas._borde(luz)
    assert 80 / 640 <= x0 <= 84 / 640 and 556 / 640 <= x1 <= 560 / 640 and (y0, y1) == (0, 1)
    assert personas._borde(np.zeros((36, 64), np.uint8)) == TODO  # fundido a negro: no son franjas


def test_ventana_de_una_videollamada():
    luz = np.full((360, 640), 20, np.uint8)
    luz[60:300, 10:310], luz[60:300, 330:630] = ruido(240, 300), ruido(240, 300)
    luz[330:350, 140:200] = 200  # los botones de la llamada
    x0, y0, x1, y1 = personas._ventana(luz, Cara(0.25, 0.5, 0.12, 0.3))
    assert x0 == 0 and x1 == pytest.approx(310 / 640, abs=0.01) and y1 == pytest.approx(300 / 360, abs=0.01)


def test_una_pista_por_persona_y_las_pequenas_no_cuentan():
    e = Elenco(analisis(lambda t: [IZQ, DER, Cara(0.5, 0.1, 0.05, 0.1)]), 10.0)
    assert len(e.pistas) == 2 and [e.cara(i, 5.0).x for i in e.presentes(1, 9)] == [0.25, 0.75]


def test_habla_quien_mueve_la_boca():
    def caras(t):
        abre = 0.1 * (round(t * 8) % 2)
        return [Cara(0.25, 0.5, 0.15, 0.4, abre if t < 5 else 0.0), Cara(0.75, 0.5, 0.15, 0.4, abre if t >= 5 else 0.0)]
    e = Elenco(analisis(caras), 10.0)
    assert e.cara(e.quien(1, 3), 2).x == 0.25 and e.cara(e.quien(7, 9), 8).x == 0.75


def test_nadie_en_pantalla():
    e = Elenco(analisis(lambda t: [IZQ] if t < 5 else [], cortes=(5.0,)), 10.0)
    assert e.quien(6, 9) is None and e.quien(4, 6) is None and e.quien(1, 4) == 0
    assert [(a, b, n) for a, b, n in e.tramos()] == [(0.0, 5.0, 1), (5.0, 10.0, 0)]


def test_lo_util_va_por_plano_y_una_imagen_oscura_no_son_franjas():
    franjas, oscura = (0.125, 0.0, 0.875, 1.0), (0.4, 0.4, 0.6, 0.6)
    e = Elenco(analisis(lambda t: [], cortes=(5.0,), bordes=lambda t: franjas if t < 5 else oscura), 10.0)
    assert e.util(1.0) == franjas and e.util(6.0) == TODO


def test_guardar_y_cargar(tmp_path, video_vertical):
    f = fuente.Fuente(video_vertical, 0.0, 1.0, 1080, 1920, "30/1", True)
    an = personas.analizar(f, tmp_path / "p.json", lambda img: [IZQ])
    assert personas.cargar(tmp_path / "p.json") == an and len(an.muestras) == 8
    assert all(len(cs) == 1 for _, cs in an.muestras)


def test_vision_colgado_no_para_el_montaje(tmp_path, monkeypatch, video_vertical):
    import threading

    from videopipeline.edicion import renderizar
    suelta = threading.Event()
    monkeypatch.setattr(pantalla, "ESPERA_VISION", 0.2)
    monkeypatch.setattr(personas, "disponible", lambda: True)
    monkeypatch.setattr(personas, "_leer_caras", lambda img: suelta.wait(10) and [])
    an = renderizar.analizar_personas(tmp_path, fuente.Fuente(video_vertical, 0.0, 1.0, 1080, 1920, "30/1", True))
    suelta.set()
    assert len(an.muestras) == 8 and not any(cs for _, cs in an.muestras)
