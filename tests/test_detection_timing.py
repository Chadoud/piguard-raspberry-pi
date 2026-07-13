from piguard.detection import Detection, DetectionTracker, get_objects


class FakeClock:
    """A controllable clock so tests don't depend on wall-clock time."""

    def __init__(self, start: float = 0.0) -> None:
        self._now = start

    def advance(self, seconds: float) -> None:
        self._now += seconds

    def __call__(self) -> float:
        return self._now


def make_detection(class_name="person", confidence=0.9):
    return Detection(class_name=class_name, confidence=confidence, box=(0, 0, 10, 10))


# --- get_objects filtering -------------------------------------------------


def test_low_confidence_detections_are_ignored():
    detections = [make_detection("person", confidence=0.3)]
    result = get_objects(detections, classes_of_interest=["person"], confidence_threshold=0.55)
    assert result == []


def test_wrong_class_is_ignored():
    detections = [make_detection("dog", confidence=0.95)]
    result = get_objects(detections, classes_of_interest=["person"], confidence_threshold=0.55)
    assert result == []


def test_matching_class_above_threshold_is_kept():
    detections = [make_detection("person", confidence=0.8)]
    result = get_objects(detections, classes_of_interest=["person"], confidence_threshold=0.55)
    assert len(result) == 1
    assert result[0].class_name == "person"


# --- DetectionTracker timing / cooldown state machine ----------------------


def test_brief_visibility_does_not_notify():
    clock = FakeClock()
    tracker = DetectionTracker(duration_seconds=3, cooldown_seconds=60, clock=clock)

    assert tracker.update(is_target_visible=True) is False
    clock.advance(1.0)
    assert tracker.update(is_target_visible=True) is False

    # Object leaves before reaching the required duration.
    clock.advance(0.5)
    assert tracker.update(is_target_visible=False) is False


def test_notifies_after_required_duration():
    clock = FakeClock()
    tracker = DetectionTracker(duration_seconds=3, cooldown_seconds=60, clock=clock)

    tracker.update(is_target_visible=True)
    clock.advance(2.9)
    assert tracker.update(is_target_visible=True) is False

    clock.advance(0.2)  # total 3.1s, over the threshold
    assert tracker.update(is_target_visible=True) is True


def test_does_not_renotify_while_continuously_visible():
    clock = FakeClock()
    tracker = DetectionTracker(duration_seconds=3, cooldown_seconds=60, clock=clock)

    tracker.update(is_target_visible=True)
    clock.advance(3.0)
    assert tracker.update(is_target_visible=True) is True

    clock.advance(5.0)
    assert tracker.update(is_target_visible=True) is False


def test_cooldown_suppresses_repeat_notification_after_object_returns():
    clock = FakeClock()
    tracker = DetectionTracker(duration_seconds=3, cooldown_seconds=60, clock=clock)

    tracker.update(is_target_visible=True)
    clock.advance(3.0)
    assert tracker.update(is_target_visible=True) is True

    # Object leaves and comes back well within the cooldown window.
    tracker.update(is_target_visible=False)
    clock.advance(10.0)
    tracker.update(is_target_visible=True)
    clock.advance(3.0)
    assert tracker.update(is_target_visible=True) is False


def test_notifies_again_once_cooldown_expires():
    clock = FakeClock()
    tracker = DetectionTracker(duration_seconds=3, cooldown_seconds=60, clock=clock)

    tracker.update(is_target_visible=True)
    clock.advance(3.0)
    assert tracker.update(is_target_visible=True) is True

    tracker.update(is_target_visible=False)
    clock.advance(61.0)
    tracker.update(is_target_visible=True)
    clock.advance(3.0)
    assert tracker.update(is_target_visible=True) is True
