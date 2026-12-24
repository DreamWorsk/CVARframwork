"""Settings page: language switch. Theme stays the current Qt dark palette."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QVBoxLayout, QWidget

from framework.i18n import language, t


class SettingsPage(QWidget):
    language_changed = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._updating = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        self.title = QLabel()
        self.title.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
        layout.addWidget(self.title)
        self.hint = QLabel()
        self.hint.setObjectName("Muted")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        form = QFormLayout()
        self.language_box = QComboBox()
        self.language_box.addItem(t("lang.ru"), "ru")
        self.language_box.addItem(t("lang.en"), "en")
        self.language_box.currentIndexChanged.connect(self._on_language)
        form.addRow(t("settings.language"), self.language_box)
        self._form = form
        layout.addLayout(form)
        layout.addStretch(1)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self._updating = True
        try:
            self.title.setText(t("settings.title"))
            self.hint.setText(t("settings.hint"))
            label = self._form.labelForField(self.language_box)
            if label is not None:
                label.setText(t("settings.language"))
            index = self.language_box.findData(language())
            if index >= 0:
                self.language_box.setCurrentIndex(index)
        finally:
            self._updating = False

    def _on_language(self) -> None:
        if self._updating:
            return
        lang = str(self.language_box.currentData() or "ru")
        self.language_changed.emit(lang)
