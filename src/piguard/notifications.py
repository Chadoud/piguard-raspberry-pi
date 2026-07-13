"""Telegram notifications.

Deliberately text-only: PiGuard never uploads images or video to Telegram
(or anywhere else). See the README "Privacy" section for details.
"""

from __future__ import annotations

import logging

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
