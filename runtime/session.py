"""In-process exclusive capture. Prevents two runtimes from opening one camera."""

from __future__ import annotations

from threading import Lock


class CaptureBusyError(RuntimeError):
    """Raised when start() is called while another runtime owns the camera."""


class CaptureSession:
    def __init__(self) -> None:
        self._lock = Lock()
        self._owner: str | None = None

    @property
    def owner(self) -> str | None:
        return self._owner

    def busy(self) -> bool:
        return self._owner is not None

    def acquire(self, owner: str) -> None:
        with self._lock:
            if self._owner is not None and self._owner != owner:
                raise CaptureBusyError(
                    f"Capture already held by {self._owner}. Stop it before opening another camera."
                )
            self._owner = owner

    def release(self, owner: str) -> None:
        with self._lock:
            if self._owner == owner:
                self._owner = None


SESSION = CaptureSession()


def capture_busy() -> bool:
    return SESSION.busy()
