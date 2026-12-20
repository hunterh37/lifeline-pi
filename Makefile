.PHONY: setup server bridge flash monitor demo test ios pdf

setup:
	cd server && python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt

server:            ## relay on http://0.0.0.0:8000 (docs at /docs)
	cd server && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

bridge:            ## USB tether: ESP32 serial <-> relay (no Wi-Fi needed)
	server/.venv/bin/python server/serial_bridge.py

flash:             ## build + flash the ESP32 and open the serial monitor
	cd esp32 && ./flash.sh

monitor:
	cd esp32 && pio device monitor -b 115200

demo:              ## simulated EchoStep walk into the relay (watch the iPhone Map tab)
	curl -s -X POST http://localhost:8000/sonar/echostep-demo/demo && echo

test:
	cd server && .venv/bin/pytest -q
	cd esp32 && pio test -e native

ios:
	cd ios && xcodegen generate && open Lifeline.xcodeproj

pdf:
	python3 docs/build_pdf.py
