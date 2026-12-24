from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from editor.game_editor import GameSystemsWidget
from editor.logic_editor import InteractionLogicWidget
from editor.preview_label import PreviewLabel
from editor.project_service import DEMO_ROUTE, point_rows
from editor.qt_preview import PreviewSession
from editor.scene_editor import SceneEditorWidget
from editor.scene_model import SceneDocument, SceneError
from editor.settings_page import SettingsPage
from framework.applog import get_logger
from framework.i18n import diag_text, language, set_language, t
from framework.package import export_package, missing_assets
from framework.paths import demo_frame_path, export_path, projects_path, source_root

ROOT = source_root()

NAV_ITEMS = (
    ("home", True),
    ("projects", True),
    ("scene", True),
    ("assets", False),
    ("tracking", False),
    ("logic", True),
    ("animation", False),
    ("game", True),
    ("player", True),
    ("settings", True),
)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(t("app.title"))
        self.resize(1320, 820)
        self.document = SceneDocument()
        self.preview = PreviewSession(self)
        self.preview.state_changed.connect(self._on_preview_state)
        self.preview.failed.connect(self._on_player_failed)
        self._preview_timer = QTimer(self)
        self._preview_timer.setInterval(33)
        self._preview_timer.timeout.connect(self._pull_preview)
        self._preview_size = (1280, 720)
        self._lang_updating = False

        shell = QWidget()
        self.setCentralWidget(shell)
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addWidget(self._build_topbar())
        right_layout.addWidget(self._build_workspace(), 1)
        layout.addWidget(right, 1)

        status = QStatusBar()
        self.setStatusBar(status)
        self.retranslate_ui()
        self._set_status(t("editor.status_open"))
        self._refresh_player_buttons()

        if DEMO_ROUTE.is_file():
            self.load_route_path(DEMO_ROUTE)

    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(248)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(6)
        self.brand_label = QLabel(t("app.title"))
        self.brand_label.setObjectName("Brand")
        layout.addWidget(self.brand_label)
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("Muted")
        layout.addWidget(self.subtitle_label)
        layout.addSpacing(12)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._nav_enabled: dict[str, bool] = {}
        for key, enabled in NAV_ITEMS:
            button = QPushButton()
            button.setObjectName("Nav")
            button.setEnabled(enabled)
            button.setProperty("active", "true" if key == "home" else "false")
            button.clicked.connect(lambda _checked=False, item=key: self._select_nav(item))
            layout.addWidget(button)
            self._nav_buttons[key] = button
            self._nav_enabled[key] = enabled
        layout.addStretch(1)
        return side

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(52)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 8, 16, 8)
        self.project_label = QLabel()
        self.project_label.setObjectName("Brand")
        layout.addWidget(self.project_label)
        layout.addStretch(1)
        self.language_box = QComboBox()
        self.language_box.addItem(t("lang.ru"), "ru")
        self.language_box.addItem(t("lang.en"), "en")
        self.language_box.currentIndexChanged.connect(self._on_language_box)
        layout.addWidget(self.language_box)
        self.save_button = QPushButton()
        self.save_button.clicked.connect(self.save_route)
        layout.addWidget(self.save_button)
        self.export_button = QPushButton()
        self.export_button.clicked.connect(self.export_project)
        layout.addWidget(self.export_button)
        self.source_box = QComboBox()
        self.source_box.addItem("", "camera:0")
        self.source_box.addItem("", "camera:1")
        self.source_box.addItem("", "camera:2")
        self.source_box.addItem("", "image")
        layout.addWidget(self.source_box)
        self.play_button = QPushButton()
        self.play_button.setObjectName("Primary")
        self.play_button.clicked.connect(self.start_player)
        layout.addWidget(self.play_button)
        self.stop_button = QPushButton()
        self.stop_button.setObjectName("Danger")
        self.stop_button.clicked.connect(self.stop_player)
        layout.addWidget(self.stop_button)
        return bar

    def _build_workspace(self) -> QWidget:
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_home_page())
        self.scene_page = SceneEditorWidget()
        self.scene_page.document_changed.connect(self._on_document_changed)
        self.scene_page.status_message.connect(self._set_status)
        self.scene_page.open_logic_requested.connect(lambda: self._select_nav("logic"))
        self.pages.addWidget(self.scene_page)
        self.logic_page = InteractionLogicWidget()
        self.logic_page.document_changed.connect(self._on_document_changed)
        self.logic_page.status_message.connect(self._set_status)
        self.pages.addWidget(self.logic_page)
        self.game_page = GameSystemsWidget()
        self.game_page.document_changed.connect(self._on_document_changed)
        self.game_page.status_message.connect(self._set_status)
        self.pages.addWidget(self.game_page)
        self.settings_page = SettingsPage()
        self.settings_page.language_changed.connect(self.apply_language)
        self.pages.addWidget(self.settings_page)
        return self.pages

    def _build_home_page(self) -> QWidget:
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(20, 16, 12, 16)
        self.home_title = QLabel()
        self.home_title.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
        left_layout.addWidget(self.home_title)
        self.home_hint = QLabel()
        self.home_hint.setObjectName("Muted")
        self.home_hint.setWordWrap(True)
        left_layout.addWidget(self.home_hint)

        actions = QHBoxLayout()
        self.open_btn = QPushButton()
        self.open_btn.clicked.connect(self.open_route_dialog)
        self.demo_btn = QPushButton()
        self.demo_btn.clicked.connect(lambda: self.load_route_path(DEMO_ROUTE))
        self.folder_btn = QPushButton()
        self.folder_btn.clicked.connect(self.open_package_dialog)
        actions.addWidget(self.open_btn)
        actions.addWidget(self.demo_btn)
        actions.addWidget(self.folder_btn)
        actions.addStretch(1)
        left_layout.addLayout(actions)

        self.route_points_label = QLabel()
        left_layout.addWidget(self.route_points_label)
        self.point_list = QListWidget()
        left_layout.addWidget(self.point_list, 1)

        self.task_label = QLabel()
        self.task_label.setObjectName("Muted")
        self.task_label.setWordWrap(True)
        left_layout.addWidget(self.task_label)
        self.point_list.currentRowChanged.connect(self._on_point_selected)

        log_panel = QWidget()
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(12, 16, 20, 16)
        self.preview_heading = QLabel()
        log_layout.addWidget(self.preview_heading)
        self.preview_label = PreviewLabel()
        self.preview_label.setObjectName("Muted")
        self.preview_label.setMinimumHeight(280)
        self.preview_label.setStyleSheet("background: #0B0B14; border: 1px solid #292940;")
        self.preview_label.mousePressEvent = self._on_preview_click  # type: ignore[method-assign]
        log_layout.addWidget(self.preview_label, 3)
        self.preview_diag = QLabel()
        self.preview_diag.setObjectName("Muted")
        self.preview_diag.setWordWrap(True)
        self.preview_diag.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        log_layout.addWidget(self.preview_diag)
        self.output_heading = QLabel()
        log_layout.addWidget(self.output_heading)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        log_layout.addWidget(self.log, 1)
        split.addWidget(left)
        split.addWidget(log_panel)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        return split

    def retranslate_ui(self) -> None:
        self._lang_updating = True
        try:
            self.brand_label.setText(t("app.title"))
            self.subtitle_label.setText(t("editor.subtitle"))
            for key, button in self._nav_buttons.items():
                button.setText(t(f"nav.{key}"))
                if not self._nav_enabled[key]:
                    button.setToolTip(t("nav.unavailable"))
                else:
                    button.setToolTip("")
            self.save_button.setText(t("editor.save"))
            self.export_button.setText(t("editor.export"))
            self.source_box.setItemText(0, t("camera.live"))
            self.source_box.setItemText(1, t("camera.n", id=1))
            self.source_box.setItemText(2, t("camera.n", id=2))
            self.source_box.setItemText(3, t("camera.still"))
            self.play_button.setText(t("editor.preview"))
            self.stop_button.setText(t("editor.stop"))
            index = self.language_box.findData(language())
            if index >= 0:
                self.language_box.setCurrentIndex(index)
            self.home_title.setText(t("nav.home"))
            self.home_hint.setText(t("editor.home_hint"))
            self.open_btn.setText(t("editor.open_yaml"))
            self.demo_btn.setText(t("editor.open_demo"))
            self.folder_btn.setText(t("editor.open_package"))
            self.route_points_label.setText(t("editor.route_points"))
            self.preview_heading.setText(t("editor.preview"))
            self.output_heading.setText(t("editor.output"))
            if not self.preview.is_running() and (
                self.preview_label.pixmap() is None or self.preview_label.pixmap().isNull()
            ):
                self.preview_label.setText(t("editor.preview_ready"))
            if not self.preview.is_running():
                self.preview_diag.setText(t("editor.runtime_idle"))
            if self.point_list.currentRow() < 0:
                self.task_label.setText(t("editor.select_point"))
            else:
                self._on_point_selected(self.point_list.currentRow())
            if self.document.path is None and not self.document.title:
                self.project_label.setText(t("editor.no_project"))
            else:
                self._sync_title()
            self.scene_page.retranslate_ui()
            self.logic_page.retranslate_ui()
            self.game_page.retranslate_ui()
            self.settings_page.retranslate_ui()
        finally:
            self._lang_updating = False

    def apply_language(self, lang: str) -> None:
        if lang == language():
            self.retranslate_ui()
            return
        set_language(lang)
        self.retranslate_ui()

    def _on_language_box(self) -> None:
        if self._lang_updating:
            return
        lang = str(self.language_box.currentData() or "ru")
        self.apply_language(lang)

    def _select_nav(self, key: str) -> None:
        for name, button in self._nav_buttons.items():
            button.setProperty("active", "true" if name == key else "false")
            button.style().unpolish(button)
            button.style().polish(button)
        if key == "projects":
            self.open_route_dialog()
            return
        if key == "player":
            self.pages.setCurrentIndex(0)
            self._append_log(t("editor.player_note"))
            return
        if key == "scene":
            self.pages.setCurrentIndex(1)
            self.scene_page.refresh()
            return
        if key == "logic":
            self.pages.setCurrentIndex(2)
            self.logic_page.set_document(self.document)
            return
        if key == "game":
            self.pages.setCurrentIndex(3)
            self.game_page.set_document(self.document)
            return
        if key == "settings":
            self.pages.setCurrentIndex(4)
            self.settings_page.retranslate_ui()
            self._set_status(t("settings.title"))
            return
        self.pages.setCurrentIndex(0)
        if self.document.path:
            self._set_status(str(self.document.path))

    def _confirm_discard(self) -> bool:
        if not self.document.dirty:
            return True
        result = QMessageBox.question(
            self,
            t("editor.unsaved_title"),
            t("editor.unsaved_text"),
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        return result == QMessageBox.StandardButton.Discard

    def open_route_dialog(self) -> None:
        if not self._confirm_discard():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self,
            t("editor.open_route"),
            str(projects_path()),
            "YAML (*.yaml *.yml);;All files (*.*)",
        )
        if path:
            self.load_route_path(path)

    def open_package_dialog(self) -> None:
        if not self._confirm_discard():
            return
        path = QFileDialog.getExistingDirectory(self, t("editor.open_package_title"), str(export_path()))
        if path:
            self.load_route_path(path)

    def load_route_path(self, path: str | Path) -> None:
        try:
            document = SceneDocument.load(path)
        except Exception as error:
            QMessageBox.critical(self, t("editor.open_fail"), str(error))
            self._set_status(t("editor.load_fail", error=error))
            return
        self.document = document
        self.scene_page.set_document(document)
        self.logic_page.set_document(document)
        self.game_page.set_document(document)
        self._refresh_home_points()
        self._sync_title()
        self._set_status(str(document.path))
        self._append_log(t("editor.opened", path=document.path))

    def save_route(self) -> None:
        path = self.document.path
        if path is None:
            chosen, _filter = QFileDialog.getSaveFileName(
                self,
                t("editor.save_route"),
                str(projects_path()),
                "YAML (*.yaml *.yml)",
            )
            if not chosen:
                return
            path = Path(chosen)
        try:
            saved = self.document.save(path)
        except SceneError as error:
            QMessageBox.warning(self, t("editor.save"), str(error))
            return
        except Exception as error:
            QMessageBox.critical(self, t("editor.save"), str(error))
            return
        self._refresh_home_points()
        self._sync_title()
        self._set_status(t("editor.saved", path=saved))
        self._append_log(t("editor.saved", path=saved))
        get_logger().info("saved route %s", saved)

    def export_project(self) -> None:
        if self.document.path is None:
            QMessageBox.warning(self, t("editor.export"), t("editor.export_need_save"))
            return
        if self.document.dirty:
            QMessageBox.information(self, t("editor.export"), t("editor.export_need_current"))
            return
        missing = missing_assets(self.document.path)
        if missing:
            QMessageBox.critical(self, t("editor.export"), t("editor.export_missing", items="\n".join(missing)))
            get_logger().error("export missing assets: %s", missing)
            return
        destination = QFileDialog.getExistingDirectory(self, t("editor.export_folder"), str(export_path()))
        if not destination:
            return
        try:
            import sys

            from editor.player_adapter import PLAYER_SCRIPT

            packed = export_package(self.document.path, destination, sys.executable, PLAYER_SCRIPT)
        except Exception as error:
            QMessageBox.critical(self, t("editor.export"), str(error))
            get_logger().error("export failed: %s", error)
            return
        self._set_status(t("editor.exported", path=packed))
        self._append_log(t("editor.exported", path=packed))
        get_logger().info("exported project %s", packed)

    def _refresh_home_points(self) -> None:
        route = {
            "title": self.document.title,
            "points": self.document.to_points(),
            "file": str(self.document.path) if self.document.path else "",
        }
        self.point_list.clear()
        for row in point_rows(route):
            item = QListWidgetItem(
                f"{row['marker_id']:02d}    {row['title']}    [{row['object']}]"
            )
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.point_list.addItem(item)
        if self.point_list.count():
            self.point_list.setCurrentRow(0)

    def _on_document_changed(self) -> None:
        self._sync_title()
        self._refresh_home_points()

    def _sync_title(self) -> None:
        name = self.document.title or t("editor.no_project")
        if self.document.dirty:
            name += " *"
        self.project_label.setText(name)
        self.setWindowTitle(f"{t('app.title')} — {name}")

    def _on_point_selected(self, row: int) -> None:
        item = self.point_list.item(row)
        if item is None:
            self.task_label.setText(t("editor.select_point"))
            return
        data = item.data(Qt.ItemDataRole.UserRole) or {}
        task = data.get("task") or t("editor.no_task")
        self.task_label.setText(f"{data.get('title', '')}: {task}")

    def start_player(self) -> None:
        if self.document.path is None:
            QMessageBox.warning(self, t("nav.player"), t("editor.need_route"))
            return
        if self.document.dirty:
            QMessageBox.information(
                self,
                t("nav.player"),
                t("editor.unsaved_preview"),
            )
        if self.preview.is_running():
            QMessageBox.warning(self, t("nav.player"), t("editor.preview_busy"))
            return
        source = str(self.source_box.currentData() or "camera:0")
        image = ""
        camera = 0
        if source == "image":
            image = str(demo_frame_path())
            if not Path(image).is_file():
                QMessageBox.critical(self, t("nav.player"), t("editor.still_missing", path=image))
                return
        elif source.startswith("camera:"):
            camera = int(source.split(":", 1)[1])
        self.pages.setCurrentIndex(0)
        get_logger().info("preview start camera=%s image=%s", camera, image)
        self.preview.start(str(self.document.path), camera=camera, image=image)
        self._preview_timer.start()
        self._refresh_player_buttons()

    def stop_player(self) -> None:
        self._preview_timer.stop()
        self.preview.stop(wait=True)
        self.preview_label.clear_frame(t("editor.preview_stopped"))
        self.preview_diag.setText(t("editor.runtime_idle"))
        self._refresh_player_buttons()

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._confirm_discard():
            event.ignore()
            return
        self._preview_timer.stop()
        self.preview.stop(wait=True)
        super().closeEvent(event)

    def _on_preview_state(self, state: str) -> None:
        self._refresh_player_buttons()
        self._set_status(t("editor.preview_state", state=state))
        if state == "ready":
            self._preview_timer.stop()

    def _pull_preview(self) -> None:
        image = self.preview.sink.take()
        if image is not None and not image.isNull():
            self._preview_size = (image.width(), image.height())
            self.preview_label.set_frame(image)
        data = self.preview.poll_diagnostics()
        if data:
            self.preview_diag.setText(diag_text(data))

    def _on_preview_click(self, event) -> None:
        pixmap = self.preview_label.pixmap()
        if pixmap is None or pixmap.isNull():
            return
        label_w = max(1, self.preview_label.width())
        label_h = max(1, self.preview_label.height())
        pix_w = pixmap.width()
        pix_h = pixmap.height()
        offset_x = (label_w - pix_w) / 2.0
        offset_y = (label_h - pix_h) / 2.0
        x = event.position().x() - offset_x
        y = event.position().y() - offset_y
        if x < 0 or y < 0 or x > pix_w or y > pix_h:
            return
        frame_w, frame_h = self._preview_size
        self.preview.handle_click(int(x * frame_w / pix_w), int(y * frame_h / pix_h))

    def _on_player_failed(self, message: str) -> None:
        self._preview_timer.stop()
        self._refresh_player_buttons()
        self.preview_label.setText(t("editor.preview_error", message=message))
        QMessageBox.critical(self, t("editor.preview"), message)
        self._set_status(message)
        self._append_log(message)

    def _refresh_player_buttons(self) -> None:
        running = self.preview.is_running()
        self.play_button.setEnabled(not running)
        self.stop_button.setEnabled(running)

    def _append_log(self, line: str) -> None:
        self.log.appendPlainText(line)

    def _set_status(self, text: str) -> None:
        self.statusBar().showMessage(text)
