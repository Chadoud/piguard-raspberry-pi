"""Object detection and detection-timing state machine.

The original prototype (``pi_guard.py``) had a bug: it read/set
``detected_for_3_seconds`` in the main loop but only ever initialised
``detected_for_5_seconds`` / ``detected_for_5_minutes`` at module scope,
so the "already notified" flag never actually existed and the guard
condition (``elapsed_time >= 3 and not detected_for_3_seconds``) raised a
``NameError`` the first time it was evaluated because the name is not
merely unset, it never exists in scope.

``DetectionTracker`` below replaces that ad-hoc global state with an
explicit, testable state machine that:

- Requires an object to be continuously visible for
  ``detection_duration_seconds`` before it fires.
- Fires at most once per continuous visibility streak.
- Enforces a cooldown between notifications, even across separate
  visibility streaks.
"""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np


@dataclass
class Detection:
    """A single detected object."""

    class_name: str
    confidence: float
    box: tuple[int, int, int, int]


class ObjectDetector:
    """Thin wrapper around an OpenCV DNN detection model."""

    def __init__(
        self,
        weights_path: str,
        config_path: str,
        class_names: Sequence[str],
        input_size: tuple[int, int] = (320, 320),
        input_scale: float = 1.0 / 127.5,
        input_mean: tuple[float, float, float] = (127.5, 127.5, 127.5),
    ) -> None:
        import cv2  # local import: keeps cv2 optional for pure-logic tests

        self._class_names = list(class_names)
        self._net = cv2.dnn_DetectionModel(weights_path, config_path)
        self._net.setInputSize(*input_size)
        self._net.setInputScale(input_scale)
        self._net.setInputMean(input_mean)
        self._net.setInputSwapRB(True)

    def detect(
        self,
        frame: np.ndarray,
        confidence_threshold: float,
        nms_threshold: float = 0.2,
    ) -> list[Detection]:
        class_ids, confidences, boxes = self._net.detect(
            frame, confThreshold=confidence_threshold, nmsThreshold=nms_threshold
        )
        return _to_detections(class_ids, confidences, boxes, self._class_names)


def _to_detections(class_ids, confidences, boxes, class_names: list[str]) -> list[Detection]:
    if class_ids is None or len(class_ids) == 0:
        return []
    detections: list[Detection] = []
    for class_id, confidence, box in zip(
        np.asarray(class_ids).flatten(),
        np.asarray(confidences).flatten(),
        np.asarray(boxes).reshape(-1, 4),
    ):
        index = int(class_id) - 1
        if 0 <= index < len(class_names):
            name = class_names[index]
        else:
            name = "unknown"
        detections.append(
            Detection(
                class_name=name,
                confidence=float(confidence),
                box=tuple(int(v) for v in box),
            )
        )
    return detections


def get_objects(
    detections: Iterable[Detection],
    classes_of_interest: Sequence[str],
    confidence_threshold: float,
) -> list[Detection]:
    """Filter raw detections down to the classes/confidence we care about."""
    wanted = set(classes_of_interest)
    return [
        d
        for d in detections
        if d.confidence >= confidence_threshold and (not wanted or d.class_name in wanted)
    ]


class DetectionTracker:
    """Tracks continuous visibility of an object and decides when to notify.

    This replaces the buggy global-variable approach in the original script
    with explicit state, so it can be unit tested without a camera or model.
    """

    def __init__(
        self,
        duration_seconds: float,
        cooldown_seconds: float,
        clock=time.monotonic,
    ) -> None:
        self._duration_seconds = duration_seconds
        self._cooldown_seconds = cooldown_seconds
        self._clock = clock

        self._visible_since: float | None = None
        self._already_notified_this_streak = False
        self._last_notification_at: float | None = None

    def update(self, is_target_visible: bool) -> bool:
        """Advance the state machine by one frame.

        Args:
            is_target_visible: whether a target object is present in the
                current frame (already filtered by class + confidence).

        Returns:
            True if this update should trigger a notification, False otherwise.
        """
        now = self._clock()

        if not is_target_visible:
            self._visible_since = None
            self._already_notified_this_streak = False
            return False

        if self._visible_since is None:
            self._visible_since = now

        visible_duration = now - self._visible_since
        if visible_duration < self._duration_seconds:
            return False

        if self._already_notified_this_streak:
            return False

        if self._last_notification_at is not None:
            since_last = now - self._last_notification_at
            if since_last < self._cooldown_seconds:
                # Still in cooldown: mark the streak as "handled" so we don't
                # re-check every frame, but don't notify.
                return False

        self._already_notified_this_streak = True
        self._last_notification_at = now
        return True
