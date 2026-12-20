"""Lifeline device main loop."""
from __future__ import annotations

import argparse
import logging
import threading
import time
import tomllib
from pathlib import Path

from .client import RelayClient
from .fall_detector import FallDetector

log = logging.getLogger("lifeline")


class Device:
    def __init__(self, hw, client: RelayClient, detector: FallDetector, countdown_s=15):
        self.hw = hw
        self.client = client
        self.detector = detector
        self.countdown_s = countdown_s
        self._cancel = threading.Event()
        self._busy = threading.Lock()
        hw.on_hold(lambda: self.trigger("sos"))
        hw.on_press(self._on_press)

    def _on_press(self) -> bool:
        if self._busy.locked():
            self._cancel.set()
            return True
        return False

    def trigger(self, kind: str, **extra):
        if not self._busy.acquire(blocking=False):
            return
        threading.Thread(target=self._run_alert, args=(kind, extra), daemon=True).start()

    def _run_alert(self, kind, extra):
        try:
            self._cancel.clear()
            log.warning("%s detected — sending in %ss unless cancelled", kind.upper(), self.countdown_s)
            for _ in range(self.countdown_s * 2):
                if self._cancel.is_set():
                    log.info("alert cancelled by wearer")
                    self.hw.beep(False)
                    return
                self.hw.beep(True); time.sleep(0.25)
                self.hw.beep(False); time.sleep(0.25)
            alert = self.client.send_alert(kind, battery_pct=self.hw.battery_pct(), **extra)
            if alert:
                log.warning("alert %s sent; waiting for caregiver", alert["id"])
                self._wait_for_ack(alert["id"])
        finally:
            self._busy.release()

    def _wait_for_ack(self, alert_id, timeout_s=600):
        end = time.time() + timeout_s
        while time.time() < end:
            if self.client.alert_status(alert_id) in ("acknowledged", "resolved"):
                log.info("caregiver acknowledged")
                self.hw.chime()
                return
            time.sleep(3)

    def run(self, hz=50, heartbeat_s=60):
        period = 1.0 / hz
        next_hb = 0.0
        while True:
            now = time.time()
            ev = self.detector.update(now, *self.hw.read_accel())
            if ev:
                self.trigger("fall", peak_g=ev.peak_g)
            if now >= next_hb:
                threading.Thread(target=self.client.heartbeat,
                                 kwargs={"battery_pct": self.hw.battery_pct()}, daemon=True).start()
                next_hb = now + heartbeat_s
            time.sleep(period)


def main():
    p = argparse.ArgumentParser(prog="lifeline")
    p.add_argument("--config", default="config.toml")
    p.add_argument("--simulate", action="store_true", help="run without Pi hardware")
    p.add_argument("--server")
    p.add_argument("--countdown", type=int)
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = {}
    if Path(a.config).exists():
        cfg = tomllib.loads(Path(a.config).read_text())
    server = a.server or cfg.get("server", "http://localhost:8000")
    countdown = a.countdown or cfg.get("countdown_s", 15)

    if a.simulate:
        from .hardware import SimHardware as HW
    else:
        from .hardware import PiHardware as HW
    hw = HW(cfg.get("pins", {}))
    det = FallDetector(**cfg.get("fall", {}))
    dev = Device(hw, RelayClient(server, cfg.get("device_id", "pendant-001")), det, countdown)
    log.info("Lifeline running → %s", server)
    dev.run()


if __name__ == "__main__":
    main()
