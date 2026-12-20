from lifeline.fall_detector import FallDetector


def feed(det, samples, hz=50, t0=0.0):
    events = []
    for i, s in enumerate(samples):
        ev = det.update(t0 + i / hz, *s)
        if ev:
            events.append(ev)
    return events


def test_detects_fall_pattern():
    det = FallDetector()
    samples = [(0, 0, 1.0)] * 25 + [(0, 0, 0.1)] * 15 + [(2, 2, 2)] * 2 + [(0, 0, 1.0)] * 150
    events = feed(det, samples)
    assert len(events) == 1
    assert events[0].peak_g > 3


def test_ignores_jump_without_stillness():
    det = FallDetector()
    moving = [(0.6, 0.3, 1.3), (0, 0, 0.7)] * 100
    samples = [(0, 0, 0.1)] * 10 + [(2, 2, 2)] + moving
    assert feed(det, samples) == []


def test_ignores_impact_without_freefall():
    det = FallDetector()
    samples = [(0, 0, 1.0)] * 20 + [(2, 2, 2)] + [(0, 0, 1.0)] * 200
    assert feed(det, samples) == []


def test_impact_outside_window_ignored():
    det = FallDetector(window_s=0.5)
    samples = [(0, 0, 0.1)] * 5 + [(0, 0, 1.0)] * 50 + [(2, 2, 2)] + [(0, 0, 1.0)] * 200
    assert feed(det, samples) == []
