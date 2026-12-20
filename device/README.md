# device/ — Raspberry Pi firmware

Python 3.11+. Runs on a Pi Zero 2 W (pendant) or Pi 4/5 (home hub).

## On the Pi

```bash
sudo raspi-config nonint do_i2c 0          # enable I2C for the MPU-6050
git clone https://github.com/hunterh37/lifeline-pi && cd lifeline-pi/device
python3 -m venv .venv && .venv/bin/pip install -r requirements-pi.txt
cp config.example.toml config.toml          # set device_id + server URL
.venv/bin/python -m lifeline
# run at boot:
sudo cp systemd/lifeline.service /etc/systemd/system/ && sudo systemctl enable --now lifeline
```

## On a laptop (simulator)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m lifeline --simulate --server http://localhost:8000 --countdown 5
```
Enter = SOS (Enter again during countdown cancels), `f` + Enter = simulated fall.

## Modules

- `fall_detector.py` — free-fall → impact → stillness state machine (unit tested).
- `hardware.py` — `PiHardware` (gpiozero + MPU-6050 over I2C) and `SimHardware`.
- `client.py` — relay client with retries and an offline queue.
- `__main__.py` — 50 Hz sensor loop, countdown/cancel, heartbeat, wait-for-ack chime.
