# Wiring (BCM pin numbers)

This page is the **Raspberry Pi** build. For the ESP32 pod (BMI160 IMU, HC-SR04 sonar, outputs) see
[`ESP32-WIRING.svg`](ESP32-WIRING.svg) / [`ESP32-WIRING.png`](ESP32-WIRING.png).

```
 Raspberry Pi Zero 2 W header                 Parts
 ───────────────────────────                  ─────
 Pin 1   3V3  ───────────────────────────────  MPU-6050 VCC
 Pin 3   GPIO2 (SDA) ────────────────────────  MPU-6050 SDA   (+ MAX17048 SDA)
 Pin 5   GPIO3 (SCL) ────────────────────────  MPU-6050 SCL   (+ MAX17048 SCL)
 Pin 6   GND ────────────────────────────────  MPU-6050 GND, common ground
 Pin 11  GPIO17 ─────────────────────────────  SOS button ── GND   (internal pull-up)
 Pin 13  GPIO27 ──── 330 Ω ──── LED(+)  LED(−) ── GND
 Pin 15  GPIO22 ─────────────────────────────  Active buzzer (+)  buzzer(−) ── GND
 Pin 16  GPIO23 ──── 1 kΩ ──── 2N2222 base;   emitter ── GND;
                                collector ── motor(−); motor(+) ── 3V3; 1N4148 across motor
 Pin 8/10 GPIO14/15 (UART) ──────────────────  GPS RX/TX (optional)
 Pin 2   5V  ◀──────────────────────────────── PowerBoost 5V out
```

## Bring-up checklist

1. `sudo raspi-config nonint do_i2c 0 && sudo reboot`
2. `i2cdetect -y 1` → should show `68` (IMU) and `36` (fuel gauge, if fitted).
3. `python3 -c "from gpiozero import Button; Button(17).wait_for_press(); print('ok')"`
4. Run `python -m lifeline` and drop the pendant onto a pillow from ~1 m to test fall detection.

## Tuning fall detection

Edit `[fall]` in `device/config.toml`. Defaults: free-fall < 0.4 g, impact > 2.5 g within 1 s, then 2 s of stillness (±0.25 g around 1 g). Lower `impact_g` if soft-floor falls are missed; raise it if sitting down hard triggers alerts.
