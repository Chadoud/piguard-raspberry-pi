"""Short video clip recording for alerts.

Frames are grabbed from a ``FrameSource`` for a fixed duration and then
encoded to an H.264 MP4 with ``ffmpeg``. ``ffmpeg`` is used (instead of
OpenCV's ``VideoWriter``) because:

- The Raspberry Pi 5 has no hardware H.264 encoder, so software ``libx264``
  is needed, and
- Telegram only plays H.264 MP4 files inline; OpenCV's default ``mp4v``
  codec usually ends up as a downloadable file instead of a playable video.

Install it on the Pi with ``sudo apt install ffmpeg``.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .camera import FrameSource

logger = logging.getLogger(__name__)

ENCODE_TIMEOUT_SECONDS = 60


def capture_frames(
    source: FrameSource,
    duration_seconds: float,
    fps: float,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[list[np.ndarray], float]:
    """Grab frames from ``source`` for ``duration_seconds``.

    At most ``fps`` frames per second are kept. If the camera delivers fewer
    than that, every frame is kept.

    Returns ``(frames, effective_fps)``. ``effective_fps`` is the rate the
    clip should be played back at so it lasts about ``duration_seconds`` in
    real time. It is 0.0 when no frames were captured.
    """
    if duration_seconds <= 0 or fps <= 0:
        return [], 0.0

    min_interval = 1.0 / fps
    frames: list[np.ndarray] = []
    last_kept: float | None = None
    start = clock()

    while True:
        now = clock()
        if now - start >= duration_seconds:
            break

        frame = source.read()
        if frame is None:
            sleep(0.01)
            continue

        if last_kept is None or now - last_kept >= min_interval:
            frames.append(frame)
            last_kept = now

    if not frames:
        return [], 0.0

    effective_fps = min(fps, len(frames) / duration_seconds)
    return frames, effective_fps


def encode_frames(
    frames: list[np.ndarray],
    fps: float,
    output_path: str | Path,
    ffmpeg_bin: str = "ffmpeg",
) -> bool:
    """Encode BGR ``frames`` into an H.264 MP4 at ``output_path``.

    Returns True on success. Returns False (and logs why) if there are no
    frames, ``ffmpeg`` is not installed, or encoding fails.
    """
    if not frames or fps <= 0:
        return False

    ffmpeg = shutil.which(ffmpeg_bin)
    if ffmpeg is None:
        logger.error("ffmpeg not found; install it with: sudo apt install ffmpeg")
        return False

    height, width = frames[0].shape[:2]
    command = [
        ffmpeg,
        "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}",
        "-framerate", f"{fps:.3f}",
        "-i", "-",
        "-an",
        # libx264 + yuv420p need even dimensions.
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(output_path),
    ]

    with tempfile.TemporaryFile() as stderr_file:
        try:
            process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stderr=stderr_file
            )
            assert process.stdin is not None
            try:
                for frame in frames:
                    process.stdin.write(np.ascontiguousarray(frame).tobytes())
                process.stdin.close()
            except BrokenPipeError:
                # ffmpeg exited early; its exit code and stderr explain why.
                pass
            return_code = process.wait(timeout=ENCODE_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError):
            logger.exception("Failed to run ffmpeg.")
            return False

        if return_code != 0:
            stderr_file.seek(0)
            details = stderr_file.read().decode(errors="replace").strip()
            logger.error("ffmpeg failed (exit %s): %s", return_code, details)
            return False

    return Path(output_path).is_file()


def record_clip(
    source: FrameSource,
    duration_seconds: float,
    fps: float,
    output_path: str | Path,
) -> bool:
    """Record ``duration_seconds`` of video from ``source`` into ``output_path``.

    Returns True if a playable file was written.
    """
    frames, effective_fps = capture_frames(source, duration_seconds, fps)
    if not frames:
        logger.warning("No frames captured; cannot build a video clip.")
        return False
    return encode_frames(frames, effective_fps, output_path)
