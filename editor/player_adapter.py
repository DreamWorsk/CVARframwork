"""Launch the existing CLI player as a child process. No engine imports."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from framework.paths import application_path, is_frozen, source_root

ROOT = source_root()
PLAYER_SCRIPT = ROOT / "player.py"


def player_executable() -> Path | None:
    candidates = [
        application_path() / "ARStudioPlayer.exe",
        application_path().parent / "Player" / "ARStudioPlayer.exe",
        application_path().parent / "ARStudioPlayer" / "ARStudioPlayer.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def build_player_command(
    route_path: str,
    *,
    camera: int = 0,
    image: str = "",
    lang: str = "",
) -> list[str]:
    frozen_player = player_executable() if is_frozen() else None
    if frozen_player is not None:
        command = [str(frozen_player), str(route_path), "--cli"]
    else:
        command = [sys.executable, str(PLAYER_SCRIPT), str(route_path)]
    if image:
        command.extend(["--image", image])
    else:
        command.extend(["--camera", str(camera)])
    if lang:
        command.extend(["--lang", lang])
    return command


class PlayerAdapter(QObject):
    """One player process at a time. Does not open a second camera while running."""

    started = Signal(str)
    stopped = Signal(int)
    failed = Signal(str)
    log_line = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process = QProcess(self)
        self._process.setWorkingDirectory(str(application_path() if is_frozen() else ROOT))
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.started.connect(self._on_started)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._process.readyReadStandardOutput.connect(self._on_output)
        self._route = ""

    def is_running(self) -> bool:
        return self._process.state() != QProcess.ProcessState.NotRunning

    def start(self, route_path: str, *, camera: int = 0, image: str = "", lang: str = "") -> None:
        if self.is_running():
            self.failed.emit("Player already running. Stop it before starting another camera session.")
            return
        from runtime.session import capture_busy

        if capture_busy():
            self.failed.emit("In-process runtime already holds the camera.")
            return
        if not is_frozen() and not PLAYER_SCRIPT.is_file():
            self.failed.emit(f"player.py not found: {PLAYER_SCRIPT}")
            return
        if is_frozen() and player_executable() is None:
            self.failed.emit("ARStudioPlayer.exe not found next to the editor.")
            return
        self._route = route_path
        command = build_player_command(route_path, camera=camera, image=image, lang=lang)
        self._process.setProgram(command[0])
        self._process.setArguments(command[1:])
        self._process.start()

    def stop(self, wait: bool = False) -> None:
        if not self.is_running():
            return
        self._process.terminate()
        if wait:
            if not self._process.waitForFinished(3000):
                self._process.kill()
                self._process.waitForFinished(2000)
            return
        QTimer.singleShot(3000, self._kill_if_running)

    def _kill_if_running(self) -> None:
        if self.is_running():
            self._process.kill()

    def _on_started(self) -> None:
        self.started.emit(self._route)
        self.log_line.emit(f"Player started: {self._route}")

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self.log_line.emit(f"Player stopped (code {exit_code}). Camera released.")
        self.stopped.emit(exit_code)

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.Crashed:
            return
        if self._process.state() == QProcess.ProcessState.NotRunning:
            self.failed.emit(self._process.errorString() or str(error))

    def _on_output(self) -> None:
        data = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        for line in data.splitlines():
            if line.strip():
                self.log_line.emit(line)
