.PHONY: setup server bridge flash monitor demo studio sim-stream test ios pdf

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

studio:            ## Research Studio (live IMU plots + data quality) on http://localhost:5173
	cd studio && npm install --silent && VITE_RELAY_URL=http://localhost:8000 npm run dev

sim-stream:        ## SYNTHETIC 100 Hz IMU stream into the relay (plumbing test, not training data)
	server/.venv/bin/python server/sim_stream.py --server http://localhost:8000

test:
	cd server && .venv/bin/pytest -q
	cd esp32 && pio test -e native
	cd studio && npm test

ios:
	cd ios && xcodegen generate && open Lifeline.xcodeproj

pdf:
	python3 docs/build_pdf.py
