"""P3-7 Today companion integration tests: flight-delay-aware replan, transit note, apply -> undo."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import flight_status_service, sample_v2, store, today_service, watch_service
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_SMTP_HOST", raising=False)
    monkeypatch.delenv("TRIPWISE_NOTIFY_EMAIL_TO", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("sample_t_today_p3"), label="Created")
    return tmp_path


async def _collect(trip_id, day_index, reason, delay_min=None):
    return [json.loads(raw[6:].strip()) async for raw in
            today_service.stream_replan_day(trip_id, day_index, reason, delay_min=delay_min)
            if raw.startswith("data: ")]


def test_flight_delay_replan_uses_saved_delay_minutes(env):
    # default (no status) is still ~2 hours
    default_prop = next(e for e in asyncio.run(_collect("sample_t_today_p3", 1, "flight_delay")) if e["type"] == "proposal")
    assert "2 hours" in (default_prop["why"] + default_prop["summary"])
    # saved delayed 45 min changes shift amount and wording
    flight_status_service.set_status("sample_t_today_p3", "delayed", delay_min=45, gate="B12")
    prop = next(e for e in asyncio.run(_collect("sample_t_today_p3", 1, "flight_delay")) if e["type"] == "proposal")
    assert "45 minutes" in (prop["why"] + prop["summary"])
    state = store.get_trip_state("sample_t_today_p3")
    d2 = (state["itinerary"]["days"][1]["items"])
    before = {i["id"]: i["time"] for i in d2}
    shifted = [o for o in prop["patch"]["ops"] if o["op"] == "update_item"]
    assert shifted
    for op in shifted:
        h, m = (int(x) for x in before[op["itemId"]].split(":"))
        total = h * 60 + m + 45
        assert op["fields"]["time"] == f"{(total // 60):02d}:{(total % 60):02d}"
    # explicit delay overrides saved status
    prop60 = next(e for e in asyncio.run(_collect("sample_t_today_p3", 1, "flight_delay", delay_min=60)) if e["type"] == "proposal")
    assert "60 minutes" in (prop60["why"] + prop60["summary"])
    # invalid delay falls back to safe 2h
    prop_bad = next(e for e in asyncio.run(_collect("sample_t_today_p3", 1, "flight_delay", delay_min=-5)) if e["type"] == "proposal")
    assert "2 hours" in (prop_bad["why"] + prop_bad["summary"])


def test_transit_note_saved_per_day_and_shown_in_today(env):
    from main import app
    with TestClient(app) as client:
        t0 = client.get("/api/trips/sample_t_today_p3/today?demoDay=1&demoTime=10:00").json()
        assert t0["transitNote"] == ""
        r = client.put("/api/trips/sample_t_today_p3/today/note",
                       json={"dayIndex": 1, "note": "Metro L2 closed - take bus 46 from Placa Catalunya"})
        assert r.status_code == 200 and r.json()["dayIndex"] == 1 and "Metro L2" in r.json()["note"]
        t1 = client.get("/api/trips/sample_t_today_p3/today?demoDay=1&demoTime=10:00").json()
        assert t1["transitNote"] == "Metro L2 closed - take bus 46 from Placa Catalunya"
        # notes are per day
        assert client.get("/api/trips/sample_t_today_p3/today?demoDay=2&demoTime=10:00").json()["transitNote"] == ""
        # update replaces, long text is capped, invalid day rejected
        r2 = client.put("/api/trips/sample_t_today_p3/today/note", json={"dayIndex": 1, "note": "x" * 700})
        assert len(r2.json()["note"]) == 500
        assert client.put("/api/trips/sample_t_today_p3/today/note", json={"dayIndex": 99, "note": "x"}).status_code == 422
        assert client.put("/api/trips/sample_t_today_p3/today/note", json={"dayIndex": "abc", "note": "x"}).status_code == 422


def test_alert_to_recovery_apply_and_undo_restores_plan(env):
    from main import app
    watch_service.set_watch("sample_t_today_p3", True)
    ev = watch_service.simulate_alert("sample_t_today_p3", 1, "rain")
    with TestClient(app) as client:
        res = client.post(f"/api/trips/sample_t_today_p3/events/{ev['id']}/apply",
                          json={"optionId": "swap-indoor", "baseRevisionSeq": 1})
        assert res.status_code == 200 and res.json()["status"] == "applied"
        assert store.get_trip_state("sample_t_today_p3")["itinerary"]["days"][1]["items"][1]["activity"].startswith("Casa Batll")
        undo = client.post("/api/trips/sample_t_today_p3/undo", json={})
        assert undo.status_code == 200
        restored = store.get_trip_state("sample_t_today_p3")
        park = next(i for i in restored["itinerary"]["days"][1]["items"] if i["id"] == "d2-park")
        assert "Park" in park["activity"] and "Casa Batll" not in park["activity"]
    # day replan patch apply -> undo also restores
    with TestClient(app) as client:
        state = store.get_trip_state("sample_t_today_p3")
        patch, _why = today_service.build_day_replan_patch(state, 1, "rain")
        applied = client.post("/api/trips/sample_t_today_p3/patches/apply",
                              json={"patch": patch, "baseRevisionSeq": store.get_trip_state("sample_t_today_p3").get("revisionSeq", 1)})
        assert applied.status_code == 200
        assert store.get_trip_state("sample_t_today_p3")["itinerary"]["days"][1]["items"][1]["activity"].startswith("Casa Batll")
        client.post("/api/trips/sample_t_today_p3/undo", json={})
        park2 = next(i for i in store.get_trip_state("sample_t_today_p3")["itinerary"]["days"][1]["items"] if i["id"] == "d2-park")
        assert "Casa Batll" not in park2["activity"]
