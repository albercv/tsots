from tests.falsos_pipeline import banner_sintetico
from videopipeline.config import PipelineConfig
from videopipeline.edicion.zonas import calcular

FUENTE = (1920, 1080)


def _cfg(**kw):
    kw = {"diseno": "karaoke_verde", **kw}
    return PipelineConfig(video="x.mp4", posicion_subs=75, tamano_subs=150,
                          subtitulos=True, **kw)


def test_difuminado():
    z = calcular(_cfg(), "difuminado", FUENTE, True)
    assert z["contenido"] == [0, 656, 1080, 608]
    assert z["subtitulos"] == [1269, 1440]


def test_cara():
    z = calcular(_cfg(), "cara", FUENTE, True)
    assert z["contenido"][1] == 555 and z["contenido"][3] == 810


def test_central():
    z = calcular(_cfg(), "central", FUENTE, True)
    assert z["contenido"] == [0, 0, 1080, 1920]


def test_titulo_al_23_por_ciento():
    assert calcular(_cfg(), "difuminado", FUENTE, True)["titulo"]["y"][0] == 442


def test_sin_titulo():
    assert calcular(_cfg(), "difuminado", FUENTE, False)["titulo"] is None


def test_sin_subtitulos():
    z = calcular(PipelineConfig(video="x.mp4"), "difuminado", FUENTE, True)
    assert z["subtitulos"] is None and z["graficos_hasta"] == 656


def test_graficos_por_encima():
    assert calcular(_cfg(), "difuminado", FUENTE, True)["graficos_hasta"] == 656
    z = calcular(_cfg(), "central", FUENTE, True)
    assert z["graficos_hasta"] == z["subtitulos"][0] - 201


def test_frases_parten_en_dos_lineas():
    dos = calcular(_cfg(diseno="caja"), "difuminado", FUENTE, True)  # fuente 129 px
    assert dos["subtitulos"] == [1175, 1440]  # 0.85 + 1.2 líneas de fuente (1 línea: 1330)


def test_banner_frena_los_graficos(tmp_path):
    banner = banner_sintetico(tmp_path)
    sin_subs = PipelineConfig(video="x.mp4", posicion_subs=60)
    assert calcular(sin_subs, "cara", FUENTE, True)["banner"] is None
    assert calcular(sin_subs, "cara", FUENTE, True, banner=banner)["banner"] == [1192, 1283]
    bajo = PipelineConfig(video="x.mp4", posicion_subs=50)  # banner en y 1000
    assert calcular(bajo, "central", FUENTE, True)["graficos_hasta"] == 1152
    assert calcular(bajo, "central", FUENTE, True, banner=banner)["graficos_hasta"] == 1000
