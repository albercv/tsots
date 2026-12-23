from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from videopipeline import difusion as _difusion

from videopipeline.edicion import pantalla as _pantalla

OCR_REAL = _pantalla.ocr_disponible
AGENTE_REAL = _difusion.AGENTE  # el valor de producción, antes de la red de seguridad
REAL_NETWORK_ENV = "TSOTS_REAL_NETWORK_TESTS"


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    """Los tests `lenta` suben vídeos con la cuenta real del usuario. Cualquier
    `-m` sustituye al filtro de pytest.ini (`-m "not slow"` también los elige),
    así que exigen además una variable de entorno explícita."""
    if item.get_closest_marker("lenta") and os.environ.get(REAL_NETWORK_ENV) != "1":
        pytest.skip(f"usa la cuenta real: solo corre con {REAL_NETWORK_ENV}=1")


@pytest.fixture(scope="session")
def video_sintetico(tmp_path_factory) -> Path:
    """Vídeo de 2 s (1 s tono + 1 s silencio) con pista de audio."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg no disponible")
    destino = tmp_path_factory.mktemp("media") / "sintetico.mp4"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=160x120:d=2:r=10",
            "-f", "lavfi",
            "-i", "sine=frequency=440:duration=1",
            "-af", "apad=whole_dur=2",
            "-c:v", "libx264", "-c:a", "aac", "-shortest",
            str(destino),
        ],
        check=True,
    )
    return destino


@pytest.fixture(scope="session")
def video_sin_audio(tmp_path_factory) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg no disponible")
    destino = tmp_path_factory.mktemp("media") / "mudo.mp4"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=160x120:d=1:r=10",
            "-c:v", "libx264", "-an", str(destino),
        ],
        check=True,
    )
    return destino


@pytest.fixture(scope="session")
def video_con_voz(tmp_path_factory) -> Path:
    """Vídeo de ~3 s con voz real sintetizada (say de macOS)."""
    ffmpeg = shutil.which("ffmpeg")
    say = shutil.which("say")
    if ffmpeg is None or say is None:
        pytest.skip("ffmpeg o say no disponibles")
    carpeta = tmp_path_factory.mktemp("media_voz")
    aiff = carpeta / "voz.aiff"
    subprocess.run(
        [say, "-v", "Monica", "-o", str(aiff),
         "hola mundo esto es una prueba de subtítulos"],
        check=True,
    )
    destino = carpeta / "voz.mp4"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:d=4:r=10",
            "-i", str(aiff),
            "-c:v", "libx264", "-c:a", "aac", "-shortest",
            str(destino),
        ],
        check=True,
    )
    return destino


@pytest.fixture(autouse=True)
def logs_en_tmp(tmp_path, monkeypatch):
    """El runner escribe un log por trabajo y la publicación otro por intento;
    en tests nunca en el proyecto."""
    from videopipeline import runner

    monkeypatch.setattr(runner, "DIR_LOGS", tmp_path / "logs")
    from videopipeline.redes import diario

    monkeypatch.setattr(diario, "DIR_LOGS", tmp_path / "logs")


@pytest.fixture(autouse=True)
def idioma_fuente(monkeypatch):
    """Los tests comparan cadenas en español (idioma fuente) salvo que un
    test instale otro idioma explícitamente."""
    from videopipeline import i18n

    # La ventana y los CLI vuelven a detectar el idioma del entorno.
    monkeypatch.setenv(i18n.VARIABLE_ENTORNO, "es")
    i18n.instalar("es")
    yield
    i18n.instalar("es")


@pytest.fixture(autouse=True)
def sin_red_ni_llavero(request, monkeypatch):
    """Red de seguridad: ningún test sale a Internet con httpx ni ejecuta
    `security` (el Llavero real). Solo los tests `lenta` quedan fuera; los
    `slow` usan modelos reales y pueden hablar con Hugging Face (descarga o
    comprobación del modelo de Whisper), y con nada más."""
    if request.node.get_closest_marker("lenta"):
        yield
        return
    import httpx

    from tests.redes_falsos import LlaveroFalso

    modelos_reales = request.node.get_closest_marker("slow") is not None

    def de_hugging_face(host: str) -> bool:
        return host in ("huggingface.co", "hf.co") or host.endswith(
            (".huggingface.co", ".hf.co")
        )

    def bloquear(self, peticion):
        host = peticion.url.host
        if host in ("localhost", "127.0.0.1") or (
            modelos_reales and de_hugging_face(host)
        ):
            return original_http(self, peticion)
        raise RuntimeError(f"Red bloqueada en tests: {peticion.url.host}")

    original_http = httpx.HTTPTransport.handle_request
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", bloquear)

    falso = LlaveroFalso()
    original_run = subprocess.run

    def run(args, *a, **kw):
        if args and Path(str(list(args)[0])).name == "security":
            return falso(args, *a, **kw)
        return original_run(args, *a, **kw)

    monkeypatch.setattr(subprocess, "run", run)
    yield falso


@pytest.fixture
def llavero_falso(sin_red_ni_llavero):
    """El Llavero en memoria que ya usan todos los tests."""
    return sin_red_ni_llavero


@pytest.fixture(autouse=True)
def sin_dialogos_modales(monkeypatch):
    """Red de seguridad: un diálogo modal real (`exec()` o los estáticos de
    QMessageBox/QFileDialog/QInputDialog) bloquearía la suite para siempre
    con QT_QPA_PLATFORM=offscreen, porque nadie puede cerrarlo. Aquí falla al
    momento con un error que dice qué diálogo se abrió. Los tests que
    necesitan uno lo sustituyen con monkeypatch (tiene prioridad)."""
    from PySide6.QtWidgets import (
        QDialog,
        QFileDialog,
        QInputDialog,
        QMessageBox,
    )

    def prohibido(nombre):
        def abrir(*args, **kwargs):
            raise RuntimeError(
                f"Diálogo modal real en un test: {nombre}. Sustitúyelo con "
                "monkeypatch; con offscreen bloquearía la suite."
            )

        return abrir

    for clase in (QDialog, QMessageBox, QFileDialog, QInputDialog):
        monkeypatch.setattr(clase, "exec", prohibido(f"{clase.__name__}.exec"))
    for estatico in ("question", "warning", "critical", "information", "about"):
        monkeypatch.setattr(
            QMessageBox, estatico, prohibido(f"QMessageBox.{estatico}")
        )
    for estatico in (
        "getOpenFileName", "getOpenFileNames", "getSaveFileName",
        "getExistingDirectory",
    ):
        monkeypatch.setattr(
            QFileDialog, estatico, prohibido(f"QFileDialog.{estatico}")
        )
    for estatico in ("getText", "getInt", "getDouble", "getItem",
                     "getMultiLineText"):
        monkeypatch.setattr(
            QInputDialog, estatico, prohibido(f"QInputDialog.{estatico}")
        )


@pytest.fixture(autouse=True)
def sin_finder(monkeypatch):
    """Red de seguridad: «Ver registro» abriría el Finder en la pantalla del
    usuario. Aquí solo se anota la ruta pedida."""
    from app.widgets import dialogo_publicar

    reveladas: list[Path] = []
    monkeypatch.setattr(dialogo_publicar, "revelar_en_finder", reveladas.append)
    return reveladas


@pytest.fixture(scope="session")
def video_720p(tmp_path_factory) -> Path:
    """Vídeo horizontal 1280x720 de 2 s con pista de audio AAC."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg no disponible")
    destino = tmp_path_factory.mktemp("media") / "720p.mp4"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=s=1280x720:d=2:r=10",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(destino),
        ],
        check=True,
    )
    return destino


@pytest.fixture(autouse=True)
def sin_medir_duraciones(monkeypatch):
    """Los vídeos de mentira no se miden con ffprobe: al reconocer un vídeo,
    su duración «no se pudo medir» (0.0), salvo que el test diga otra."""
    monkeypatch.setattr("videopipeline.ficha.duracion_video", lambda ruta: 0.0)


@pytest.fixture(autouse=True)
def sin_agente_del_blog(monkeypatch):
    """Red de seguridad: ningún test lanza el agente del blog real (`claude -p`
    sobre ~/TSOTS/blog). Sin script, `lanzar_agente` vuelve sin tocar nada; los
    tests que lo prueban ponen el suyo."""
    monkeypatch.setattr("videopipeline.difusion.AGENTE",
                        Path("/sin-agente-del-blog-en-los-tests"))


@pytest.fixture(autouse=True)
def sin_agente_de_edicion(monkeypatch):
    """Red de seguridad: ningún test lanza el agente de edición real."""
    monkeypatch.setattr("videopipeline.edicion.AGENTE",
                        Path("/sin-agente-de-edicion-en-los-tests"))


@pytest.fixture(autouse=True)
def sin_dir_de_edicion_real(monkeypatch, tmp_path):
    """Red de seguridad: ningún test encola trabajos en ~/TSOTS/edicion."""
    monkeypatch.setattr("videopipeline.edicion.DIR_EDICION", tmp_path / "dir-edicion-falso")
    monkeypatch.setattr("videopipeline.edicion.DIR_MUSICA", tmp_path / "dir-musica-falso")


@pytest.fixture(scope="session")
def video_vertical(tmp_path_factory) -> Path:
    """Vídeo vertical 1080x1920 de 4 s a 30 fps: `testsrc2` + voz de `say`
    (si existe) rellena hasta 4 s, o un seno de 440 Hz."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("ffmpeg no disponible")
    carpeta = tmp_path_factory.mktemp("media_vertical")
    say = shutil.which("say")
    if say is not None:
        aiff = carpeta / "voz.aiff"
        subprocess.run([say, "-o", str(aiff), "hola mundo esto es una prueba"],
                       check=True)
        audio = ["-i", str(aiff), "-af", "apad=whole_dur=4"]
    else:
        audio = ["-f", "lavfi", "-i", "sine=frequency=440:duration=4"]
    destino = carpeta / "vertical.mp4"
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=s=1080x1920:d=4:r=30",
            *audio,
            "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(destino),
        ],
        check=True,
    )
    return destino


@pytest.fixture(autouse=True)
def sin_ocr_real(monkeypatch):
    """Red de seguridad: ningún test lanza el OCR real de Vision sobre un vídeo.
    Los que lo necesitan ponen ocr_disponible a True y sustituyen analizar."""
    monkeypatch.setattr("videopipeline.edicion.pantalla.ocr_disponible", lambda: False)
