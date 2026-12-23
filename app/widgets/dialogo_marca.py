from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

from videopipeline.i18n import _


class DialogoMarca(QDialog):
    """Contexto de marca (va al prompt) y cierre fijo de las publicaciones."""

    def __init__(self, texto_inicial: str = "", parent=None,
                 perfil: str = "", cierre: str = ""):
        super().__init__(parent)
        self.setWindowTitle(
            _("Contexto de marca · perfil «{perfil}»").format(perfil=perfil)
            if perfil else _("Contexto de marca"))
        self.resize(520, 320)
        layout = QVBoxLayout(self)
        ayuda = QLabel(
            _(
                "Quién eres y a quién hablas. Se envía al modelo para el "
                "título; los hashtags salen solo de lo que se dice en el vídeo."
            )
        )
        ayuda.setWordWrap(True)
        layout.addWidget(ayuda)
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(texto_inicial)
        self.editor.setPlaceholderText(
            _(
                "Ej.: Soy Alberto, consultor de IA para pymes (Evolve2Digital). "
                "Tono directo y cercano."
            )
        )
        layout.addWidget(self.editor, 1)
        ayuda_cierre = QLabel(
            _("Cierre: se pega tal cual al final del caption y del post de LinkedIn.")
        )
        ayuda_cierre.setWordWrap(True)
        layout.addWidget(ayuda_cierre)
        self.editor_cierre = QPlainTextEdit()
        self.editor_cierre.setPlainText(cierre)
        layout.addWidget(self.editor_cierre, 1)
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)

    def texto(self) -> str:
        return self.editor.toPlainText().strip()

    def texto_cierre(self) -> str:
        return self.editor_cierre.toPlainText().strip()
