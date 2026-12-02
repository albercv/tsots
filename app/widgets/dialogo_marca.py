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
    """Texto libre que se añade al prompt del caption SEO."""

    def __init__(self, texto_inicial: str = "", parent=None,
                 perfil: str = ""):
        super().__init__(parent)
        self.setWindowTitle(
            _("Contexto de marca · perfil «{perfil}»").format(perfil=perfil)
            if perfil else _("Contexto de marca"))
        self.resize(520, 320)
        layout = QVBoxLayout(self)
        ayuda = QLabel(
            _(
                "Quién eres, a quién hablas, tono y llamada a la acción "
                "habitual. Se envía al modelo con cada vídeo; los hashtags "
                "salen solo de lo que se dice en el vídeo."
            )
        )
        ayuda.setWordWrap(True)
        layout.addWidget(ayuda)
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(texto_inicial)
        self.editor.setPlaceholderText(
            _(
                "Ej.: Soy Alberto, consultor de IA para pymes (Evolve2Digital). "
                "Tono directo y cercano. CTA: sígueme para más."
            )
        )
        layout.addWidget(self.editor, 1)
        botones = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        layout.addWidget(botones)

    def texto(self) -> str:
        return self.editor.toPlainText().strip()
