// Copy to secrets.h (git-ignored) and fill in. Without secrets.h the firmware
// builds with these placeholders and runs in offline mode (beeps only).
#pragma once
#define WIFI_SSID     "your-wifi-or-hotspot"
#define WIFI_PASSWORD "your-password"
#define RELAY_URL     "http://192.168.1.20:8000"   // laptop LAN IP or https ngrok URL
#define DEVICE_ID     "esp32-pendant-001"
