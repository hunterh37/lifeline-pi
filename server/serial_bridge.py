"""USB tether for the ESP32 (pendant or EchoStep shoe pod) when it has no Wi-Fi.

Reads the board's serial port, forwards the research IMU stream (S/H lines) to /stream and legacy
EchoStep samples (F lines) to the relay's /sonar mapper,
tunnels the board's HTTP requests (alerts, heartbeats, ack polls), and sends trip
warnings back so the shoe buzzes.

    server/.venv/bin/python server/serial_bridge.py [--port /dev/cu.usbserial-0001] [--server http://localhost:8000]
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import threading
import time

import httpx
import serial  # pyserial


def find_port() -> str | None:
    for pat in ("/dev/cu.usbserial-*", "/dev/cu.SLAB_USBtoUART*", "/dev/cu.wchusbserial*", "/dev/ttyUSB*"):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--server", default="http://localhost:8000")
    ap.add_argument("--device", default=None, help="device id for sonar frames (default: from the boot banner)")
    a = ap.parse_args()
    port = a.port or find_port()
    if not port:
        sys.exit("No ESP32 serial port found")
    ser = serial.Serial(port, a.baud, timeout=0.05)
    http = httpx.Client(base_url=a.server, timeout=5)
    lock = threading.Lock()
    device = a.device or "esp32-pendant-001"
    batch: list[list[float]] = []
    raw: list[list[float]] = []          # research stream rows (S lines)
    hdr = {"imu": "unknown", "accel_range_g": 16, "gyro_range_dps": 2000, "dropped": 0, "sonar": False, "boot": 0,
           "timing": "polled"}
    last_flush = time.time()
    cfg_sent = {"line": "", "at": 0.0}
    print(f"[bridge] {port} <-> {a.server}")

    def send(line: str):
        with lock:
            ser.write((line + "\n").encode())

    def keepalive():
        while True:
            send("#bridge")
            time.sleep(1.0)

    threading.Thread(target=keepalive, daemon=True).start()

    def flush():
        nonlocal batch, raw, last_flush
        last_flush = time.time()
        if raw:
            rows, raw = raw, []
            try:
                r = http.post(f"/stream/{device}/frames", json={**hdr, "samples": rows}).json()
                if r.get("warn"):
                    send("W " + r["warn"]["label"])
                    print(f"[bridge] BUZZ {r['warn']['label']}")
                cfg = r.get("cfg")
                if cfg:     # buzzer volume / test sound: "V vol test" (vol -1 = unchanged)
                    line = f"V {cfg.get('vol', -1)} {cfg.get('test', -1)}"   # -1 = nothing to change
                    if line != cfg_sent["line"] or time.time() - cfg_sent["at"] > 5:   # resend: device may reboot
                        send(line)
                        if line != cfg_sent["line"]:
                            print(f"[bridge] sound settings {line}")
                        cfg_sent.update(line=line, at=time.time())
            except Exception as e:
                print(f"[bridge] relay error: {e}")
        if not batch:
            return
        rows, batch = batch, []
        try:
            r = http.post(f"/sonar/{device}/frames", json={"samples": rows}).json()
            if r.get("warn"):
                send("W " + r["warn"]["label"])
                print(f"[bridge] BUZZ {r['warn']['label']}")
        except Exception as e:
            print(f"[bridge] relay error: {e}")

    buf = b""
    while True:
        buf += ser.read(4096)
        while b"\n" in buf:
            chunk, buf = buf.split(b"\n", 1)
            line = chunk.decode(errors="replace").strip()
            if line.startswith("S "):           # S idx t_us ax ay az (mg) gx gy gz (cdps) r1 r2 (mm)
                p = line.split()
                if len(p) == 12:
                    try:
                        idx, t_us, ax, ay, az, gx, gy, gz, r1, r2 = map(int, p[1:11])
                    except ValueError:
                        continue
                    raw.append([idx, t_us, ax / 1000, ay / 1000, az / 1000, gx / 100, gy / 100, gz / 100,
                                r1 / 10 if r1 >= 0 else -1, r2 / 10 if r2 >= 0 else -1])
            elif line.startswith("H "):         # H boot imu accel_range_g gyro_range_dps dropped sonar timing
                p = line.split()
                if len(p) == 8:
                    try:
                        hdr.update(boot=int(p[1]), imu=p[2], accel_range_g=float(p[3]),
                                   gyro_range_dps=float(p[4]), dropped=int(p[5]), sonar=p[6] == "1",
                                   timing=p[7])
                    except ValueError:
                        pass
            elif line.startswith("F "):
                p = line.split()
                if len(p) == 10:
                    t, ax, ay, az, gx, gy, gz, r1, r2 = map(int, p[1:])
                    batch.append([t, ax / 1000, ay / 1000, az / 1000, gx / 100, gy / 100, gz / 100,
                                  r1 / 10 if r1 >= 0 else -1, r2 / 10 if r2 >= 0 else -1])
            elif line.startswith("@"):
                try:
                    req = json.loads(line[1:])
                    body = req.get("b")
                    resp = http.request(req["m"], req["p"], json=body if body is not None else None)
                    send("<" + json.dumps({"id": req["id"], "code": resp.status_code, "body": resp.text}))
                    print(f"[bridge] {req['m']} {req['p']} -> {resp.status_code}")
                except Exception as e:
                    print(f"[bridge] tunnel error: {e}")
            else:
                if line.startswith(("EchoStep ESP32 ", "Lifeline ESP32 ")) and not a.device:
                    device = line.split()[2]
                if line:
                    print(f"[esp32] {line}")
        if len(batch) + len(raw) >= 20 or ((batch or raw) and time.time() - last_flush > 0.2):
            flush()


if __name__ == "__main__":
    main()
