from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, QUrl
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QGroupBox, QLabel,
)

from app.widgets.dialogo_reproceso import DialogoReproceso, preguntar_reproceso
from app.widgets.panel_opciones import PanelOpciones
from app.widgets.zona_drop import ZonaDrop
from videopipeline.config import PipelineConfig
from videopipeline.reproceso_plan import Consulta, Decisiones


def test_zona_drop_filtra_extensiones(qtbot):
    zona = ZonaDrop()
    qtbot.addWidget(zona)
    recibido = []
    zona.archivos_soltados.connect(recibido.extend)
    mime = QMimeData()
    mime.setUrls([
        QUrl.fromLocalFile("/v/bueno.MOV"),
        QUrl.fromLocalFile("/v/malo.txt"),
        QUrl.fromLocalFile("/v/otro.mp4"),
    ])
    zona._procesar_mime(mime)  # helper interno testeable
    assert recibido == [Path("/v/bueno.MOV"), Path("/v/otro.mp4")]


def test_panel_valores_defecto_construyen_config(qtbot, tmp_path):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    valores = panel.valores()
    config = PipelineConfig(video=tmp_path / "v.mp4", **valores)
    config.validar()
    assert (config.paso_audio, config.paso_silencios) == (True, True)
    assert config.modelo == "MossFormer2_SE_48K"
    assert config.margen == "0.2s"
    assert config.umbral == "4%"


def test_panel_modelo_sigue_a_tarea(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.combo_tarea.setCurrentText("Separación de hablantes")
    assert panel.valores()["tarea"] == "speech_separation"
    assert panel.valores()["modelo"] == "MossFormer2_SS_16K"


def test_panel_deshabilita_por_paso(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_audio.setChecked(False)
    assert not panel.combo_tarea.isEnabled()
    assert panel.check_audio.isEnabled()
    panel.check_audio.setChecked(True)
    panel.check_silencios.setChecked(False)
    assert panel.combo_tarea.isEnabled()
    assert not panel.campo_margen.isEnabled()


def test_panel_velocidad_solo_con_acelerar(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert not panel.spin_velocidad.isEnabled()
    panel.combo_silencios.setCurrentText("Acelerar")
    assert panel.spin_velocidad.isEnabled()
    assert panel.valores()["silencios"] == "acelerar"


def test_panel_aviso_checkpoint(qtbot, tmp_path, monkeypatch):
    from app.widgets import panel_opciones

    monkeypatch.setattr(panel_opciones, "CHECKPOINTS_DIR", tmp_path)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    # Ningún checkpoint en tmp_path → aviso visible
    assert not panel.aviso_modelo.isHidden() or panel.aviso_modelo.text() != ""
    (tmp_path / "MossFormer2_SE_48K").mkdir()
    panel._refrescar_aviso_modelo()
    assert panel.aviso_modelo.text() == ""


def test_panel_cargar_restaura(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"paso_audio": True, "paso_silencios": False, "margen": "0.5s",
                  "silencios": "acelerar", "velocidad_silencios": 8})
    valores = panel.valores()
    assert (valores["paso_audio"], valores["paso_silencios"]) == (True, False)
    assert valores["margen"] == "0.5s"
    assert valores["velocidad_silencios"] == 8


def test_panel_subtitulos_defecto_off_y_deshabilitado(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    valores = panel.valores()
    assert valores["subtitulos"] is False
    assert valores["diseno"] == "reels_bold"
    assert valores["posicion_subs"] == 75
    assert valores["idioma_subs"] == "es"
    assert valores["modelo_whisper"] == "turbo"
    assert not panel.combo_diseno.isEnabled()
    assert not panel.spin_posicion.isEnabled()


def test_panel_subtitulos_toggle_habilita(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(True)
    assert panel.combo_diseno.isEnabled()
    assert panel.spin_posicion.isEnabled()
    assert panel.valores()["subtitulos"] is True


def test_panel_subtitulos_mapeos(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(True)
    panel.combo_diseno.setCurrentText("Caja negra")
    panel.combo_idioma_subs.setCurrentText("Autodetectar")
    panel.combo_modelo_whisper.setCurrentText("medium (más preciso)")
    panel.spin_posicion.setValue(85)
    valores = panel.valores()
    assert valores["diseno"] == "caja"
    assert valores["idioma_subs"] == "auto"
    assert valores["modelo_whisper"] == "medium"
    assert valores["posicion_subs"] == 85


def test_panel_subtitulos_config_valida(qtbot, tmp_path):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(True)
    config = PipelineConfig(video=tmp_path / "v.mp4", **panel.valores())
    config.validar()


def test_panel_subtitulos_cargar_tolera_claves_ausentes(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"modo": "completo"})  # config vieja sin claves de subs
    assert panel.valores()["subtitulos"] is False
    panel.cargar({"subtitulos": True, "diseno": "caja", "posicion_subs": 90})
    valores = panel.valores()
    assert valores["subtitulos"] is True
    assert valores["diseno"] == "caja"
    assert valores["posicion_subs"] == 90


def test_panel_aviso_whisper(qtbot, tmp_path, monkeypatch):
    from app.widgets import panel_opciones

    from videopipeline import subtitles

    monkeypatch.setattr(panel_opciones, "WHISPER_CACHE_DIR", tmp_path)
    monkeypatch.setattr(subtitles, "usa_mlx", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(True)
    panel._refrescar_aviso_whisper()
    assert "1,6 GB" in panel.aviso_whisper.text()  # turbo por defecto
    (tmp_path / "models--mlx-community--whisper-large-v3-turbo").mkdir()
    panel._refrescar_aviso_whisper()
    assert panel.aviso_whisper.text() == ""


def test_panel_cargar_recalcula_aviso(qtbot, tmp_path, monkeypatch):
    from app.widgets import panel_opciones

    monkeypatch.setattr(panel_opciones, "WHISPER_CACHE_DIR", tmp_path)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"subtitulos": True, "modelo_whisper": "small"})
    assert panel.aviso_whisper.text() != ""  # sin caché → aviso visible tras cargar


def test_panel_slider_tamano(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.slider_tamano.minimum() == 50
    assert panel.slider_tamano.maximum() == 150
    assert panel.valores()["tamano_subs"] == 100
    panel.check_subtitulos.setChecked(True)
    panel.slider_tamano.setValue(130)
    assert panel.valores()["tamano_subs"] == 130
    assert panel.etiqueta_tamano.text() == "130 %"


def test_panel_slider_tamano_cargar_y_deshabilitado(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert not panel.slider_tamano.isEnabled()  # toggle off
    panel.cargar({"subtitulos": True, "tamano_subs": 80})
    assert panel.valores()["tamano_subs"] == 80
    assert panel.slider_tamano.isEnabled()


def test_panel_emite_opciones_subs_cambiadas(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    with qtbot.waitSignal(panel.opciones_subs_cambiadas, timeout=1000):
        panel.check_subtitulos.setChecked(True)
    with qtbot.waitSignal(panel.opciones_subs_cambiadas, timeout=1000):
        panel.slider_tamano.setValue(120)
    with qtbot.waitSignal(panel.opciones_subs_cambiadas, timeout=1000):
        panel.spin_posicion.setValue(80)
    with qtbot.waitSignal(panel.opciones_subs_cambiadas, timeout=1000):
        panel.combo_diseno.setCurrentText("Caja negra")


def test_dialogo_marca_devuelve_texto(qtbot):
    from app.widgets.dialogo_marca import DialogoMarca

    d = DialogoMarca("inicial")
    qtbot.addWidget(d)
    assert d.texto() == "inicial"
    d.editor.setPlainText("  Soy Alberto  ")
    assert d.texto() == "Soy Alberto"


def test_dialogo_marca_devuelve_el_cierre(qtbot):
    from app.widgets.dialogo_marca import DialogoMarca

    d = DialogoMarca("m", cierre="  Sígueme.  ")
    qtbot.addWidget(d)
    assert (d.texto(), d.texto_cierre()) == ("m", "Sígueme.")


def test_dialogo_marca_nombra_el_perfil(qtbot):
    from app.widgets.dialogo_marca import DialogoMarca

    assert DialogoMarca("x", perfil="six").windowTitle() == "Contexto de marca · perfil «six»"
    assert DialogoMarca("x").windowTitle() == "Contexto de marca"


def test_panel_caption_defecto_off_y_en_valores(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.valores()["caption_seo"] is False
    panel.check_caption.setChecked(True)
    assert panel.valores()["caption_seo"] is True
    PipelineConfig(video=Path("/v.mp4"), **panel.valores()).validar()


def test_casillas_blog_y_linkedin_por_separado(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert (panel.valores()["blog"], panel.valores()["linkedin"]) == (False, False)
    panel.check_linkedin.setChecked(True)
    assert (panel.valores()["blog"], panel.valores()["linkedin"]) == (False, True)
    PipelineConfig(video=Path("/v.mp4"), **panel.valores()).validar()
    panel.cargar({"blog": "true", "linkedin": "false"})
    assert panel.check_blog.isChecked() and not panel.check_linkedin.isChecked()


def test_casilla_antigua_blog_y_linkedin_marca_las_dos(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"difusion": "true"})
    assert panel.check_blog.isChecked() and panel.check_linkedin.isChecked()
    panel.cargar({"difusion": "false"})
    assert not panel.check_blog.isChecked() and not panel.check_linkedin.isChecked()


def test_panel_caption_cargar_desde_qsettings(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"caption_seo": "true"})
    assert panel.check_caption.isChecked()
    panel.cargar({"caption_seo": False})
    assert not panel.check_caption.isChecked()
    panel.cargar({})  # clave ausente → sigue como estaba
    assert not panel.check_caption.isChecked()


def test_panel_boton_marca_emite_senal(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    with qtbot.waitSignal(panel.editar_marca, timeout=1000):
        panel.boton_marca.click()


def _caption_ejemplo():
    from videopipeline.caption import Caption
    return Caption(titulo="Título X", caption="Cuerpo\ndos líneas",
                   hashtags=["#a", "#b"], palabras_clave=["k"])


def test_panel_caption_marcador_sin_datos_y_muestra_con_datos(qtbot):
    from app.widgets.panel_caption import PanelCaption

    panel = PanelCaption()
    qtbot.addWidget(panel)
    panel.show()
    qtbot.waitExposed(panel)
    # Sin caption no se oculta: enseña un marcador y conserva su alto.
    assert not panel.isHidden()
    assert panel.etiqueta_vacia.isVisible()
    assert not panel.etiqueta_titulo.isVisible()
    alto = panel.sizeHint().height()
    panel.mostrar(_caption_ejemplo())
    assert not panel.etiqueta_vacia.isVisible()
    assert panel.etiqueta_titulo.isVisible()
    assert panel.sizeHint().height() == alto
    panel.mostrar(None)
    assert panel.etiqueta_vacia.isVisible()
    panel.mostrar(_caption_ejemplo())
    assert panel.etiqueta_titulo.text() == "Título X"
    assert panel.texto_caption.toPlainText() == "Cuerpo\ndos líneas"
    assert panel.etiqueta_hashtags.text() == "#a #b"


def test_panel_caption_etiquetas_no_interpretan_html(qtbot):
    from PySide6.QtCore import Qt
    from app.widgets.panel_caption import PanelCaption
    from videopipeline.caption import Caption

    panel = PanelCaption()
    qtbot.addWidget(panel)
    panel.mostrar(Caption(titulo="<b>x</b>", caption="c", hashtags=["#a"],
                          palabras_clave=["k"]))
    assert panel.etiqueta_titulo.text() == "<b>x</b>"
    assert panel.etiqueta_titulo.textFormat() == Qt.TextFormat.PlainText
    assert panel.etiqueta_hashtags.textFormat() == Qt.TextFormat.PlainText


def test_panel_caption_copia_al_portapapeles(qtbot):
    from PySide6.QtWidgets import QApplication
    from app.widgets.panel_caption import PanelCaption

    panel = PanelCaption()
    qtbot.addWidget(panel)
    panel.mostrar(_caption_ejemplo())
    portapapeles = QApplication.clipboard()
    panel.boton_copiar_titulo.click()
    assert portapapeles.text() == "Título X"
    panel.boton_copiar_caption.click()
    assert portapapeles.text() == "Cuerpo\ndos líneas"
    panel.boton_copiar_hashtags.click()
    assert portapapeles.text() == "#a #b"
    panel.boton_copiar_todo.click()
    assert portapapeles.text() == "Título X\n\nCuerpo\ndos líneas\n\n#a #b\n"


def test_panel_caption_copiar_sin_datos_no_revienta(qtbot):
    from PySide6.QtWidgets import QApplication
    from app.widgets.panel_caption import PanelCaption

    panel = PanelCaption()
    qtbot.addWidget(panel)
    QApplication.clipboard().setText("intacto")
    panel.mostrar(None)
    for boton in (panel.boton_copiar_titulo, panel.boton_copiar_caption,
                  panel.boton_copiar_hashtags, panel.boton_copiar_todo):
        boton.click()  # no debe lanzar ni tocar el portapapeles
    assert QApplication.clipboard().text() == "intacto"


def _modelos():
    from videopipeline.ollama import Modelo
    GB = 1024 ** 3
    return [Modelo("chico:1b", 1 * GB), Modelo("grande:70b", 40 * GB),
            Modelo("medio:9b", 10 * GB)]


def test_panel_modelos_pobla_deshabilita_grandes_y_selecciona(qtbot):
    from PySide6.QtCore import Qt

    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.poblar_modelos(_modelos(), memoria=27 * 1024 ** 3, seleccionado="medio:9b")
    combo = panel.combo_modelo_caption
    assert [combo.itemData(i) for i in range(combo.count())] == [
        "chico:1b", "grande:70b", "medio:9b"
    ]
    assert combo.itemText(1).startswith("grande:70b")
    item_grande = combo.model().item(1)
    assert not (item_grande.flags() & Qt.ItemFlag.ItemIsEnabled)
    assert "GB" in item_grande.toolTip() and "27" in item_grande.toolTip()
    assert combo.model().item(0).flags() & Qt.ItemFlag.ItemIsEnabled
    assert panel.modelo_caption() == "medio:9b"


def test_panel_modelos_pesado_seleccionable_con_aviso(qtbot):
    from PySide6.QtCore import Qt
    from videopipeline.ollama import Modelo

    GB = 1024 ** 3
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    modelos = [Modelo("gemma4:12b", int(7.6 * GB)), Modelo("gemma4:26b", 18 * GB)]
    panel.poblar_modelos(modelos, memoria=27 * GB, seleccionado="gemma4:26b")
    combo = panel.combo_modelo_caption
    item_pesado = combo.model().item(1)
    assert item_pesado.flags() & Qt.ItemFlag.ItemIsEnabled
    assert "ralentizar" in item_pesado.toolTip()
    assert "ralentizar" in panel.aviso_modelos.text()
    combo.setCurrentIndex(0)  # uno ligero: el aviso desaparece
    assert panel.aviso_modelos.text() == ""
    combo.setCurrentIndex(1)
    assert "ralentizar" in panel.aviso_modelos.text()


def test_panel_modelos_sin_ollama_conserva_el_guardado(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.poblar_modelos([], memoria=27 * 1024 ** 3, seleccionado="qwen3.5:9b")
    assert panel.modelo_caption() == "qwen3.5:9b"
    assert "Ollama" in panel.aviso_modelos.text()


def test_panel_modelos_guardado_no_instalado_aparece_marcado(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.poblar_modelos(_modelos(), memoria=27 * 1024 ** 3, seleccionado="viejo:x")
    assert panel.modelo_caption() == "viejo:x"
    assert "no instalado" in panel.combo_modelo_caption.currentText()


def test_panel_modelos_cambio_emite_senal(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.poblar_modelos(_modelos(), memoria=27 * 1024 ** 3, seleccionado="chico:1b")
    with qtbot.waitSignal(panel.modelo_caption_cambiado, timeout=1000) as bloque:
        panel.combo_modelo_caption.setCurrentIndex(2)
    assert bloque.args == ["medio:9b"]
    with qtbot.waitSignal(panel.refrescar_modelos, timeout=1000):
        panel.boton_refrescar_modelos.click()


def test_panel_combos_funcionan_via_currentdata(qtbot):
    """Los combos con etiquetas traducibles guardan el valor interno en la
    `data` del ítem: los lookups deben ir por currentData(), no currentText()."""
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.combo_silencios.setCurrentIndex(
        panel.combo_silencios.findData("acelerar")
    )
    assert panel.valores()["silencios"] == "acelerar"
    panel.combo_diseno.setCurrentIndex(panel.combo_diseno.findData("caja"))
    assert panel.valores()["diseno"] == "caja"
    panel.combo_idioma_subs.setCurrentIndex(
        panel.combo_idioma_subs.findData("en")
    )
    assert panel.valores()["idioma_subs"] == "en"
    panel.combo_modelo_whisper.setCurrentIndex(
        panel.combo_modelo_whisper.findData("medium")
    )
    assert panel.valores()["modelo_whisper"] == "medium"
    panel.combo_tarea.setCurrentIndex(
        panel.combo_tarea.findData("speech_separation")
    )
    assert panel.valores()["tarea"] == "speech_separation"


def test_estado_trabajo_display_usa_traduccion(qtbot):
    """El valor mostrado en la cola pasa por _() (los valores del enum están
    marcados con N_ para su extracción, no traducidos de por sí)."""
    from PySide6.QtCore import Qt
    from app.queue_model import EstadoTrabajo, ModeloCola

    m = ModeloCola()
    m.anadir([(Path("/v/a.mp4"), None)])
    texto = m.data(m.index(0), Qt.ItemDataRole.DisplayRole)
    assert EstadoTrabajo.ESPERA.value in texto  # español = idioma fuente


def test_combo_diseno_ofrece_todos_los_estilos(qtbot):
    from videopipeline.config import DISENOS

    panel = PanelOpciones()
    qtbot.addWidget(panel)
    datos = [panel.combo_diseno.itemData(i) for i in range(panel.combo_diseno.count())]
    assert datos == list(DISENOS)


def test_etiquetas_de_estilo_traducidas_al_ingles():
    """Cada estilo tiene traducción en el catálogo inglés (puede coincidir)."""
    import re

    from app.widgets.panel_opciones import ETIQUETA_DISENO

    po = (Path(__file__).parent.parent / "locale/en/LC_MESSAGES/tsots.po").read_text(
        encoding="utf-8")
    traducidas = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', po, re.M))
    assert [e for e in ETIQUETA_DISENO if e not in traducidas] == []


def test_combo_whisper_ofrece_turbo_primero(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    datos = [panel.combo_modelo_whisper.itemData(i)
             for i in range(panel.combo_modelo_whisper.count())]
    assert datos[0] == "turbo"
    assert set(datos) == {"turbo", "small", "medium"}


# --- glosario de términos ----------------------------------------------------------

def test_dialogo_glosario_devuelve_texto_y_resumen(qtbot):
    from app.widgets.dialogo_glosario import DialogoGlosario

    d = DialogoGlosario("Claude Code = Cloud Code, Claus Code\nAnthropic")
    qtbot.addWidget(d)
    assert d.texto() == "Claude Code = Cloud Code, Claus Code\nAnthropic"
    assert "2" in d.resumen.text() and "2" in d.resumen.text().split("·")[1]
    d.editor.setPlainText("  TSOTS  ")
    assert d.texto() == "TSOTS"
    assert "1" in d.resumen.text()
    assert d.aviso.text() == ""


def test_dialogo_glosario_avisa_si_no_cabe_en_la_pista(qtbot):
    from app.widgets.dialogo_glosario import DialogoGlosario

    d = DialogoGlosario("\n".join(f"termino{i:03d}" for i in range(200)))
    qtbot.addWidget(d)
    assert d.aviso.text() != ""


def test_panel_boton_glosario_emite_senal(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(True)
    with qtbot.waitSignal(panel.editar_glosario, timeout=1000):
        panel.boton_glosario.click()


def test_panel_boton_glosario_activo_con_subtitulos_o_caption(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(False)
    panel.check_caption.setChecked(False)
    panel.check_titulo.setChecked(False)
    assert not panel.boton_glosario.isEnabled()
    panel.check_subtitulos.setChecked(True)
    assert panel.boton_glosario.isEnabled()
    panel.check_subtitulos.setChecked(False)
    panel.check_caption.setChecked(True)
    assert panel.boton_glosario.isEnabled()
    panel.check_caption.setChecked(False)
    panel.check_titulo.setChecked(True)
    assert panel.boton_glosario.isEnabled()


# --- título al inicio ---


def test_titulo_marcado_por_defecto_y_en_valores(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.check_titulo.isChecked()
    assert panel.valores()["titulo"] is True
    assert panel.secciones["subtitulos"].contenido.isAncestorOf(panel.check_titulo)


def test_cargar_titulo(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"titulo": "false"})
    assert not panel.check_titulo.isChecked()
    panel.cargar({})
    assert panel.check_titulo.isChecked()
    panel.cargar({"titulo": False})
    assert not panel.check_titulo.isChecked()
    assert panel.valores()["titulo"] is False
    panel.cargar({})
    assert panel.check_titulo.isChecked()


def test_titulo_sin_subtitulos_habilita_idioma_y_modelo(qtbot, tmp_path, monkeypatch):
    from app.widgets import panel_opciones

    monkeypatch.setattr(panel_opciones, "WHISPER_CACHE_DIR", tmp_path)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_subtitulos.setChecked(False)
    panel.check_titulo.setChecked(True)
    assert panel.combo_idioma_subs.isEnabled()
    assert panel.combo_modelo_whisper.isEnabled()
    assert not panel.combo_diseno.isEnabled()
    assert not panel.spin_posicion.isEnabled()
    assert not panel.slider_tamano.isEnabled()
    # Se transcribe igual: sin caché, el aviso de descarga de Whisper sigue.
    assert panel.aviso_whisper.text() != ""
    panel.check_titulo.setChecked(False)
    assert not panel.combo_idioma_subs.isEnabled()
    assert not panel.combo_modelo_whisper.isEnabled()
    assert panel.aviso_whisper.text() == ""


def test_titulo_no_es_un_paso(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    for casilla in panel._casillas_pasos().values():
        casilla.setChecked(False)
    assert panel.check_titulo.isChecked()
    assert panel.hay_pasos() is False
    assert panel.check_titulo not in panel._casillas_pasos().values()


# --- cabecera ---


def test_cabecera_carga_logo(qtbot):
    from app.widgets.cabecera import LADO_LOGO, Cabecera

    cabecera = Cabecera()
    qtbot.addWidget(cabecera)
    cabecera.show()
    pixmap = cabecera.logo.pixmap()
    assert not pixmap.isNull()
    assert cabecera.logo.isVisible()
    assert cabecera.logo.size().width() == LADO_LOGO
    assert cabecera.logo.size().height() == LADO_LOGO
    # Sin el margen transparente del icono: el cuadrado llega al borde.
    imagen = pixmap.toImage()
    assert imagen.pixelColor(1, imagen.height() // 2).alpha() == 255


def test_pixmap_logo_escala_con_dpr():
    from PySide6.QtGui import QImage

    from app.main import RUTA_ICONO
    from app.widgets.cabecera import pixmap_logo

    imagen = QImage(str(RUTA_ICONO))
    pixmap = pixmap_logo(imagen, 44, 2.0)
    assert pixmap.width() == 88 and pixmap.height() == 88
    assert pixmap.devicePixelRatio() == 2.0
    assert pixmap_logo(imagen, 44, 1.0).width() == 44


def test_cabecera_muestra_nombre_y_lema(qtbot):
    from app.widgets.cabecera import Cabecera

    cabecera = Cabecera()
    qtbot.addWidget(cabecera)
    assert cabecera.titulo.text() == "The Silence of the Shorts"
    assert cabecera.lema.text() == "Edita en silencio. Crea a lo grande."


def test_cabecera_sin_logo_no_falla(qtbot, tmp_path):
    from app.widgets.cabecera import Cabecera

    cabecera = Cabecera(ruta_logo=tmp_path / "no_existe.png")
    qtbot.addWidget(cabecera)
    cabecera.show()
    assert not cabecera.logo.isVisible()
    assert cabecera.titulo.isVisible()
    assert not cabecera.grab().isNull()


def test_cabecera_sigue_la_paleta(qtbot):
    """Sin colores fijos: el título se pinta con el WindowText de la paleta,
    así el modo oscuro de macOS funciona."""
    from PySide6.QtGui import QColor, QPalette

    from app.widgets.cabecera import Cabecera

    cabecera = Cabecera()
    qtbot.addWidget(cabecera)
    assert cabecera.styleSheet() == ""
    assert all(
        not hijo.styleSheet() for hijo in (cabecera.titulo, cabecera.lema)
    )
    oscura = QPalette(cabecera.palette())
    for grupo in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        oscura.setColor(grupo, QPalette.ColorRole.Window, QColor("#1e1e1e"))
        oscura.setColor(grupo, QPalette.ColorRole.WindowText, QColor("#ffffff"))
    cabecera.setPalette(oscura)
    cabecera.titulo.setAutoFillBackground(True)
    cabecera.show()
    imagen = cabecera.titulo.grab().toImage()
    mas_clara = max(
        QColor(imagen.pixel(x, y)).lightness()
        for x in range(imagen.width())
        for y in range(imagen.height())
    )
    assert mas_clara > 200


def test_cabecera_lema_traducible(qtbot, tmp_path):
    import subprocess

    from videopipeline import i18n

    from app.widgets.cabecera import Cabecera

    carpeta = tmp_path / "en" / "LC_MESSAGES"
    carpeta.mkdir(parents=True)
    po = carpeta / "tsots.po"
    po.write_text(
        'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n'
        'msgid "Edita en silencio. Crea a lo grande."\n'
        'msgstr "Edit quieter. Create louder."\n',
        encoding="utf-8",
    )
    subprocess.run(
        ["msgfmt", "-o", str(carpeta / "tsots.mo"), str(po)], check=True
    )
    i18n.instalar("en", dir_locale=tmp_path)
    cabecera = Cabecera()
    qtbot.addWidget(cabecera)
    assert cabecera.lema.text() == "Edit quieter. Create louder."
    assert cabecera.titulo.text() == "The Silence of the Shorts"


# --- secciones plegables (acordeón) ---


def _seccion_con_contenido(titulo="Sección", ancho=420):
    from PySide6.QtWidgets import QLabel, QVBoxLayout

    from app.widgets.seccion_plegable import SeccionPlegable

    seccion = SeccionPlegable(titulo)
    etiqueta = QLabel("contenido")
    etiqueta.setMinimumWidth(ancho)
    QVBoxLayout(seccion.contenido).addWidget(etiqueta)
    return seccion


def test_seccion_plegable_abre_y_cierra(qtbot):
    from PySide6.QtCore import Qt

    seccion = _seccion_con_contenido("Modo")
    qtbot.addWidget(seccion)
    assert seccion.cabecera.text() == "Modo"
    assert not seccion.esta_abierta()
    assert seccion.contenido.isHidden()
    assert seccion.cabecera.arrowType() == Qt.ArrowType.RightArrow
    seccion.expandir(True)
    assert seccion.esta_abierta()
    assert not seccion.contenido.isHidden()
    assert seccion.cabecera.arrowType() == Qt.ArrowType.DownArrow
    seccion.expandir(False)
    assert seccion.contenido.isHidden()
    assert seccion.cabecera.arrowType() == Qt.ArrowType.RightArrow


def test_seccion_plegable_ancho_cuenta_contenido_plegado(qtbot):
    """El ancho no salta al abrir: la sección plegada ya reserva el del
    contenido."""
    seccion = _seccion_con_contenido(ancho=420)
    qtbot.addWidget(seccion)
    assert seccion.contenido.isHidden()
    assert seccion.minimumSizeHint().width() >= 420
    alto_plegada = seccion.sizeHint().height()
    seccion.expandir(True)
    assert seccion.sizeHint().height() > alto_plegada


def test_acordeon_solo_una_abierta(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    from app.widgets.seccion_plegable import Acordeon

    contenedor = QWidget()
    qtbot.addWidget(contenedor)
    layout = QVBoxLayout(contenedor)
    a, b, c = (_seccion_con_contenido(t) for t in "ABC")
    acordeon = Acordeon(contenedor)
    for seccion in (a, b, c):
        layout.addWidget(seccion)
        acordeon.anadir(seccion)
    acordeon.abrir(a)
    contenedor.show()
    qtbot.waitExposed(contenedor)
    assert acordeon.abierta() is a
    qtbot.mouseClick(b.cabecera, Qt.MouseButton.LeftButton)
    assert acordeon.abierta() is b
    assert [s.esta_abierta() for s in (a, b, c)] == [False, True, False]
    assert a.contenido.isHidden() and not b.contenido.isHidden()
    # Pulsar la abierta no la pliega: siempre queda exactamente una.
    qtbot.mouseClick(b.cabecera, Qt.MouseButton.LeftButton)
    assert [s.esta_abierta() for s in (a, b, c)] == [False, True, False]


def test_panel_secciones_en_orden_y_audio_abierto(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert list(panel.secciones) == [
        "audio", "silencios", "subtitulos", "caption", "vertical", "shorts",
    ]
    assert [s.cabecera.text() for s in panel.secciones.values()] == [
        "✓ Limpieza de audio", "✓ Corte de silencios", "Subtítulos",
        "Caption SEO", "Formato vertical", "Shorts",
    ]
    assert panel.seccion_abierta() == "audio"
    assert [s.esta_abierta() for s in panel.secciones.values()] == [
        True, False, False, False, False, False,
    ]


def test_panel_clic_en_otra_seccion_cambia_la_abierta(qtbot):
    from PySide6.QtCore import Qt

    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.show()
    qtbot.waitExposed(panel)
    qtbot.mouseClick(panel.secciones["subtitulos"].cabecera,
                     Qt.MouseButton.LeftButton)
    assert panel.seccion_abierta() == "subtitulos"
    assert panel.secciones["audio"].contenido.isHidden()
    assert panel.check_subtitulos.isVisible()
    assert not panel.check_audio.isVisible()
    qtbot.mouseClick(panel.secciones["caption"].cabecera,
                     Qt.MouseButton.LeftButton)
    assert panel.seccion_abierta() == "caption"
    assert panel.secciones["subtitulos"].contenido.isHidden()


def test_panel_valores_no_dependen_de_la_seccion_abierta(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"modo": "solo_audio", "subtitulos": True,
                  "diseno": "caja", "caption_seo": True, "margen": "0.5s"})
    esperado = panel.valores()
    for clave in panel.secciones:
        panel.abrir_seccion(clave)
        assert panel.seccion_abierta() == clave
        assert panel.valores() == esperado
    assert (esperado["paso_audio"], esperado["paso_silencios"]) == (True, False)
    assert esperado["diseno"] == "caja"
    assert esperado["caption_seo"] is True


def test_panel_habilitados_no_tocan_cabeceras(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_audio.setChecked(False)
    assert not panel.combo_tarea.isEnabled()
    assert panel.secciones["audio"].cabecera.isEnabled()
    panel.check_audio.setChecked(True)
    panel.check_silencios.setChecked(False)
    assert not panel.campo_margen.isEnabled()
    assert panel.secciones["silencios"].cabecera.isEnabled()
    panel.check_subtitulos.setChecked(False)
    assert panel.secciones["subtitulos"].cabecera.isEnabled()


def test_panel_pasos_por_defecto(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    v = panel.valores()
    assert (v["paso_audio"], v["paso_silencios"], v["paso_vertical"]) == (
        True, True, False)
    assert (v["subtitulos"], v["caption_seo"], v["encuadre"]) == (
        False, False, "central")
    assert "modo" not in v
    assert panel.check_completo.checkState() == Qt.CheckState.PartiallyChecked
    assert panel.hay_pasos()


def test_panel_pipeline_completo_marca_y_desmarca_todo(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    casillas = (panel.check_audio, panel.check_silencios, panel.check_subtitulos,
                panel.check_caption, panel.check_vertical)
    panel.check_completo.click()
    assert all(c.isChecked() for c in casillas)
    assert panel.check_completo.checkState() == Qt.CheckState.Checked
    panel.check_completo.click()
    assert not any(c.isChecked() for c in casillas)
    assert panel.check_completo.checkState() == Qt.CheckState.Unchecked
    assert not panel.hay_pasos()


def test_panel_pasos_cambiados_se_emite(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    with qtbot.waitSignal(panel.pasos_cambiados, timeout=1000):
        panel.check_vertical.setChecked(True)


def test_panel_cabecera_marca_pasos_activos(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.secciones["audio"].cabecera.text().startswith("✓ ")
    assert not panel.secciones["vertical"].cabecera.text().startswith("✓ ")
    panel.check_vertical.setChecked(True)
    assert panel.secciones["vertical"].cabecera.text() == "✓ Formato vertical"
    panel.check_audio.setChecked(False)
    assert panel.secciones["audio"].cabecera.text() == "Limpieza de audio"


def test_panel_vertical_habilita_encuadre_y_aviso_cara(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert not panel.combo_encuadre.isEnabled()
    panel.check_vertical.setChecked(True)
    assert panel.combo_encuadre.isEnabled()
    panel.combo_encuadre.setCurrentIndex(panel.combo_encuadre.findData("cara"))
    assert panel.aviso_encuadre.text() != ""
    panel.combo_encuadre.setCurrentIndex(panel.combo_encuadre.findData("central"))
    assert panel.aviso_encuadre.text() == ""


def test_panel_cargar_modo_antiguo(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"modo": "solo_silencios"})
    v = panel.valores()
    assert (v["paso_audio"], v["paso_silencios"]) == (False, True)


def test_panel_cargar_no_restaura_vertical(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"paso_audio": "false", "paso_silencios": "true",
                  "paso_vertical": "true", "encuadre": "difuminado",
                  "modo": "completo"})
    v = panel.valores()
    assert (v["paso_audio"], v["paso_vertical"], v["encuadre"]) == (
        False, False, "difuminado")


def test_panel_vertical_config_valida(qtbot, tmp_path):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_vertical.setChecked(True)
    panel.combo_encuadre.setCurrentIndex(panel.combo_encuadre.findData("cara"))
    PipelineConfig(video=tmp_path / "a.mp4", **panel.valores()).validar()


def test_panel_encuadres_traducidos():
    """Cada encuadre tiene traducción en el catálogo inglés."""
    import re

    from app.widgets.panel_opciones import ETIQUETA_ENCUADRE

    po = (Path(__file__).parent.parent / "locale/en/LC_MESSAGES/tsots.po").read_text(
        encoding="utf-8")
    traducidas = dict(re.findall(r'^msgid "(.+)"\nmsgstr "(.+)"$', po, re.M))
    assert [e for e in ETIQUETA_ENCUADRE if e not in traducidas] == []


def test_seccion_shorts_valores_por_defecto(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.valores_shorts() == {
        "shorts_subtitulos": True, "shorts_banner": False, "shorts_banner_ruta": "",
        "shorts_encuadre": "cara", "shorts_al_procesar": False,
        "shorts_editar": False, "shorts_estilo": "divertido", "shorts_musica": False,
    }
    assert panel.check_shorts_subtitulos.text() == "Subtítulos"
    assert panel.check_shorts_al_procesar.text() == "Crear shorts al procesar"
    assert panel.boton_crear_shorts.text() == "Crear shorts"
    assert panel.combo_encuadre_shorts.count() == panel.combo_encuadre.count()
    # Propio: el del vertical se desactiva sin el paso vertical.
    assert not panel.combo_encuadre.isEnabled()
    assert panel.combo_encuadre_shorts.isEnabled()
    assert panel.check_shorts_banner.text() == "Banner"
    assert panel.boton_banner.text() == "Elegir imagen…"
    for control in (panel.check_shorts_subtitulos, panel.check_shorts_banner,
                    panel.boton_banner,
                    panel.check_shorts_al_procesar, panel.boton_crear_shorts):
        assert control.toolTip()


def test_cargar_restaura_shorts_menos_al_procesar(qtbot, tmp_path):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    banner = tmp_path / "banner.png"
    banner.write_bytes(b"png")
    panel.cargar({"shorts_subtitulos": "false", "shorts_banner": "true",
                  "shorts_banner_ruta": str(banner),
                  "shorts_encuadre": "barras", "shorts_al_procesar": "true"})
    assert panel.valores_shorts() == {
        "shorts_subtitulos": False, "shorts_banner": True, "shorts_banner_ruta": str(banner),
        "shorts_encuadre": "barras", "shorts_al_procesar": False,
        "shorts_editar": False, "shorts_estilo": "divertido", "shorts_musica": False,
    }
    assert panel.boton_banner.text() == "banner.png"
    panel.cargar({})  # ajustes de antes de los shorts: valores por defecto
    assert panel.valores_shorts() == {
        "shorts_subtitulos": True, "shorts_banner": False, "shorts_banner_ruta": "",
        "shorts_encuadre": "cara", "shorts_al_procesar": False,
        "shorts_editar": False, "shorts_estilo": "divertido", "shorts_musica": False,
    }


def test_banner_sin_imagen_la_pide(qtbot, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    pedidas = []
    elegida = ""
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        lambda *a: pedidas.append(a) or (elegida, ""))
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    # Una imagen guardada que ya no está no se marca ni abre el diálogo al cargar.
    panel.cargar({"shorts_banner": "true", "shorts_banner_ruta": str(tmp_path / "no.png")})
    assert not panel.check_shorts_banner.isChecked() and not pedidas
    panel.check_shorts_banner.setChecked(True)  # sin imagen: diálogo, cancelado
    assert len(pedidas) == 1 and not panel.check_shorts_banner.isChecked()
    elegida = str(tmp_path / "b.png")
    Path(elegida).write_bytes(b"png")
    panel.check_shorts_banner.setChecked(True)
    assert panel.check_shorts_banner.isChecked()
    assert panel.valores_shorts()["shorts_banner_ruta"] == elegida
    panel.check_shorts_banner.setChecked(False)
    panel.boton_banner.click()  # el botón también elige y marca
    assert len(pedidas) == 3 and panel.check_shorts_banner.isChecked()


def test_editar_y_estilo_se_guardan_y_restauran(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_editar_claude.setChecked(True)
    panel.combo_estilo_shorts.setCurrentIndex(panel.combo_estilo_shorts.findData("formal"))
    valores = panel.valores_shorts()
    assert (valores["shorts_editar"], valores["shorts_estilo"]) == (True, "formal")
    panel.cargar({})
    panel.cargar({"shorts_editar": "true", "shorts_estilo": "academico"})
    valores = panel.valores_shorts()
    assert (valores["shorts_editar"], valores["shorts_estilo"]) == (True, "academico")


def test_musica_apagada_por_defecto_y_se_restaura(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.check_musica_shorts.isEnabled() and panel.check_musica_shorts.toolTip()
    assert panel.valores_shorts()["shorts_musica"] is False
    panel.cargar({"shorts_musica": "true"})
    assert panel.valores_shorts()["shorts_musica"] is True
    panel.cargar({})  # ajustes de antes de la casilla: apagada
    assert panel.valores_shorts()["shorts_musica"] is False


def test_combo_estilo_activo_con_claude_aunque_no_se_marque_la_casilla(qtbot, monkeypatch):
    # El estilo también vale para «Editar con Claude…», sin editar al crear.
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.combo_estilo_shorts.isEnabled() is True
    assert panel.check_editar_claude.isChecked() is False
    assert panel.hay_claude() is True


def test_boton_editar_con_claude_emite_senal(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.boton_editar_con_claude.isEnabled() is False  # lo activa la ventana
    panel.boton_editar_con_claude.setEnabled(True)
    with qtbot.waitSignal(panel.editar_con_claude, timeout=1000):
        panel.boton_editar_con_claude.click()


def test_boton_editar_con_claude_explica_que_necesita_claude(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: False)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.hay_claude() is False
    assert "claude" in panel.boton_editar_con_claude.toolTip()


def test_sin_claude_casilla_desactivada(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: False)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.cargar({"shorts_editar": "true"})
    assert panel.check_editar_claude.isEnabled() is False
    assert panel.check_editar_claude.isChecked() is False
    assert "claude" in panel.check_editar_claude.toolTip()
    assert panel.combo_estilo_shorts.isEnabled() is False


def test_boton_crear_shorts_emite_senal(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    with qtbot.waitSignal(panel.crear_shorts, timeout=1000):
        panel.boton_crear_shorts.click()


def test_valores_sigue_siendo_un_pipeline_config(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_shorts_al_procesar.setChecked(True)
    PipelineConfig(video=Path("x.mp4"), **panel.valores())


def test_cabecera_shorts_marcada_al_procesar(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.secciones["shorts"].cabecera.text() == "Shorts"
    panel.check_shorts_al_procesar.setChecked(True)
    assert panel.secciones["shorts"].cabecera.text() == "✓ Shorts"
    panel.check_shorts_al_procesar.setChecked(False)
    assert panel.secciones["shorts"].cabecera.text() == "Shorts"


def test_shorts_no_cuentan_como_paso(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.check_completo.click()  # todo marcado
    panel.check_completo.click()  # todo desmarcado
    panel.check_shorts_al_procesar.setChecked(True)
    assert not panel.hay_pasos()
    assert panel.check_completo.checkState() == Qt.CheckState.Unchecked
    panel.check_completo.click()  # marca los pasos, no los shorts
    panel.check_shorts_al_procesar.setChecked(False)
    assert panel.check_completo.checkState() == Qt.CheckState.Checked


def test_panel_hay_pasos_cuenta_el_caption(qtbot):
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    for casilla in (panel.check_audio, panel.check_silencios):
        casilla.setChecked(False)
    assert not panel.hay_pasos()
    panel.check_caption.setChecked(True)  # «solo caption» es un trabajo válido
    assert panel.hay_pasos()


# --- diálogo de reproceso ---


def _consultas():
    """Dos vídeos con los mismos pasos hechos (a) y otros ajustes (b)."""
    hecho = Consulta("audio", "hecho", '"a" ya tiene la limpieza de audio.')
    cambios = Consulta("subtitulos", "otros_ajustes", '"a" ya tiene subtítulos.',
                       ("diseno: reels_bold → caja",))
    base = Consulta("silencios", "cambia_base", "Recortar cambia los tiempos.")
    bloqueado = Consulta("vertical", "bloqueado", "Arrastra el original.")
    return {
        "fa": ("a.mp4", [hecho, cambios, base, bloqueado]),
        "fb": ("b.mp4", [Consulta("audio", "hecho", '"b" ya tiene audio.'),
                         Consulta("caption", "hecho", '"b" ya tiene caption.')]),
    }


def test_dialogo_mantener_por_defecto(qtbot):
    dialogo = DialogoReproceso(_consultas(), {"fa"})
    qtbot.addWidget(dialogo)
    # Una casilla «Rehacer» por consulta de hecho u otros_ajustes; los avisos
    # de cambia_base y bloqueado no se pueden marcar.
    assert {id_: set(c) for id_, c in dialogo.casillas_rehacer.items()} == {
        "fa": {"audio", "subtitulos"}, "fb": {"audio", "caption"}}
    assert not any(c.isChecked() for cs in dialogo.casillas_rehacer.values()
                   for c in cs.values())
    assert set(dialogo.casillas_vertical) == {"fa"}  # solo si hay vertical
    assert not dialogo.casillas_vertical["fa"].isChecked()
    assert dialogo.decisiones() == {"fa": Decisiones(), "fb": Decisiones()}
    textos = " ".join(etiqueta.text() for etiqueta in dialogo.findChildren(QLabel))
    for esperado in ("ya tiene subtítulos", "diseno: reels_bold → caja",
                     "Recortar cambia", "Arrastra el original"):
        assert esperado in textos
    assert [g.title() for g in dialogo.findChildren(QGroupBox)] == [
        "a.mp4", "b.mp4"]  # un bloque por vídeo


def test_dialogo_rehacer_marca_decision(qtbot):
    dialogo = DialogoReproceso(_consultas(), {"fa"})
    qtbot.addWidget(dialogo)
    dialogo.casillas_rehacer["fa"]["audio"].setChecked(True)
    dialogo.casillas_rehacer["fa"]["subtitulos"].setChecked(True)
    dialogo.casillas_vertical["fa"].setChecked(True)
    dialogo.casillas_rehacer["fb"]["caption"].setChecked(True)
    assert dialogo.decisiones() == {
        "fa": Decisiones(frozenset({"audio", "subtitulos"}), True),
        "fb": Decisiones(frozenset({"caption"}), False)}


def test_dialogo_aplicar_a_todos(qtbot):
    dialogo = DialogoReproceso(_consultas(), {"fa", "fb"})
    qtbot.addWidget(dialogo)
    dialogo.casillas_rehacer["fa"]["audio"].setChecked(True)
    dialogo.casillas_rehacer["fa"]["subtitulos"].setChecked(True)  # fb no lo tiene
    dialogo.casillas_vertical["fa"].setChecked(True)
    dialogo.check_todos.setChecked(True)
    assert dialogo.decisiones() == {
        "fa": Decisiones(frozenset({"audio", "subtitulos"}), True),
        "fb": Decisiones(frozenset({"audio"}), True)}
    # Mientras está marcada, lo que cambia en el primero llega a los demás.
    dialogo.casillas_rehacer["fa"]["audio"].setChecked(False)
    assert dialogo.decisiones()["fb"].rehacer == frozenset()
    # Desmarcarla devuelve el control de cada vídeo.
    dialogo.check_todos.setChecked(False)
    dialogo.casillas_rehacer["fb"]["caption"].setChecked(True)
    assert dialogo.decisiones()["fb"].rehacer == frozenset({"caption"})


def test_dialogo_aplicar_a_todos_solo_con_varios_videos(qtbot):
    solo = {"fa": _consultas()["fa"]}
    dialogo = DialogoReproceso(solo, set())
    qtbot.addWidget(dialogo)
    assert dialogo.check_todos.isHidden()
    assert not dialogo.casillas_vertical  # sin vertical no hay casilla


def test_preguntar_reproceso_devuelve_decisiones_o_none(qtbot, monkeypatch):
    marcadas = {}

    def aceptar(dialogo):
        dialogo.casillas_rehacer["fa"]["audio"].setChecked(True)
        marcadas["procesar"] = dialogo.botones.button(
            QDialogButtonBox.StandardButton.Ok).text()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(DialogoReproceso, "exec", aceptar)
    decisiones = preguntar_reproceso(None, _consultas(), set())
    assert decisiones["fa"].rehacer == frozenset({"audio"})
    assert marcadas["procesar"] == "Procesar"
    monkeypatch.setattr(DialogoReproceso, "exec",
                        lambda dialogo: QDialog.DialogCode.Rejected)
    assert preguntar_reproceso(None, _consultas(), set()) is None


def test_panel_cada_valor_tiene_icono_de_ayuda(qtbot):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    from PySide6.QtTest import QTest

    from app.widgets.panel_opciones import AYUDAS

    panel = PanelOpciones()
    qtbot.addWidget(panel)
    panel.show()
    assert set(panel.iconos_info) == set(AYUDAS)
    assert len(AYUDAS) == 15
    for clave, icono in panel.iconos_info.items():
        assert hasattr(panel, clave)
        assert icono.titulo.strip() and len(icono.cuerpo.strip()) > 20, clave

    icono = panel.iconos_info["campo_umbral"]
    panel.abrir_seccion("silencios")
    assert not icono.tarjeta_visible()
    centro = QPointF(icono.rect().center())
    QApplication.sendEvent(icono, QEnterEvent(centro, centro, centro))
    assert icono.tarjeta_visible()
    QApplication.sendEvent(icono, QEvent(QEvent.Type.Leave))
    assert not icono.tarjeta_visible()
    QTest.mouseClick(icono, Qt.MouseButton.LeftButton)
    assert icono.tarjeta_visible()
    QTest.keyClick(icono, Qt.Key.Key_Escape)
    assert not icono.tarjeta_visible()
    QTest.keyClick(icono, Qt.Key.Key_Space)
    assert icono.tarjeta_visible()
    icono.ocultar()

    # Con el paso desactivado el control se apaga, pero su ayuda sigue activa.
    panel.check_silencios.setChecked(False)
    assert not panel.campo_umbral.isEnabled() and icono.isEnabled()


def _dialogo_pixabay(qtbot, monkeypatch, prueba):
    from app.widgets import dialogo_pixabay
    from app.widgets.dialogo_pixabay import DialogoPixabay

    monkeypatch.setattr(dialogo_pixabay.broll, "probar_clave", prueba)
    avisos = []
    monkeypatch.setattr(dialogo_pixabay.QMessageBox, "warning",
                        lambda *a, **k: avisos.append(a[2]))
    dialogo = DialogoPixabay()
    qtbot.addWidget(dialogo)
    return dialogo, avisos


def test_dialogo_pixabay_guarda_si_la_prueba_va_bien(qtbot, monkeypatch, llavero_falso):
    from app import credenciales

    dialogo, avisos = _dialogo_pixabay(qtbot, monkeypatch, lambda clave: clave == "buena")
    assert credenciales.hay_clave("pixabay") is False
    dialogo.campo_clave.setText("mala")
    dialogo.boton_guardar.click()
    assert credenciales.hay_clave("pixabay") is False and len(avisos) == 1
    dialogo.campo_clave.setText("buena")
    dialogo.boton_guardar.click()
    assert credenciales.hay_clave("pixabay") is True and len(avisos) == 1


def test_dialogo_pixabay_clave_con_caracteres_invalidos(qtbot, monkeypatch, llavero_falso):
    from app import credenciales

    dialogo, avisos = _dialogo_pixabay(qtbot, monkeypatch, lambda clave: True)
    dialogo.campo_clave.setText('con "comillas"')
    dialogo.boton_guardar.click()
    assert credenciales.hay_clave("pixabay") is False and len(avisos) == 1


def test_dialogo_pixabay_borra(qtbot, monkeypatch, llavero_falso):
    from app import credenciales

    credenciales.guardar("pixabay", "abc123")
    dialogo, _avisos = _dialogo_pixabay(qtbot, monkeypatch, lambda clave: True)
    assert dialogo.boton_borrar.isEnabled()
    dialogo.boton_borrar.click()
    assert credenciales.hay_clave("pixabay") is False
    assert not dialogo.boton_borrar.isEnabled()


def test_dialogo_pixabay_no_muestra_la_clave(qtbot, monkeypatch, llavero_falso):
    dialogo, _avisos = _dialogo_pixabay(qtbot, monkeypatch, lambda clave: True)
    dialogo.campo_clave.setText("secreta123")
    dialogo.boton_guardar.click()
    assert dialogo.campo_clave.text() == ""
    assert "secreta123" not in dialogo.estado.text()


def test_boton_pixabay_en_panel(qtbot, monkeypatch):
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: True)
    panel = PanelOpciones()
    qtbot.addWidget(panel)
    assert panel.boton_pixabay.isEnabled()
    with qtbot.waitSignal(panel.configurar_pixabay):
        panel.boton_pixabay.click()
    monkeypatch.setattr("app.widgets.panel_opciones.claude_disponible", lambda: False)
    otro = PanelOpciones()
    qtbot.addWidget(otro)
    assert not otro.boton_pixabay.isEnabled()
