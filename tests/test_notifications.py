from unittest.mock import patch

import requests

from piguard.notifications import send_telegram_message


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


def test_missing_camera_frame_is_handled_by_mock_source():
    from piguard.camera import MockFrameSource

    source = MockFrameSource(frames=[])
    source.start()
    assert source.read() is None
    source.stop()
    assert source.started and source.stopped
