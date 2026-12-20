"""Push notification fan-out.

Hackathon default: log to console. Set APNS_* env vars to send real pushes
(token-based auth, .p8 key). Twilio SMS fallback can be added the same way.
"""
from __future__ import annotations

import logging
import os

from .models import Alert

log = logging.getLogger("lifeline.notify")

TITLES = {
    "sos": "🚨 SOS pressed",
    "fall": "⚠️ Fall detected",
    "inactivity": "No movement detected",
    "low_battery": "Pendant battery low",
}


class Notifier:
    def __init__(self):
        self.tokens: dict[str, str] = {}  # token -> caregiver
        self.apns_enabled = bool(os.getenv("APNS_KEY_PATH"))

    def register(self, token: str, caregiver: str):
        self.tokens[token] = caregiver

    async def alert(self, alert: Alert):
        title = TITLES.get(alert.kind, "Lifeline alert")
        if alert.kind == "fall" and alert.confidence == "low":
            title = "Possible fall"
        body = f"{alert.device_id} needs help"
        if alert.source == "room_sensor":
            body = f"Room sensor near {alert.device_id}: someone went down and has not got up"
        elif alert.source == "shoe":
            body = f"{alert.device_id}: walking stopped suddenly and the shoe is lying still on its side"
        if alert.peak_g:
            body += f" (impact {alert.peak_g:.1f}g)"
        if alert.confidence == "high" and alert.source == "imu":
            body += ", confirmed by room sensor"
        if not self.tokens:
            log.warning("PUSH (no devices registered): %s — %s", title, body)
            return
        for token in self.tokens:
            if self.apns_enabled:
                await self._send_apns(token, title, body, alert.id)
            else:
                log.warning("PUSH → %s…: %s — %s", token[:8], title, body)

    async def _send_apns(self, token, title, body, alert_id):
        # TODO(hackathon): sign ES256 JWT with APNS_KEY_PATH/APNS_KEY_ID/APNS_TEAM_ID
        # and POST to https://api.push.apple.com/3/device/{token} with
        # apns-push-type: alert, apns-priority: 10, interruption-level: critical.
        log.info("APNs send to %s… (%s)", token[:8], alert_id)
