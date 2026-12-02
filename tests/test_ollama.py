from __future__ import annotations

import json
import subprocess
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from videopipeline import ollama
from videopipeline.steps import PasoFallido


class _Falso(BaseHTTPRequestHandler):
    """Servidor Ollama falso. `respuestas` lo configura cada test."""

    respuestas: dict = {}
    peticiones: list = []

    def log_message(self, *args):  # silencio
        pass

    respuestas_get: dict = {}

    def do_GET(self):
        if self.path in _Falso.respuestas_get:
            self._responder(*_Falso.respuestas_get[self.path])
        elif self.path == "/api/version":
            self._responder(200, {"version": "0.33.2"})
        else:
            self._responder(404, {"error": "no"})

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Falso.peticiones.append((self.path, cuerpo))
        codigo, datos = _Falso.respuestas.get(self.path, (404, {"error": "no"}))
        self._responder(codigo, datos)

    def _responder(self, codigo, datos):
        # Si datos es bytes, envía sin JSON encoding
        if isinstance(datos, bytes):
            cuerpo = datos
        else:
            cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


@pytest.fixture()
def servidor_falso():
    _Falso.respuestas = {}
    _Falso.respuestas_get = {}
    _Falso.peticiones = []
    httpd = HTTPServer(("127.0.0.1", 0), _Falso)
    hilo = threading.Thread(target=httpd.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_disponible_true_con_servidor(servidor_falso):
    assert ollama.disponible(servidor_falso) is True


def test_disponible_false_sin_servidor():
    assert ollama.disponible("http://127.0.0.1:1", timeout=0.2) is False


def test_chat_json_envia_formato_y_parsea(servidor_falso):
    _Falso.respuestas["/api/chat"] = (
        200, {"message": {"role": "assistant", "content": '{"titulo": "Hola"}'}}
    )
    esquema = {"type": "object", "properties": {"titulo": {"type": "string"}}}
    datos = ollama.chat_json("m", [{"role": "user", "content": "x"}], esquema,
                             url=servidor_falso)
    assert datos == {"titulo": "Hola"}
    ruta, cuerpo = _Falso.peticiones[0]
    assert ruta == "/api/chat"
    assert cuerpo["model"] == "m"
    assert cuerpo["stream"] is False
    assert cuerpo["format"] == esquema
    assert cuerpo["think"] is False
    assert cuerpo["options"]["num_ctx"] == 16384
    # Liberar la memoria del modelo en cuanto responde.
    assert cuerpo["keep_alive"] == 0
    # Un modelo que se embala no puede llenar todo el contexto.
    assert cuerpo["options"]["num_predict"] == ollama.MAX_TOKENS


def test_chat_json_respuesta_cortada_por_longitud(servidor_falso):
    _Falso.respuestas["/api/chat"] = (
        200, {"message": {"role": "assistant", "content": '{"titulo": "Ho'},
              "done_reason": "length"})
    with pytest.raises(PasoFallido, match="gemma4:12b-mlx") as e:
        ollama.chat_json("gemma4:12b-mlx", [{"role": "user", "content": "x"}], {},
                         url=servidor_falso)
    assert "se alargó" in str(e.value)


@pytest.mark.parametrize("error", [TimeoutError("timed out"),
                                   urllib.error.URLError(TimeoutError("timed out"))])
def test_chat_json_tiempo_agotado_no_dice_que_ollama_no_responde(monkeypatch, error):
    def lento(*a, **k):
        raise error
    monkeypatch.setattr(ollama.urllib.request, "urlopen", lento)
    with pytest.raises(PasoFallido) as e:
        ollama.chat_json("gemma4:12b-mlx", [], {}, timeout=300)
    assert "gemma4:12b-mlx" in str(e.value) and "300 s" in str(e.value)
    assert "no responde" not in str(e.value)


def test_chat_json_sin_servidor_sigue_diciendo_que_no_responde(monkeypatch):
    def rechazo(*a, **k):
        raise urllib.error.URLError(ConnectionRefusedError("refused"))
    monkeypatch.setattr(ollama.urllib.request, "urlopen", rechazo)
    with pytest.raises(PasoFallido, match="Ollama no responde"):
        ollama.chat_json("m", [], {})


def test_chat_json_modelo_no_descargado(servidor_falso):
    _Falso.respuestas["/api/chat"] = (404, {"error": "model 'm' not found"})
    with pytest.raises(PasoFallido, match="Modelo no descargado: m") as info:
        ollama.chat_json("m", [], {}, url=servidor_falso)
    assert "not found" in info.value.detalle


def test_chat_json_contenido_no_json(servidor_falso):
    _Falso.respuestas["/api/chat"] = (
        200, {"message": {"role": "assistant", "content": "esto no es json"}}
    )
    with pytest.raises(PasoFallido, match="no es JSON") as info:
        ollama.chat_json("m", [], {}, url=servidor_falso)
    assert "esto no es json" in info.value.detalle


def test_chat_json_envoltura_no_json(servidor_falso):
    _Falso.respuestas["/api/chat"] = (200, b"<html>gateway error</html>")
    with pytest.raises(PasoFallido, match="respuesta no válida") as info:
        ollama.chat_json("m", [], {}, url=servidor_falso)
    assert "gateway error" in info.value.detalle


def test_chat_json_envoltura_no_dict(servidor_falso):
    _Falso.respuestas["/api/chat"] = (200, ["no", "es", "dict"])
    with pytest.raises(PasoFallido, match="respuesta no válida"):
        ollama.chat_json("m", [], {}, url=servidor_falso)


def test_chat_json_temperatura_por_defecto_y_fijada(servidor_falso):
    _Falso.respuestas["/api/chat"] = (
        200, {"message": {"role": "assistant", "content": "{}"}}
    )
    ollama.chat_json("m", [], {}, url=servidor_falso)
    ollama.chat_json("m", [], {}, url=servidor_falso, temperatura=0)
    assert _Falso.peticiones[0][1]["options"]["temperature"] == 0.7
    assert _Falso.peticiones[1][1]["options"]["temperature"] == 0


def test_chat_json_pasa_keep_alive(servidor_falso):
    _Falso.respuestas["/api/chat"] = (
        200, {"message": {"role": "assistant", "content": "{}"}}
    )
    ollama.chat_json("m", [], {}, url=servidor_falso, keep_alive="5m")
    assert _Falso.peticiones[0][1]["keep_alive"] == "5m"


def test_descargar_pide_keep_alive_cero_y_no_lanza(servidor_falso):
    _Falso.respuestas["/api/generate"] = (200, {"done": True})
    ollama.descargar("m", url=servidor_falso)
    assert _Falso.peticiones == [("/api/generate", {"model": "m", "keep_alive": 0})]
    _Falso.respuestas["/api/generate"] = (500, {"error": "x"})
    ollama.descargar("m", url=servidor_falso)
    ollama.descargar("m", url="http://127.0.0.1:1")


def test_systemone_envia_formato_y_devuelve_answers(servidor_falso):
    _Falso.respuestas["/v1/systemone"] = (200, {"answers": {"interes": 3, "ok": True}})
    preguntas = {"interes": {"type": "number"}, "ok": {"type": "boolean"}}
    respuesta = ollama.systemone("tev1:0.8b", "texto", preguntas, url=servidor_falso)
    assert respuesta == {"interes": 3, "ok": True}
    assert _Falso.peticiones == [("/v1/systemone", {
        "model": "tev1:0.8b", "state": "texto", "questions": preguntas,
    })]


def test_systemone_404_modelo_no_descargado(servidor_falso):
    _Falso.respuestas["/v1/systemone"] = (404, {"error": "model 'tev1:0.8b' not found"})
    with pytest.raises(PasoFallido) as info:
        ollama.systemone("tev1:0.8b", "texto", {}, url=servidor_falso)
    assert str(info.value) == "Modelo no descargado: tev1:0.8b"
    assert "not found" in info.value.detalle


@pytest.mark.parametrize("cuerpo", [
    {"foo": 1}, ["no", "es", "dict"], b"<html>gateway error</html>",
], ids=["sin_answers", "lista", "no_json"])
def test_systemone_sin_answers_es_respuesta_no_valida(servidor_falso, cuerpo):
    _Falso.respuestas["/v1/systemone"] = (200, cuerpo)
    with pytest.raises(PasoFallido) as info:
        ollama.systemone("tev1:0.8b", "texto", {}, url=servidor_falso)
    assert str(info.value) == "Ollama devolvió una respuesta no válida"


def test_systemone_sin_servidor():
    with pytest.raises(PasoFallido) as info:
        ollama.systemone("tev1:0.8b", "texto", {}, url="http://127.0.0.1:1", timeout=0.5)
    assert str(info.value).startswith("Ollama no responde en")


def test_asegurar_servidor_no_arranca_si_ya_responde(servidor_falso, monkeypatch):
    monkeypatch.setattr(ollama.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("no debe lanzar ollama serve"))
    s = ollama.asegurar_servidor(servidor_falso)
    assert s.arrancado_por_nosotros is False
    s.cerrar()  # no hace nada


def test_asegurar_servidor_arranca_y_cierra(monkeypatch):
    lanzado = {}

    class ProcesoFalso:
        def __init__(self):
            self.terminado = False
            self.wait_llamado_veces = 0
            self.kill_llamado = False

        def terminate(self):
            self.terminado = True

        def wait(self, timeout=None):
            self.wait_llamado_veces += 1
            # Primera llamada: timeout; segunda: éxito
            if self.wait_llamado_veces == 1 and timeout == 5:
                raise subprocess.TimeoutExpired("ollama", 5)
            return 0

        def kill(self):
            self.terminado = True
            self.kill_llamado = True

    proceso = ProcesoFalso()

    def falso_popen(cmd, **kwargs):
        lanzado["cmd"] = cmd
        return proceso

    monkeypatch.setattr(ollama.subprocess, "Popen", falso_popen)
    monkeypatch.setattr(ollama.shutil, "which", lambda n: "/opt/homebrew/bin/ollama")
    # Primera sonda: no responde; tras arrancar: responde.
    sondas = iter([False, False, True])
    monkeypatch.setattr(ollama, "disponible",
                        lambda url=ollama.URL, timeout=1.0: next(sondas))
    monkeypatch.setattr(ollama.time, "sleep", lambda s: None)
    s = ollama.asegurar_servidor("http://x")
    assert lanzado["cmd"] == ["/opt/homebrew/bin/ollama", "serve"]
    assert s.arrancado_por_nosotros is True
    s.cerrar()
    assert proceso.terminado is True
    assert proceso.kill_llamado is True
    assert proceso.wait_llamado_veces == 2  # Una vez con timeout, otra para reap


def test_asegurar_servidor_sin_binario(monkeypatch):
    monkeypatch.setattr(ollama, "disponible",
                        lambda url=ollama.URL, timeout=1.0: False)
    monkeypatch.setattr(ollama.shutil, "which", lambda n: None)
    with pytest.raises(PasoFallido, match="Ollama no está instalado"):
        ollama.asegurar_servidor("http://x")


def test_asegurar_servidor_no_responde_tras_arrancar(monkeypatch):
    class ProcesoFalso:
        def terminate(self): pass
        def wait(self, timeout=None): return 0
        def kill(self): pass

    monkeypatch.setattr(ollama.subprocess, "Popen", lambda *a, **k: ProcesoFalso())
    monkeypatch.setattr(ollama.shutil, "which", lambda n: "/x/ollama")
    monkeypatch.setattr(ollama, "disponible",
                        lambda url=ollama.URL, timeout=1.0: False)
    monkeypatch.setattr(ollama.time, "sleep", lambda s: None)
    tiempos = iter([0.0, 5.0, 10.0, 16.0, 17.0])
    monkeypatch.setattr(ollama.time, "monotonic", lambda: next(tiempos))
    with pytest.raises(PasoFallido, match="Ollama no responde"):
        ollama.asegurar_servidor("http://x", espera_max=15.0)


GB = 1024 ** 3


def test_listar_modelos_devuelve_nombre_y_tamano_ordenados(servidor_falso):
    _Falso.respuestas_get["/api/tags"] = (200, {"models": [
        {"name": "zeta:9b", "size": 7 * GB, "details": {"family": "qwen3"}},
        {"name": "alfa:latest", "size": 2 * GB},
    ]})
    modelos = ollama.listar_modelos(servidor_falso)
    assert [m.nombre for m in modelos] == ["alfa:latest", "zeta:9b"]
    assert modelos[1].tamano == 7 * GB


def test_listar_modelos_sin_servidor_es_lista_vacia():
    assert ollama.listar_modelos("http://127.0.0.1:1", timeout=0.2) == []


def test_memoria_para_modelos_es_tres_cuartos_de_la_ram():
    assert ollama.memoria_para_modelos(ram_bytes=36 * GB) == 27 * GB


def test_cabe_y_motivo():
    memoria = 27 * GB
    assert ollama.cabe(ollama.Modelo("chico", 10 * GB), memoria) is True
    assert ollama.cabe(ollama.Modelo("justo", 25 * GB), memoria) is True
    assert ollama.cabe(ollama.Modelo("grande", 26 * GB), memoria) is False  # + margen
    motivo = ollama.motivo_no_cabe(ollama.Modelo("grande", 30 * GB), memoria)
    assert "30" in motivo and "27" in motivo and "GB" in motivo


def test_pesado_y_motivo():
    memoria = 27 * GB  # Mac de 36 GB
    # gemma4:26b cabe, pero ocupa más de la mitad: pesado.
    gemma26 = ollama.Modelo("gemma4:26b", 18 * GB)
    assert ollama.cabe(gemma26, memoria) and ollama.pesado(gemma26, memoria)
    assert not ollama.pesado(ollama.Modelo("gemma4:12b", int(7.6 * GB)), memoria)
    assert not ollama.pesado(ollama.Modelo("qwen3.5:9b", int(6.6 * GB)), memoria)
    motivo = ollama.motivo_pesado(gemma26, memoria)
    assert "19,5" in motivo and "27" in motivo and "ralentizar" in motivo


def test_modelo_etiqueta_con_tamano():
    assert ollama.Modelo("qwen3.5:9b", int(6.6 * GB)).etiqueta == "qwen3.5:9b · 6,6 GB"
