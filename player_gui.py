"""Standalone Qt Player. Uses the same RuntimeEngine as the CLI player."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from editor.preview_label import PreviewLabel
from editor.qt_preview import PreviewSession
from editor.theme import apply_theme
from framework.applog import get_logger, install_excepthook, setup_logging
from framework.i18n import diag_text, language, load_settings, set_language, t
from framework.paths import APP_VERSION, demo_frame_path, demo_route_path, projects_path, resolve_existing


class PlayerWindow(QMainWindow):
    def __init__(self, route: str = "", camera: int = 0, image: str = "") -> None:
        super().__init__()
        self.setWindowTitle(t("player.title", version=APP_VERSION))
        self.resize(1100, 720)
        self._route = route
        self._image = image
        self._lang_updating = False
        self.preview = PreviewSession(self)
        self.preview.failed.connect(self._on_failed)
        self.preview.state_changed.connect(self._on_state)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._pull)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        bar = QHBoxLayout()
        self.open_button = QPushButton()
        self.open_button.clicked.connect(self._open_route)
        bar.addWidget(self.open_button)
        self.source_box = QComboBox()
        self.source_box.addItem("", ("camera", 0))
        self.source_box.addItem("", ("camera", 1))
        self.source_box.addItem("", ("camera", 2))
        self.source_box.addItem("", ("image", 0))
        bar.addWidget(self.source_box)
        self.start_button = QPushButton()
        self.start_button.clicked.connect(self.start)
        bar.addWidget(self.start_button)
        self.stop_button = QPushButton()
        self.stop_button.clicked.connect(self.stop)
        bar.addWidget(self.stop_button)
        self.language_box = QComboBox()
        self.language_box.addItem(t("lang.ru"), "ru")
        self.language_box.addItem(t("lang.en"), "en")
        self.language_box.currentIndexChanged.connect(self._on_language)
        bar.addWidget(self.language_box)
        bar.addStretch(1)
        layout.addLayout(bar)
        self.route_label = QLabel()
        layout.addWidget(self.route_label)
        self.view = PreviewLabel()
        self.view.setMinimumHeight(480)
        self.view.setStyleSheet("background: #0B0B14; border: 1px solid #292940;")
        layout.addWidget(self.view, 1)
        self.diag = QLabel()
        self.diag.setWordWrap(True)
        self.diag.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.diag)
        self.retranslate_ui()
        self._refresh()
        if camera:
            index = self.source_box.findData(("camera", camera))
            if index >= 0:
                self.source_box.setCurrentIndex(index)
        if image:
            self.source_box.setCurrentIndex(self.source_box.findData(("image", 0)))
        if route:
            self.load_route(route)
        elif not self._route:
            self.route_label.setText(t("player.open_route_first"))

    def retranslate_ui(self) -> None:
        self._lang_updating = True
        try:
            self.setWindowTitle(t("player.title", version=APP_VERSION))
            self.open_button.setText(t("player.open"))
            self.source_box.setItemText(0, t("camera.live"))
            self.source_box.setItemText(1, t("camera.n", id=1))
            self.source_box.setItemText(2, t("camera.n", id=2))
            self.source_box.setItemText(3, t("camera.still"))
            self.start_button.setText(t("player.start"))
            self.stop_button.setText(t("player.stop"))
            index = self.language_box.findData(language())
            if index >= 0:
                self.language_box.setCurrentIndex(index)
            if not self._route:
                self.route_label.setText(t("player.open_route_first"))
            if not self.preview.is_running() and (self.view.pixmap() is None or self.view.pixmap().isNull()):
                self.view.setText(t("player.ready"))
            if not self.preview.is_running():
                self.diag.setText(t("player.runtime_stopped"))
        finally:
            self._lang_updating = False

    def _on_language(self) -> None:
        if self._lang_updating:
            return
        lang = str(self.language_box.currentData() or "ru")
        set_language(lang)
        self.retranslate_ui()

    def load_route(self, path: str) -> None:
        resolved = resolve_existing(path)
        self._route = str(resolved)
        self.route_label.setText(self._route)
        get_logger().info("player loaded route %s", self._route)

    def _open_route(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self,
            t("editor.open_route"),
            str(projects_path()),
            "YAML (*.yaml *.yml);;All files (*.*)",
        )
        if path:
            self.load_route(path)

    def start(self) -> None:
        if not self._route:
            demo = demo_route_path()
            if demo.is_file():
                self.load_route(str(demo))
        if not self._route:
            QMessageBox.warning(self, t("nav.player"), t("player.open_route_first"))
            return
        if self.preview.is_running():
            return
        kind, camera = self.source_box.currentData()
        image = ""
        if kind == "image":
            image = self._image or str(demo_frame_path())
            if not Path(image).is_file():
                QMessageBox.critical(self, t("nav.player"), t("player.still_missing", path=image))
                return
        get_logger().info("runtime start route=%s camera=%s image=%s", self._route, camera, image)
        self.preview.start(self._route, camera=int(camera), image=image)
        self._timer.start()
        self._refresh()

    def stop(self) -> None:
        self._timer.stop()
        self.preview.stop(wait=True)
        self.view.clear_frame(t("player.stopped"))
        get_logger().info("runtime stop")
        self._refresh()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.stop()
        super().closeEvent(event)

    def _pull(self) -> None:
        image = self.preview.sink.take()
        if image is not None and not image.isNull():
            self.view.set_frame(image)
        data = self.preview.poll_diagnostics()
        if data:
            self.diag.setText(diag_text(data))

    def _on_failed(self, message: str) -> None:
        get_logger().error("player runtime error: %s", message)
        self._timer.stop()
        self._refresh()
        QMessageBox.critical(self, t("nav.player"), message)

    def _on_state(self, state: str) -> None:
        if state == "ready":
            self._timer.stop()
        self._refresh()

    def _refresh(self) -> None:
        running = self.preview.is_running()
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)


def run_self_test(route: str, image: str = "", camera: int = 0, out: str = "") -> int:
    from runtime.engine import create_runtime
    from runtime.session import capture_busy

    setup_logging("player")
    engine, _loaded = create_runtime(route, camera=camera, image=image, owner="player-self-test")
    engine.start()
    frame = None
    detected: set[str] = set()
    for _ in range(8):
        frame = engine.tick()
        if engine.interaction is not None:
            detected = set(engine.interaction.world.detected)
        if detected:
            break
    overlay = ""
    score = 0
    if engine.interaction is not None:
        view = engine.interaction.view()
        overlay = str(view.get("text") or "")
        score = int(view.get("score") or 0)
    engine.stop()
    if frame is None:
        get_logger().error("self-test produced no frame")
        return 1
    if capture_busy():
        get_logger().error("self-test camera still busy")
        return 1
    if out:
        import cv2

        cv2.imwrite(out, frame)
        get_logger().info("self-test wrote %s", out)
    get_logger().info(
        "self-test ok detected=%s overlay=%s score=%s",
        sorted(detected),
        overlay,
        score,
    )
    return 0


def main(route: str = "", camera: int = 0, image: str = "", reload_settings: bool = True) -> None:
    install_excepthook("player")
    if reload_settings:
        load_settings()
    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)
    window = PlayerWindow(route=route, camera=camera, image=image)
    window.show()
    sys.exit(app.exec())
