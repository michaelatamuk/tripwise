"""TW 4.0 M3.3 weather watch cooldown/dedupe tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store, watch_service
from services.agent import proposals as proposal_service, watch_state
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_AGENT_COOLDOWN", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("TRIPWISE_AGENT_WATCH_COOLDOWN_SEC", raising=False)
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _trip(trip_id):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    return trip_id


def _rain_forecast(trip_id, force=False):
    state = store.get_trip_state(trip_id)
    target = None
    for d in (state.get("itinerary") or {}).get("days") or []:
        if any("park g" in (it.get("activity") or "").lower() for it in (d.get("items") or [])):
            target = d.get("date")
            break
    days = []
    for d in (state.get("itinerary") or {}).get("days") or []:
        days.append({"date": d.get("date"),
                     "precipProbability": 0.7 if d.get("date") == target else 0.1,
                     "weatherCode": 61 if d.get("date") == target else 1,
                     "maxTemp": 21, "minTemp": 14})
    return {"status": "ok", "provider": "Open-Meteo", "fetchedAt": "2027-06-05T10:00:00Z",
            "source": "live_forecast", "forecastEligible": True, "forecastStatus": "ok",
            "days": days, "summary": f"70% precipitation on {target}",
            "peakDate": target, "peakProbability": 0.7}


def _create_mission(client, trip_id, goal=None):
    r = client.post(f"/api/trips/{trip_id}/agent/missions", json={
        "kind": "watch_weather", "goal": goal or {"threshold": 0.4},
    })
    assert r.status_code == 200, r.text
    return r.json()["mission"]


def test_weather_watch_starts_cooldown_and_blocks_repeat_until_expiry_or_force(client, monkeypatch):
    tid = _trip("sample_cool")
    monkeypatch.setattr(watch_service, "get_live_forecast", _rain_forecast)
    mission = _create_mission(client, tid)
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200 and rr.json()["status"] == "proposal_created"
    prop = rr.json()["proposal"]
    state = watch_state.get_watch_state(tid, "weather_rain_v1")
    assert state and state["cooldownUntil"] == "2027-06-05T16:00:00Z"
    assert state["lastValue"]["proposalId"] == prop["id"]
    assert state["lastNotifiedAt"] == "2027-06-05T10:00:00Z"

    # Reject the proposal, then a repeated watch run is still blocked by cooldown.
    client.post(f"/api/agent/proposals/{prop['id']}/reject", json={"reason": "Keep current plan"})
    rr2 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr2.status_code == 200
    body2 = rr2.json()
    assert body2["status"] == "no_proposal" and "cooling down" in body2["reason"].lower()
    assert len(proposal_service.list_proposals(tid)) == 1

    # force=true explicitly bypasses cooldown.
    forced = _create_mission(client, tid, {"threshold": 0.4, "force": True})
    rr3 = client.post(f"/api/agent/missions/{forced['id']}/run", json={})
    assert rr3.status_code == 200 and rr3.json()["status"] == "proposal_created"
    forced_prop = rr3.json()["proposal"]
    client.post(f"/api/agent/proposals/{forced_prop['id']}/reject", json={"reason": "force reject"})

    # After cooldown expiry a normal run is allowed again.
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T16:01:00Z")
    rr4 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr4.status_code == 200 and rr4.json()["status"] == "proposal_created"


def test_clear_forecast_does_not_start_cooldown(client, monkeypatch):
    tid = _trip("sample_clear")
    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "ok", "provider": "Open-Meteo", "fetchedAt": "2027-06-05T10:00:00Z",
        "forecastEligible": True, "days": [
            {"date": "2027-06-12", "precipProbability": 0.05, "maxTemp": 24, "minTemp": 15},
        ], "summary": "Low rain risk", "peakProbability": 0.05,
    })
    mission = _create_mission(client, tid)
    rr1 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr1.status_code == 200 and rr1.json()["status"] == "no_proposal"
    state = watch_state.get_watch_state(tid, "weather_rain_v1")
    assert state and state["cooldownUntil"] is None and state["lastValue"]["status"] == "clear"
    rr2 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr2.status_code == 200 and rr2.json()["status"] == "no_proposal"
    assert "cooling down" not in rr2.json()["reason"].lower()


def test_weather_watch_force_parsed_and_default_cooldown_env_override(client, monkeypatch):
    tid = _trip("sample_cool_env")
    monkeypatch.setenv("TRIPWISE_AGENT_WATCH_COOLDOWN_SEC", "60")
    monkeypatch.setattr(watch_service, "get_live_forecast", _rain_forecast)
    mission = _create_mission(client, tid)
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200 and rr.json()["status"] == "proposal_created"
    state = watch_state.get_watch_state(tid, "weather_rain_v1")
    assert state["cooldownUntil"] == "2027-06-05T10:01:00Z"
