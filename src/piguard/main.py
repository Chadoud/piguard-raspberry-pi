"""PiGuard entry point.

Wires together configuration, the camera frame source, the object
detector, the detection-timing tracker, and Telegram notifications.

Run with:

    python -m piguard.main

or, once installed, via the ``piguard`` console script.
"""

from __future__ import annotations

import argparse
import logging
import time

from .camera import PiCamera2FrameSource
from .config import Config, load_config
from .detection import DetectionTracker, ObjectDetector, get_objects
from .notifications import send_telegram_message

logger = logging.getLogger(__name__)


def _load_class_names(config: Config) -> list[str]:
    with open(config.class_names_path) as f:
        return f.read().rstrip("\n").split("\n")


def run(config: Config | None = None, show_preview: bool = False) -> None:
    logging.basicConfig(level=logging.INFO)
    config = config or load_config()

    class_names = _load_class_names(config)
    detector = ObjectDetector(
        weights_path=str(config.model_weights_path),
        config_path=str(config.model_config_path),
        class_names=class_names,
    )
    tracker = DetectionTracker(
        duration_seconds=config.detection_duration_seconds,
        cooldown_seconds=config.notification_cooldown_seconds,
    )

    camera = PiCamera2FrameSource()
    camera.start()
    logger.info("PiGuard started. Watching for: %s", ", ".join(config.detection_classes))

    try:
        while True:
            frame = camera.read()
            if frame is None:
                logger.warning("No frame available from camera; retrying.")
                time.sleep(0.2)
                continue

            detections = detector.detect(frame, config.detection_threshold)
            matches = get_objects(
                detections, config.detection_classes, config.detection_threshold
            )

            should_notify = tracker.update(is_target_visible=bool(matches))
            if should_notify:
                names = ", ".join(sorted({d.class_name for d in matches}))
                sent = send_telegram_message(
                    config.telegram_bot_token,
                    config.telegram_chat_id,
                    f"PiGuard: {names} detected for "
                    f"{config.detection_duration_seconds:.0f}s+",
                )
                if not sent:
                    logger.error("Notification failed to send.")

            if show_preview:
                import cv2

                cv2.imshow("PiGuard", frame)
                if cv2.waitKey(200) == 27:  # Esc key
                    break
    except KeyboardInterrupt:
        logger.info("Stopping PiGuard.")
    finally:
        camera.stop()
        if show_preview:
            import cv2

            cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description="PiGuard detection loop")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Show a live preview window (requires a display + OpenCV GUI support).",
    )
    args = parser.parse_args()
    run(show_preview=args.preview)


if __name__ == "__main__":
    main()
