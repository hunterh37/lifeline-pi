from fastapi.testclient import TestClient

from app.main import app, alerts

client = TestClient(app)


def setup_function():
    alerts.clear()


def test_alert_lifecycle():
    r = client.post("/alerts", json={"device_id": "p1", "kind": "fall", "peak_g": 3.4})
    assert r.status_code == 201
    aid = r.json()["id"]
    assert r.json()["status"] == "open"

    r = client.post(f"/alerts/{aid}/ack", json={"caregiver": "Sam"})
    assert r.json()["status"] == "acknowledged"
    assert r.json()["acknowledged_by"] == "Sam"

    r = client.post(f"/alerts/{aid}/resolve", json={"note": "Got up fine"})
    assert r.json()["status"] == "resolved"
    assert client.get("/alerts", params={"status": "open"}).json() == []


def test_rejects_unknown_kind():
    assert client.post("/alerts", json={"device_id": "p1", "kind": "zombie"}).status_code == 422


def test_heartbeat_and_devices():
    client.post("/devices/p1/heartbeat", json={"device_id": "p1", "battery_pct": 80})
    devs = client.get("/devices").json()
    assert devs[0]["device_id"] == "p1" and devs[0]["online"]


def test_websocket_receives_alert():
    with client.websocket_connect("/ws") as ws:
        client.post("/alerts", json={"device_id": "p1", "kind": "sos"})
        msg = ws.receive_json()
        assert msg["event"] == "alert" and msg["data"]["kind"] == "sos"


def test_missing_alert_404():
    assert client.get("/alerts/nope").status_code == 404
