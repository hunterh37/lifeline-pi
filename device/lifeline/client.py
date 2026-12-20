"""HTTP client for the relay server with retry + offline queue."""
from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime, timezone

import requests

log = logging.getLogger(__name__)


class RelayClient:
    def __init__(self, base_url: str, device_id: str, timeout=5.0):
        self.base = base_url.rstrip("/")
        self.device_id = device_id
        self.timeout = timeout
        self.queue: deque[dict] = deque(maxlen=50)

    def send_alert(self, kind: str, **extra) -> dict | None:
        payload = {
            "device_id": self.device_id,
            "kind": kind,
            "triggered_at": datetime.now(timezone.utc).isoformat(),
            **{k: v for k, v in extra.items() if v is not None},
        }
        self.queue.append(payload)
        return self.flush()

    def flush(self) -> dict | None:
        last = None
        while self.queue:
            payload = self.queue[0]
            for attempt in range(4):
                try:
                    r = requests.post(f"{self.base}/alerts", json=payload, timeout=self.timeout)
                    r.raise_for_status()
                    last = r.json()
                    self.queue.popleft()
                    break
                except requests.RequestException as e:
                    wait = 2 ** attempt
                    log.warning("alert send failed (%s), retry in %ss", e, wait)
                    time.sleep(wait)
            else:
                log.error("relay unreachable; %d alert(s) queued", len(self.queue))
                return None
        return last

    def heartbeat(self, **extra):
        try:
            requests.post(f"{self.base}/devices/{self.device_id}/heartbeat",
                          json={"device_id": self.device_id, **extra}, timeout=self.timeout)
            self.flush()
        except requests.RequestException as e:
            log.debug("heartbeat failed: %s", e)

    def alert_status(self, alert_id: str) -> str | None:
        try:
            r = requests.get(f"{self.base}/alerts/{alert_id}", timeout=self.timeout)
            r.raise_for_status()
            return r.json().get("status")
        except requests.RequestException:
            return None
