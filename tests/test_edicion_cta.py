from videopipeline.edicion import cta, estilos
D, F = estilos.cargar("divertido").paleta, estilos.cargar("formal").paleta

def en(ts, tipo="megusta", burbuja="¡Gracias!", paleta=D):
    return cta.Dibujo(tipo, burbuja, cta.DURACION_CTA, paleta).en(ts)

def test_aparece_y_se_va():
    opaco = lambda ts: en(ts).getchannel("A").getextrema()[1]
    assert en(1.4).size[0] == 1080 and opaco(0.0) == 0 and opaco(1.4) == 255 and opaco(3.29) < 40

def test_boton_pulsado_cambia_de_color():
    antes, despues = en(0.5), en(1.4)
    # fondo del botón sin glifos: justo dentro de su borde derecho, a media altura
    x = max(x for x in range(1080) if antes.getpixel((x, 450))[3] == 255) - 15
    assert antes.getpixel((x, 450))[:3] != despues.getpixel((x, 450))[:3]

def test_burbuja_solo_tras_pulsar():
    assert en(0.5).crop((0, 230, 1080, 360)).getchannel("A").getbbox() is None
    assert en(1.4).crop((0, 230, 1080, 360)).getchannel("A").getbbox() is not None

def test_pregunta_larga_sin_espacios_no_se_sale():
    f = en(2.0, "comenta", "¿" + "A" * 43 + "?")
    bb = f.crop((0, 0, 1080, 420)).getchannel("A").getbbox()
    assert bb[0] >= 60 and bb[2] <= 1020

def test_burbuja_formal_usa_la_paleta():
    f = en(2.0, "sigue", cta.BURBUJA["sigue"], F)
    assert F.fondo[:3] in {f.getpixel((x, 310))[:3] for x in range(300, 780, 4)}

def test_hueco_megusta_primer_hueco_libre():
    assert cta.hueco_megusta([], 60.0, 5.0) == 15.0
    assert cta.hueco_megusta([(14.0, 18.0)], 60.0, 5.0) == 18.0

def test_hueco_megusta_sin_hueco_o_corto():
    assert cta.hueco_megusta([(10.0, 40.0)], 60.0, 5.0) is None
    assert cta.hueco_megusta([], 19.9, 0.0) is None

def test_hueco_respeta_desde():
    assert cta.hueco_megusta([], 40.0, 12.0) == 12.0

def test_eventos():
    assert [e.tipo for e in cta.eventos("megusta", 10.0)] == ["whoosh_b", "pop", "tap", "pop"]
    sig = cta.eventos("sigue", 10.0)
    assert sig[-1].tipo == "ding" and abs(sig[-1].t - 10.95) < 1e-9 and sig[2].freq == 850
