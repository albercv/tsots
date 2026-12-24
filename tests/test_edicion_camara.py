"""La cámara: encuadres que no enseñan fuera de la imagen y planos que cubren todo el vídeo."""
from pathlib import Path

import pytest

from videopipeline.edicion import camara as cam
from videopipeline.edicion.camara import Camara, Plano, dirigir, encuadre
from videopipeline.edicion.fuente import Fuente
from videopipeline.edicion.lienzo import W
from videopipeline.edicion.personas import Analisis, Cara, Elenco

RITMO = (2.0, 4.0)


def fuente(ancho=1920, alto=1080, dur=30.0, encuadre="difuminado", limpia=True, cara=()):
    return Fuente(Path("x.mp4"), 0.0, dur, ancho, alto, "30/1", limpia, encuadre, cara)


def elenco(*caras, dur=30.0, cortes=(), hasta=None):
    """Un vídeo con esas caras quietas (hasta `hasta` s)."""
    ts = [k / 8 for k in range(int(dur * 8))]
    return Elenco(Analisis(tuple(cortes), tuple((t, caras if t < (hasta or dur) else ()) for t in ts),
                           ((0.0, 0.0, 1.0, 1.0),) * len(ts)), dur)


CENTRO = Cara(0.5, 0.45, 0.2, 0.4)


@pytest.mark.parametrize("f", [fuente(), fuente(encuadre="central"), fuente(encuadre="cara", cara=((0.0, 700),)),
                               fuente(1080, 1920), fuente(720, 1280), fuente(1080, 1440)], ids=str)
@pytest.mark.parametrize("modo", cam.MODOS)
@pytest.mark.parametrize("x", [0.1, 0.5, 0.95])
def test_ningun_encuadre_ensena_fuera_de_la_imagen(f, modo, x):
    e = elenco(Cara(x, 0.4, 0.2, 0.35))
    for t in (0.0, 2.0, 5.0):
        q = encuadre(Plano(0, 5, modo, 1.14, 0, (f.ancho * x, 100, 200, 40)), f, e, t)
        x0, y0 = cam.fuente_de(q, q.x, q.y)
        x1, y1 = cam.fuente_de(q, q.x + q.w, q.y + q.h)
        assert x0 >= -1 and y0 >= -1 and x1 <= f.ancho + 1 and y1 <= f.alto + 1


def test_sin_mover_es_el_encuadre_del_corte():
    e = cam.base(fuente(encuadre="cara", cara=((0.0, 100), (10.0, 400))), 5.0)
    assert e.w == W and cam.fuente_de(e, 0, e.y)[0] == pytest.approx(100, abs=1)
    e = cam.base(fuente(encuadre="cara", cara=((0.0, 100), (10.0, 400))), 11.0)
    assert cam.fuente_de(e, 0, e.y)[0] == pytest.approx(400, abs=1)


@pytest.mark.parametrize("f", [fuente(), fuente(1080, 1920)], ids=["apaisado", "vertical"])
@pytest.mark.parametrize("modo", ["cerca", "panel"])
def test_los_subtitulos_no_tapan_la_boca(f, modo):
    c = Camara(f, elenco(CENTRO), [Plano(0, 30, modo, 1.0, 0)])
    _, y, alto = c.cara_lienzo(3.0)
    assert y + 0.45 * alto < 1400
    if modo == "panel":  # la cabeza asoma, pero la cara queda bajo el panel
        assert y - 0.45 * alto > cam.JUNTA - cam.CABEZA_FUERA


def test_no_se_acerca_de_mas():
    _, _, alto = Camara(fuente(), elenco(Cara(0.5, 0.5, 0.2, 0.35)), [Plano(0, 30, "cerca", 1.14, 0)]).cara_lienzo(29.0)
    assert alto == pytest.approx(cam.CARA_MAX)


def test_dirigir_cubre_todo_sin_huecos_y_respeta_lo_pedido():
    pedidos = [Plano(5, 7, "cerca", 1.12), Plano(12, 15, "panel", desliza=True)]
    planos = dirigir(pedidos, fuente(), elenco(CENTRO), [2.5, 8.1, 9.9, 17.0, 20.0], RITMO, False)
    assert planos[0].t0 == 0 and planos[-1].t1 == 30
    assert all(a.t1 == b.t0 for a, b in zip(planos, planos[1:]))
    assert max(p.t1 - p.t0 for p in planos) <= RITMO[1] + RITMO[0]
    assert (5, 7, "cerca") in [(p.t0, p.t1, p.modo) for p in planos]
    assert (12, 15, "panel") in [(p.t0, p.t1, p.modo) for p in planos]
    assert {"medio", "cerca"} <= {p.modo for p in planos if p.t0 >= 15}  # alterna abierto y cerrado


def test_cambia_de_plano_en_las_transiciones():
    planos = dirigir([], fuente(), elenco(CENTRO), [], RITMO, False, forzados=(10.7,))
    assert 10.7 in [p.t0 for p in planos]


def test_sin_cara_no_hay_primer_plano():
    planos = dirigir([Plano(5, 7, "cerca", 1.12)], fuente(), elenco(), [], RITMO, False)
    assert {p.modo for p in planos} == {"normal"}


def test_corta_cuando_la_persona_deja_paso_a_la_pantalla():
    planos = dirigir([], fuente(), elenco(CENTRO, cortes=(10.0,), hasta=10.0), [], RITMO, False)
    assert any(p.t0 == 10.0 and p.persona is None for p in planos)
    assert all(p.persona is None for p in planos if p.t0 >= 10.0)


def test_medio_solo_si_no_corta_nada():
    pide = [Plano(5, 7, "medio")]
    en5 = lambda **kw: next(p.modo for p in dirigir(pide, fuente(), kw.pop("e", elenco(CENTRO)), [], RITMO, False, **kw) if p.t0 == 5)
    assert en5() == "medio"
    assert en5(entero=lambda a, b: True) == "normal"
    assert en5(e=elenco(Cara(0.25, 0.5, 0.2, 0.4), Cara(0.75, 0.5, 0.2, 0.4))) == "normal"


def test_sin_base_limpia_la_imagen_no_se_mueve():
    assert dirigir([Plano(5, 7, "cerca")], fuente(1080, 1920, limpia=False), None, [], RITMO, False) == [Plano(0, 30.0)]


def test_llega_deslizandose():
    c = Camara(fuente(), elenco(CENTRO), [Plano(0, 5, "normal", 1.0, 0), Plano(5, 10, "panel", 1.0, 0, desliza=True)])
    a, medio, b = c.en(4.999), c.en(5 + cam.DESLIZA / 3), c.en(5 + cam.DESLIZA)
    assert min(a.y, b.y) < medio.y < max(a.y, b.y)
    assert c.en(5.0).y == pytest.approx(a.y, abs=2)


def test_foco_agranda_el_texto_sin_cortarlo():
    f = fuente(1080, 1920)
    for ancho in (120, 400, 900):
        e = encuadre(Plano(0, 3, "foco", caja=(100, 700, ancho, 50)), f, None, 1.5)
        izq, der = e.a_lienzo(100, 0)[0], e.a_lienzo(100 + ancho, 0)[0]
        assert der - izq > ancho and izq >= 0 and der <= W, ancho
