"""Settings the apps push to a device: buzzer volume and a "play a test sound" request.

The relay has no way to call the device, so settings ride back on replies the device already gets:
every research-stream batch (POST /stream/{id}/frames, ~5x a second) and every heartbeat. The reply
carries {"cfg": {"vol": 0-100, "test": n}}. The device keeps the volume in flash. "test" is only
included for TEST_WINDOW_S after the button was pressed; the device plays its test beeps once for
each new value (a retried batch carrying the same value does not play them again).

Nothing is sent until an app has set something for that device, so a relay restart never overwrites
the volume the device already has. Saved to server/data/device_settings.json.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

DATA = Path(os.environ.get("LIFELINE_DATA", Path(__file__).resolve().parents[1] / "data"))
FILE = DATA / "device_settings.json"

TEST_WINDOW_S = 5.0

# device_id -> {"volume": int, "test": int}
settings: dict[str, dict] = {}
# device_id -> volume the device last reported (heartbeat), so the app can show what it really has
reported: dict[str, int] = {}
# device_id -> when the test sound was last requested (not saved: a stale request must not replay)
test_at: dict[str, float] = {}


def load() -> None:
    try:
        settings.update(json.loads(FILE.read_text()))
    except (OSError, ValueError):
        pass


def _save() -> None:
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(settings, indent=1))
    except OSError:
        pass


def get(device_id: str) -> dict:
    s = settings.get(device_id, {})
    return {"device_id": device_id, "volume": s.get("volume"), "test": s.get("test", 0),
            "reported_volume": reported.get(device_id)}


def set_volume(device_id: str, volume: int) -> dict:
    s = settings.setdefault(device_id, {"test": 0})
    s["volume"] = max(0, min(100, int(volume)))
    _save()
    return get(device_id)


def request_test(device_id: str) -> dict:
    s = settings.setdefault(device_id, {"test": 0})
    s["test"] = s.get("test", 0) + 1
    test_at[device_id] = time.time()
    _save()
    return get(device_id)


def cfg(device_id: str) -> Optional[dict]:
    """What goes in the device's reply, or None if no app has set anything for it."""
    s = settings.get(device_id, {})
    out = {}
    if s.get("volume") is not None:
        out["vol"] = s["volume"]
    if time.time() - test_at.get(device_id, 0) < TEST_WINDOW_S:
        out["test"] = s.get("test", 0)
    return out or None
