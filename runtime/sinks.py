"""Presentation sinks. Runtime does not own windows. Qt sink comes later."""

from __future__ import annotations

from typing import Protocol

import cv2
import numpy as np


class FrameSink(Protocol):
    def present(self, frame: np.ndarray) -> bool:
        """Show a frame. Return False when the user wants to quit."""

    def close(self) -> None:
        ...


class OpenCVWindowSink:
    """CLI / legacy player window. Not used by the Qt editor in Phase 3."""

    def __init__(self, title: str, width: int = 1280, height: int = 720) -> None:
        self.title = title
        self.width = width
        self.height = height
        self._open = False
        self._click_handler = None

    def set_click_handler(self, handler) -> None:
        self._click_handler = handler

    def present(self, frame: np.ndarray) -> bool:
        if not self._open:
            cv2.namedWindow(self.title, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.title, self.width, self.height)
            cv2.setMouseCallback(self.title, self._on_mouse)
            self._open = True
        cv2.imshow(self.title, frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            return False
        try:
            if cv2.getWindowProperty(self.title, cv2.WND_PROP_VISIBLE) < 1:
                return False
        except cv2.error:
            return False
        return True

    def _on_mouse(self, event: int, x: int, y: int, _flags: int, _param) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and self._click_handler is not None:
            self._click_handler(x, y)

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        try:
            cv2.destroyWindow(self.title)
        except cv2.error:
            pass
