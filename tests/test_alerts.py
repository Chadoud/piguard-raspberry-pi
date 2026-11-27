from pathlib import Path
from unittest.mock import patch

from piguard.camera import MockFrameSource
from piguard.config import Config
from piguard.main import send_alert

MESSAGE = "PiGuard: person detected for 3s+"


def _config(**overrides) -> Config:
    values = {"telegram_bot_token": "token", "telegram_chat_id": "chat"}
    values.update(overrides)
    return Config(**values)


@patch("piguard.main.send_telegram_message")
@patch("piguard.main.send_telegram_video", return_value=True)
@patch("piguard.main.record_clip", return_value=True)
def test_video_is_sent_with_caption_and_no_text(mock_record, mock_video, mock_text):
    camera = MockFrameSource()

    assert send_alert(_config(), camera, MESSAGE) is True

    mock_record.assert_called_once()
    assert mock_record.call_args.args[:3] == (camera, 20.0, 15.0)
    mock_video.assert_called_once()
    assert mock_video.call_args.kwargs["caption"] == MESSAGE
    mock_text.assert_not_called()


@patch("piguard.main.send_telegram_message", return_value=True)
@patch("piguard.main.send_telegram_video")
@patch("piguard.main.record_clip", return_value=False)
def test_falls_back_to_text_when_recording_fails(mock_record, mock_video, mock_text):
    assert send_alert(_config(), MockFrameSource(), MESSAGE) is True

    mock_video.assert_not_called()
    mock_text.assert_called_once_with("token", "chat", MESSAGE)


@patch("piguard.main.send_telegram_message", return_value=True)
@patch("piguard.main.send_telegram_video", return_value=False)
@patch("piguard.main.record_clip", return_value=True)
def test_falls_back_to_text_when_video_upload_fails(mock_record, mock_video, mock_text):
    assert send_alert(_config(), MockFrameSource(), MESSAGE) is True

    mock_text.assert_called_once_with("token", "chat", MESSAGE)


@patch("piguard.main.send_telegram_message", return_value=True)
@patch("piguard.main.send_telegram_video")
@patch("piguard.main.record_clip")
def test_video_disabled_sends_text_only(mock_record, mock_video, mock_text):
    config = _config(video_enabled=False)

    assert send_alert(config, MockFrameSource(), MESSAGE) is True

    mock_record.assert_not_called()
    mock_video.assert_not_called()
    mock_text.assert_called_once_with("token", "chat", MESSAGE)


@patch("piguard.main.send_telegram_message", return_value=False)
@patch("piguard.main.send_telegram_video", return_value=False)
@patch("piguard.main.record_clip", return_value=True)
def test_returns_false_when_everything_fails(mock_record, mock_video, mock_text):
    assert send_alert(_config(), MockFrameSource(), MESSAGE) is False


def test_clip_is_deleted_after_sending():
    seen: dict[str, Path] = {}

    def fake_record(camera, duration, fps, path):
        path = Path(path)
        path.write_bytes(b"fake mp4 data")
        seen["path"] = path
        return True

    def fake_send(token, chat_id, path, caption=None):
        assert Path(path).exists()  # still there while uploading
        return True

    with (
        patch("piguard.main.record_clip", side_effect=fake_record),
        patch("piguard.main.send_telegram_video", side_effect=fake_send),
    ):
        assert send_alert(_config(), MockFrameSource(), MESSAGE) is True

    assert not seen["path"].exists()
    assert not seen["path"].parent.exists()
