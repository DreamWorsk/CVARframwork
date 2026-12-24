"""Preview surface that stays inside the layout when camera frames arrive."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget


class PreviewLabel(QLabel):
    """Shows the latest runtime frame without letting pixmap size drive the layout."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._frame: QImage | None = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setMinimumSize(160, 120)
        self.setScaledContents(False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(320, 240)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(160, 120)

    def frame_size(self) -> tuple[int, int]:
        if self._frame is None or self._frame.isNull():
            return (0, 0)
        return (self._frame.width(), self._frame.height())

    def set_frame(self, image: QImage | None) -> None:
        if image is None or image.isNull():
            self.clear_frame()
            return
        self._frame = image.copy()
        self._paint_frame()

    def clear_frame(self, text: str = "") -> None:
        self._frame = None
        self.setPixmap(QPixmap())
        if text:
            self.setText(text)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._paint_frame()

    def _paint_frame(self) -> None:
        if self._frame is None or self._frame.isNull():
            return
        target = self.contentsRect().size()
        if target.width() < 2 or target.height() < 2:
            return
        pixmap = QPixmap.fromImage(self._frame)
        self.setPixmap(
            pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
