from unittest.mock import patch

import requests

from piguard.notifications import send_telegram_message, send_telegram_video


def test_missing_credentials_returns_false():
    assert send_telegram_message("", "", "hello") is False


@patch("piguard.notifications.requests.post")
def test_successful_send_returns_true(mock_post):
    mock_post.return_value.raise_for_status.return_value = None

    result = send_telegram_message("token", "chat-id", "Person detected")

    assert result is True
    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert "token" in args[0]
    assert kwargs["data"] == {"chat_id": "chat-id", "text": "Person detected"}


@patch("piguard.notifications.requests.post")
def test_network_failure_returns_false(mock_post):
    mock_post.side_effect = requests.ConnectionError("boom")

    result = send_telegram_message("token", "chat-id", "Person detected")

    assert result is False


@patch("piguard.notifications.requests.post")
def test_http_error_returns_false(mock_post):
    mock_post.return_value.raise_for_status.side_effect = requests.HTTPError("bad request")

    result = send_telegram_message("token", "chat-id", "Person detected")

    assert result is False


def _video_file(tmp_path):
    video = tmp_path / "alert.mp4"
    video.write_bytes(b"fake mp4 data")
    return video


def test_video_missing_credentials_returns_false(tmp_path):
    assert send_telegram_video("", "", _video_file(tmp_path)) is False


@patch("piguard.notifications.requests.post")
def test_video_successful_send_returns_true(mock_post, tmp_path):
    mock_post.return_value.raise_for_status.return_value = None

    result = send_telegram_video(
        "token", "chat-id", _video_file(tmp_path), caption="Person detected"
    )

    assert result is True
    mock_post.assert_called_once()
    args, kwargs = mock_post.call_args
    assert args[0].endswith("/bottoken/sendVideo")
    assert kwargs["data"]["chat_id"] == "chat-id"
    assert kwargs["data"]["caption"] == "Person detected"
    assert "video" in kwargs["files"]


@patch("piguard.notifications.requests.post")
def test_video_omits_caption_when_not_given(mock_post, tmp_path):
    mock_post.return_value.raise_for_status.return_value = None

    send_telegram_video("token", "chat-id", _video_file(tmp_path))

    assert "caption" not in mock_post.call_args.kwargs["data"]


@patch("piguard.notifications.requests.post")
def test_video_network_failure_returns_false(mock_post, tmp_path):
    mock_post.side_effect = requests.ConnectionError("boom")

    assert send_telegram_video("token", "chat-id", _video_file(tmp_path)) is False


@patch("piguard.notifications.requests.post")
def test_video_http_error_returns_false(mock_post, tmp_path):
    mock_post.return_value.raise_for_status.side_effect = requests.HTTPError("bad")

    assert send_telegram_video("token", "chat-id", _video_file(tmp_path)) is False


@patch("piguard.notifications.requests.post")
def test_video_missing_file_returns_false(mock_post, tmp_path):
    result = send_telegram_video("token", "chat-id", tmp_path / "nope.mp4")

    assert result is False
    mock_post.assert_not_called()


def test_missing_camera_frame_is_handled_by_mock_source():
    from piguard.camera import MockFrameSource

    source = MockFrameSource(frames=[])
    source.start()
    assert source.read() is None
    source.stop()
    assert source.started and source.stopped
