import math

from fastapi.testclient import TestClient

from app import device_settings, motion, stream
from app.main import alerts, app, clips

client = TestClient(app)


def setup_function():
    alerts.clear()
    clips.clear()
    motion.buffers.clear()
    stream.streams.clear()
    device_settings.settings.clear()
    device_settings.reported.clear()
    device_settings.test_at.clear()
    device_settings._save = lambda: None      # keep tests out of server/data


def stream_rows(rows, dev="p1", idx0=0):
    """Post synth rows ([t_s, ax..gz]) to the research stream in 20-sample batches."""
    for i in range(0, len(rows), 20):
        batch = [[idx0 + i + j, int(r[0] * 1e6), *r[1:7]] for j, r in enumerate(rows[i:i + 20])]
        assert client.post(f"/stream/{dev}/frames", json={"boot": 1, "samples": batch}).status_code == 200


def test_filter_finds_tilt_from_gravity():
    # Lying on the side the whole time: relative rotation stays ~identity (no turn happened).
    rows = [[i / 100, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0] for i in range(300)]
    qs = motion.orientations(rows)
    up_in_sensor = motion.qrot(motion.qconj(qs[-1]), (0, 0, 1))
    assert up_in_sensor[0] > 0.99                          # sensor x points up


def test_synth_fall_clip_shows_a_forward_fall():
    stream_rows(motion.synth_fall("forward"))
    clip = motion.capture("p1")
    s = clip["summary"]
    assert s["peak_g"] > 3
    assert s["posture"] == "lying" and 75 < s["final_tilt_deg"] < 100
    assert s["still_after"] is True
    assert 0.1 < s["freefall_s"] < 0.5 and s["drop_m_rough"] is not None
    first, last = clip["frames"][0], clip["frames"][-1]
    assert -3.0 <= first[0] < -2.95 and abs(first[8] - 1) < 1e-3     # starts at identity
    assert last[0] >= 4.5
    assert len(clip["columns"]) == len(first)


def test_direction_changes_which_way_the_figure_falls():
    ends = {}
    for d in ("forward", "left"):
        motion.buffers.clear()
        stream_rows(motion.synth_fall(d), dev=d)
        f = motion.capture(d)["frames"][-1]
        ends[d] = motion.qrot(tuple(f[8:12]), (0, 0, 1))      # where "up" ended
    assert abs(ends["forward"][0]) > 0.9 and abs(ends["forward"][1]) < 0.2
    assert abs(ends["left"][1]) > 0.9 and abs(ends["left"][0]) < 0.2


def test_latest_impact_wins_over_an_older_bigger_bump():
    still = lambda t: [t, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]          # noqa: E731
    rows = [still(i / 100) for i in range(1500)]
    rows[300] = [3.0, 0.0, 0.0, 6.0, 0, 0, 0]                    # old, bigger bump at 3 s
    rows[1200] = [12.0, 0.0, 0.0, 3.5, 0, 0, 0]                  # the fall at 12 s
    stream_rows(rows)
    assert motion.capture("p1")["summary"]["peak_g"] == 3.5


def test_fall_alert_gets_motion_and_endpoint_serves_it():
    stream_rows(motion.synth_fall("backward"))
    a = client.post("/alerts", json={"device_id": "p1", "kind": "fall", "peak_g": 4}).json()
    assert a["motion"]["posture"] == "lying"
    m = client.get(f"/alerts/{a['id']}/motion").json()
    assert m["frames"] and m["summary"] == a["motion"]


def test_no_stream_means_no_motion():
    a = client.post("/alerts", json={"device_id": "nobody", "kind": "fall"}).json()
    assert a["motion"] is None
    assert client.get(f"/alerts/{a['id']}/motion").status_code == 404


def test_sos_alert_has_no_motion():
    stream_rows(motion.synth_fall())
    a = client.post("/alerts", json={"device_id": "p1", "kind": "sos"}).json()
    assert a["motion"] is None


def test_demo_fall_rejects_bad_direction():
    assert client.post("/alerts/demo-fall", params={"direction": "up"}).status_code == 422


def test_reboot_clears_the_buffer():
    motion.feed("p1", [[0, 5_000_000, 0, 0, 1, 0, 0, 0]])
    motion.feed("p1", [[1, 1_000, 0, 0, 1, 0, 0, 0]])
    assert len(motion.buffers["p1"]) == 1


def test_volume_and_test_sound_ride_on_the_stream_reply():
    body = {"boot": 1, "samples": [[0, 0, 0, 0, 1, 0, 0, 0]]}
    assert "cfg" not in client.post("/stream/p1/frames", json=body).json()   # nothing set: send nothing
    client.post("/devices/p1/volume", json={"volume": 40})
    client.post("/devices/p1/test-sound")
    body["samples"] = [[1, 10_000, 0, 0, 1, 0, 0, 0]]
    assert client.post("/stream/p1/frames", json=body).json()["cfg"] == {"vol": 40, "test": 1}
    assert client.post("/devices/p1/volume", json={"volume": 101}).status_code == 422
    device_settings.test_at["p1"] -= 10                       # request is stale: stop sending it
    body["samples"] = [[2, 20_000, 0, 0, 1, 0, 0, 0]]
    assert client.post("/stream/p1/frames", json=body).json()["cfg"] == {"vol": 40}


def test_heartbeat_reports_volume_and_carries_cfg():
    client.post("/devices/p1/volume", json={"volume": 70})
    d = client.post("/devices/p1/heartbeat", json={"device_id": "p1", "volume": 55}).json()
    assert d["cfg"] == {"vol": 70} and d["volume"] == 55
    s = client.get("/devices/p1/settings").json()
    assert s["volume"] == 70 and s["reported_volume"] == 55


def test_quaternion_helpers():
    q = motion.q_from_to((1, 0, 0), (0, 0, 1))
    v = motion.qrot(q, (1, 0, 0))
    assert all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(v, (0, 0, 1)))
    q = motion.q_from_to((0, 0, -1), (0, 0, 1))
    assert math.isclose(motion.qrot(q, (0, 0, -1))[2], 1, abs_tol=1e-9)
