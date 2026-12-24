"""PySide6 entry. Must not be imported by the AR engine."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from editor.main_window import MainWindow
from editor.theme import apply_theme
from framework.applog import get_logger, install_excepthook, setup_logging
from framework.i18n import load_settings, t
from framework.paths import demo_route_path


def run_preview_self_test() -> int:
    """Start in-process Qt Preview on the still frame and require a real image."""
    import time

    from framework.paths import demo_frame_path, log_dir
    from runtime.session import capture_busy

    setup_logging("editor")
    load_settings()
    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)
    window = MainWindow()
    window.show()
    app.processEvents()
    frame_path = demo_frame_path()
    if not frame_path.is_file():
        get_logger().error("preview self-test missing still frame: %s", frame_path)
        return 1
    index = window.source_box.findData("image")
    if index < 0:
        get_logger().error("preview self-test has no still-frame source")
        return 1
    window.source_box.setCurrentIndex(index)
    window.start_player()
    deadline = time.time() + 10
    image = None
    pixmap = None
    while time.time() < deadline:
        app.processEvents()
        window._pull_preview()
        pixmap = window.preview_label.pixmap()
        image = window.preview.sink.take()
        if pixmap is not None and not pixmap.isNull() and pixmap.width() > 32:
            break
        if image is not None and not image.isNull() and image.width() > 32:
            break
        time.sleep(0.03)
    running = window.preview.is_running()
    has_pixmap = pixmap is not None and not pixmap.isNull() and pixmap.width() > 32
    has_image = image is not None and not image.isNull() and image.width() > 32
    out = ""
    if "--preview-self-test-out" in sys.argv:
        idx = sys.argv.index("--preview-self-test-out")
        if idx + 1 < len(sys.argv):
            out = sys.argv[idx + 1]
    if not out:
        out = str(log_dir() / "preview_self_test.png")
    saved = False
    if has_pixmap:
        saved = bool(pixmap.save(out, "PNG"))
    elif has_image:
        saved = bool(image.save(out, "PNG"))
    window.stop_player()
    window.close()
    app.processEvents()
    if capture_busy():
        get_logger().error("preview self-test camera still busy")
        return 1
    if not running:
        get_logger().error("preview self-test runtime did not stay running")
        return 1
    if not (has_pixmap or has_image):
        get_logger().error("preview self-test produced no Qt frame")
        return 1
    if not saved:
        get_logger().error("preview self-test could not save frame: %s", out)
        return 1
    get_logger().info("editor preview self-test ok frame=%s", out)
    return 0


def run_self_test() -> int:
    from editor.scene_model import SceneDocument
    from runtime.session import capture_busy

    setup_logging("editor")
    load_settings()
    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)
    window = MainWindow()
    window.show()
    app.processEvents()
    route = demo_route_path()
    if not route.is_file():
        get_logger().error("self-test demo route missing: %s", route)
        return 1
    document = SceneDocument.load(route)
    if not document.nodes:
        return 1
    window._select_nav("scene")
    window._select_nav("logic")
    window._select_nav("game")
    app.processEvents()
    window.close()
    app.processEvents()
    if capture_busy():
        get_logger().error("self-test camera still busy")
        return 1
    get_logger().info("editor self-test ok")
    return 0


def main() -> None:
    install_excepthook("editor")
    if "--preview-self-test" in sys.argv:
        sys.exit(run_preview_self_test())
    if "--self-test" in sys.argv:
        sys.exit(run_self_test())
    load_settings()
    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)

    def _gui_hook(exc_type, exc, tb) -> None:
        get_logger().exception("unhandled UI exception", exc_info=(exc_type, exc, tb))
        QMessageBox.critical(None, t("app.title"), t("editor.crash", exc=exc))

    sys.excepthook = _gui_hook
    window = MainWindow()
    window.show()
    get_logger().info("editor window shown")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
