"""CLI: python -m videopipeline.edicion.validar_plan <trabajo>

Imprime OK (más sugerencias no bloqueantes) y escribe plan.validado.json, o un error por línea (exit 1).
"""
import json
import subprocess
import sys
from pathlib import Path

from videopipeline.edicion import broll, estilos, fuente, pantalla, plan as P
from videopipeline.subtitles import Palabra


def main(argv: list[str]) -> int:
    d = Path(argv[0])
    salida = d / "plan.validado.json"
    salida.unlink(missing_ok=True)
    try:
        plan = P.leer(d / "plan.json")
        palabras = [Palabra(**p) for p in json.loads((d / "palabras.json").read_text("utf-8"))]
        tj = json.loads((d / "trabajo.json").read_text("utf-8"))
        leida = pantalla.cargar(d / "pantalla.json") if (d / "pantalla.json").exists() else None
        estilo, f = estilos.cargar(tj["estilo"]), fuente.abrir(d, tj)
        nuevo, errs = P.validar(plan, palabras, tj["zonas"], estilo, f.dur, leida, broll.hay_clave(), camara=f.limpia)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as e:
        print(f"Error: {e}")
        return 1
    if errs:
        print("\n".join(errs))
        return 1
    P.guardar(nuevo, salida)
    print("\n".join(["OK", *P.sugerencias(nuevo, leida, tj["zonas"], estilo, f.dur)]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
