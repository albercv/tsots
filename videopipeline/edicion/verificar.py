"""Hojas de contactos para que Claude revise el montaje.

`python -m videopipeline.edicion.verificar <trabajo>` monta solo los fotogramas de la hoja a
partir del plan validado: enseña el resultado en segundos, antes de renderizar el vídeo.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
from PIL import Image, ImageDraw

from videopipeline.edicion import montaje, renderizar
from videopipeline.edicion.lienzo import fuente

ANCHO, ALTO, COLUMNAS, FILAS = 300, 533, 6, 3
CADA = 3.0  # s sin fotograma como mucho
MAX_HOJAS = 4


def _tiempos(m: dict, dur: float) -> list[tuple[float, str]]:
    """(segundo, qué se ve): cada pieza ya dibujada, cada transición y, en los huecos, el plano."""
    ts = [(0.5, "inicio")]
    for p in m["piezas"]:
        ts.append((p["t"] + min(0.72 * p["dur"], p["dur"] - 0.3), p["clase"]))
        if p["clase"] == "lista":  # cada punto recién entrado
            ts += [(x + 0.6, "lista") for x, *_ in p["params"]["puntos"][:-1] if x >= p["t"]]
    ts += [(t - 0.07, tipo) for t, tipo in m["transiciones"]]
    ts.sort()
    for (a, _), (b, _) in zip(list(ts), [*ts[1:], (dur, "")]):
        n = int((b - a) // CADA)
        ts += [(a + (b - a) * k / (n + 1), "") for k in range(1, n + 1)]
    return sorted((min(max(t, 0.0), dur - 0.1), que) for t, que in ts)


def _modo(m: dict, t: float) -> str:
    return next((p["modo"] for p in m["planos"] if t < p["t1"]), "")


def hojas(trabajo: Path) -> list[Path]:
    trabajo = Path(trabajo).resolve()
    renderizar.resolver(trabajo)
    m = json.loads((trabajo / "montaje.json").read_text("utf-8"))
    dur = m["planos"][-1]["t1"]
    ts = _tiempos(m, dur)
    maximo = COLUMNAS * FILAS * MAX_HOJAS
    if len(ts) > maximo:  # un vídeo largo: primero sobran los fotogramas de relleno
        con = [x for x in ts if x[1]]
        sin = [x for x in ts if not x[1]][:max(0, maximo - len(con))]
        ts = sorted((con + sin)[:maximo])
    tmp = Path(tempfile.mkdtemp(dir=trabajo))
    try:
        imgs = montaje.imagenes(trabajo, [t for t, _ in ts], tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for vieja in trabajo.glob("verificacion-*.jpg"):
        vieja.unlink()
    rutas, por_hoja = [], COLUMNAS * FILAS
    for h in range(0, len(ts), por_hoja):
        grupo = list(zip(ts, imgs))[h:h + por_hoja]
        filas = -(-len(grupo) // COLUMNAS)
        lienzo = Image.new("RGB", (ANCHO * COLUMNAS, (ALTO + 26) * filas), (30, 30, 30))
        dib = ImageDraw.Draw(lienzo)
        for i, ((t, que), img) in enumerate(grupo):
            mini = cv2.cvtColor(cv2.resize(img, (ANCHO - 4, ALTO), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
            x, y = (i % COLUMNAS) * ANCHO, (i // COLUMNAS) * (ALTO + 26)
            dib.text((x + 4, y + 4), f"{t:.1f} s · {que or 'plano ' + _modo(m, t)}", fill=(255, 220, 0),
                     font=fuente("Inter-Black.ttf", 16))
            lienzo.paste(Image.fromarray(mini), (x, y + 26))
        rutas.append(trabajo / f"verificacion-{len(rutas) + 1}.jpg")
        lienzo.save(rutas[-1], quality=88)
    return rutas


def main(args: list[str]) -> int:
    try:
        print("\n".join(str(r) for r in hojas(Path(args[0]))))
        return 0
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo crear la hoja de verificación: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
