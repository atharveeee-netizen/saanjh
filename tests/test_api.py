"""Every API endpoint answers with the documented shape (backend/main.py)."""
import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture(autouse=True)
def api_token(monkeypatch):
    monkeypatch.setenv("SAANJH_API_TOKEN", "test-token:Test Operator, other-token")
    monkeypatch.delenv("SAANJH_API_INSECURE_DEV", raising=False)


@pytest.fixture(scope="module")
def dt_id():
    r = client.get("/api/dts")
    assert r.status_code == 200 and r.json()
    return r.json()[0]["id"]


@pytest.fixture(scope="module")
def event(dt_id):
    evs = client.get("/api/events", params={"dt_id": dt_id}).json()
    assert evs
    return evs[0]


def test_meta():
    assert "annual" in client.get("/api/meta").json()


def test_dt_detail(dt_id):
    d = client.get(f"/api/dts/{dt_id}").json()
    assert d["id"] == dt_id and d["rating_kva"] > 0
    assert client.get("/api/dts/DT-9999").status_code == 404


def test_state(dt_id):
    days = client.get(f"/api/dts/{dt_id}/days").json()
    s = client.get(f"/api/dts/{dt_id}/state", params={"at": f"{days[0]['date']}T18:30"}).json()
    assert s["block"] == 74 and len([s["phase_current_a"][k] for k in "ryb"]) == 3
    assert s["at"].endswith("+05:30")
    assert client.get(f"/api/dts/{dt_id}/state").status_code == 200


def test_timeseries_and_forecast(dt_id):
    ts = client.get(f"/api/dts/{dt_id}/timeseries", params={"from": 68, "to": 71}).json()
    assert len(ts["blocks"]) == 4
    fc = client.get(f"/api/dts/{dt_id}/forecast").json()
    assert "evening_deficit_kwh" in fc


def test_events_and_actions(event):
    eid = event["id"]
    detail = client.get(f"/api/events/{eid}").json()
    assert detail["decision_log"] and "mv" in detail
    # The body's "operator" is ignored; the identity comes from the token config.
    r = client.post(f"/api/events/{eid}/approve", json={"operator": "spoofed", "note": ""},
                    headers=AUTH)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert r.json()["decision_log"][-1]["by"] == "Test Operator"
    r = client.post(f"/api/events/{eid}/modify", json={"band_floor_w": 750}, headers=AUTH)
    assert "band floor set to 750 W" in r.json()["decision_log"][-1]["text"]
    r = client.post(f"/api/events/{eid}/cancel", json={"note": "supply restored"}, headers=AUTH)
    assert r.json()["status"] == "cancelled"
    assert client.post(f"/api/events/{eid}/approve", json={}, headers=AUTH).status_code == 409


def test_event_list_has_the_same_decision_log_as_the_detail(dt_id):
    """The console's Overview reads the day's decision log from the list (as from the static
    bundle); without it the Overview crashed in API mode."""
    evs = client.get("/api/events", params={"dt_id": dt_id}).json()
    assert all(isinstance(e["decision_log"], list) for e in evs)
    eid = evs[-1]["id"]
    r = client.post(f"/api/events/{eid}/modify", json={"band_floor_w": 750}, headers=AUTH)
    assert r.status_code == 200
    listed = next(e for e in client.get("/api/events", params={"dt_id": dt_id}).json() if e["id"] == eid)
    assert listed == client.get(f"/api/events/{eid}").json()
    assert listed["status"] == "modified" and listed["decision_log"][-1]["by"] == "Test Operator"


def test_households(dt_id):
    rows = client.get("/api/households", params={"dt_id": dt_id}).json()
    assert rows and rows[0]["id"].startswith("HH-")
    h = client.get(f"/api/households/{rows[0]['id']}").json()
    assert len(h["profile"]) == 96


def test_reports_protocol_clock(dt_id):
    rep = client.get("/api/reports/monthly", params={"dt_id": dt_id}).json()
    assert len(rep["months"]) == 12
    p = client.get("/api/protocol/samples").json()
    assert "openadr_event" in p and "ieee2030_5_dercontrol" in p
    c = client.post("/api/sim/clock", json={"dt_id": dt_id, "speed": 120, "start_time": "18:00"},
                    headers=AUTH).json()
    assert c["speed"] == 120 and client.get("/api/sim/clock").json()["start_time"] == "18:00"


def test_fleet_band_and_validation_guards(dt_id):
    fl = client.get("/api/fleet")
    assert fl.status_code == 200 and len(fl.json()["rows"]) >= 2
    band = client.get(f"/api/dts/{dt_id}/band")
    assert band.status_code == 200 and len(band.json()["band_w_by_block"]) == 96

    assert client.get("/api/households/malformed").status_code == 404
    assert client.get("/api/dts/DT-9999/days").status_code == 404
    assert client.get("/api/reports/monthly", params={"dt_id": "DT-9999"}).status_code == 404
    assert client.get(f"/api/dts/{dt_id}/timeseries", params={"from": -1}).status_code == 422
    assert client.get(f"/api/dts/{dt_id}/timeseries", params={"from": 20, "to": 10}).status_code == 422
    assert client.post("/api/sim/clock", json={"start_time": "99:99"}, headers=AUTH).status_code == 422
    assert client.post("/api/sim/clock", json={"speed": -5}, headers=AUTH).status_code == 422

    reset = client.post("/api/sim/clock", json={"dt_id": None, "date": None}, headers=AUTH).json()
    assert reset["dt_id"] is None and reset["date"] is None


def test_state_changing_routes_require_token(event, monkeypatch):
    eid = event["id"]
    writes = [("/api/events/%s/approve" % eid, {}), ("/api/events/%s/modify" % eid, {}),
              ("/api/events/%s/cancel" % eid, {}), ("/api/sim/clock", {"speed": 60})]
    for path, body in writes:
        r = client.post(path, json=body)
        assert r.status_code == 401, path
        assert r.headers.get("www-authenticate") == "Bearer"
        r = client.post(path, json=body, headers={"Authorization": "Bearer wrong"})
        assert r.status_code == 401, path
    # A bare token (no ":name") gets the default operator identity.
    r = client.post("/api/sim/clock", json={"speed": 60},
                    headers={"Authorization": "Bearer other-token"})
    assert r.status_code == 200
    # No token configured at all: writes are disabled, not open.
    monkeypatch.delenv("SAANJH_API_TOKEN")
    assert client.post("/api/sim/clock", json={"speed": 60}).status_code == 503
    # Explicit local-demo escape hatch.
    monkeypatch.setenv("SAANJH_API_INSECURE_DEV", "1")
    assert client.post("/api/sim/clock", json={"speed": 60}).status_code == 200
    # Reads stay open.
    assert client.get("/api/sim/clock").status_code == 200


def test_cors_is_strict():
    r = client.options("/api/sim/clock", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
    r = client.options("/api/sim/clock", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "DELETE"})
    assert r.status_code == 400


def test_modify_is_not_approval(dt_id):
    """A modified plan waits for an explicit approval (matches the UI lifecycle)."""
    evs = client.get("/api/events", params={"dt_id": dt_id}).json()
    eid = evs[1]["id"]
    r = client.post(f"/api/events/{eid}/modify", json={"band_floor_w": 500}, headers=AUTH)
    assert r.status_code == 200 and r.json()["status"] == "modified"
    r = client.post(f"/api/events/{eid}/approve", json={}, headers=AUTH)
    assert r.json()["status"] == "approved"


def test_operator_sync_requires_token_and_is_idempotent():
    item = {"id": "q-1", "kind": "enrol", "created": "2026-12-05T10:00:00Z", "payload": {"home": "H-1"}}
    assert client.post("/api/operator/sync", json=[item]).status_code in (401, 503)
    r = client.post("/api/operator/sync", json=[item, item], headers=AUTH)
    assert r.status_code == 200 and r.json()["count"] == 2
    bad = dict(item, kind="delete-everything")
    assert client.post("/api/operator/sync", json=[bad], headers=AUTH).status_code == 422


# ---------------------------------------------------------------- bounds (fix round FR-A)

def _fresh_event(dt_id, index):
    evs = client.get("/api/events", params={"dt_id": dt_id}).json()
    return evs[index]["id"]


def test_insecure_dev_never_overrides_configured_tokens(event, monkeypatch):
    monkeypatch.setenv("SAANJH_API_INSECURE_DEV", "1")
    wrong = {"Authorization": "Bearer nope"}
    assert client.post("/api/sim/clock", json={"speed": 60}, headers=wrong).status_code == 401
    assert client.post("/api/sim/clock", json={"speed": 60}).status_code == 401
    assert client.post("/api/sim/clock", json={"speed": 60}, headers=AUTH).status_code == 200


def test_approve_twice_is_409_with_approver(dt_id):
    eid = _fresh_event(dt_id, 2)
    assert client.post(f"/api/events/{eid}/approve", json={}, headers=AUTH).status_code == 200
    r = client.post(f"/api/events/{eid}/approve", json={},
                    headers={"Authorization": "Bearer other-token"})
    assert r.status_code == 409
    assert "already approved by Test Operator" in r.json()["detail"]
    assert client.get(f"/api/events/{eid}").json()["status"] == "approved"
    # Modify re-opens the plan; approve is then allowed again.
    assert client.post(f"/api/events/{eid}/modify", json={}, headers=AUTH).status_code == 200
    assert client.post(f"/api/events/{eid}/approve", json={}, headers=AUTH).status_code == 200


def test_modify_bounds(dt_id):
    eid = _fresh_event(dt_id, 3)
    hh = [f"HH-{dt_id.split('-', 1)[1]}-{i:04d}" for i in range(300)]
    assert client.post(f"/api/events/{eid}/modify", json={"exclude_homes": hh},
                       headers=AUTH).status_code == 200
    assert client.post(f"/api/events/{eid}/modify", json={"exclude_homes": hh + [hh[0]]},
                       headers=AUTH).status_code == 422
    assert client.post(f"/api/events/{eid}/modify", json={"exclude_homes": ["../etc/passwd"]},
                       headers=AUTH).status_code == 422
    assert client.post(f"/api/events/{eid}/modify", json={"note": "n" * 501},
                       headers=AUTH).status_code == 422
    assert client.post(f"/api/events/{eid}/modify", json={"note": "n" * 500},
                       headers=AUTH).status_code == 200
    assert client.post(f"/api/events/{eid}/cancel", json={"note": "x" * 501},
                       headers=AUTH).status_code == 422


def test_request_body_limit():
    big = [{"id": "a", "kind": "call", "created": "t", "payload": {"x": "A" * 2_000_000}}]
    assert client.post("/api/operator/sync", json=big, headers=AUTH).status_code == 413


def test_operator_sync_item_payload_limit():
    ok = {"id": "p-ok", "kind": "call", "created": "t", "payload": {"x": "A" * 16_000}}
    assert client.post("/api/operator/sync", json=[ok], headers=AUTH).status_code == 200
    big = {"id": "p-big", "kind": "call", "created": "t", "payload": {"x": "A" * 16_400}}
    assert client.post("/api/operator/sync", json=[big], headers=AUTH).status_code == 422
    too_many = [{"id": f"m-{i}", "kind": "call", "created": "t"} for i in range(501)]
    assert client.post("/api/operator/sync", json=too_many, headers=AUTH).status_code == 413


def test_operator_inbox_is_capped(monkeypatch):
    import backend.main as M
    monkeypatch.setattr(M, "_operator_inbox", {})
    monkeypatch.setattr(M, "MAX_OPERATOR_INBOX", 600)

    def batch(k):
        return [{"id": f"{k}-{i}", "kind": "call", "created": "t"} for i in range(300)]

    assert client.post("/api/operator/sync", json=batch("a"), headers=AUTH).status_code == 200
    assert client.post("/api/operator/sync", json=batch("b"), headers=AUTH).status_code == 200
    r = client.post("/api/operator/sync", json=batch("c"), headers=AUTH)
    assert r.status_code == 507 and len(M._operator_inbox) == 600
    # Re-sending items already held is still idempotent and accepted.
    assert client.post("/api/operator/sync", json=batch("a"), headers=AUTH).status_code == 200


def test_operator_media_upload_is_bounded_typed_and_idempotent():
    """Consent audio/photos go to /api/operator/media; sync items carry only the media_id."""
    blob = b"RIFF" + b"\x00" * 2000
    assert client.post("/api/operator/media", content=blob, headers={"Content-Type": "audio/wav"}).status_code in (401, 503)
    h = {**AUTH, "Content-Type": "audio/wav"}
    r1 = client.post("/api/operator/media", content=blob, headers=h)
    r2 = client.post("/api/operator/media", content=blob, headers=h)
    assert r1.status_code == 200 and r1.json()["media_id"] == r2.json()["media_id"]
    assert client.post("/api/operator/media", content=b"x", headers={**AUTH, "Content-Type": "text/html"}).status_code == 415
    assert client.post("/api/operator/media", content=b"\0" * 950_000, headers={**AUTH, "Content-Type": "image/jpeg"}).status_code == 413
    item = {"id": "q-media-1", "kind": "enrol", "created": "2026-12-05T10:00:00Z",
            "payload": {"consent_audio": {"name": "consent.wav", "media_id": r1.json()["media_id"], "type": "audio/wav", "size": len(blob)}}}
    assert client.post("/api/operator/sync", json=[item], headers=AUTH).status_code == 200


def test_modify_records_sldc_cap_and_rejects_unsupported_band(dt_id):
    evs = client.get("/api/events", params={"dt_id": dt_id}).json()
    eid = evs[2]["id"]
    r = client.post(f"/api/events/{eid}/modify", headers=AUTH,
                    json={"dt_cap_kw": 42.5, "sldc_ref": "ALDC/LKO/07", "sldc_homes_off_est": 12})
    assert r.status_code == 200 and r.json()["status"] == "modified"
    text = r.json()["decision_log"][-1]["text"]
    assert "42.5 kW" in text and "ALDC/LKO/07" in text and "about 12 homes off" in text
    assert client.post(f"/api/events/{eid}/modify", headers=AUTH, json={"band_floor_w": 300}).status_code == 422
