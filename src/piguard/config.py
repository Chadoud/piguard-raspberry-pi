"""Configuration loading for PiGuard.

All settings are read from environment variables (optionally loaded from a
``.env`` file via python-dotenv). Nothing here is hardcoded to a particular
user's home directory or machine, unlike the original prototype.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def _get_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    """Runtime configuration for PiGuard.

    Attributes:
        telegram_bot_token: Telegram bot API token used to send notifications.
        telegram_chat_id: Telegram chat ID that receives notifications.
        detection_classes: Object classes (from coco.names) that trigger a notification.
        detection_threshold: Minimum confidence (0-1) for a detection to count.
        detection_duration_seconds: How long an object must be continuously
            visible before a notification is sent.
        notification_cooldown_seconds: Minimum time between two notifications,
            to avoid spamming the same chat repeatedly.
        video_enabled: Send a short video clip with the alert instead of text only.
        video_duration_seconds: Length of the alert clip, recorded right after
            the detection fires.
        video_fps: Maximum frames per second stored in the clip.
        model_dir: Directory containing the model files.
        class_names_file: Filename (relative to model_dir) with one class name per line.
        model_config: Filename (relative to model_dir) of the model's .pbtxt config.
        model_weights: Filename (relative to model_dir) of the model's .pb weights.
    """

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    detection_classes: tuple[str, ...] = ("person",)
    detection_threshold: float = 0.55
    detection_duration_seconds: float = 3.0
    notification_cooldown_seconds: float = 60.0
    video_enabled: bool = True
    video_duration_seconds: float = 20.0
    video_fps: float = 15.0
    model_dir: Path = field(default_factory=lambda: Path("./models"))
    class_names_file: str = "coco.names"
    model_config: str = "ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt"
    model_weights: str = "frozen_inference_graph.pb"

    @property
    def class_names_path(self) -> Path:
        return self.model_dir / self.class_names_file

    @property
    def model_config_path(self) -> Path:
        return self.model_dir / self.model_config

    @property
    def model_weights_path(self) -> Path:
        return self.model_dir / self.model_weights


def load_config(env_file: str | Path | None = ".env") -> Config:
    """Load configuration from environment variables.

    If ``env_file`` exists it is loaded first (via python-dotenv) without
    overriding variables already present in the environment, so real
    environment variables always take precedence over the file.
    """
    if env_file is not None:
        load_dotenv(dotenv_path=env_file, override=False)

    classes_raw = os.getenv("DETECTION_CLASSES", "person")
    detection_classes = tuple(
        name.strip() for name in classes_raw.split(",") if name.strip()
    )

    return Config(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        detection_classes=detection_classes or ("person",),
        detection_threshold=float(os.getenv("DETECTION_THRESHOLD", "0.55")),
        detection_duration_seconds=float(
            os.getenv("DETECTION_DURATION_SECONDS", "3")
        ),
        notification_cooldown_seconds=float(
            os.getenv("NOTIFICATION_COOLDOWN_SECONDS", "60")
        ),
        video_enabled=_get_bool(os.getenv("VIDEO_ENABLED", "true")),
        video_duration_seconds=float(os.getenv("VIDEO_DURATION_SECONDS", "20")),
        video_fps=float(os.getenv("VIDEO_FPS", "15")),
        model_dir=Path(os.getenv("MODEL_DIR", "./models")),
        class_names_file=os.getenv("CLASS_NAMES_FILE", "coco.names"),
        model_config=os.getenv(
            "MODEL_CONFIG", "ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt"
        ),
        model_weights=os.getenv("MODEL_WEIGHTS", "frozen_inference_graph.pb"),
    )
