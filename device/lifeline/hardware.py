"""Hardware abstraction. Real GPIO/I2C on a Pi, console stubs elsewhere."""
from __future__ import annotations

import logging
import sys
import threading
import time

log = logging.getLogger(__name__)

MPU6050_ADDR = 0x68
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B
ACCEL_SCALE = 16384.0  # LSB/g at +/-2g


class PiHardware:
    def __init__(self, pins: dict):
        from gpiozero import Button, LED, Buzzer, DigitalOutputDevice
        from smbus2 import SMBus

        self.button = Button(pins.get("button", 17), hold_time=1.0, bounce_time=0.05)
        self.led = LED(pins.get("led", 27))
        self.buzzer = Buzzer(pins.get("buzzer", 22))
        self.vibe = DigitalOutputDevice(pins.get("vibration", 23))
        self.bus = SMBus(1)
        self.bus.write_byte_data(MPU6050_ADDR, PWR_MGMT_1, 0)  # wake IMU

    def on_hold(self, cb):
        self.button.when_held = cb

    def on_press(self, cb):
        self.button.when_pressed = cb

    def read_accel(self):
        d = self.bus.read_i2c_block_data(MPU6050_ADDR, ACCEL_XOUT_H, 6)

        def s16(h, l):
            v = (h << 8) | l
            return v - 65536 if v > 32767 else v

        return tuple(s16(d[i], d[i + 1]) / ACCEL_SCALE for i in (0, 2, 4))

    def beep(self, on: bool):
        self.buzzer.value = on
        self.led.value = on
        self.vibe.value = on

    def chime(self):
        for _ in range(3):
            self.buzzer.on(); time.sleep(0.08); self.buzzer.off(); time.sleep(0.08)

    def battery_pct(self) -> int | None:
        return None  # wire a fuel gauge (MAX17048) to report this


class SimHardware:
    """Keyboard-driven simulator: Enter = SOS hold / cancel, 'f' + Enter = fall."""

    def __init__(self, pins=None):
        self._hold = None
        self._press = None
        self._fall_until = 0.0
        threading.Thread(target=self._stdin_loop, daemon=True).start()
        print("[sim] Enter = SOS (or cancel during countdown), 'f'+Enter = simulate fall")

    def _stdin_loop(self):
        for line in sys.stdin:
            cmd = line.strip().lower()
            if cmd == "f":
                self._fall_until = time.time() + 4.0
            elif self._press and self._press():
                pass
            elif self._hold:
                self._hold()

    def on_hold(self, cb):
        self._hold = cb

    def on_press(self, cb):
        # return True if the press was consumed (e.g. cancelled a countdown)
        self._press = cb

    def read_accel(self):
        remaining = self._fall_until - time.time()
        if remaining > 3.7:
            return (0.0, 0.0, 0.1)   # free-fall
        if remaining > 3.6:
            return (2.0, 2.0, 2.0)   # impact ~3.5g
        return (0.0, 0.0, 1.0)       # lying still / normal

    def beep(self, on: bool):
        if on:
            print("[sim] BEEP", flush=True)

    def chime(self):
        print("[sim] ♪ help is coming ♪", flush=True)

    def battery_pct(self):
        return 87
