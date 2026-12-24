import json
import subprocess

import pytest

from videopipeline.config import PipelineConfig
from videopipeline.edicion import broll, estilos, fuente, pantalla, personas, rastreo, verificar
from videopipeline.edicion import renderizar as rmod
from videopipeline.edicion.componer import FFMPEG
from videopipeline.edicion.plan import DURACION, DURACION_FINAL, Momento, Plan
from videopipeline.edicion.renderizar import derivar, renderizar, resolver
from videopipeline.subtitles import Palabra

ZONAS = {"contenido": [0, 656, 1080, 608], "subtitulos": [1269, 1440], "titulo": None,
         "graficos_hasta": 656}
D = estilos.cargar("divertido")
DET = pantalla.Deteccion("Factura", (100, 700, 300, 60), 0.9)
LECTURA = [pantalla.Muestra(t, (DET,)) for t in (1.0, 5.0)]


def M(tipo, t=0.0, **kw):
    return Momento(tipo, t, **kw)


def der(momentos, final=None, estilo=D, dur=20.0, **kw):
    return derivar(Plan(momentos, final), ZONAS, estilo, dur, **{"cta": False, **kw})


def sfx(s, tipo):
    return [e for e in s.sfx if e.tipo == tipo]


def clases(s):
    return [p.clase for p in s.piezas]


# ---- derivar ----
def test_cada_momento_su_pieza_su_sonido_y_su_plano():
    s = der([M("etiqueta", 1, texto=["A"]), M("titulo", 4, texto=["T"]), M("golpe", 8), M("error", 9.5),
             M("dato", 11, valor=40, texto="DE LOS CASOS", unidad="%"),
             M("comparar", 15, izquierda="A", derecha="B", gana="derecha")])
    assert clases(s) == ["etiqueta", "cartel", "golpe", "error", "dato", "comparar"]
    assert s.piezas[4].params == {"valor": 40, "texto": "DE LOS CASOS", "unidad": "%"}
    assert sfx(s, "boom")[0].t == 0.05 and sfx(s, "impact")[0].t == 4 and sfx(s, "golpe") and sfx(s, "error")
    assert sfx(s, "riser")[0].t == pytest.approx(2.93)
    assert s.golpes == [8, pytest.approx(9.62)]
    assert [(p.t0, p.modo) for p in s.planos] == [(1, "medio"), (4, "normal"), (11, "panel"), (15, "panel")]
    assert all(e.db == D.sfx[e.tipo] for e in s.sfx)


def test_frase_suena_en_cada_palabra():
    s = der([M("frase", 2, texto="nadie lee nada", tiempos=[2.0, 2.4, 3.1], t1=4.0)])
    assert s.piezas[0].params["tiempos"] == [2.0, 2.4, 3.1] and s.piezas[0].dur == 2.0
    assert [e.t for e in s.sfx if e.tipo.startswith("tick")] == [2.0, 2.4, 3.1]


def test_transiciones_rotan_y_empiezan_segun_la_semilla():
    ms = [M("transicion", 2 * i + 1) for i in range(5)]
    tipos = [t for _, t in der(ms).transiciones]
    assert len(tipos) == 5 and all(a != b for a, b in zip(tipos, tipos[1:])) and set(tipos) == set(D.transiciones)
    assert {der(ms, semilla=k).transiciones[0][1] for k in range(4)} == set(D.transiciones)
    assert len([e for e in der(ms).sfx if e.tipo.startswith("whoosh")]) == 5


def test_los_puntos_de_una_lista_comparten_panel():
    s = der([M("contador", 2, lista=1, num=1, texto="A"), M("contador", 4, lista=1, num=2, texto="B"),
             M("contador", 12, lista=1, num=3, texto="C")])
    juntos, tarde = [p for p in s.piezas if p.clase == "lista"]
    assert (juntos.t, juntos.t + juntos.dur) == (2, 4 + DURACION["contador"])
    assert [x[1:] for x in juntos.params["puntos"]] == [(1, "A"), (2, "B")]
    assert tarde.t == 12 and [x[2] for x in tarde.params["puntos"]] == ["A", "B", "C"]  # vuelve con los dichos
    assert [e.num for e in sfx(s, "pop")] == [1, 2, 3]


def test_senalar_y_lupa_llevan_la_caja_leida():
    s = der([M("senalar", 1.0, pantalla="Factura", forma="flecha"), M("lupa", 5.0, pantalla="Factura")], pantalla=LECTURA)
    a, b = s.piezas
    assert (a.params["forma"], a.params["caja"], b.params["forma"]) == ("flecha", DET, "subrayado")
    assert [(p.modo, p.caja) for p in s.planos if p.t0 == 5.0] == [("foco", DET.caja)]
    for lectura in (None, []):
        assert der([M("senalar", 1.0, pantalla="Factura")], pantalla=lectura).piezas == []


def test_broll_a_medias_mueve_la_camara():
    s = der([M("broll", 2, buscar="a b", mitad=True), M("broll", 9, buscar="c d", mitad=False)])
    assert [(p.t0, p.modo) for p in s.planos] == [(2, "panel")]


def test_un_plano_pedido_quita_los_que_solo_convenian():
    s = der([M("zoom", t0=1.0, t1=4.0), M("etiqueta", 2, texto=["A"])])
    assert [(p.t0, p.modo) for p in s.planos] == [(1.0, "cerca")]


def test_con_el_titulo_puesto_la_camara_no_se_acerca():
    zonas = {**ZONAS, "titulo": {"y": [442, 695], "hasta": 5.0}}
    planos = lambda ms: [(p.t0, p.t1, p.modo) for p in derivar(Plan(ms), zonas, D, 20.0, cta=False).planos]
    assert planos([]) == [(0, 2.5, "normal"), (2.5, 5.0, "normal")]
    assert planos([M("zoom", t0=2.0, t1=4.0)]) == [(2.0, 4.0, "cerca")]  # salvo que se pida


def test_final_ocupa_hasta_el_fin():
    p = der([], final={"texto": ["FIN"], "check": True}).piezas[-1]
    assert p.clase == "cartel" and p.params["check"]
    assert p.t == pytest.approx(20 - DURACION_FINAL) and p.t + p.dur == pytest.approx(20)


def test_recorte_y_descarte():
    s = der([M("etiqueta", 19.0, texto=["A"]), M("etiqueta", 19.9, texto=["B"])])
    assert len(s.piezas) == 1 and s.piezas[0].t + s.piezas[0].dur == pytest.approx(20)
    assert len(sfx(s, "tick")) + len(sfx(s, "tick2")) == 1


def test_estilo_sin_un_sonido_usa_otro_o_ninguno():
    F = estilos.cargar("formal")
    ms = [M("etiqueta", 1, texto=["A"]), M("golpe", 5)]
    assert [e.tipo for e in der(ms, estilo=F).sfx] == ["tick2"]  # formal no tiene boom ni golpe


def test_plan_vacio_y_sin_musica_por_defecto():
    s = der([])
    assert s.piezas == [] and [e.tipo for e in s.sfx] == ["boom"] and s.musica is None
    assert der([], musica=True).musica == D.musica


def test_derivar_tres_cta():
    s = der([M("comenta", 9.0, pregunta="¿Sí o no?")], dur=30.0, cta=True)
    c = {p.params["tipo"]: p for p in s.piezas if p.clase == "cta"}
    assert set(c) == {"megusta", "comenta", "sigue"}
    assert c["sigue"].t == pytest.approx(26.7) and c["comenta"].params["texto"] == "¿Sí o no?"
    assert c["megusta"].params["texto"] == "¡Gracias!" and len(c["sigue"].sfx) == 4
    assert all(any(e is x for x in s.sfx) for p in c.values() for e in p.sfx)


def test_sin_comenta_y_final_adelantado_con_cta():
    s = der([], final={"texto": ["FIN"], "check": False}, dur=30.0, cta=True)
    assert {p.params["tipo"] for p in s.piezas if p.clase == "cta"} == {"megusta", "sigue"}
    fin = next(p for p in s.piezas if p.clase == "cartel")
    assert fin.t + fin.dur == pytest.approx(26.7)


# ---- resolver y renderizar ----
@pytest.fixture(autouse=True)
def sin_vision(monkeypatch):
    """Los vídeos de prueba no tienen personas; Vision real se prueba aparte."""
    monkeypatch.setattr(personas, "disponible", lambda: False)


def _trabajo(tmp_path, video, momentos, final=None, **datos):
    t = tmp_path / "t"
    t.mkdir()
    (t / "video.mp4").symlink_to(video)
    (t / "palabras.json").write_text(json.dumps([{"texto": "hola.", "inicio": 0.2, "fin": 0.5},
                                                 {"texto": "mundo", "inicio": 2.4, "fin": 2.8}]))
    (t / "trabajo.json").write_text(json.dumps({"estilo": "divertido", "zonas": ZONAS, **datos}))
    (t / "plan.validado.json").write_text(json.dumps({"momentos": momentos, **({"final": final} if final else {})}))
    return t


def _sonda(ruta, extra):
    return subprocess.run(["ffprobe", "-v", "error", *extra, "-of", "csv=p=0", str(ruta)],
                          capture_output=True, text=True, check=True).stdout.split()


@pytest.fixture
def clip_mp4(tmp_path):
    ruta = tmp_path / "clip.mp4"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(ruta)], check=True)
    return ruta


def test_renderizar_sobre_el_short_ya_cortado(tmp_path, video_vertical):
    t = _trabajo(tmp_path, video_vertical, [{"tipo": "etiqueta", "t": 0.5, "texto": ["HOLA"]}])
    salida = renderizar(t, borrador=True)
    assert salida == t / "salida.mp4"
    assert _sonda(salida, ["-select_streams", "v:0", "-count_packets", "-show_entries",
                           "stream=width,height,nb_read_packets"]) == ["720,1280,120"]
    assert abs(float(_sonda(salida, ["-show_entries", "format=duration"])[0]) - 4) <= 0.1
    assert _sonda(salida, ["-select_streams", "a:0", "-show_entries", "stream=codec_type"]) == ["audio"]


def test_renderizar_desde_la_base_en_varios_tramos(tmp_path, video_vertical, clip_mp4, monkeypatch):
    """Base apaisada de 12 s, short de 9 s: se reencuadra, se corta en dos procesos y no pierde fotogramas."""
    base, corte = tmp_path / "base.mp4", tmp_path / "corte.mp4"
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=12:r=25", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=12", "-pix_fmt", "yuv420p", str(base)], check=True)
    subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", "2", "-i", str(base), "-t", "9", "-vf", "scale=1080:1920,setsar=1",
                    str(corte)], check=True)
    monkeypatch.setattr(broll, "obtener", lambda buscar, usados, carpeta, clave=None, **k: broll.Clip(clip_mp4, "Ana", "https://p/1", 1))
    t = _trabajo(tmp_path, corte, [{"tipo": "broll", "t": 1.0, "buscar": "person typing", "mitad": True},
                                   {"tipo": "transicion", "t": 4.6}])
    m = fuente.guardar(fuente.Montaje(base, 2.0, "difuminado", PipelineConfig(video=base),
                                      [Palabra("hola", 0.2, 0.5)], "", [], None), t)
    datos = json.loads((t / "trabajo.json").read_text())
    (t / "trabajo.json").write_text(json.dumps({**datos, "montaje": m}))
    monkeypatch.setattr(rmod.montaje, "PROCESOS", 2)
    salida = renderizar(t, borrador=True)
    assert _sonda(salida, ["-select_streams", "v:0", "-count_packets", "-show_entries",
                           "stream=color_space,color_transfer,nb_read_packets"]) == ["bt709,bt709,225"]
    assert json.loads((t / "broll.json").read_text("utf-8")) == [
        {"autor": "Ana", "url": "https://p/1", "buscar": "person typing", "t": 1.0}]
    planos = json.loads((t / "montaje.json").read_text())["planos"]
    assert planos[0]["t0"] == 0 and planos[-1]["t1"] == pytest.approx(9, abs=0.1) and "panel" in {p["modo"] for p in planos}


def test_lo_que_no_se_puede_resolver_se_omite_con_su_sonido(tmp_path, video_vertical, monkeypatch):
    def rota(*a, **k):
        raise RuntimeError("vision")
    monkeypatch.setattr(rastreo, "seguir", rota)
    monkeypatch.setattr(broll, "obtener", lambda *a, **k: None)
    t = _trabajo(tmp_path, video_vertical, [{"tipo": "senalar", "t": 1.0, "pantalla": "Factura", "forma": "circulo"},
                                            {"tipo": "broll", "t": 0.5, "buscar": "person typing", "mitad": True}])
    (t / "pantalla.json").write_text(json.dumps({"version": 1, "muestras": [
        {"t": 1.0, "detecciones": [{"texto": "Factura", "caja": [100, 700, 300, 60], "confianza": 0.9}]}]}))
    (t / "broll.json").write_text("[]")  # resto de un render anterior
    s = resolver(t)
    assert clases(s) == ["cta"] and not any(p.modo == "panel" for p in s.planos)
    assert [e.tipo for e in s.sfx] == ["boom", *(e.tipo for e in rmod.eventos_cta("sigue", 0.7))]
    assert not (t / "broll.json").exists()


@pytest.mark.parametrize("visibles,sale", [(15, False), (21, True)])  # a 30 fps: 0,5 s se omite; 0,7 s, no
def test_un_texto_que_se_pierde_enseguida_no_se_senala(tmp_path, video_vertical, monkeypatch, visibles, sale):
    monkeypatch.setattr(rastreo, "seguir", lambda *a, **k: [DET.caja] * visibles + [None] * (60 - visibles))
    monkeypatch.setattr(pantalla, "cargar", lambda ruta: LECTURA)
    t = _trabajo(tmp_path, video_vertical, [{"tipo": "senalar", "t": 1.0, "pantalla": "Factura", "forma": "circulo"}])
    (t / "pantalla.json").write_text("{}")
    assert ("senalar" in clases(resolver(t))) is sale


def test_verificar_ensena_todo_sin_renderizar(tmp_path, video_vertical):
    t = _trabajo(tmp_path, video_vertical, [{"tipo": "etiqueta", "t": 0.5, "texto": ["HOLA"]}])
    (t / "verificacion-3.jpg").write_bytes(b"vieja")
    rutas = verificar.hojas(t)
    assert [r.name for r in rutas] == ["verificacion-1.jpg"] == [r.name for r in t.glob("verificacion-*.jpg")]
    assert not (t / "salida.mp4").exists()


def test_verificar_mira_cada_pieza_y_no_deja_huecos():
    m = {"piezas": [{"t": 9.0, "dur": 3.3, "clase": "cta"},
                    {"t": 20.0, "dur": 6.0, "clase": "lista", "params": {"puntos": [[20.0, 1, "a"], [23.0, 2, "b"]]}}],
         "transiciones": [[15.0, "zoom"]], "planos": []}
    ts = verificar._tiempos(m, 30.0)
    assert {q for _, q in ts} == {"inicio", "cta", "lista", "zoom", ""}
    assert any(9.0 < t < 12.3 and q == "cta" for t, q in ts) and sum(q == "lista" for _, q in ts) == 2
    assert all(b - a <= verificar.CADA + 0.01 for (a, _), (b, _) in zip(ts, ts[1:]))
