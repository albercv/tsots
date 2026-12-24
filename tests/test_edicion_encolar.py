import json

from videopipeline.edicion import encolar
from videopipeline.subtitles import Palabra


def _llamar(carpeta, dir_edicion, stems=("s",)):
    return encolar(carpeta, "ep", list(stems), {"s": [Palabra("hola", 0.0, 0.5)]},
                   "formal", {"s": {"x": 1}}, "es", "cara", dir_edicion=dir_edicion)


def test_encolar_nombre_ocupado(tmp_path):
    carpeta = tmp_path / "c"
    carpeta.mkdir()
    (carpeta / "s.mp4").write_bytes(b"V")
    (carpeta / "s.srt").write_text("1")
    d = tmp_path / "ed"
    a, b = _llamar(carpeta, d)[0], _llamar(carpeta, d)[0]
    assert a.name == "ep - s" and b.name == "ep - s-2"
    assert (a / "subs.srt").is_file() and not (a / "caption.md").exists()
    assert not [p for p in (d / "pendientes").iterdir() if p.name.startswith(".")]


def test_encolar_salta_lo_que_no_existe(tmp_path):
    assert _llamar(tmp_path, tmp_path / "ed", ("falta",)) == []


def test_encolar_guarda_el_grupo(tmp_path):
    carpeta = tmp_path / "c"
    carpeta.mkdir()
    (carpeta / "s.mp4").write_bytes(b"V")
    d = tmp_path / "ed"
    con = encolar(carpeta, "ep", ["s"], {}, "formal", {}, "es", "cara",
                  dir_edicion=d, grupo="/x/v.mp4")[0]
    sin = _llamar(carpeta, d)[0]
    assert json.loads((con / "trabajo.json").read_text())["grupo"] == "/x/v.mp4"
    assert json.loads((sin / "trabajo.json").read_text())["grupo"] == str(carpeta)


def test_encolar_guarda_la_marca(tmp_path):
    carpeta = tmp_path / "c"
    carpeta.mkdir()
    (carpeta / "s.mp4").write_bytes(b"V")
    d = tmp_path / "ed"
    con = encolar(carpeta, "ep", ["s"], {}, "formal", {}, "es", "cara",
                  dir_edicion=d, marca="Hablo a pymes")[0]
    sin = _llamar(carpeta, d)[0]
    assert json.loads((con / "trabajo.json").read_text())["marca"] == "Hablo a pymes"
    assert json.loads((sin / "trabajo.json").read_text())["marca"] == ""


def test_encolar_sin_musica_salvo_que_se_pida(tmp_path):
    carpeta = tmp_path / "c"
    carpeta.mkdir()
    (carpeta / "s.mp4").write_bytes(b"V")
    d = tmp_path / "ed"
    con = encolar(carpeta, "ep", ["s"], {}, "formal", {}, "es", "cara",
                  dir_edicion=d, musica=True)[0]
    sin = _llamar(carpeta, d)[0]
    assert json.loads((con / "trabajo.json").read_text())["musica"] is True
    assert json.loads((sin / "trabajo.json").read_text())["musica"] is False


def test_encolar_guarda_de_que_base_sale(tmp_path):
    from videopipeline.config import PipelineConfig
    from videopipeline.edicion.fuente import Montaje
    base = tmp_path / "base.mp4"
    base.write_bytes(b"B")
    (tmp_path / "s.mp4").write_bytes(b"V")
    m = Montaje(base, 12.5, "cara", PipelineConfig(video=base), [Palabra("hola", 0.0, 0.5)], "", [(0.0, 40)], None)
    d = tmp_path / "ed"
    con = encolar(tmp_path, "ep", ["s"], {}, "formal", {}, "es", "cara", dir_edicion=d, montajes={"s": m})[0]
    sin = _llamar(tmp_path, d)[0]
    guardado = json.loads((con / "trabajo.json").read_text())["montaje"]
    assert (guardado["base"], guardado["inicio"], guardado["cara"]) == (str(base), 12.5, [[0.0, 40]])
    assert (con / "subs.ass").is_file()
    assert json.loads((sin / "trabajo.json").read_text())["montaje"] is None
