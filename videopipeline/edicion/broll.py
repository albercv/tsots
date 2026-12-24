"""B-roll gratuito de Pixabay: clave en el Llavero, búsqueda con caché y lectura.

La clave nunca se escribe en caché ni en logs.
"""
from __future__ import annotations

import io
import json
import logging
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import httpx
from PIL import Image, ImageStat

from videopipeline.edicion.componer import FFMPEG

log = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx registra la URL completa, que lleva la clave: no subir su nivel

SERVICIO = "tsots-pixabay"
CUENTA = "api-key"
DURACION = 3.2  # s mínimos de un clip útil
LUZ_MIN = 45  # luminosidad media: por debajo, en un móvil no se ve nada
INTENTOS = 12  # miniaturas que se miran buscando un clip con luz
SECURITY = "/usr/bin/security"
URL_BUSQUEDA = "https://pixabay.com/api/videos/"


@dataclass(frozen=True)
class Clip:
    archivo: Path
    autor: str
    url: str
    id: int


def _security(*extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([SECURITY, "find-generic-password", "-s", SERVICIO, "-a", CUENTA, *extra],
                          capture_output=True, text=True, timeout=30)


def leer_clave() -> str | None:
    try:
        r = _security("-w")
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("Llavero no disponible (%s)", type(e).__name__)
        return None
    return (r.stdout.strip() or None) if r.returncode == 0 else None  # 44 = no existe


def hay_clave() -> bool:
    try:
        return _security().returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def probar_clave(clave: str, cliente: httpx.Client | None = None) -> bool:
    try:
        c = cliente or httpx.Client()
        r = c.get(URL_BUSQUEDA, params={"key": clave, "q": "nature", "per_page": 3}, timeout=10)
        return r.status_code == 200
    except Exception:
        return False


def _slug(buscar: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", buscar.lower()).strip("-")[:60] or "q"


def _version(v: dict) -> dict | None:
    """La versión más grande con ambos lados ≤ 1920 (si ninguna, la más pequeña)."""
    vs = [x for x in (v.get("videos") or {}).values() if x.get("url") and (x.get("width") or 0) > 0
          and (x.get("height") or 0) > 0]
    ok = [x for x in vs if x["width"] <= 1920 and x["height"] <= 1920]
    if ok:
        return max(ok, key=lambda x: x["width"] * x["height"])
    return min(vs, key=lambda x: x["width"] * x["height"]) if vs else None


def _candidatos(hits: list, buscar: str) -> list[dict]:
    """Vídeos de ≥ DURACION s con su versión elegida: primero los que más palabras de `buscar`
    llevan en sus etiquetas, luego los verticales y luego el orden de la API."""
    pide = set(buscar.lower().split())
    sal = []
    for v in hits:
        ver = _version(v)
        if v.get("duration", 0) >= DURACION and ver:
            sal.append({"id": v["id"], "autor": v.get("user", ""), "url": v.get("pageURL", ""),
                        "link": ver["url"], "mini": ver.get("thumbnail"),
                        "aciertos": len(pide & set(re.findall(r"\w+", v.get("tags", "").lower()))), "vertical": ver["height"] > ver["width"]})
    return sorted(sal, key=lambda x: (-x["aciertos"], not x["vertical"]))  # sort estable


def _con_luz(cands: list[dict], cliente: httpx.Client) -> dict | None:
    """El primer candidato cuya miniatura no sea casi negra o, si todas lo son, el más claro."""
    mejor, luz_mejor = None, -1.0
    for x in cands:
        try:
            r = cliente.get(x["mini"], timeout=10, follow_redirects=True)
            luz = ImageStat.Stat(Image.open(io.BytesIO(r.content)).convert("L")).mean[0]
        except Exception:  # noqa: BLE001 — sin miniatura legible se da por bueno
            luz = 255.0
        if luz > luz_mejor:
            mejor, luz_mejor = x, luz
        if luz >= LUZ_MIN:
            break
    return mejor


def obtener(buscar: str, usados: set[int], carpeta: Path, clave: str | None = None,
            cliente: httpx.Client | None = None) -> Clip | None:
    """Primer clip largo no usado para `buscar` (verticales antes); `None` ante cualquier fallo.

    La clave va en la URL de la petición: no se registran URLs ni mensajes de httpx."""
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        indice = carpeta / f"{_slug(buscar)}.json"
        c = cliente or httpx.Client()
        if indice.exists():
            cands = json.loads(indice.read_text())
        else:
            clave = clave or leer_clave()
            if not clave:
                log.warning("B-roll: sin clave de Pixabay")
                return None
            r = c.get(URL_BUSQUEDA, timeout=10,
                      params={"key": clave, "q": buscar, "per_page": 20, "safesearch": "true",
                              "video_type": "film"})
            if r.status_code != 200:
                log.warning("B-roll: Pixabay respondió %s", r.status_code)
                return None
            cands = _candidatos(r.json().get("hits", []), buscar)
            if cands:
                indice.write_text(json.dumps(cands))
        cand = _con_luz([x for x in cands if x["id"] not in usados][:INTENTOS], c)
        if cand is None:
            log.warning("B-roll: sin clips válidos para %r", buscar)
            return None
        archivo = carpeta / f"{cand['id']}.mp4"
        if not archivo.exists():
            d = c.get(cand["link"], timeout=30, follow_redirects=True)
            d.raise_for_status()
            tmp = archivo.with_suffix(".part")
            tmp.write_bytes(d.content)
            tmp.rename(archivo)
        return Clip(archivo, cand["autor"], cand["url"], cand["id"])
    except Exception as e:  # red, JSON, disco: el B-roll es opcional
        log.warning("B-roll: fallo %s", type(e).__name__)
        return None


def decodificar(clip: Path, ancho: int, alto: int, dur: float, fps: int, inicio: float = 0.0):
    """Frames RGB del clip (desde `inicio` s) llenando `ancho`×`alto`; en bucle si es más corto que `dur`."""
    cmd = [FFMPEG, "-v", "error", "-stream_loop", "-1", "-ss", f"{inicio:.3f}", "-i", str(clip), "-t", f"{dur:.3f}",
           "-r", str(fps), "-vf",
           f"scale={ancho}:{alto}:force_original_aspect_ratio=increase,crop={ancho}:{alto}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = ancho * alto * 3
    try:
        while len(buf := p.stdout.read(n)) == n:
            yield Image.frombytes("RGB", (ancho, alto), buf)
    finally:
        p.kill()
        p.wait()
