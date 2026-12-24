from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from videopipeline.edicion.componer import FFMPEG, sonido, unir


def _sonda(ruta: Path, flujo: str, campos: str) -> str:
    return subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", flujo, "-show_entries",
         f"stream={campos}", "-of", "csv=p=0", str(ruta)],
        capture_output=True, text=True, check=True).stdout.strip()


def _wav(destino: Path, dur: float = 4) -> Path:
    subprocess.run(
        [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i",
         f"sine=frequency=220:duration={dur}", "-ar", "48000", str(destino)],
        check=True)
    return destino


@pytest.mark.parametrize("musica", [False, True])
def test_loudness_final(tmp_path, musica):
    # Un tono fijo: la voz de `say` cambia en cada Mac y, en 4 s, mueve la medida casi 2 LUFS.
    sal = sonido(_wav(tmp_path / "voz.wav", 12), tmp_path / "a.m4a", [_wav(tmp_path / "x.wav", 1)],
                 _wav(tmp_path / "m.wav", 12) if musica else None, -14.0)
    err = subprocess.run(
        [FFMPEG, "-nostats", "-i", str(sal), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True, check=True).stderr
    lufs = float(re.findall(r"I:\s+(-?\d+\.\d+) LUFS", err)[-1])
    assert -15.5 < lufs < -13.5
    assert abs(float(_sonda(sal, "a:0", "duration")) - 12) < 0.1


def test_efectos_pasados_del_final_no_alargan(video_vertical, tmp_path):
    sal = sonido(video_vertical, tmp_path / "a.m4a", [_wav(tmp_path / "x.wav", 9)])
    assert abs(float(_sonda(sal, "a:0", "duration")) - 4) < 0.1


def test_fuente_sin_audio_error_claro(video_sin_audio, tmp_path):
    with pytest.raises(ValueError, match="audio"):
        sonido(video_sin_audio, tmp_path / "a.m4a", [])


def test_unir_pone_el_sonido_al_video(video_vertical, tmp_path):
    sal = unir(video_vertical, sonido(video_vertical, tmp_path / "a.m4a", []), tmp_path / "s.mp4")
    assert _sonda(sal, "a:0", "codec_name") == "aac" and _sonda(sal, "v:0", "codec_name") == "h264"
