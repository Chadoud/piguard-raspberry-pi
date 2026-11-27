import shutil
from unittest.mock import patch

import numpy as np
import pytest

from piguard.camera import MockFrameSource
from piguard.recording import capture_frames, encode_frames, record_clip

requires_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg is not installed"
)


class FakeClock:
    """Clock that advances by a fixed step on every call."""

    def __init__(self, step: float) -> None:
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        value = self.now
        self.now += self.step
        return value


def _frame(width: int = 64, height: int = 48) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, size=(height, width, 3), dtype=np.uint8)


def test_capture_frames_caps_frame_rate():
    source = MockFrameSource(frames=[_frame()], loop=True)
    clock = FakeClock(step=0.01)  # camera could deliver ~100 fps

    frames, fps = capture_frames(
        source, duration_seconds=1.0, fps=10.0, clock=clock, sleep=lambda _: None
    )

    assert 9 <= len(frames) <= 11
    assert 0 < fps <= 10.0


def test_capture_frames_keeps_everything_when_camera_is_slower_than_cap():
    source = MockFrameSource(frames=[_frame()], loop=True)
    clock = FakeClock(step=0.1)  # camera delivers ~10 fps, cap is 100 fps

    frames, fps = capture_frames(
        source, duration_seconds=1.0, fps=100.0, clock=clock, sleep=lambda _: None
    )

    assert len(frames) >= 9
    assert fps == pytest.approx(len(frames) / 1.0)


def test_capture_frames_without_camera_frames_returns_nothing():
    source = MockFrameSource(frames=[])
    clock = FakeClock(step=0.1)

    frames, fps = capture_frames(
        source, duration_seconds=1.0, fps=15.0, clock=clock, sleep=lambda _: None
    )

    assert frames == []
    assert fps == 0.0


def test_capture_frames_ignores_invalid_settings():
    source = MockFrameSource(frames=[_frame()], loop=True)

    assert capture_frames(source, duration_seconds=0, fps=15.0) == ([], 0.0)
    assert capture_frames(source, duration_seconds=5, fps=0) == ([], 0.0)


def test_encode_frames_without_frames_returns_false(tmp_path):
    assert encode_frames([], 15.0, tmp_path / "clip.mp4") is False


def test_encode_frames_without_ffmpeg_returns_false(tmp_path):
    with patch("piguard.recording.shutil.which", return_value=None):
        assert encode_frames([_frame()], 15.0, tmp_path / "clip.mp4") is False


@requires_ffmpeg
def test_encode_frames_writes_h264_mp4(tmp_path):
    output = tmp_path / "clip.mp4"

    assert encode_frames([_frame() for _ in range(10)], 10.0, output) is True

    data = output.read_bytes()
    assert len(data) > 0
    assert data[4:8] == b"ftyp"  # MP4 container header


@requires_ffmpeg
def test_encode_frames_handles_odd_dimensions(tmp_path):
    output = tmp_path / "odd.mp4"

    frames = [_frame(width=65, height=49) for _ in range(5)]

    assert encode_frames(frames, 10.0, output) is True
    assert output.stat().st_size > 0


@requires_ffmpeg
def test_encode_frames_returns_false_when_ffmpeg_fails(tmp_path):
    unwritable = tmp_path / "missing-dir" / "clip.mp4"

    assert encode_frames([_frame() for _ in range(5)], 10.0, unwritable) is False


def test_record_clip_returns_false_when_no_frames(tmp_path):
    source = MockFrameSource(frames=[])

    with patch(
        "piguard.recording.capture_frames", return_value=([], 0.0)
    ) as mock_capture:
        assert record_clip(source, 5.0, 15.0, tmp_path / "clip.mp4") is False

    mock_capture.assert_called_once_with(source, 5.0, 15.0)
