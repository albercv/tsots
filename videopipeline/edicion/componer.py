"""Sonido del short editado (voz, efectos y música con ducking, a −14 LUFS) y sondas de ffprobe."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

FFMPEG = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"


def _ejecutar(cmd: list[str]) -> str:
    """Ejecuta ffmpeg; si falla, el error lleva su stderr. Devuelve el stderr."""
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True).stderr
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg falló al componer: {e.stderr}") from e


def _duracion(fuente: Path) -> str:
    return subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(fuente)],
        capture_output=True, text=True, check=True).stdout.strip()


def _tiene_audio(fuente: Path) -> bool:
    return bool(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=index", "-of", "csv=p=0", str(fuente)],
        capture_output=True, text=True, check=True).stdout.strip())


def sonido(fuente: Path, destino: Path, sfx: list[Path], musica: Path | None = None,
           musica_db: float = 0.0, borrador: bool = False) -> Path:
    """La voz de `fuente` con los efectos y, si hay, la música que baja al hablar."""
    if not _tiene_audio(fuente):
        raise ValueError(f"La fuente no tiene pista de audio: {fuente}")
    entradas = ["-i", str(fuente)]
    for wav in [*sfx, *([musica] if musica else [])]:
        entradas += ["-i", str(wav)]
    pistas = [f"[{n}:a]" for n in range(1, len(sfx) + 1)]
    if musica is not None:
        fa = ["[0:a]loudnorm=I=-16:TP=-1.5,asplit=2[voz][sc]",
              f"[{len(sfx) + 1}:a]volume={musica_db}dB[mus]",
              "[mus][sc]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=400[duck]"]
        pistas.append("[duck]")
    else:
        fa = ["[0:a]loudnorm=I=-16:TP=-1.5[voz]"]
    fa.append(f"[voz]{''.join(pistas)}amix=inputs={len(pistas) + 1}:duration=first:normalize=0[mix]")
    # loudnorm de una pasada se pasa de largo en clips cortos: dos pasadas
    ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    medida = _ejecutar([FFMPEG, "-y", "-v", "info", *entradas, "-filter_complex",
                        ";".join(fa) + f";[mix]{ln}:print_format=json[x]",
                        "-map", "[x]", "-f", "null", "-"])
    m = json.loads(re.findall(r"\{[^{}]*\}", medida)[-1])
    ln += (f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
           f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
           f":offset={m['target_offset']}:linear=true")
    fa.append(f"[mix]{ln},aresample=48000[aout]")
    _ejecutar([FFMPEG, "-y", "-v", "error", *entradas, "-filter_complex", ";".join(fa), "-map", "[aout]",
               "-t", _duracion(fuente), "-c:a", "aac", "-b:a", "160k" if borrador else "256k", "-ar", "48000",
               str(destino)])
    return destino


def unir(video: Path, audio: Path, destino: Path) -> Path:
    _ejecutar([FFMPEG, "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
               "-c", "copy", "-movflags", "+faststart", str(destino)])
    return destino
