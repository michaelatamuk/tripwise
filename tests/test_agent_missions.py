"""TW 4.0 missions API, deterministic workflows, weather watch and agent events tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store, watch_service
from services.agent import proposals as proposal_service
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _sample_trip(trip_id="t_missions"):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    return trip_id


def _rain_forecast(trip_id, force=False):
    state = store.get_trip_state(trip_id)
    # pick the day with Park Güell so the deterministic rain reflow can apply
    target = None
    for i, d in enumerate((state.get("itinerary") or {}).get("days") or []):
        if any("park güell" in (it.get("activity") or "").lower() for it in (d.get("items") or [])):
            target = d.get("date")
            break
    days = []
    for d in (state.get("itinerary") or {}).get("days") or []:
        days.append({"date": d.get("date"), "precipProbability": 0.7 if d.get("date") == target else 0.1,
                     "weatherCode": 61 if d.get("date") == target else 1, "maxTemp": 21, "minTemp": 14})
    return {"status": "ok", "provider": "Open-Meteo", "fetchedAt": "2027-06-05T10:00:00Z",
            "source": "live_forecast", "forecastEligible": True, "forecastStatus": "ok",
            "days": days, "summary": f"70% precipitation on {target}", "peakDate": target, "peakProbability": 0.7}


def test_edit_mission_api_creates_proposal_runs_and_events(client):
    tid = _sample_trip("t_mission_edit")
    r = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "edit_trip",
        "goal": {"instruction": "Swap hotel to a boutique under $420/night"},
    })
    assert r.status_code == 200
    mission = r.json()["mission"]
    assert mission["id"].startswith("msn_") and mission["status"] == "active"
    assert mission["budget"]["maxSteps"] == 6

    lst = client.get(f"/api/trips/{tid}/agent/missions")
    assert lst.status_code == 200 and len(lst.json()["missions"]) == 1

    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    run = data["run"]
    assert prop["status"] == "pending" and run["status"] == "done"
    assert data["mission"]["lastRunAt"]
    # no mutation before approval
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"

    # run API trace
    gr = client.get(f"/api/agent/runs/{run['runId']}")
    assert gr.status_code == 200
    assert gr.json()["run"]["workflow"] == "edit_trip_v1"
    assert any(c["tool"] == "get_trip" for c in gr.json()["run"]["toolCallsList"])

    # events persisted + polling cursor
    ev = client.get(f"/api/trips/{tid}/agent/events?afterSeq=0")
    assert ev.status_code == 200
    body = ev.json()
    types = [e["type"] for e in body["events"]]
    assert "proposal.created" in types and "run.done" in types
    run_ev = next(e for e in body["events"] if e["type"] == "run.done")
    assert run_ev["payload"]["missionTitle"] == mission["title"]
    assert run_ev["payload"]["missionKind"] == "edit_trip"
    assert run_ev["payload"]["proposalIds"] == [prop["id"]]
    created_ev = next(e for e in body["events"] if e["type"] == "proposal.created")
    assert created_ev["payload"]["title"] == prop["title"]
    mission_ev = next(e for e in body["events"] if e["type"] == "mission.updated")
    assert mission_ev["payload"]["action"] == "created" and mission_ev["payload"]["title"] == mission["title"]
    # a run emits a single run.done event, not a duplicate mission.updated noise event
    assert not any(e["type"] == "mission.updated" and "lastRunAt" in e["payload"] for e in body["events"])
    assert [e["seq"] for e in body["events"]] == sorted(e["seq"] for e in body["events"])
    last_seq = body["latestSeq"]
    ev2 = client.get(f"/api/trips/{tid}/agent/events?afterSeq={last_seq}")
    assert ev2.json()["events"] == []

    # approve emits proposal.resolved and increments seq
    ap = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
        "previewHash": prop["previewHash"], "baseRevisionSeq": prop["baseRevisionSeq"], "idempotencyKey": "k",
    })
    assert ap.status_code == 200
    ev3 = client.get(f"/api/trips/{tid}/agent/events?afterSeq={last_seq}").json()
    assert any(e["type"] == "proposal.resolved" for e in ev3["events"])
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Casa Fuster Hotel"


def test_weather_watch_mission_rain_creates_verified_reflow_proposal(client, monkeypatch):
    tid = _sample_trip("t_mission_rain")
    monkeypatch.setattr(watch_service, "get_live_forecast", _rain_forecast)
    r = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "watch_weather", "goal": {"threshold": 0.4},
    })
    assert r.status_code == 200
    mission = r.json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "day_reflow" and prop["status"] == "pending"
    assert prop["confidence"] == "high"
    assert prop["evidenceIds"]
    assert "rain" in prop["title"].lower() or "rain" in prop["summary"].lower()
    assert data["rainDay"] in prop["summary"] or data["rainDay"] in prop["diff"].get("after", {}).get("title", "")
    # live weather evidence attached and not invented
    from services.agent import evidence as evidence_service
    ev = evidence_service.get_evidence(tid, prop["evidenceIds"][0])
    assert ev["sourceType"] == "live" and "open-meteo" in ev["sourceUrl"]
    # trip untouched before approval
    state = store.get_trip_state(tid)
    activities = [it.get("activity") for d in state["itinerary"]["days"] for it in d["items"]]
    assert any("Park Güell" in (a or "") for a in activities)
    # approve changes the rainy day (Park Güell -> indoor alternative) with new revision
    ap = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                            base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    state2 = store.get_trip_state(tid)
    activities2 = [it.get("activity") for d in state2["itinerary"]["days"] for it in d["items"]]
    assert "Casa Batlló visit" in activities2
    assert state2["revisionSeq"] == 2


def test_weather_watch_no_rain_and_unavailable(client, monkeypatch):
    tid = _sample_trip("t_mission_dry")
    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "ok", "provider": "Open-Meteo", "fetchedAt": "2027-06-05T10:00:00Z",
        "forecastEligible": True, "days": [
            {"date": "2027-06-12", "precipProbability": 0.05, "maxTemp": 24, "minTemp": 15},
            {"date": "2027-06-13", "precipProbability": 0.1, "maxTemp": 24, "minTemp": 15},
        ], "summary": "Low rain risk", "peakProbability": 0.1,
    })
    mission = client.post(f"/api/trips/{tid}/agent/missions", json={"kind": "watch_weather"}).json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200
    data = rr.json()
    assert data["status"] == "no_proposal" and data["proposal"] is None
    assert "rain probability" in data["reason"].lower()
    assert store.get_trip_state(tid)["revisionSeq"] == 1

    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "unavailable", "reason": "network_error", "forecastEligible": True,
        "summary": "Live forecast unavailable — check connection", "days": [],
    })
    rr2 = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr2.status_code == 200 and rr2.json()["status"] == "no_proposal"
    assert "unavailable" in rr2.json()["reason"].lower()


def test_today_briefing_mission_and_capability_guard(client, monkeypatch):
    tid = _sample_trip("t_mission_today")
    watch_service._insert_event(tid, "weather_rain", "warning", "Rain likely Day 2",
                                {"source": "live_forecast", "dayIndex": 1})
    mission = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "today_briefing", "goal": {"demoDay": 0, "demoTime": "09:00"},
    }).json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200
    body = rr.json()
    assert body["status"] == "briefing"
    briefing = body["briefing"]
    assert briefing["dayNumber"] == 1 and briefing["next"] is not None
    assert briefing["isToday"] is False and briefing["tripPhase"] == "before"
    assert briefing["date"] and briefing["date"] != "2027-06-05"
    assert "remainingBudget" in briefing
    assert briefing["alerts"][0]["title"] == "Rain likely Day 2"
    assert briefing["alerts"][0]["source"] == "live_forecast"
    assert store.get_trip_state(tid)["revisionSeq"] == 1

    # unavailable mission kind returns capability error before creating anything
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "0")
    r = client.post(f"/api/trips/{tid}/agent/missions", json={"kind": "edit_trip", "goal": {"instruction": "x"}})
    assert r.status_code in (403, 409)
    assert r.json()["error"]["code"] in ("agent_disabled", "capability_unavailable")

    # memory_proposal is available with a model key and honestly reports no candidate for vague text.
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "test-key")
    m2 = client.post(f"/api/trips/{tid}/agent/missions", json={"kind": "memory_proposal", "goal": {"text": "x"}}).json()["mission"]
    rr2 = client.post(f"/api/agent/missions/{m2['id']}/run", json={})
    assert rr2.status_code == 200 and rr2.json()["status"] == "no_proposal"


def test_manual_check_now_is_rate_limited_but_internal_runs_are_not(client, monkeypatch):
    tid = _sample_trip("t_manual_check")
    mission = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "today_briefing", "goal": {"demoDay": 0, "demoTime": "09:00"},
    }).json()["mission"]
    first = client.post(f"/api/agent/missions/{mission['id']}/run", json={"manualCheck": True})
    assert first.status_code == 200 and first.json()["status"] == "briefing"
    second = client.post(f"/api/agent/missions/{mission['id']}/run", json={"manualCheck": True})
    assert second.status_code == 429
    err = second.json()["error"]
    assert err["code"] == "manual_check_rate_limited"
    assert 1 <= err["details"]["retryAfterSec"] <= 30
    # Non-UI / scheduler runs without manualCheck are not blocked by the manual throttle.
    assert client.post(f"/api/agent/missions/{mission['id']}/run", json={}).status_code == 200
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:31Z")
    third = client.post(f"/api/agent/missions/{mission['id']}/run", json={"manualCheck": True})
    assert third.status_code == 200 and third.json()["status"] == "briefing"


def test_daily_mission_run_quota_is_per_trip(client, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_RUNS_PER_DAY", "2")
    tid = _sample_trip("t_quota")
    tid2 = _sample_trip("t_quota_other")
    m = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "today_briefing", "goal": {"demoDay": 0, "demoTime": "09:00"},
    }).json()["mission"]
    m2 = client.post(f"/api/trips/{tid2}/agent/missions", json={
        "kind": "today_briefing", "goal": {"demoDay": 0, "demoTime": "09:00"},
    }).json()["mission"]
    assert client.post(f"/api/agent/missions/{m['id']}/run", json={}).status_code == 200
    assert client.post(f"/api/agent/missions/{m['id']}/run", json={}).status_code == 200
    over = client.post(f"/api/agent/missions/{m['id']}/run", json={})
    assert over.status_code == 429
    err = over.json()["error"]
    assert err["code"] == "quota_exceeded"
    assert err["details"]["limit"] == 2 and err["details"]["used"] == 2
    # Other trips keep their own quota.
    assert client.post(f"/api/agent/missions/{m2['id']}/run", json={}).status_code == 200
    # Next UTC day resets the quota.
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-06T00:01:00Z")
    assert client.post(f"/api/agent/missions/{m['id']}/run", json={}).status_code == 200


def test_mission_pause_resume_api_and_scheduler_skip(client):
    from services.agent import scheduler
    tid = _sample_trip("t_pause_mission")
    created = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "watch_weather", "goal": {"threshold": 0.4},
        "schedule": {"mode": "interval", "everySeconds": 300},
    })
    assert created.status_code == 200
    mid = created.json()["mission"]["id"]
    paused = client.patch(f"/api/agent/missions/{mid}", json={"status": "paused"})
    assert paused.status_code == 200
    pm = paused.json()["mission"]
    assert pm["status"] == "paused" and pm["nextRunAt"] is None
    # Paused mission is skipped by scheduler.
    skipped = scheduler.tick(now="2027-06-05T10:10:00Z", poll_watches=False, respect_quiet=False)
    assert skipped["scheduledMissions"] == [] and skipped["counts"]["done"] == 0
    resumed = client.patch(f"/api/agent/missions/{mid}", json={"status": "active"})
    assert resumed.status_code == 200
    rm = resumed.json()["mission"]
    assert rm["status"] == "active" and rm["nextRunAt"] == "2027-06-05T10:05:00Z"
    ran = scheduler.tick(now="2027-06-05T10:05:00Z", poll_watches=False, respect_quiet=False)
    assert len(ran["scheduledMissions"]) == 1 and ran["counts"]["done"] == 1
    # Validation: invalid status and empty update rejected.
    assert client.patch(f"/api/agent/missions/{mid}", json={"status": "bogus"}).status_code == 422
    assert client.patch(f"/api/agent/missions/{mid}", json={}).status_code == 422


def test_mission_delete_api_removes_task_and_logs_event(client):
    tid = _sample_trip("t_mission_delete")
    m = client.post(f"/api/trips/{tid}/agent/missions", json={"kind": "watch_weather"}).json()["mission"]
    d = client.delete(f"/api/agent/missions/{m['id']}")
    assert d.status_code == 200 and d.json()["deleted"] is True
    left = client.get(f"/api/trips/{tid}/agent/missions").json()["missions"]
    assert all(x["id"] != m["id"] for x in left)
    assert client.delete(f"/api/agent/missions/{m['id']}").status_code == 404
    ev = client.get(f"/api/trips/{tid}/agent/events?afterSeq=0").json()["events"]
    assert any(e["type"] == "mission.updated" and e["payload"].get("action") == "deleted"
               and e["payload"].get("title") == m["title"] for e in ev)


def test_run_trace_reports_unreported_cost_honestly(client):
    tid = _sample_trip("t_cost_trace")
    mission = client.post(f"/api/trips/{tid}/agent/missions", json={
        "kind": "today_briefing", "goal": {"demoDay": 0, "demoTime": "09:00"},
    }).json()["mission"]
    rr = client.post(f"/api/agent/missions/{mission['id']}/run", json={})
    assert rr.status_code == 200
    run = rr.json()["run"]
    assert run["costReported"] is False
    assert run["costUsd"] is None and run["tokensIn"] is None and run["tokensOut"] is None
