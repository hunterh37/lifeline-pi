.PHONY: setup server device-sim test ios pdf

setup:
	cd device && python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt
	cd server && python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt

server:
	cd server && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

device-sim:
	cd device && .venv/bin/python -m lifeline --simulate --server http://localhost:8000

test:
	cd device && .venv/bin/pytest -q
	cd server && .venv/bin/pytest -q

ios:
	cd ios && xcodegen generate && open Lifeline.xcodeproj

pdf:
	python3 docs/build_pdf.py
