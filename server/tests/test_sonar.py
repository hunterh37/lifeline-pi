"""EchoStep sonar mapping: dead reckoning, projection, hazards and the HTTP API, on a simulated walk."""
import math
import time

from fastapi.testclient import TestClient

from app.main import app
from app.sonar import api as sonar_api
from app.sonar import sim
from app.sonar.mapper import Session

client = TestClient(app)


def _walk(laps=4, new_after=None):
    s = Session("t")
    warns = []
    for i, rows in enumerate(_chunks(list(sim.generate(laps, new_object_after=new_after)), 10)):
        if new_after is not None and s.map.baseline is None and rows[0][0] / 1000 >= new_after:
            s.map.baseline = set(s.map.occupied())
            s.map.version += 1
        w = s.ingest(rows)
        if w:
            warns.append(w)
    return s, warns


def _chunks(rows, n):
    for i in range(0, len(rows), n):
        yield rows[i:i + n]


def test_dead_reckoning_closes_the_loop():
    s, _ = _walk()
    true_dist = 4 * sum(math.dist(a, b) for a, b in zip(sim.LAP, sim.LAP[1:]))
    assert abs(s.nav.distance - true_dist) / true_dist < 0.05
    assert math.hypot(s.nav.x[0], s.nav.x[1]) < 0.15          # back at the start
    assert s.nav.steps >= 30


def test_maps_walls_furniture_and_the_parcel():
    s, warns = _walk()
    b = s.map.bounds()
    # room is 5 x 4 m; start (1.0, 0.8) is the origin, so walls are near x=-1 / y=-0.8
    assert b["min"][0] < -0.7 and b["max"][0] > 3.4
    classes = {p[3] for p in s.map.points()}
    assert {0, 1, 2} <= classes
    hz = s.hazards()
    parcel = [h for h in hz if h.kind == "clutter" and abs(h.x - 3.02) < 0.3 and abs(h.y - 1.8) < 0.3]
    assert parcel, hz
    assert len(hz) <= 2                                         # no ghost clutter
    assert any("ahead" in w["label"] for w in warns)            # trip warning fired on approach


def test_new_object_after_baseline():
    walk = sim.Walk(5)
    s, _ = _walk(5, new_after=walk.lap_end(2))
    new = [h for h in s.hazards() if h.kind == "new"]
    assert new and new[0].is_new
    assert abs(new[0].x - 2.5) < 0.35 and abs(new[0].y - 0.23) < 0.35


def test_api_frames_map_reset(tmp_path, monkeypatch):
    monkeypatch.setattr(sonar_api, "DATA_DIR", tmp_path)
    rows = list(sim.generate(1))
    for i in range(0, len(rows), 50):
        r = client.post("/sonar/shoe-1/frames", json={"samples": rows[i:i + 50]})
        assert r.status_code == 200
    assert r.json()["ready"] and r.json()["steps"] > 5
    m = client.get("/sonar/shoe-1/map").json()
    assert m["points"] and m["path"] and m["pose"] and m["stats"]["pings"] > 100
    assert len(m["points"][0]) == 5
    assert any(d["device_id"] == "shoe-1" for d in client.get("/sonar").json())
    sonar_api.save(sonar_api.sessions["shoe-1"])
    restored = Session.from_json(__import__("json").loads((tmp_path / "sonar_shoe-1.json").read_text()))
    assert len(restored.map.occupied()) == m["stats"]["points"]
    assert client.post("/sonar/shoe-1/baseline").json()["ok"]
    assert client.post("/sonar/shoe-1/reset").json()["ok"]
    assert client.get("/sonar/shoe-1/map").json()["stats"]["points"] == 0
    assert client.get("/sonar/nope/map").status_code == 404


# ── Gait, stumbles and the shoe-mode fall check ─────────────────────────
def _ingest_all(s, rows):
    for rows_ in _chunks(rows, 10):
        s.ingest(rows_)


def test_gait_metrics_match_the_simulated_walk():
    s = Session("g")
    _ingest_all(s, list(sim.generate(3)))
    g = s.gait()
    walk = sim.Walk(3)
    true_speed = 1.0 / walk.cycle                       # ~1 m strides every STANCE + SWING seconds
    assert abs(g["speed_mps"] - true_speed) < 0.1
    assert abs(g["cadence_spm"] - 120 / walk.cycle) < 3
    assert 0.9 < g["stride_m"] < 1.15
    assert g["stumbles"] == 0 and g["risk"] in ("low", "moderate")


def test_normal_walk_has_no_stumbles_and_no_fall_check():
    s = Session("n")
    _ingest_all(s, list(sim.generate(3)))
    assert not any(st.stumble for st in s.nav.strides)
    assert s.check_after_stumble(time.time() + 60) is None


def test_trip_is_detected_and_raises_fall_check_after_30s():
    s = Session("trip")
    _ingest_all(s, list(sim.generate(3, stumble=True)))
    assert s.nav.strides[-1].stumble
    assert s.gait()["stumbles"] == 1
    assert s.check_after_stumble(time.time() + 5) is None          # too soon
    info = s.check_after_stumble(time.time() + 31)
    assert info and info["device_id"] == "trip" and info["peak_g"] >= 2.5
    assert s.check_after_stumble(time.time() + 60) is None         # only once per stumble


def test_fall_check_creates_a_caregiver_alert(monkeypatch):
    s = Session("trip-api")
    _ingest_all(s, list(sim.generate(3, stumble=True)))
    monkeypatch.setitem(sonar_api.sessions, "trip-api", s)
    import asyncio
    raised = asyncio.run(sonar_api.check_once(time.time() + 31))
    assert raised and raised[0]["device_id"] == "trip-api"
    alerts = client.get("/alerts").json()
    assert any(a["device_id"] == "trip-api" and a["kind"] == "fall" for a in alerts)
    assert client.get("/sonar/trip-api/gait").json()["gait"]["stumbles"] == 1
