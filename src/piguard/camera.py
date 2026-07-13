"""Frame sources for PiGuard.

``picamera2`` is only importable on a Raspberry Pi (it talks to the
libcamera stack), so it must never be imported at module load time -
otherwise importing this module on a Mac/CI box would fail before any
test even runs. The import is deferred into ``PiCamera2FrameSource.start``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class FrameSource(ABC):
    """Abstract source of BGR frames."""

    def start(self) -> None:
        """Start/open the underlying camera. Optional to override."""

    def stop(self) -> None:
        """Stop/close the underlying camera. Optional to override."""

    @abstractmethod
    def read(self) -> np.ndarray | None:
        """Return the next frame as a BGR numpy array, or None if unavailable."""

    def __enter__(self) -> FrameSource:
        self.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self.stop()


class PiCamera2FrameSource(FrameSource):
    """Frame source backed by a Raspberry Pi camera via ``picamera2``."""

    def __init__(self, size: tuple[int, int] = (640, 480)) -> None:
        self._size = size
        self._picam2 = None

    def start(self) -> None:
        from picamera2 import Picamera2  # deferred: only available on a Pi

        self._picam2 = Picamera2()
        config = self._picam2.create_preview_configuration(
            main={"format": "XRGB8888", "size": self._size}
        )
        self._picam2.configure(config)
        self._picam2.start()

    def stop(self) -> None:
        if self._picam2 is not None:
            self._picam2.stop()
            self._picam2 = None

    def read(self) -> np.ndarray | None:
        import cv2  # deferred alongside picamera2 for consistency

        if self._picam2 is None:
            return None
        frame = self._picam2.capture_array("main")
        return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)


class MockFrameSource(FrameSource):
    """Deterministic in-memory frame source for tests and local dev.

    Cycles through a fixed list of frames (or yields None once exhausted,
    simulating a dropped/missing camera frame).
    """

    def __init__(self, frames: list | None = None, loop: bool = False) -> None:
        self._frames = frames or []
        self._loop = loop
        self._index = 0
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def read(self) -> np.ndarray | None:
        if not self._frames:
            return None
        if self._index >= len(self._frames):
            if self._loop:
                self._index = 0
            else:
                return None
        frame = self._frames[self._index]
        self._index += 1
        return frame
