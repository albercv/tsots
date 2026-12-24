from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from videopipeline import subtitles
from videopipeline.config import MODELOS_POR_TAREA, pasos_desde_modo
from videopipeline.edicion import claude_disponible
from videopipeline.i18n import N_, _
from videopipeline.ollama import (
    Modelo, cabe, motivo_no_cabe, motivo_pesado, pesado,
)

from .info import IconoInfo, etiqueta_con_info
from .seccion_plegable import Acordeon, SeccionPlegable

# clearvoice/app/widgets/panel_opciones.py → clearvoice/checkpoints
CHECKPOINTS_DIR = Path(__file__).resolve().parents[2] / "checkpoints"

WHISPER_CACHE_DIR = Path.home() / ".cache" / "huggingface" / "hub"

# Las claves son los msgid (N_ las marca para extracción); el combo se puebla
# con addItem(_(etiqueta), valor) — texto traducido, dato = valor interno.
ETIQUETA_TAREA = {
    N_("Mejora de voz"): "speech_enhancement",
    N_("Separación de hablantes"): "speech_separation",
    N_("Super-resolución"): "speech_super_resolution",
}

ETIQUETA_SILENCIOS = {N_("Cortar"): "cortar", N_("Acelerar"): "acelerar"}

ETIQUETA_DISENO = {
    N_("Reels Bold"): "reels_bold",
    N_("Reels Karaoke"): "reels_karaoke",
    N_("Caja negra"): "caja",
    N_("Impacto"): "impacto",
    N_("Amarillo"): "amarillo",
    N_("Karaoke verde"): "karaoke_verde",
    N_("Minimalista"): "minimal",
    N_("Caja blanca"): "caja_blanca",
}

# "Español" y "English" son nombres de idioma: no se traducen.
ETIQUETA_IDIOMA = {"Español": "es", N_("Autodetectar"): "auto", "English": "en"}

ETIQUETA_ENCUADRE = {
    N_("Recorte central"): "central",
    N_("Fondo difuminado (16:9)"): "difuminado",
    N_("Barras negras"): "barras",
    N_("Seguir la cara (4:3)"): "cara",
}

ETIQUETA_ESTILO = {
    N_("Divertido"): "divertido",
    N_("Formal"): "formal",
    N_("Académico"): "academico",
}

ETIQUETA_MODELO_WHISPER = {
    N_("turbo (recomendado)"): "turbo",
    N_("small (rápido)"): "small",
    N_("medium (más preciso)"): "medium",
}


# Sangría del contenido de cada sección (px lógicos), bajo el título.
MARGEN_CONTENIDO = 22

# Marca en la cabecera de las secciones cuyo paso está activo: con el acordeón
# solo se ve una abierta y así se sabe qué pasos van a correr.
MARCA_ACTIVO = "✓ "

# Ayuda de cada valor editable: clave = atributo del control → (título, cuerpo).
AYUDAS = {
    "combo_tarea": (
        N_("Tarea de audio"),
        N_("Qué hace el modelo con la voz.\n"
           "Mejora de voz: quita ruido y limpia la grabación (lo habitual).\n"
           "Separación de hablantes: aísla cada voz de una conversación.\n"
           "Super-resolución: reconstruye el agudo de un audio de poca calidad."),
    ),
    "combo_modelo": (
        N_("Modelo de audio"),
        N_("Red neuronal que hace la limpieza; la lista depende de la tarea.\n"
           "La cifra final (16K, 48K) es la frecuencia de muestreo: 48K "
           "conserva más agudos y es el modelo por defecto.\n"
           "Si no está descargado, se baja la primera vez que se usa."),
    ),
    "campo_margen": (
        N_("Margen"),
        N_("Audio que se conserva antes y después de cada tramo con voz para "
           "no cortar palabras. Por defecto 0.2s.\n"
           "Una pausa solo se corta si dura más de 2 × margen + 0,2 s, y de "
           "una pausa cortada queda más o menos 2 × margen.\n"
           "Más bajo: pausas más cortas entre frases, pero cortes más secos "
           "(0s se come consonantes). Más alto: más natural, menos recorte.\n"
           "Admite dos valores, «antes,después»: 0.05s,0.1s."),
    ),
    "campo_umbral": (
        N_("Umbral de silencio"),
        N_("Un fragmento cuenta como silencio si su volumen máximo queda por "
           "debajo de este % del nivel máximo posible (2 % ≈ −34 dBFS). Es "
           "absoluto, no relativo a tu vídeo.\n"
           "Más alto: corta más (respiraciones, finales de palabra suaves). "
           "Más bajo: corta menos.\n"
           "El corte se hace sobre el audio ya limpio, así que con la mejora "
           "activada suele bastar 2–3 %; por encima de 4–5 % puede comerse "
           "sílabas suaves. Por defecto 4 %."),
    ),
    "combo_silencios": (
        N_("Qué hacer con los silencios"),
        N_("Cortar: elimina los silencios del vídeo.\n"
           "Acelerar: no los quita, los reproduce más rápido (ver Velocidad) "
           "y el vídeo conserva su ritmo."),
    ),
    "spin_velocidad": (
        N_("Velocidad de los silencios"),
        N_("Factor de aceleración de los silencios cuando eliges Acelerar: "
           "4 significa que se reproducen 4 veces más rápido.\n"
           "Solo se usa con Acelerar; con Cortar no hace nada. Por defecto 4."),
    ),
    "combo_diseno": (
        N_("Diseño de los subtítulos"),
        N_("Estilo del texto quemado en el vídeo: fuente, color, contorno o "
           "caja de fondo y tamaño base.\n"
           "Los Karaoke resaltan cada palabra a medida que se dice."),
    ),
    "spin_posicion": (
        N_("Posición vertical"),
        N_("Altura a la que se apoyan los subtítulos, medida desde arriba del "
           "vídeo: 50 % es el centro y 95 % casi el borde inferior.\n"
           "Sube el valor para bajar el texto y viceversa. Por defecto 75 %."),
    ),
    "slider_tamano": (
        N_("Tamaño de los subtítulos"),
        N_("Escala el tamaño del texto respecto al del diseño elegido: 100 % "
           "es el tamaño original, de 50 % a 150 %.\n"
           "Si un subtítulo no cabe en el ancho, se reduce solo."),
    ),
    "combo_idioma_subs": (
        N_("Idioma hablado"),
        N_("Idioma del audio, para que Whisper transcriba bien.\n"
           "Autodetectar lo deduce de la grabación; si ya lo sabes, elegirlo "
           "evita errores en vídeos con poca voz o mezcla de idiomas.\n"
           "Lo usan los subtítulos y el título del inicio."),
    ),
    "combo_modelo_whisper": (
        N_("Modelo Whisper"),
        N_("Modelo que transcribe el audio.\n"
           "small: rápido y ligero (~500 MB). medium: más preciso (~1,5 GB). "
           "turbo: la mejor relación calidad/velocidad (~1,6 GB) y el "
           "recomendado.\n"
           "Se descarga la primera vez que se usa."),
    ),
    "combo_modelo_caption": (
        N_("Modelo del caption"),
        N_("Modelo local de Ollama que escribe el título, el caption, los "
           "hashtags y el título del inicio a partir de la transcripción.\n"
           "Uno más grande suele escribir mejor, pero tarda más y gasta más "
           "memoria; los que no caben en tu Mac salen deshabilitados."),
    ),
    "combo_encuadre": (
        N_("Encuadre vertical"),
        N_("Cómo se adapta un vídeo horizontal a 9:16.\n"
           "Recorte central: corta una franja del centro.\n"
           "Fondo difuminado: el vídeo entero sobre su propio fondo borroso.\n"
           "Barras negras: el vídeo entero con bandas negras.\n"
           "Seguir la cara: recorte 4:3 que sigue al hablante sobre fondo "
           "difuminado (más lento, analiza el vídeo)."),
    ),
    "combo_encuadre_shorts": (
        N_("Encuadre de los shorts"),
        N_("Igual que el encuadre del formato vertical, pero propio de los "
           "shorts.\n"
           "Recorte central, Fondo difuminado, Barras negras o Seguir la "
           "cara (por defecto; más lento porque analiza el vídeo)."),
    ),
    "combo_estilo_shorts": (
        N_("Estilo de la edición"),
        N_("Divertido: ritmo ágil, zooms y emojis.\n"
           "Formal: sobrio, sin adornos.\n"
           "Académico: claro y didáctico, con rótulos de apoyo.\n"
           "Claude (Sonnet) edita cada short en segundo plano al acabar el "
           "lote, con la cuenta que tengas iniciada en `claude`."),
    ),
}


def _como_bool(valor, defecto: bool) -> bool:
    """Booleano de QSettings: puede llegar como bool o como "true"/"1"."""
    if valor is None:
        return defecto
    if isinstance(valor, bool):
        return valor
    return str(valor).lower() in ("true", "1")


class PanelOpciones(QWidget):
    opciones_subs_cambiadas = Signal()
    editar_marca = Signal()
    editar_glosario = Signal()
    modelo_caption_cambiado = Signal(str)  # nombre del modelo elegido
    refrescar_modelos = Signal()
    seccion_abierta_cambiada = Signal(str)  # clave de la sección abierta
    pasos_cambiados = Signal()
    crear_shorts = Signal()
    publicar_shorts = Signal()
    editar_con_claude = Signal()
    configurar_pixabay = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        # Secciones plegables en acordeón: solo una abierta, Audio al arrancar.
        self.secciones: dict[str, SeccionPlegable] = {}
        self.iconos_info: dict[str, IconoInfo] = {}
        self._titulos: dict[str, str] = {}
        self._acordeon = Acordeon(self)
        self._acordeon.cambiada.connect(self._emitir_seccion_abierta)

        # Tres estados: todos los pasos, algunos o ninguno. Pulsarla marca
        # todos (o los desmarca si ya estaban todos).
        self.check_completo = QCheckBox(_("Pipeline completo"))
        self.check_completo.setTristate(True)
        self.check_completo.clicked.connect(self._marcar_todo)
        fila_completo = QHBoxLayout()
        fila_completo.setContentsMargins(8, 6, 4, 6)
        fila_completo.addWidget(self.check_completo)
        layout.addLayout(fila_completo)

        form_audio = self._seccion(
            "audio", _("Limpieza de audio"), QFormLayout
        )
        self.check_audio = QCheckBox(_("Mejorar audio"))
        self.check_audio.setChecked(True)
        form_audio.addRow(self.check_audio)
        self.combo_tarea = QComboBox()
        for etiqueta, valor in ETIQUETA_TAREA.items():
            self.combo_tarea.addItem(_(etiqueta), valor)
        self.combo_modelo = QComboBox()
        self.combo_tarea.currentIndexChanged.connect(self._repoblar_modelos)
        self.aviso_modelo = QLabel("")
        self.aviso_modelo.setStyleSheet("color: #b8860b;")
        self.aviso_modelo.setWordWrap(True)
        self.combo_modelo.currentTextChanged.connect(
            self._refrescar_aviso_modelo
        )
        form_audio.addRow(self._etiqueta(_("Tarea:"), "combo_tarea"), self.combo_tarea)
        form_audio.addRow(self._etiqueta(_("Modelo:"), "combo_modelo"), self.combo_modelo)
        form_audio.addRow("", self.aviso_modelo)
        self._repoblar_modelos()
        self._refrescar_aviso_modelo()

        form_sil = self._seccion(
            "silencios", _("Corte de silencios"), QFormLayout
        )
        self.check_silencios = QCheckBox(_("Recortar silencios"))
        self.check_silencios.setChecked(True)
        form_sil.addRow(self.check_silencios)
        self.campo_margen = QLineEdit("0.2s")
        self.campo_umbral = QLineEdit("4%")
        self.combo_silencios = QComboBox()
        for etiqueta, valor in ETIQUETA_SILENCIOS.items():
            self.combo_silencios.addItem(_(etiqueta), valor)
        self.spin_velocidad = QSpinBox()
        self.spin_velocidad.setRange(2, 99)
        self.spin_velocidad.setValue(4)
        self.combo_silencios.currentIndexChanged.connect(
            self._actualizar_habilitados
        )
        form_sil.addRow(self._etiqueta(_("Margen:"), "campo_margen"), self.campo_margen)
        form_sil.addRow(self._etiqueta(_("Umbral:"), "campo_umbral"), self.campo_umbral)
        form_sil.addRow(self._etiqueta(_("Silencios:"), "combo_silencios"), self.combo_silencios)
        form_sil.addRow(self._etiqueta(_("Velocidad:"), "spin_velocidad"), self.spin_velocidad)

        form_subs = self._seccion(
            "subtitulos", _("Subtítulos"), QFormLayout
        )
        self.check_subtitulos = QCheckBox(_("Añadir subtítulos"))
        # No es un paso: acompaña al vídeo que salga, con o sin subtítulos.
        self.check_titulo = QCheckBox(_("Título al inicio"))
        self.check_titulo.setToolTip(
            _(
                "Tres a cinco palabras clave arriba durante los 5 primeros "
                "segundos, escritas por el modelo del caption (Ollama) a "
                "partir de la transcripción."
            )
        )
        self.check_titulo.setChecked(True)
        self.combo_diseno = QComboBox()
        for etiqueta, valor in ETIQUETA_DISENO.items():
            self.combo_diseno.addItem(_(etiqueta), valor)
        self.spin_posicion = QSpinBox()
        self.spin_posicion.setRange(50, 95)
        self.spin_posicion.setValue(75)
        self.spin_posicion.setSuffix(" %")
        self.slider_tamano = QSlider(Qt.Orientation.Horizontal)
        self.slider_tamano.setRange(50, 150)
        self.slider_tamano.setValue(100)
        self.slider_tamano.setSingleStep(5)
        self.slider_tamano.setPageStep(10)
        self.etiqueta_tamano = QLabel("100 %")
        self.slider_tamano.valueChanged.connect(
            lambda v: self.etiqueta_tamano.setText(f"{v} %")
        )
        self.combo_idioma_subs = QComboBox()
        for etiqueta, valor in ETIQUETA_IDIOMA.items():
            self.combo_idioma_subs.addItem(_(etiqueta), valor)
        self.combo_modelo_whisper = QComboBox()
        for etiqueta, valor in ETIQUETA_MODELO_WHISPER.items():
            self.combo_modelo_whisper.addItem(_(etiqueta), valor)
        self.aviso_whisper = QLabel("")
        self.aviso_whisper.setStyleSheet("color: #b8860b;")
        self.aviso_whisper.setWordWrap(True)
        form_subs.addRow(self.check_subtitulos)
        form_subs.addRow(self.check_titulo)
        form_subs.addRow(self._etiqueta(_("Diseño:"), "combo_diseno"), self.combo_diseno)
        form_subs.addRow(
            self._etiqueta(_("Posición vertical:"), "spin_posicion"), self.spin_posicion)
        fila_tamano = QHBoxLayout()
        fila_tamano.addWidget(self.slider_tamano, 1)
        fila_tamano.addWidget(self.etiqueta_tamano)
        form_subs.addRow(self._etiqueta(_("Tamaño:"), "slider_tamano"), fila_tamano)
        form_subs.addRow(self._etiqueta(_("Idioma:"), "combo_idioma_subs"), self.combo_idioma_subs)
        self.boton_glosario = QPushButton(_("Términos…"))
        self.boton_glosario.setToolTip(
            _("Marcas y nombres propios que Whisper debe escribir bien.")
        )
        self.boton_glosario.clicked.connect(self.editar_glosario)
        form_subs.addRow(
            self._etiqueta(_("Modelo:"), "combo_modelo_whisper"), self.combo_modelo_whisper)
        form_subs.addRow("", self.aviso_whisper)
        # Fila propia: junto al combo ensancharía la columna de opciones.
        form_subs.addRow("", self.boton_glosario)
        self.check_subtitulos.toggled.connect(self._actualizar_subtitulos)
        self.check_titulo.toggled.connect(self._actualizar_subtitulos)
        self.combo_modelo_whisper.currentIndexChanged.connect(
            self._refrescar_aviso_whisper
        )
        self._actualizar_subtitulos()

        caption_layout = self._seccion(
            "caption", _("Caption SEO"), QVBoxLayout
        )
        fila_caption = QHBoxLayout()
        self.check_caption = QCheckBox(_("Título, caption y hashtags"))
        self.check_caption.setToolTip(
            _(
                "Genera nombre_limpio.md con un modelo local (Ollama) a partir "
                "de la transcripción."
            )
        )
        self.boton_marca = QPushButton(_("Marca…"))
        self.boton_marca.setToolTip(_("Contexto de marca que se añade al prompt."))
        self.boton_marca.clicked.connect(self.editar_marca)
        fila_caption.addWidget(self.check_caption, 1)
        fila_caption.addWidget(self.boton_marca)
        caption_layout.addLayout(fila_caption)
        self.check_blog = QCheckBox(_("Blog"))
        self.check_blog.setToolTip(
            _("Prepara un borrador para el blog de evolve2digital. Se hace una "
              "vez por vídeo.")
        )
        self.check_linkedin = QCheckBox(_("LinkedIn"))
        self.check_linkedin.setToolTip(
            _("Prepara un post de LinkedIn con portada, ideas clave y "
              "capturas del vídeo. Se hace una vez por vídeo.")
        )
        fila_difusion = QHBoxLayout()
        fila_difusion.addWidget(self.check_blog)
        fila_difusion.addWidget(self.check_linkedin)
        fila_difusion.addStretch(1)
        caption_layout.addLayout(fila_difusion)
        # El glosario sirve a subtítulos, caption y título: activo si hay alguno.
        self.check_subtitulos.toggled.connect(self._actualizar_glosario)
        self.check_caption.toggled.connect(self._actualizar_glosario)
        self.check_titulo.toggled.connect(self._actualizar_glosario)
        self._actualizar_glosario()
        # Selector de modelo: se rellena con los modelos instalados en Ollama
        # (poblar_modelos); los que no caben en memoria quedan deshabilitados.
        fila_modelo = QHBoxLayout()
        self.combo_modelo_caption = QComboBox()
        self.combo_modelo_caption.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.combo_modelo_caption.setMinimumContentsLength(18)
        self.boton_refrescar_modelos = QPushButton("↻")
        self.boton_refrescar_modelos.setToolTip(
            _("Volver a leer los modelos instalados en Ollama (tras un ollama pull).")
        )
        self.boton_refrescar_modelos.setFixedWidth(32)
        self.boton_refrescar_modelos.clicked.connect(self.refrescar_modelos)
        fila_modelo.addWidget(self._etiqueta(_("Modelo:"), "combo_modelo_caption"))
        fila_modelo.addWidget(self.combo_modelo_caption, 1)
        fila_modelo.addWidget(self.boton_refrescar_modelos)
        caption_layout.addLayout(fila_modelo)
        self.aviso_modelos = QLabel("")
        self.aviso_modelos.setStyleSheet("color: #b8860b;")
        self.aviso_modelos.setWordWrap(True)
        caption_layout.addWidget(self.aviso_modelos)
        self._hay_modelos = False
        self._modelos_pesados: dict[str, str] = {}
        self._modelos_no_caben = 0
        self.combo_modelo_caption.currentIndexChanged.connect(
            self._emitir_cambio_modelo
        )
        self.combo_modelo_caption.currentIndexChanged.connect(
            self._refrescar_aviso_modelos
        )

        form_vertical = self._seccion(
            "vertical", _("Formato vertical"), QFormLayout
        )
        self.check_vertical = QCheckBox(_("Convertir a vertical (9:16)"))
        self.check_vertical.setToolTip(
            _("Además del horizontal, guarda nombre_limpio_vertical.mp4 para "
              "Reels y TikTok (solo el vertical si no hay audio ni silencios).")
        )
        self.combo_encuadre = QComboBox()
        for etiqueta, valor in ETIQUETA_ENCUADRE.items():
            self.combo_encuadre.addItem(_(etiqueta), valor)
        self.aviso_encuadre = QLabel("")
        self.aviso_encuadre.setStyleSheet("color: #b8860b;")
        self.aviso_encuadre.setWordWrap(True)
        form_vertical.addRow(self.check_vertical)
        form_vertical.addRow(self._etiqueta(_("Encuadre:"), "combo_encuadre"), self.combo_encuadre)
        form_vertical.addRow("", self.aviso_encuadre)
        self.combo_encuadre.currentIndexChanged.connect(
            self._refrescar_aviso_encuadre
        )

        # Los shorts no son un paso (no están en `_casillas_pasos`): se lanzan
        # con su botón o, con la casilla, al final de cada procesado.
        form_shorts = self._seccion("shorts", _("Shorts"), QFormLayout)
        self.check_shorts_subtitulos = QCheckBox(_("Subtítulos"))
        self.check_shorts_subtitulos.setChecked(True)
        self.check_shorts_subtitulos.setToolTip(
            _("Con el estilo de la sección Subtítulos.")
        )
        self.check_shorts_banner = QCheckBox(_("Banner"))
        self.check_shorts_banner.setToolTip(
            _("Quema la imagen elegida a lo ancho, justo debajo de los "
              "subtítulos de cada short.")
        )
        self.check_shorts_banner.toggled.connect(self._al_marcar_banner)
        self.boton_banner = QPushButton()
        self.boton_banner.clicked.connect(self.elegir_banner)
        self._poner_banner("")
        fila_banner = QWidget()
        lay_banner = QHBoxLayout(fila_banner)
        lay_banner.setContentsMargins(0, 0, 0, 0)
        lay_banner.addWidget(self.check_shorts_banner)
        lay_banner.addWidget(self.boton_banner, 1)
        # Propio: el del vertical se desactiva sin el paso vertical.
        self.combo_encuadre_shorts = QComboBox()
        for etiqueta, valor in ETIQUETA_ENCUADRE.items():
            self.combo_encuadre_shorts.addItem(_(etiqueta), valor)
        self.combo_encuadre_shorts.setCurrentIndex(
            self.combo_encuadre_shorts.findData("cara")
        )
        self.check_editar_claude = QCheckBox(_("Editar con Claude"))
        self.combo_estilo_shorts = QComboBox()
        for etiqueta, valor in ETIQUETA_ESTILO.items():
            self.combo_estilo_shorts.addItem(_(etiqueta), valor)
        self._claude_disponible = claude_disponible()
        sin_claude = _("Necesita Claude Code instalado y con la sesión iniciada "
                       "(comando claude).")
        if not self._claude_disponible:
            self.check_editar_claude.setEnabled(False)
            self.check_editar_claude.setToolTip(sin_claude)
        else:
            self.check_editar_claude.setToolTip(
                _("Edita con Claude los shorts al crearlos y los vídeos "
                  "verticales al procesarlos."))
        # También es el estilo de «Editar con Claude…»: no depende de la casilla.
        self.combo_estilo_shorts.setEnabled(self._claude_disponible)
        self.check_musica_shorts = QCheckBox(_("Música de fondo"))
        self.check_musica_shorts.setToolTip(
            sin_claude if not self._claude_disponible else
            _("Añade música de fondo a los vídeos editados con Claude: tus pistas "
              "de ~/TSOTS/musica o, sin ellas, una sintetizada."))
        self.check_musica_shorts.setEnabled(self._claude_disponible)
        self.boton_pixabay = QPushButton(_("Pixabay…"))
        self.boton_pixabay.setToolTip(
            sin_claude if not self._claude_disponible else
            _("Guarda la clave gratuita de Pixabay que usa «Editar con Claude» "
              "para añadir B-roll."))
        self.boton_pixabay.setEnabled(self._claude_disponible)
        self.boton_pixabay.clicked.connect(self.configurar_pixabay)
        fila_estilo = QWidget()
        lay_estilo = QHBoxLayout(fila_estilo)
        lay_estilo.setContentsMargins(0, 0, 0, 0)
        lay_estilo.addWidget(self.combo_estilo_shorts, 1)
        lay_estilo.addWidget(self.boton_pixabay)
        self.boton_editar_con_claude = QPushButton(_("Editar con Claude…"))
        self.boton_editar_con_claude.setToolTip(
            sin_claude if not self._claude_disponible else
            _("Edita con Claude, en el estilo de arriba, los shorts ya creados del "
              "vídeo elegido o el propio vídeo si su final es vertical "
              "1080×1920. Los shorts usan el encuadre y los subtítulos de este "
              "panel; el vídeo, los que se guardaron con él. Cada "
              "short y cada vídeo es una ejecución de Claude, y los editados "
              "aparecen junto a los originales al cabo de unos minutos."))
        self.boton_editar_con_claude.setEnabled(False)
        self.boton_editar_con_claude.clicked.connect(self.editar_con_claude)
        self.check_shorts_al_procesar = QCheckBox(_("Crear shorts al procesar"))
        self.check_shorts_al_procesar.setToolTip(
            _("Al terminar de procesar cada vídeo, saca sus mejores trozos de "
              "1 a 3 minutos en vertical.")
        )
        self.boton_crear_shorts = QPushButton(_("Crear shorts"))
        self.boton_crear_shorts.setToolTip(
            _("Saca los shorts del vídeo elegido en la cola a una carpeta con "
              "su nombre, junto a sus salidas.")
        )
        self.boton_crear_shorts.clicked.connect(self.crear_shorts)
        self.boton_publicar_shorts = QPushButton(_("Publicar shorts…"))
        self.boton_publicar_shorts.setToolTip(
            _("Programa en redes los shorts ya creados del vídeo elegido, cada uno "
              "con su fecha."))
        self.boton_publicar_shorts.setEnabled(False)
        self.boton_publicar_shorts.clicked.connect(self.publicar_shorts)
        form_shorts.addRow(self.check_shorts_subtitulos)
        form_shorts.addRow(fila_banner)
        form_shorts.addRow(
            self._etiqueta(_("Encuadre:"), "combo_encuadre_shorts"), self.combo_encuadre_shorts)
        form_shorts.addRow(self.check_editar_claude)
        form_shorts.addRow(
            self._etiqueta(_("Estilo:"), "combo_estilo_shorts"), fila_estilo)
        form_shorts.addRow(self.check_musica_shorts)
        form_shorts.addRow(self.check_shorts_al_procesar)
        # Fila propia, como «Términos…»: junto al combo ensancharía la columna.
        form_shorts.addRow("", self.boton_crear_shorts)
        form_shorts.addRow("", self.boton_publicar_shorts)
        form_shorts.addRow("", self.boton_editar_con_claude)
        self.check_shorts_al_procesar.toggled.connect(self._actualizar_cabecera_shorts)

        for seccion in self.secciones.values():
            layout.addWidget(seccion)
            self._acordeon.anadir(seccion)
        layout.addStretch(1)

        self._grupo_audio = self.secciones["audio"].contenido
        self._grupo_silencios = self.secciones["silencios"].contenido
        for casilla in self._casillas_pasos().values():
            casilla.toggled.connect(self._actualizar_pasos)
        self._actualizar_pasos()

        self.check_subtitulos.toggled.connect(self._emitir_cambio_subs)
        self.combo_diseno.currentIndexChanged.connect(self._emitir_cambio_subs)
        self.spin_posicion.valueChanged.connect(self._emitir_cambio_subs)
        self.slider_tamano.valueChanged.connect(self._emitir_cambio_subs)

    def _etiqueta(self, texto: str, clave: str) -> QWidget:
        """Etiqueta de fila con su icono de ayuda (`iconos_info[clave]`)."""
        titulo, cuerpo = AYUDAS[clave]
        icono = IconoInfo(_(titulo), _(cuerpo))
        self.iconos_info[clave] = icono
        return etiqueta_con_info(texto, icono)

    def _seccion(self, clave: str, titulo: str, tipo_layout):
        """Crea la sección plegable `clave` y devuelve el layout de su contenido.

        Los controles van en `contenido`: la lógica de habilitados lo recorre
        entero sin tocar nunca la cabecera."""
        seccion = SeccionPlegable(titulo)
        self.secciones[clave] = seccion
        self._titulos[clave] = titulo
        layout = tipo_layout(seccion.contenido)
        # Sangría para alinear los controles con el título, tras la flecha.
        layout.setContentsMargins(MARGEN_CONTENIDO, 2, 4, 10)
        return layout

    def seccion_abierta(self) -> str:
        abierta = self._acordeon.abierta()
        return next(
            (clave for clave, s in self.secciones.items() if s is abierta), ""
        )

    def abrir_seccion(self, clave: str) -> None:
        self._acordeon.abrir(self.secciones[clave])

    def _emitir_seccion_abierta(self, *args) -> None:
        self.seccion_abierta_cambiada.emit(self.seccion_abierta())

    def _repoblar_modelos(self) -> None:
        tarea = self.combo_tarea.currentData()
        self.combo_modelo.clear()
        self.combo_modelo.addItems(MODELOS_POR_TAREA[tarea])

    def _refrescar_aviso_modelo(self) -> None:
        modelo = self.combo_modelo.currentText()
        if modelo and not (CHECKPOINTS_DIR / modelo).is_dir():
            self.aviso_modelo.setText(
                _("El modelo se descargará al primer uso.")
            )
        else:
            self.aviso_modelo.setText("")

    def _casillas_pasos(self) -> dict[str, QCheckBox]:
        """Casilla de cada paso, por la clave de su sección."""
        return {
            "audio": self.check_audio,
            "silencios": self.check_silencios,
            "subtitulos": self.check_subtitulos,
            "caption": self.check_caption,
            "vertical": self.check_vertical,
        }

    def hay_pasos(self) -> bool:
        """Hay algo que hacer. El caption solo vale: se pide sobre un vídeo ya procesado."""
        return any(c.isChecked() for c in self._casillas_pasos().values())

    def _marcar_todo(self, *args) -> None:
        casillas = self._casillas_pasos().values()
        marcar = not all(c.isChecked() for c in casillas)
        for casilla in casillas:
            casilla.setChecked(marcar)
        self._actualizar_pasos()

    def _actualizar_pasos(self, *args) -> None:
        casillas = self._casillas_pasos()
        for clave, casilla in casillas.items():
            self._marcar_cabecera(clave, casilla)
        marcadas = sum(c.isChecked() for c in casillas.values())
        estado = (
            Qt.CheckState.Checked if marcadas == len(casillas)
            else Qt.CheckState.Unchecked if marcadas == 0
            else Qt.CheckState.PartiallyChecked
        )
        self.check_completo.blockSignals(True)
        self.check_completo.setCheckState(estado)
        self.check_completo.blockSignals(False)
        self._actualizar_habilitados()
        self.pasos_cambiados.emit()

    def _marcar_cabecera(self, clave: str, casilla: QCheckBox) -> None:
        marca = MARCA_ACTIVO if casilla.isChecked() else ""
        self.secciones[clave].cabecera.setText(marca + self._titulos[clave])

    def hay_claude(self) -> bool:
        """Si se encontró el comando `claude` al crear el panel."""
        return self._claude_disponible

    def _actualizar_cabecera_shorts(self, *args) -> None:
        self._marcar_cabecera("shorts", self.check_shorts_al_procesar)

    def _actualizar_habilitados(self, *args) -> None:
        audio = self.check_audio.isChecked()
        for hijo in self._grupo_audio.findChildren(QWidget):
            if hijo is not self.check_audio and not hijo.property("ayuda"):
                hijo.setEnabled(audio)
        silencios = self.check_silencios.isChecked()
        for hijo in self._grupo_silencios.findChildren(QWidget):
            if hijo is not self.check_silencios and not hijo.property("ayuda"):
                hijo.setEnabled(silencios)
        if silencios:
            acelerar = self.combo_silencios.currentData() == "acelerar"
            self.spin_velocidad.setEnabled(acelerar)
        self.combo_encuadre.setEnabled(self.check_vertical.isChecked())
        self._refrescar_aviso_encuadre()

    def _refrescar_aviso_encuadre(self, *args) -> None:
        cara = (
            self.check_vertical.isChecked()
            and self.combo_encuadre.currentData() == "cara"
        )
        self.aviso_encuadre.setText(_("Más lento: analiza el vídeo.") if cara else "")

    def _actualizar_subtitulos(self, *args) -> None:
        activo = self.check_subtitulos.isChecked()
        for control in (
            self.combo_diseno, self.spin_posicion, self.slider_tamano,
        ):
            control.setEnabled(activo)
        # El título también transcribe: necesita idioma y modelo.
        transcribe = activo or self.check_titulo.isChecked()
        for control in (self.combo_idioma_subs, self.combo_modelo_whisper):
            control.setEnabled(transcribe)
        self._refrescar_aviso_whisper()

    def _actualizar_glosario(self, *args) -> None:
        self.boton_glosario.setEnabled(
            self.check_subtitulos.isChecked() or self.check_caption.isChecked()
            or self.check_titulo.isChecked()
        )

    def _emitir_cambio_subs(self, *args) -> None:
        self.opciones_subs_cambiadas.emit()

    def _refrescar_aviso_whisper(self, *args) -> None:
        if not (self.check_subtitulos.isChecked() or self.check_titulo.isChecked()):
            self.aviso_whisper.setText("")
            return
        modelo = self.combo_modelo_whisper.currentData()
        self.aviso_whisper.setText(
            "" if subtitles.modelo_en_cache(modelo, WHISPER_CACHE_DIR)
            else _("El modelo Whisper se descargará al primer uso ({tamano}).").format(
                tamano=subtitles.TAMANO_DESCARGA[modelo])
        )

    # --- selector de modelo de caption ---

    def poblar_modelos(self, modelos: list[Modelo], memoria: int,
                       seleccionado: str) -> None:
        """Rellena el desplegable con los modelos instalados.

        Los que no caben en `memoria` quedan deshabilitados con el motivo en
        el tooltip; los pesados se pueden elegir, pero con aviso. Si
        `seleccionado` no está instalado (o no hay lista), se añade marcado
        para no perder el ajuste guardado.
        """
        combo = self.combo_modelo_caption
        combo.blockSignals(True)
        combo.clear()
        self._hay_modelos = bool(modelos)
        self._modelos_pesados = {}
        self._modelos_no_caben = 0
        for modelo in modelos:
            combo.addItem(modelo.etiqueta, modelo.nombre)
            item = combo.model().item(combo.count() - 1)
            if not cabe(modelo, memoria):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                item.setToolTip(motivo_no_cabe(modelo, memoria))
                self._modelos_no_caben += 1
            elif pesado(modelo, memoria):
                motivo = motivo_pesado(modelo, memoria)
                item.setToolTip(motivo)
                self._modelos_pesados[modelo.nombre] = motivo
        if seleccionado and combo.findData(seleccionado) < 0:
            combo.insertItem(
                0, _("{modelo} (no instalado)").format(modelo=seleccionado),
                seleccionado,
            )
        combo.setCurrentIndex(max(0, combo.findData(seleccionado)))
        combo.blockSignals(False)
        if not modelos:
            self.aviso_modelos.setText(
                _(
                    "Ollama no responde: no se pueden listar los modelos. "
                    "Ábrelo y pulsa ↻."
                )
            )
        else:
            self._refrescar_aviso_modelos()

    def _refrescar_aviso_modelos(self, *args) -> None:
        if not self._hay_modelos:
            return  # el aviso de Ollama caído lo pone poblar_modelos
        avisos = []
        motivo = self._modelos_pesados.get(self.modelo_caption())
        if motivo:
            avisos.append(motivo)
        if self._modelos_no_caben:
            avisos.append(
                _("{n} modelo(s) no caben en memoria (ver tooltip).").format(
                    n=self._modelos_no_caben
                )
            )
        self.aviso_modelos.setText("\n".join(avisos))

    def modelo_caption(self) -> str:
        return str(self.combo_modelo_caption.currentData() or "")

    def _emitir_cambio_modelo(self, *args) -> None:
        modelo = self.modelo_caption()
        if modelo:
            self.modelo_caption_cambiado.emit(modelo)

    def valores(self) -> dict:
        return {
            "paso_audio": self.check_audio.isChecked(),
            "paso_silencios": self.check_silencios.isChecked(),
            "paso_vertical": self.check_vertical.isChecked(),
            "encuadre": self.combo_encuadre.currentData(),
            "tarea": self.combo_tarea.currentData(),
            "modelo": self.combo_modelo.currentText(),
            "margen": self.campo_margen.text().strip() or "0.2s",
            "umbral": self.campo_umbral.text().strip() or "4%",
            "silencios": self.combo_silencios.currentData(),
            "velocidad_silencios": self.spin_velocidad.value(),
            "subtitulos": self.check_subtitulos.isChecked(),
            "titulo": self.check_titulo.isChecked(),
            "diseno": self.combo_diseno.currentData(),
            "posicion_subs": self.spin_posicion.value(),
            "tamano_subs": self.slider_tamano.value(),
            "idioma_subs": self.combo_idioma_subs.currentData(),
            "modelo_whisper": self.combo_modelo_whisper.currentData(),
            "caption_seo": self.check_caption.isChecked(),
            "blog": self.check_blog.isChecked(),
            "linkedin": self.check_linkedin.isChecked(),
        }

    def _poner_banner(self, ruta: str) -> None:
        self._ruta_banner = ruta
        # Elidido: un nombre largo ensancharía todo el panel; la ruta va en el tooltip.
        self.boton_banner.setText(self.boton_banner.fontMetrics().elidedText(
            Path(ruta).name, Qt.TextElideMode.ElideMiddle, 200) if ruta
            else _("Elegir imagen…"))
        self.boton_banner.setToolTip(
            ruta or _("Una franja con fondo transparente, como un PNG de "
                      "1920 píxeles de ancho."))

    def elegir_banner(self) -> None:
        ruta, _filtro = QFileDialog.getOpenFileName(
            self, _("Imagen del banner"), self._ruta_banner,
            _("Imágenes ({extensiones})").format(extensiones="*.png *.jpg *.jpeg"))
        if ruta:
            self._poner_banner(ruta)
            self.check_shorts_banner.setChecked(True)

    def _al_marcar_banner(self, marcada: bool) -> None:
        # Sin imagen no hay banner: marcar la casilla la pide.
        if marcada and not Path(self._ruta_banner).is_file():
            self.elegir_banner()
            if not Path(self._ruta_banner).is_file():
                self.check_shorts_banner.setChecked(False)

    def valores_shorts(self) -> dict:
        """Aparte de `valores`, que se pasa entero a `PipelineConfig`."""
        return {
            "shorts_subtitulos": self.check_shorts_subtitulos.isChecked(),
            "shorts_banner": self.check_shorts_banner.isChecked(),
            "shorts_banner_ruta": self._ruta_banner,
            "shorts_encuadre": self.combo_encuadre_shorts.currentData(),
            "shorts_al_procesar": self.check_shorts_al_procesar.isChecked(),
            "shorts_editar": self.check_editar_claude.isChecked(),
            "shorts_estilo": self.combo_estilo_shorts.currentData(),
            "shorts_musica": self.check_musica_shorts.isChecked(),
        }

    def cargar(self, valores: dict) -> None:
        if "paso_audio" in valores or "paso_silencios" in valores:
            pasos = {
                "paso_audio": _como_bool(valores.get("paso_audio"), True),
                "paso_silencios": _como_bool(valores.get("paso_silencios"), True),
            }
        else:
            # Ajustes de una versión anterior: solo guardaban el modo.
            try:
                pasos = pasos_desde_modo(str(valores.get("modo", "completo")))
            except ValueError:
                pasos = pasos_desde_modo("completo")
        self.check_audio.setChecked(pasos["paso_audio"])
        self.check_silencios.setChecked(pasos["paso_silencios"])
        # El vertical es un paso ocasional: nunca se restaura; el encuadre sí.
        self.check_vertical.setChecked(False)
        indice = self.combo_encuadre.findData(valores.get("encuadre", "central"))
        if indice >= 0:
            self.combo_encuadre.setCurrentIndex(indice)
        tarea = valores.get("tarea", "speech_enhancement")
        indice = self.combo_tarea.findData(tarea)
        if indice >= 0:
            self.combo_tarea.setCurrentIndex(indice)
        modelo = valores.get("modelo")
        if modelo and modelo in MODELOS_POR_TAREA.get(tarea, []):
            self.combo_modelo.setCurrentText(modelo)
        if valores.get("margen"):
            self.campo_margen.setText(str(valores["margen"]))
        if valores.get("umbral"):
            self.campo_umbral.setText(str(valores["umbral"]))
        silencios = valores.get("silencios", "cortar")
        indice = self.combo_silencios.findData(silencios)
        if indice >= 0:
            self.combo_silencios.setCurrentIndex(indice)
        if valores.get("velocidad_silencios"):
            self.spin_velocidad.setValue(int(valores["velocidad_silencios"]))
        self.check_subtitulos.setChecked(
            str(valores.get("subtitulos", "")).lower() in ("true", "1")
            if not isinstance(valores.get("subtitulos"), bool)
            else valores.get("subtitulos", False)
        )
        self.check_titulo.setChecked(_como_bool(valores.get("titulo"), True))
        diseno = valores.get("diseno", "reels_bold")
        indice = self.combo_diseno.findData(diseno)
        if indice >= 0:
            self.combo_diseno.setCurrentIndex(indice)
        if valores.get("posicion_subs"):
            self.spin_posicion.setValue(int(valores["posicion_subs"]))
        if valores.get("tamano_subs"):
            self.slider_tamano.setValue(int(valores["tamano_subs"]))
        idioma = valores.get("idioma_subs", "es")
        indice = self.combo_idioma_subs.findData(idioma)
        if indice >= 0:
            self.combo_idioma_subs.setCurrentIndex(indice)
        modelo = valores.get("modelo_whisper", "turbo")
        indice = self.combo_modelo_whisper.findData(modelo)
        if indice >= 0:
            self.combo_modelo_whisper.setCurrentIndex(indice)
        if "caption_seo" in valores:
            valor = valores["caption_seo"]
            self.check_caption.setChecked(
                valor if isinstance(valor, bool)
                else str(valor).lower() in ("true", "1")
            )
        # «difusion»: la casilla única de antes, que hacía las dos cosas.
        for clave, casilla in (("blog", self.check_blog), ("linkedin", self.check_linkedin)):
            casilla.setChecked(_como_bool(valores.get(clave, valores.get("difusion")), False))
        self.check_shorts_subtitulos.setChecked(
            _como_bool(valores.get("shorts_subtitulos"), True))
        self._poner_banner(str(valores.get("shorts_banner_ruta") or ""))
        # Una imagen que ya no está no se marca: abriría el diálogo al arrancar.
        self.check_shorts_banner.setChecked(
            _como_bool(valores.get("shorts_banner"), False)
            and Path(self._ruta_banner).is_file())
        indice = self.combo_encuadre_shorts.findData(
            valores.get("shorts_encuadre", "cara"))
        if indice >= 0:
            self.combo_encuadre_shorts.setCurrentIndex(indice)
        self.check_editar_claude.setChecked(
            self._claude_disponible and _como_bool(valores.get("shorts_editar"), False))
        indice = self.combo_estilo_shorts.findData(valores.get("shorts_estilo", "divertido"))
        if indice >= 0:
            self.combo_estilo_shorts.setCurrentIndex(indice)
        self.check_musica_shorts.setChecked(_como_bool(valores.get("shorts_musica"), False))
        # Como el vertical, «al procesar» es ocasional: nunca se restaura.
        self.check_shorts_al_procesar.setChecked(False)
        self._actualizar_pasos()
        self._actualizar_subtitulos()
