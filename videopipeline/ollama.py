"""Cliente mínimo de Ollama (HTTP local), sin dependencias externas.

Solo transporte y ciclo de vida del servidor. La lógica del caption vive
en `caption.py`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .i18n import _
from .steps import PasoFallido

URL = "http://localhost:11434"


def disponible(url: str = URL, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/version", timeout=timeout) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


@dataclass
class Servidor:
    """Handle del servidor. Solo termina el proceso si lo arrancamos nosotros."""

    proceso: subprocess.Popen | None = None

    @property
    def arrancado_por_nosotros(self) -> bool:
        return self.proceso is not None

    def cerrar(self) -> None:
        if self.proceso is None:
            return
        self.proceso.terminate()
        try:
            self.proceso.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proceso.kill()
            self.proceso.wait()  # Reap el proceso tras kill
        self.proceso = None


def asegurar_servidor(url: str = URL, espera_max: float = 15.0) -> Servidor:
    """Devuelve un servidor operativo, arrancando `ollama serve` si hace falta."""
    if disponible(url):
        return Servidor()
    binario = shutil.which("ollama")
    if binario is None:
        raise PasoFallido(
            _("Ollama no está instalado (no se encuentra 'ollama' en PATH)")
        )
    proceso = subprocess.Popen(
        [binario, "serve"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    inicio = time.monotonic()
    while time.monotonic() - inicio < espera_max:
        if disponible(url):
            return Servidor(proceso=proceso)
        time.sleep(0.5)
    Servidor(proceso=proceso).cerrar()
    raise PasoFallido(
        _("Ollama no responde en {url} tras {segundos:.0f} s").format(
            url=url, segundos=espera_max)
    )


GB = 1024 ** 3
# macOS deja a Metal ~3/4 de la memoria unificada para la GPU.
FRACCION_GPU = 0.75
# Contexto de 16k tokens + KV cache + sobrecarga del runner.
MARGEN_CONTEXTO = int(1.5 * GB)


@dataclass(frozen=True)
class Modelo:
    nombre: str
    tamano: int  # bytes en disco (≈ memoria que ocupa cargado)

    @property
    def etiqueta(self) -> str:
        return f"{self.nombre} · {_gb(self.tamano)} GB"


def _gb(n: int) -> str:
    return f"{n / GB:.1f}".replace(".", ",")


def listar_modelos(url: str = URL, timeout: float = 2.0) -> list[Modelo]:
    """Modelos instalados según `GET /api/tags`. Sin servidor → lista vacía."""
    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=timeout) as r:
            datos = json.load(r)
    except (urllib.error.URLError, OSError, ValueError):
        return []
    modelos = []
    for entrada in datos.get("models", []) if isinstance(datos, dict) else []:
        nombre = entrada.get("name")
        if nombre:
            modelos.append(Modelo(str(nombre), int(entrada.get("size", 0) or 0)))
    return sorted(modelos, key=lambda m: m.nombre.lower())


def memoria_para_modelos(ram_bytes: int | None = None) -> int:
    """Memoria que macOS deja a la GPU para modelos (≈ 75 % de la RAM)."""
    if ram_bytes is None:
        import os
        ram_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return int(ram_bytes * FRACCION_GPU)


# Por encima de esta fracción de `memoria` el modelo cabe, pero compite con
# ClearVoice, Whisper y el resto de apps: el Mac tira de swap y se arrastra.
FRACCION_PESADO = 0.5


def cabe(modelo: Modelo, memoria: int) -> bool:
    return modelo.tamano + MARGEN_CONTEXTO <= memoria


def pesado(modelo: Modelo, memoria: int) -> bool:
    return modelo.tamano + MARGEN_CONTEXTO > memoria * FRACCION_PESADO


def motivo_no_cabe(modelo: Modelo, memoria: int) -> str:
    return _(
        "Necesita ~{total} GB de memoria ({modelo} GB del modelo + contexto) "
        "y este Mac deja ~{memoria} GB para modelos."
    ).format(total=_gb(modelo.tamano + MARGEN_CONTEXTO), modelo=_gb(modelo.tamano),
             memoria=_gb(memoria))


def motivo_pesado(modelo: Modelo, memoria: int) -> str:
    return _(
        "Ocupa ~{total} GB, más de la mitad de los ~{memoria} GB que este Mac "
        "deja para modelos: puede ralentizar el equipo. Mejor uno más ligero."
    ).format(total=_gb(modelo.tamano + MARGEN_CONTEXTO), memoria=_gb(memoria))


# Tope de tokens por respuesta: el post de LinkedIn ocupa ~500. Sin él, un
# modelo que se embala escribe hasta llenar el contexto (~5 min) y se agota la espera.
MAX_TOKENS = 4096


def _post_json(ruta: str, cuerpo: dict, modelo: str, url: str, timeout: float) -> object:
    """POST JSON a `url + ruta` y devuelve el JSON de la respuesta, ya parseado.

    Traduce los fallos de HTTP, de red y de JSON a `PasoFallido`.
    """
    peticion = urllib.request.Request(
        f"{url}{ruta}", data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as r:
            cuerpo_bruto = r.read()
        try:
            return json.loads(cuerpo_bruto)
        except (json.JSONDecodeError, ValueError):
            # El cuerpo no es JSON válido
            detalle = cuerpo_bruto.decode("utf-8", errors="replace")
            raise PasoFallido(
                _("Ollama devolvió una respuesta no válida"), detalle=detalle[:2000]
            ) from None
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")
        if error.code == 404 and "not found" in detalle:
            raise PasoFallido(
                _("Modelo no descargado: {modelo}").format(modelo=modelo),
                detalle=detalle,
            ) from None
        raise PasoFallido(
            _("Ollama devolvió HTTP {codigo}").format(codigo=error.code),
            detalle=detalle,
        ) from None
    except (urllib.error.URLError, OSError) as error:
        if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
            raise PasoFallido(
                _("El modelo {modelo} no terminó de responder en {segundos:.0f} s").format(
                    modelo=modelo, segundos=timeout), detalle=str(error)
            ) from None
        raise PasoFallido(
            _("Ollama no responde en {url}").format(url=url), detalle=str(error)
        ) from None


def chat_json(
    modelo: str,
    mensajes: list[dict],
    esquema: dict,
    url: str = URL,
    timeout: float = 300.0,
    temperatura: float = 0.7,
    keep_alive: int | str = 0,
) -> dict:
    """POST /api/chat con salida forzada a `esquema`. Devuelve el JSON parseado."""
    respuesta = _post_json("/api/chat", {
        "model": modelo,
        "messages": mensajes,
        "stream": False,
        "format": esquema,
        "think": False,
        # Por defecto se descarga nada más responder: si no, Ollama lo retiene
        # 5 min y el siguiente vídeo de la cola limpia audio y transcribe con
        # esos GB ocupados. Quien encadena llamadas lo mantiene y llama a `descargar`.
        "keep_alive": keep_alive,
        "options": {"temperature": temperatura, "num_ctx": 16384, "num_predict": MAX_TOKENS},
    }, modelo, url, timeout)
    try:
        contenido = respuesta.get("message", {}).get("content", "")
    except (AttributeError, TypeError):
        # respuesta no es un dict: e.g. JSON array o valor primitivo
        raise PasoFallido(
            _("Ollama devolvió una respuesta no válida"),
            detalle=json.dumps(respuesta)[:2000]
        ) from None
    if respuesta.get("done_reason") == "length":
        raise PasoFallido(
            _("El modelo {modelo} se alargó más de {tokens} tokens sin terminar la respuesta").format(
                modelo=modelo, tokens=MAX_TOKENS),
            detalle=str(contenido)[-2000:],
        )
    try:
        return json.loads(contenido)
    except (json.JSONDecodeError, TypeError):
        raise PasoFallido(
            _("La respuesta del modelo no es JSON válido"),
            detalle=str(contenido)[:2000],
        ) from None


def descargar(modelo: str, url: str = URL) -> None:
    """Descarga el modelo de memoria. Es higiene: cualquier error se ignora."""
    try:
        _post_json("/api/generate", {"model": modelo, "keep_alive": 0},
                   modelo, url, 10.0)
    except PasoFallido:
        pass


def systemone(
    modelo: str,
    estado: str,
    preguntas: dict,
    url: str = URL,
    timeout: float = 60.0,
) -> dict:
    """POST /v1/systemone (ruta de Ollama sin documentar, la de `tev1`).

    Devuelve `answers`: una respuesta por cada clave de `preguntas`.
    """
    respuesta = _post_json("/v1/systemone", {
        "model": modelo, "state": estado, "questions": preguntas,
    }, modelo, url, timeout)
    respuestas = respuesta.get("answers") if isinstance(respuesta, dict) else None
    if not isinstance(respuestas, dict):
        raise PasoFallido(
            _("Ollama devolvió una respuesta no válida"),
            detalle=json.dumps(respuesta)[:2000],
        )
    return respuestas
