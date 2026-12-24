"""La base sin subtítulos: se guarda al encolar, se comprueba al montar y se lee en su sitio."""
import json
import os
import subprocess

import numpy as np
import pytest

from videopipeline.config import PipelineConfig
from videopipeline.edicion import fuente
from videopipeline.edicion.componer import FFMPEG
from videopipeline.subtitles import Palabra

PALS = [Palabra("hola", 0.2, 0.5), Palabra("mundo", 0.6, 1.0)]


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """8 s a 24 fps, 640×360: cada fotograma es de un gris distinto (su número, módulo 100, más 60)."""
    ruta = tmp_path_factory.mktemp("base") / "base.mp4"
    grises = b"".join(np.full((360, 640, 3), 60 + n % 100, np.uint8).tobytes() for n in range(192))
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", "24",
                    "-i", "-", "-f", "lavfi", "-i", "anoisesrc=d=8:c=pink:seed=1:r=48000", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-qp", "0",
                    "-pix_fmt", "yuv420p", str(ruta)], input=grises, check=True)
    return ruta


def corte(base, carpeta, inicio=2.0, dur=4.0):
    subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", str(inicio), "-i", str(base), "-t", str(dur), "-vf",
                    "scale=1080:1920,setsar=1", "-c:v", "libx264", str(carpeta / "video.mp4")], check=True)


def montaje(base, **kw):
    return fuente.Montaje(**{"base": base, "inicio": 2.0, "encuadre": "difuminado", "config": PipelineConfig(video=base),
                             "palabras": PALS, "titulo": "", "cara": [], "banner": None, **kw})


def test_guardar_y_abrir(tmp_path, base):
    corte(base, tmp_path)
    m = fuente.guardar(montaje(base, titulo="Un título"), tmp_path)
    assert json.loads(json.dumps(m)) and "Dialogue:" in (tmp_path / "subs.ass").read_text("utf-8")
    f = fuente.abrir(tmp_path, {"montaje": json.loads(json.dumps(m))})
    assert f.limpia and (f.ruta, f.inicio, f.ancho, f.alto) == (base, 2.0, 640, 360)
    assert f.subs == tmp_path / "subs.ass" and f.dur == pytest.approx(4.0, abs=0.1)


def test_guardar_sin_subtitulos_ni_base(tmp_path, base):
    assert fuente.guardar(montaje(base, palabras=[]), tmp_path)["subs"] is None
    assert not (tmp_path / "subs.ass").exists()
    assert fuente.guardar(None, tmp_path) is None
    assert fuente.guardar(montaje(tmp_path / "no.mp4"), tmp_path) is None


def test_banner_a_su_altura(tmp_path, base):
    from PIL import Image
    Image.new("RGB", (400, 40), (255, 0, 0)).save(tmp_path / "b.png")
    m = fuente.guardar(montaje(base, banner=tmp_path / "b.png"), tmp_path)
    corte(base, tmp_path)
    ruta, y = fuente.abrir(tmp_path, {"montaje": m}).banner
    assert ruta.exists() and 0 < y < 1920


@pytest.mark.parametrize("caso", ["sin", "cambiada", "borrada", "corta", "de otro tramo"])
def test_sin_base_fiable_se_usa_el_short(tmp_path, base, caso):
    corte(base, tmp_path)
    copia = tmp_path / "copia.mp4"
    copia.write_bytes(base.read_bytes())
    m = fuente.guardar(montaje(copia, inicio={"corta": 6.0, "de otro tramo": 2.4}.get(caso, 2.0)), tmp_path)
    if caso == "cambiada":
        os.utime(copia, (1, 1))
    elif caso == "borrada":
        copia.unlink()
    f = fuente.abrir(tmp_path, {} if caso == "sin" else {"montaje": m})
    assert not f.limpia and f.ruta == tmp_path / "video.mp4" and (f.ancho, f.alto) == (1080, 1920)


@pytest.mark.parametrize("t0", [0.0, 1.0, 2.5])
def test_cada_fotograma_es_el_suyo_y_con_su_color(tmp_path, base, t0):
    corte(base, tmp_path)
    f = fuente.abrir(tmp_path, {"montaje": fuente.guardar(montaje(base), tmp_path)})
    vistos = [round(float(img.mean())) for img in fuente.fotogramas(f, t0, t0 + 0.5)]
    primero = round((2.0 + t0) * 24)
    assert len(vistos) >= 12
    assert all(abs(v - (60 + (primero + i) % 100)) <= 1 for i, v in enumerate(vistos[:12]))


def test_fotogramas_reducidos(tmp_path, base):
    corte(base, tmp_path)
    f = fuente.abrir(tmp_path, {"montaje": fuente.guardar(montaje(base), tmp_path)})
    assert next(fuente.fotogramas(f, ancho=320)).shape == (180, 320, 3)
