"""File logging for Editor and Player. Logs stay out of PyInstaller temp dirs."""

from __future__ import annotations

import logging
import sys
import traceback
from pathlib import Path

from framework.paths import APP_VERSION, is_frozen, log_dir

_CONFIGURED: set[str] = set()


def log_file(app: str) -> Path:
    name = "editor.log" if app == "editor" else "player.log"
    return log_dir() / name


def setup_logging(app: str) -> logging.Logger:
    logger = logging.getLogger("arstudio")
    if app in _CONFIGURED:
        return logger
    logger.setLevel(logging.INFO)
    path = log_file(app)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    _CONFIGURED.add(app)
    from framework.paths import is_portable, log_dir as current_log_dir

    logger.info("startup app=%s version=%s frozen=%s executable=%s", app, APP_VERSION, is_frozen(), sys.executable)
    logger.info("log_dir=%s portable=%s", current_log_dir(), is_portable())
    logger.info("python=%s meipass=%s", sys.version.replace("\n", " "), getattr(sys, "_MEIPASS", ""))
    _log_runtime(logger)
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger("arstudio")


def install_excepthook(app: str) -> None:
    logger = setup_logging(app)

    def _hook(exc_type, exc, tb) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        logger.error("unhandled exception\n%s", text)
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook


def _log_runtime(logger: logging.Logger) -> None:
    try:
        import cv2

        logger.info("opencv=%s aruco=%s", cv2.__version__, hasattr(cv2, "aruco"))
        if hasattr(cv2, "aruco"):
            logger.info("aruco DICT_4X4_50=%s", hasattr(cv2.aruco, "DICT_4X4_50"))
    except Exception as error:
        logger.error("opencv initialization failed: %s", error)
