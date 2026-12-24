"""Cada gráfico se pinta donde debe: ni sobre los subtítulos ni sobre la cara."""
import subprocess

import numpy as np
import pytest

from videopipeline.edicion import estilos, piezas
from videopipeline.edicion.camara import JUNTA
from videopipeline.edicion.componer import FFMPEG
from videopipeline.edicion.iconos import ICONOS
from videopipeline.edicion.lienzo import H, W, icono

P = estilos.cargar("divertido").paleta
TECHO = 1400  # donde empiezan los subtítulos
CARA = (540.0, 900.0, 420.0)  # x, y, alto


def pinta(pieza, ts, cabeza=None, fondo=90):
    """Filas y columnas del lienzo que cambia la pieza: (y0, y1, x0, x1), o None."""
    lienzo = np.full((H, W, 3), fondo, np.uint8)
    pieza.pintar(lienzo, ts, cabeza)
    ys, xs = np.nonzero(np.abs(lienzo.astype(int) - fondo).max(axis=2) > 40)
    return (ys.min(), ys.max(), xs.min(), xs.max()) if len(ys) else None


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    ruta = tmp_path_factory.mktemp("clip") / "clip.mp4"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(ruta)], check=True)
    return ruta


def test_etiqueta_entre_la_cabeza_y_los_subtitulos():
    baja = pinta(piezas.Etiqueta(0, 2, P, ["hola", "mundo"], TECHO), 1.0, (540.0, 1000.0, 400.0))
    assert baja[0] >= piezas.ARRIBA and baja[1] < 1000 - 400 * 0.6  # sobre la frente
    alta = pinta(piezas.Etiqueta(0, 2, P, ["hola"], TECHO), 1.0, (540.0, 500.0, 400.0))
    assert 500 + 200 < alta[0] and alta[1] <= TECHO  # sin sitio arriba: bajo la barbilla


def test_etiqueta_larga_cabe_a_lo_ancho():
    _, _, x0, x1 = pinta(piezas.Etiqueta(0, 2, P, ["W" * 26], TECHO, sobrio=True), 1.0)
    assert x0 > 0 and x1 < W - 1


def test_cartel_detras_de_la_cabeza_solo_si_se_lee():
    libre = piezas.Cartel(0, 2.8, P, ["the silence", "of the shorts"], TECHO)
    pinta(libre, 1.0, (540.0, 1100.0, 400.0))
    assert libre.detras
    tapado = piezas.Cartel(0, 2.8, P, ["the silence", "of the shorts"], TECHO)
    pinta(tapado, 1.0, (540.0, 700.0, 600.0))
    assert not tapado.detras and tapado.y + 250 <= TECHO


def test_frase_entra_palabra_a_palabra():
    f = piezas.Frase(5, 3, P, ["nadie", "lee", "nada"], [5.0, 6.0, 7.0], "nada", H)
    claros = lambda ts: (lambda l: (f.pintar(l, ts, None), int((l.min(axis=2) > 230).sum()))[1])(np.zeros((H, W, 3), np.uint8))
    assert f.oculta_subs and 0 < claros(0.5) < claros(1.5)


@pytest.mark.parametrize("pieza", [
    piezas.Lista(0, 6, P, [(0, 1, "uno"), (2, 2, "dos")]), piezas.Dato(0, 3, P, 80, "de los casos", "%"),
    piezas.Comparar(0, 3.6, P, "A mano", "Con IA", "derecha")], ids=lambda p: type(p).__name__)
def test_los_paneles_se_quedan_arriba(pieza):
    y0, y1, x0, x1 = pinta(pieza, 2.0, CARA, fondo=255)
    assert pieza.panel and (y0, x0, x1) == (0, 0, W - 1) and y1 <= JUNTA


def test_la_lista_suma_puntos():
    lista = piezas.Lista(0, 6, P, [(0, 1, "uno"), (2, 2, "dos")])
    naranja = lambda ts: (lambda l: (lista.pintar(l, ts, None), int((np.abs(l.astype(int) - P.acento[::-1]).max(axis=2) < 25).sum()))[1])(np.zeros((H, W, 3), np.uint8))
    assert pinta(lista, 1.5) and naranja(1.5) > 1000 and naranja(3.0) > 1000


def test_dato_con_decimales_a_la_espanola():
    assert (piezas._formato(10), piezas._formato(3.5)) == ("10", "3,5")


def test_broll_llena_la_pantalla_o_la_mitad(clip):
    y0, y1, _, _ = pinta(piezas.Broll(0, 3.2, P, clip, "TU OFICINA", 30), 1.0)
    assert y0 < 40 and y1 > H - 40
    mitad = pinta(piezas.BrollMitad(0, 3.2, P, clip, None, 30), 1.0)
    assert mitad[1] <= JUNTA


def test_clip_vacio_da_un_error_claro(tmp_path):
    malo = tmp_path / "malo.mp4"
    malo.write_bytes(b"x")
    with pytest.raises(Exception):
        pinta(piezas.Broll(0, 3.2, P, malo, None, 30), 1.0)


def test_adornos_junto_a_la_cabeza_sin_tapar_la_cara():
    for pieza in (piezas.emoji(0, 1.6, P, "🍉", True), piezas.insignia(0, 1.8, P, "documento", True)):
        y0, y1, x0, x1 = pinta(pieza, 1.0, CARA)
        x, y, alto = CARA
        ojos = (x - 0.3 * alto, x + 0.3 * alto, y - 0.3 * alto, y + 0.4 * alto)
        assert x1 < ojos[0] or x0 > ojos[1] or y1 < ojos[2] or y0 > ojos[3]


def test_marca_rodea_la_caja_y_desaparece_con_ella():
    caja = lambda ts: (300, 400, 300, 80) if ts < 1.5 else None
    for forma in ("circulo", "flecha", "subrayado"):
        m = piezas.Marca(0, 2, P, forma, caja)
        y0, y1, x0, x1 = pinta(m, 1.0)
        assert y0 < 520 and y1 > 330 and x0 < 600 and x1 > 300, forma
        assert pinta(m, 1.99) is None, forma


def test_todo_desaparece_al_acabar(clip):
    for pieza in (piezas.Etiqueta(0, 2, P, ["hola"], TECHO), piezas.Cartel(0, 2, P, ["hola"], TECHO, check=True),
                  piezas.Dato(0, 2, P, 8, "x", None), piezas.Cruz(0, 2, P),
                  piezas.Cta(0, 3.3, P, "sigue", "Para más")):
        assert pinta(pieza, pieza.dur / 2), type(pieza).__name__
        assert pinta(pieza, pieza.dur - 0.001) is None, type(pieza).__name__


def test_la_vineta_da_el_golpe_y_se_apaga():
    v = piezas.Vineta(0, 0.9, P)
    assert pinta(v, 0.05, fondo=255) and pinta(v, 0.89, fondo=255) is None


def test_catalogo_de_iconos_se_dibuja():
    assert len(ICONOS) >= 40
    for nombre in ICONOS.values():
        assert icono(nombre, 100, (255, 255, 255)).getchannel("A").getextrema()[1] > 200, nombre
