from pathlib import Path

from piguard.config import load_config


def test_defaults_when_env_missing(monkeypatch, tmp_path):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("DETECTION_CLASSES", raising=False)
    monkeypatch.delenv("DETECTION_THRESHOLD", raising=False)
    monkeypatch.delenv("DETECTION_DURATION_SECONDS", raising=False)
    monkeypatch.delenv("NOTIFICATION_COOLDOWN_SECONDS", raising=False)
    monkeypatch.delenv("VIDEO_ENABLED", raising=False)
    monkeypatch.delenv("VIDEO_DURATION_SECONDS", raising=False)
    monkeypatch.delenv("VIDEO_FPS", raising=False)
    monkeypatch.delenv("MODEL_DIR", raising=False)

    missing_env_file = tmp_path / "does-not-exist.env"
    config = load_config(env_file=missing_env_file)

    assert config.telegram_bot_token == ""
    assert config.telegram_chat_id == ""
    assert config.detection_classes == ("person",)
    assert config.detection_threshold == 0.55
    assert config.detection_duration_seconds == 3.0
    assert config.notification_cooldown_seconds == 60.0
    assert config.video_enabled is True
    assert config.video_duration_seconds == 20.0
    assert config.video_fps == 15.0
    assert config.model_dir == Path("./models")


def test_video_settings_from_env_file(monkeypatch, tmp_path):
    for key in ("VIDEO_ENABLED", "VIDEO_DURATION_SECONDS", "VIDEO_FPS"):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "VIDEO_ENABLED=false\nVIDEO_DURATION_SECONDS=8\nVIDEO_FPS=10\n"
    )

    config = load_config(env_file=env_file)

    assert config.video_enabled is False
    assert config.video_duration_seconds == 8.0
    assert config.video_fps == 10.0


def test_loads_from_env_file(monkeypatch, tmp_path):
    for key in (
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "DETECTION_CLASSES",
        "DETECTION_THRESHOLD",
        "DETECTION_DURATION_SECONDS",
        "NOTIFICATION_COOLDOWN_SECONDS",
        "MODEL_DIR",
    ):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "TELEGRAM_BOT_TOKEN=abc123\n"
        "TELEGRAM_CHAT_ID=999\n"
        "DETECTION_CLASSES=person,dog\n"
        "DETECTION_THRESHOLD=0.7\n"
        "DETECTION_DURATION_SECONDS=5\n"
        "NOTIFICATION_COOLDOWN_SECONDS=120\n"
        "MODEL_DIR=/tmp/models\n"
    )

    config = load_config(env_file=env_file)

    assert config.telegram_bot_token == "abc123"
    assert config.telegram_chat_id == "999"
    assert config.detection_classes == ("person", "dog")
    assert config.detection_threshold == 0.7
    assert config.detection_duration_seconds == 5.0
    assert config.notification_cooldown_seconds == 120.0
    assert config.model_dir == Path("/tmp/models")


def test_environment_overrides_env_file(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "from-env")
    env_file = tmp_path / ".env"
    env_file.write_text("TELEGRAM_BOT_TOKEN=from-file\n")

    config = load_config(env_file=env_file)

    assert config.telegram_bot_token == "from-env"
