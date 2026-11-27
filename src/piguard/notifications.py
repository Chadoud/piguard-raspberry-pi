"""Telegram notifications.

Supports plain-text messages and short video clips. Nothing is uploaded
unless a detection fires. See the README "Privacy" section for details.
"""

from __future__ import annotations

import logging
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"


def send_telegram_message(
    bot_token: str,
    chat_id: str,
    message: str,
    timeout: float = 10.0,
) -> bool:
    """Send a plain-text Telegram message.

    Returns True on success, False on any failure (network error, non-2xx
    response, etc.). Never raises for expected failure modes so callers in
    the detection loop can keep running.
    """
    if not bot_token or not chat_id:
        logger.warning("Telegram not configured; skipping notification.")
        return False

    url = f"{TELEGRAM_API_BASE}/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message}

    try:
        response = requests.post(url, data=payload, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Failed to send Telegram notification.")
        return False

    return True


def send_telegram_video(
    bot_token: str,
    chat_id: str,
    video_path: str | Path,
    caption: str | None = None,
    timeout: float = 120.0,
) -> bool:
    """Send an MP4 video file to Telegram, with an optional caption.

    Returns True on success, False on any failure (missing file, network
    error, non-2xx response, etc.). Never raises for expected failure modes
    so callers in the detection loop can keep running.
    """
    if not bot_token or not chat_id:
        logger.warning("Telegram not configured; skipping video notification.")
        return False

    url = f"{TELEGRAM_API_BASE}/bot{bot_token}/sendVideo"
    payload = {"chat_id": chat_id, "supports_streaming": "true"}
    if caption:
        payload["caption"] = caption

    try:
        with Path(video_path).open("rb") as video_file:
            response = requests.post(
                url,
                data=payload,
                files={"video": ("alert.mp4", video_file, "video/mp4")},
                timeout=timeout,
            )
        response.raise_for_status()
    except (OSError, requests.RequestException):
        logger.exception("Failed to send Telegram video.")
        return False

    return True
