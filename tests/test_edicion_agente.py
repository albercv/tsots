"""Agente de edición (`lanzador/edicion/`): el script con un `claude` falso, nunca el real."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from videopipeline import edicion

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "lanzador" / "edicion" / "procesar_pendientes.sh"
NOMBRE = "short 1"


def _trabajo(tmp_path, video, nombre=NOMBRE):
    """Carpeta pendiente con video.mp4 y trabajo.json; el origen vive en tmp_path/orig."""
    orig = tmp_path / "orig"
    orig.mkdir(exist_ok=True)
    origen = orig / f"{nombre}.mp4"
    shutil.copy(video, origen)
    st = origen.stat()
    edi = tmp_path / "edicion"
    carpeta = edi / "pendientes" / nombre
    carpeta.mkdir(parents=True)
    shutil.copy(video, carpeta / "video.mp4")
    (carpeta / "trabajo.json").write_text(json.dumps({
        "origen": str(origen), "origen_tam": st.st_size, "origen_mtime": st.st_mtime,
        "destino": str(orig / f"{nombre}.editado.mp4"), "estilo": "divertido"}))
    return edi, origen


def _ejecutar(tmp_path, edi, claude=None, **extra):
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    if claude is not None:
        falso = bin_ / "claude"
        falso.write_text("#!/bin/bash\nprintf '%s\\0' \"$@\" > args.bin\n" + claude)
        falso.chmod(0o755)
    env = {"PATH": f"{bin_}:/usr/bin:/bin", "HOME": str(tmp_path / "home"),
           "TSOTS_EDICION_PYTHON": sys.executable, **extra}
    return subprocess.run(["/bin/bash", str(SCRIPT), str(edi)], env=env,
                          capture_output=True, text=True, timeout=60)


def test_exito(tmp_path, video_vertical):
    edi, origen = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi, "mkdir tmp; echo x > tmp/slot_00.mov\ncp video.mp4 salida.mp4\n")
    assert r.returncode == 0, r.stderr
    assert not (edi / "hechos" / NOMBRE / "tmp").exists()
    hecho = edi / "hechos" / NOMBRE
    assert (origen.parent / f"{NOMBRE}.editado.mp4").exists()
    assert (hecho / "resultado.json").exists() and not (hecho / "video.mp4").exists()
    args = (hecho / "args.bin").read_text().split("\0")[:-1]
    assert args[args.index("--model") + 1] == "claude-sonnet-5-6"
    assert args[args.index("--effort") + 1] == "high"
    assert args[1].endswith(f"\n\nTrabajo: {edi / 'pendientes' / NOMBRE}")
    assert "@PYTHON@" not in args[1]
    permitidas = args[args.index("--allowedTools") + 1].split(",")
    prohibidas = args[args.index("--disallowedTools") + 1].split(",")
    # Sin rutas ni Python en los permisos: solo el atajo ./tsots del trabajo.
    assert permitidas == ["Read", "Edit(./plan.json)", "Bash(./tsots:*)"]
    assert "Edit" not in prohibidas and "NotebookEdit" in prohibidas
    assert not args[1].startswith("-") and "name: editar-short" not in args[1]
    assert "./tsots preparar ." in args[1]
    assert "Modo interactivo" not in args[1]  # es para el chat, no para el agente
    assert not (edi / ".bloqueo").exists()
    assert int((hecho / "inicio").read_text()) > 0  # para el avance en la cola
    assert not (hecho / "tsots").exists()


def test_el_atajo_solo_ejecuta_los_pasos_de_claude(tmp_path, video_vertical):
    edi, _origen = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi,
                  "./tsots entregar . > /dev/null 2>&1; echo $? > rc_entregar\n"
                  "./tsots validar_plan . > validar.txt 2>&1; echo $? > rc_validar\n"
                  "cp video.mp4 salida.mp4\n")
    assert r.returncode == 0, r.stderr
    hecho = edi / "hechos" / NOMBRE
    assert (hecho / "rc_entregar").read_text().strip() == "2"  # entregar es del script
    # validar_plan sí corre (y falla: no hay plan.json), con el Python de TSOTS
    assert (hecho / "rc_validar").read_text().strip() == "1"
    assert "plan.json" in (hecho / "validar.txt").read_text()


def test_salida_mala_va_a_errores(tmp_path, video_vertical):
    edi, origen = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi, "mkdir tmp; echo x > tmp/slot_00.mov\n")
    assert r.returncode == 0, r.stderr
    error = edi / "errores" / NOMBRE
    assert not (error / "tmp").exists()
    assert "No existe salida.mp4" in (error / "motivo.txt").read_text()
    assert (error / "video.mp4").exists()  # para reintentar
    assert not (origen.parent / f"{NOMBRE}.editado.mp4").exists()


def test_origen_cambiado(tmp_path, video_vertical):
    edi, origen = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi, f"cp video.mp4 salida.mp4\ntouch -t 200101010101 '{origen}'\n")
    assert r.returncode == 0, r.stderr
    assert "origen cambiado" in (edi / "errores" / NOMBRE / "motivo.txt").read_text()
    assert not (origen.parent / f"{NOMBRE}.editado.mp4").exists()


def test_origen_cambiado_antes_de_claude_no_lo_llama(tmp_path, video_vertical):
    edi, origen = _trabajo(tmp_path, video_vertical)
    os.utime(origen, (1, 1))
    r = _ejecutar(tmp_path, edi, "cp video.mp4 salida.mp4\n")
    assert r.returncode == 0, r.stderr
    error = edi / "errores" / NOMBRE
    assert "origen cambiado" in (error / "motivo.txt").read_text()
    assert not (error / "args.bin").exists() and not (error / "video.mp4").exists()
    assert not (origen.parent / f"{NOMBRE}.editado.mp4").exists()


def test_tiempo_agotado(tmp_path, video_vertical):
    edi, _ = _trabajo(tmp_path, video_vertical)
    inicio = time.monotonic()
    r = _ejecutar(tmp_path, edi, "exec sleep 30\n", TSOTS_EDICION_LIMITE="1")
    assert r.returncode == 0, r.stderr
    assert time.monotonic() - inicio < 15
    assert "Tiempo agotado" in (edi / "errores" / NOMBRE / "motivo.txt").read_text()


@pytest.mark.parametrize("aviso", [
    "You've hit your 5-hour limit · resets 9:10pm (Europe/Madrid)",
    "You've hit your weekly limit · resets Jan 2, 11am (Europe/Madrid)",
    "You're out of usage credits. Switch to another model to continue.",
])
def test_sin_cuota_espera_y_repite_los_trabajos(tmp_path, video_vertical, aviso):
    """Los dos trabajos acaban editados, y el cortado a medias empieza de cero."""
    edi, origen = _trabajo(tmp_path, video_vertical)
    _trabajo(tmp_path, video_vertical, "short 2")
    r = _ejecutar(tmp_path, edi, f"""
basename "$PWD" >> '{tmp_path}/llamadas'
if [ "$(wc -l < '{tmp_path}/llamadas')" -le 1 ]; then
    mkdir tmp broll; echo a medias | tee plan.json .oculto broll/x > /dev/null
    echo "{aviso}"; exit 1
fi
ls -A > vistos.txt
cp video.mp4 salida.mp4
""", TSOTS_EDICION_ESPERA="0")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "llamadas").read_text().split("\n")[:-1] == [NOMBRE, "short 2", NOMBRE]
    assert f"{NOMBRE}: en pausa, sin cuota de Claude ({aviso})" in r.stdout
    assert not list((edi / "errores").iterdir()) and not list((edi / "pendientes").iterdir())
    vistos = (edi / "hechos" / NOMBRE / "vistos.txt").read_text().split("\n")
    assert {"video.mp4", "trabajo.json"} <= set(vistos)
    assert not {"plan.json", ".oculto", "broll", "tmp"} & set(vistos)
    assert (origen.parent / f"{NOMBRE}.editado.mp4").exists()
    assert not (edi / ".bloqueo").exists()


def test_hablar_de_un_limite_no_es_quedarse_sin_cuota(tmp_path, video_vertical):
    edi, _ = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi, "echo \"El short dice: You've hit your 5-hour limit\"\n",
                  TSOTS_EDICION_ESPERA="0")
    assert r.returncode == 0, r.stderr
    assert (edi / "errores" / NOMBRE / "motivo.txt").exists()


@pytest.mark.skipif(Path("/opt/homebrew/bin/claude").exists(),
                    reason="el script también busca claude en /opt/homebrew/bin")
def test_sin_claude(tmp_path, video_vertical):
    edi, _ = _trabajo(tmp_path, video_vertical)
    r = _ejecutar(tmp_path, edi)
    assert r.returncode == 0, r.stderr
    assert "sin claude" in r.stdout
    assert "No se encuentra claude" in (edi / "errores" / NOMBRE / "motivo.txt").read_text()


def test_bloqueo(tmp_path, video_vertical):
    edi, _ = _trabajo(tmp_path, video_vertical)
    (edi / ".bloqueo").mkdir()
    r = _ejecutar(tmp_path, edi, "cp video.mp4 salida.mp4\n")
    assert r.returncode == 0 and "bloqueo activo" in r.stdout
    assert (edi / "pendientes" / NOMBRE).is_dir()
    assert not (edi / "pendientes" / NOMBRE / "claude.log").exists()


def test_nombre_con_interrogacion(tmp_path, video_vertical):
    nombre = "Episodio 20 - 01 - ¿Juniors o Seniors"
    edi, origen = _trabajo(tmp_path, video_vertical, nombre)
    r = _ejecutar(tmp_path, edi, "cp video.mp4 salida.mp4\n")
    assert r.returncode == 0, r.stderr
    assert (edi / "hechos" / nombre).is_dir()
    assert (origen.parent / f"{nombre}.editado.mp4").exists()


def test_no_define_credenciales():
    texto = SCRIPT.read_text()
    assert "ANTHROPIC_API_KEY" not in texto and "OAUTH_TOKEN" not in texto


def test_lanzar_agente(tmp_path, monkeypatch):
    monkeypatch.setattr(edicion, "AGENTE", SCRIPT)
    lanzados = []
    monkeypatch.setattr(edicion.subprocess, "Popen", lambda *a, **k: lanzados.append(a))
    assert edicion.lanzar_agente_edicion(tmp_path) is False  # ni existe pendientes/
    (tmp_path / "pendientes" / ".oculta").mkdir(parents=True)
    assert edicion.lanzar_agente_edicion(tmp_path) is False
    (tmp_path / "pendientes" / "uno").mkdir()
    assert edicion.lanzar_agente_edicion(tmp_path) is True
    assert lanzados[0][0] == [str(SCRIPT), str(tmp_path)]


def test_claude_disponible(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    if Path("/opt/homebrew/bin/claude").exists():
        pytest.skip("hay un claude real en /opt/homebrew")
    assert edicion.claude_disponible() is False


def test_la_app_lanza_este_script():
    assert os.access(SCRIPT, os.X_OK) and (SCRIPT.parent / "SKILL.md").is_file()


def _skill():
    return (RAIZ / "lanzador" / "edicion" / "SKILL.md").read_text("utf-8")


def test_skill_tiene_tabla_de_decision():
    s = _skill()
    for x in ("senalar", "lupa", "broll", "icono", "dato", "## En pantalla", "## Números dichos",
              "## Iconos", "Sugerencia", "## Cómo se monta", "frase", "comparar", "verificacion-1.jpg"):
        assert x in s, x


def test_skill_formato_valida(tmp_path):
    import re
    from videopipeline.edicion import plan
    bloque = re.search(r"## Formato de plan.json\s+```json\n(.*?)```", _skill(), re.S).group(1)
    ruta = tmp_path / "plan.json"
    ruta.write_text(bloque, "utf-8")
    p = plan.leer(ruta)
    tipos = {m.tipo for m in p.momentos}
    assert tipos <= set(plan.TIPOS)
    assert {"senalar", "lupa", "broll", "icono", "dato"} <= tipos
