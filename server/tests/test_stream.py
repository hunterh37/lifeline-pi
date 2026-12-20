from fastapi.testclient import TestClient

from app import stream
from app.main import app

client = TestClient(app)


def rows(start, n, t0_us=0, dt_us=10_000, ax=0.0, az=1.0):
    return [[i, t0_us + (i - start) * dt_us, ax, 0.0, az, 0.0, 0.0, 0.0] for i in range(start, start + n)]


def setup_function():
    stream.streams.clear()
    stream._last_stats.clear()


def post(dev, body, **kw):
    return client.post(f"/stream/{dev}/frames", json=body, **kw)


def test_ingest_counts_and_qc():
    r = post("s1", {"imu": "LSM6DS3", "boot": 1, "samples": rows(0, 50)})
    assert r.status_code == 200 and r.json()["accepted"] == 50
    d = client.get("/stream/devices").json()[0]
    assert d["samples"] == 50 and d["lost_samples"] == 0 and d["imu"] == "LSM6DS3"
    assert d["qc"]["rate_hz"] == 100.0 and d["qc"]["dt_ms_std"] == 0.0
    assert d["qc"]["late_pct"] == 0.0 and d["qc"]["clipped_pct"] == 0.0


def test_gap_counts_as_lost_not_as_long_dt():
    post("s1", {"boot": 1, "samples": rows(0, 10)})
    post("s1", {"boot": 1, "samples": rows(15, 10, t0_us=150_000)})   # idx 10..14 lost
    d = client.get("/stream/devices").json()[0]
    assert d["lost_samples"] == 5 and d["samples"] == 20
    assert d["qc"]["dt_ms_max"] == 10.0                 # 50 ms over 5 steps
    assert d["qc"]["lost_pct"] == 20.0


def test_retried_batch_is_deduplicated():
    body = {"boot": 7, "samples": rows(0, 10)}
    post("s1", body)
    r = post("s1", body)
    assert r.json()["accepted"] == 0
    d = client.get("/stream/devices").json()[0]
    assert d["samples"] == 10 and d["duplicate_samples"] == 10


def test_reboot_restarts_counters_without_false_duplicates():
    post("s1", {"boot": 1, "samples": rows(0, 10)})
    r = post("s1", {"boot": 2, "samples": rows(0, 10)})
    assert r.json()["accepted"] == 10
    assert client.get("/stream/devices").json()[0]["reboots"] == 1


def test_clipping_and_jitter_flagged():
    rs = rows(0, 20, ax=15.99)                          # at the +/-16 g rail
    rs[10][1] += 8_000                                  # one 18 ms gap, then 2 ms
    post("s1", {"boot": 1, "accel_range_g": 16, "samples": rs})
    q = client.get("/stream/devices").json()[0]["qc"]
    assert q["clipped_pct"] == 100.0
    assert q["dt_ms_max"] == 18.0 and q["late_pct"] > 0


def test_malformed_rows_rejected():
    post("s1", {"boot": 1, "samples": [[1, 2, 3], [0, 0, 0, 0, 1, 0, 0, 0]]})
    d = client.get("/stream/devices").json()[0]
    assert d["malformed_rows"] == 1 and d["samples"] == 1


def test_live_subscriber_gets_samples():
    with client.websocket_connect("/stream/live/s1") as ws:
        assert ws.receive_json()["event"] == "stats"
        post("s1", {"boot": 1, "samples": rows(0, 5, az=0.98)})
        msg = ws.receive_json()
        assert msg["event"] == "samples" and msg["idx"] == [0, 1, 2, 3, 4]
        assert msg["az"] == [0.98] * 5 and len(msg["gx"]) == 5
        assert ws.receive_json()["event"] == "stats"


def test_token_enforced(monkeypatch):
    monkeypatch.setenv("LIFELINE_STREAM_TOKEN", "secret")
    assert post("s1", {"samples": rows(0, 1)}).status_code == 401
    assert post("s1", {"samples": rows(0, 1)}, headers={"X-Stream-Token": "secret"}).status_code == 200
    assert client.get("/stream/devices").status_code == 401
    assert client.get("/stream/devices", params={"token": "secret"}).status_code == 200


def test_sonar_flag_feeds_mapper():
    r = post("shoe1", {"boot": 1, "sonar": True,
                       "samples": [r + [50.0, -1] for r in rows(0, 40)]})
    assert r.status_code == 200
    assert any(m["device_id"] == "shoe1" for m in client.get("/sonar").json())
