"""Qt styles for AR Studio. Engine modules must not import this."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

UI_FONT_FAMILY = "Segoe UI"
_FONT_FILES = (
    "segoeui.ttf",
    "segoeuib.ttf",
    "segoeuii.ttf",
    "segoeuiz.ttf",
    "arial.ttf",
    "arialbd.ttf",
    "tahoma.ttf",
)

COLORS = {
    "background": "#080812",
    "main": "#0D0D1A",
    "panel": "#121225",
    "elevated": "#19192F",
    "primary": "#8B5CF6",
    "secondary": "#2563EB",
    "accent": "#22D3EE",
    "text": "#F8FAFC",
    "text_secondary": "#A1A1B5",
    "muted": "#71718A",
    "border": "#292940",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "error": "#EF4444",
}


def windows_fonts_dir() -> Path:
    windir = os.environ.get("WINDIR") or r"C:\Windows"
    return Path(windir) / "Fonts"


def register_ui_fonts() -> str:
    """Ensure glyphs exist even when Qt cannot see the system font catalog.

    Offscreen / CI platforms start with an empty QFontDatabase and render tofu
    boxes unless fonts are loaded from files.
    """
    global UI_FONT_FAMILY
    families = set(QFontDatabase.families())
    if "Segoe UI" in families:
        UI_FONT_FAMILY = "Segoe UI"
        return UI_FONT_FAMILY

    fonts_dir = windows_fonts_dir()
    loaded: list[str] = []
    for filename in _FONT_FILES:
        path = fonts_dir / filename
        if not path.is_file():
            continue
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id != -1:
            loaded.extend(QFontDatabase.applicationFontFamilies(font_id))

    families = set(QFontDatabase.families())
    for candidate in ("Segoe UI", "Arial", "Tahoma"):
        if candidate in families:
            UI_FONT_FAMILY = candidate
            return UI_FONT_FAMILY
    if loaded:
        UI_FONT_FAMILY = loaded[0]
        return UI_FONT_FAMILY
    UI_FONT_FAMILY = "Sans Serif"
    return UI_FONT_FAMILY


def stylesheet() -> str:
    c = COLORS
    font = UI_FONT_FAMILY
    return f"""
    QMainWindow, QWidget {{
        background: {c["background"]};
        color: {c["text"]};
        font-family: "{font}";
        font-size: 13px;
    }}
    QDockWidget {{
        titlebar-close-icon: none;
        titlebar-normal-icon: none;
    }}
    QDockWidget::title {{
        background: {c["panel"]};
        padding: 6px 10px;
        border-bottom: 1px solid {c["border"]};
    }}
    QSplitter::handle {{
        background: {c["border"]};
        width: 1px;
        height: 1px;
    }}
    QFrame#Sidebar {{
        background: {c["main"]};
        border-right: 1px solid {c["border"]};
    }}
    QFrame#TopBar {{
        background: {c["main"]};
        border-bottom: 1px solid {c["border"]};
    }}
    QLabel#Brand {{
        color: {c["text"]};
        font-weight: 600;
        font-size: 14px;
    }}
    QLabel#Muted {{
        color: {c["muted"]};
    }}
    QPushButton {{
        background: {c["elevated"]};
        color: {c["text"]};
        border: 1px solid {c["border"]};
        border-radius: 6px;
        padding: 7px 12px;
    }}
    QPushButton:hover {{
        border-color: {c["primary"]};
    }}
    QPushButton:pressed {{
        background: {c["panel"]};
    }}
    QPushButton:disabled {{
        color: {c["muted"]};
        border-color: {c["border"]};
    }}
    QPushButton#Primary {{
        background: {c["primary"]};
        border: none;
        color: {c["text"]};
        font-weight: 600;
    }}
    QPushButton#Primary:hover {{
        background: #7C4FE0;
    }}
    QPushButton#Danger {{
        background: {c["elevated"]};
        border: 1px solid {c["error"]};
    }}
    QPushButton#Nav {{
        text-align: left;
        padding: 8px 12px;
        border: none;
        border-radius: 6px;
        background: transparent;
        color: {c["text_secondary"]};
    }}
    QPushButton#Nav:hover {{
        background: {c["elevated"]};
        color: {c["text"]};
    }}
    QPushButton#Nav[active="true"] {{
        background: {c["elevated"]};
        color: {c["text"]};
        border-left: 3px solid {c["primary"]};
    }}
    QPushButton#Nav:disabled {{
        color: {c["muted"]};
        background: transparent;
    }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
        background: {c["panel"]};
        border: 1px solid {c["border"]};
        border-radius: 6px;
        padding: 6px 8px;
        color: {c["text"]};
        selection-background-color: {c["secondary"]};
    }}
    QGroupBox {{
        border: 1px solid {c["border"]};
        border-radius: 8px;
        margin-top: 12px;
        padding: 10px 8px 8px 8px;
        color: {c["text"]};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 4px;
        color: {c["text_secondary"]};
    }}
    QTreeWidget::item {{
        padding: 4px 6px;
    }}
    QTreeWidget::item:selected {{
        background: {c["elevated"]};
        color: {c["text"]};
    }}
    QListWidget, QPlainTextEdit, QTreeWidget {{
        background: {c["panel"]};
        border: 1px solid {c["border"]};
        border-radius: 8px;
        color: {c["text"]};
        outline: none;
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-bottom: 1px solid {c["border"]};
    }}
    QListWidget::item:selected {{
        background: {c["elevated"]};
        color: {c["text"]};
    }}
    QStatusBar {{
        background: {c["main"]};
        color: {c["muted"]};
        border-top: 1px solid {c["border"]};
    }}
    QComboBox {{
        background: {c["elevated"]};
        border: 1px solid {c["border"]};
        border-radius: 6px;
        padding: 6px 8px;
        color: {c["text"]};
    }}
    QCheckBox {{
        color: {c["text"]};
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {c["border"]};
        border-radius: 3px;
        background: {c["panel"]};
    }}
    QCheckBox::indicator:checked {{
        background: {c["primary"]};
        border-color: {c["primary"]};
    }}
    QComboBox QAbstractItemView {{
        background: {c["elevated"]};
        color: {c["text"]};
        selection-background-color: {c["secondary"]};
    }}
    """


def apply_theme(app: QApplication) -> str:
    family = register_ui_fonts()
    app.setStyle("Fusion")
    font = QFont(family, 10)
    app.setFont(font)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(COLORS["background"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(COLORS["panel"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(COLORS["elevated"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(COLORS["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(COLORS["secondary"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(COLORS["text"]))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet())
    return family
