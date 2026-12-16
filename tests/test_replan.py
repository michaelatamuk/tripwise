"""S1 Re-plan Copilot backend tests: deterministic intents, SSE contract, apply/undo."""
import asyncio
import copy
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, llm_proposer, patch_engine, replan_service, sample_v2, store
from services.errors import LockedConflictError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


@pytest.fixture()
def sample_trip(env):
    st = sample_v2.build_sample_state("t_replan")
    return store.create_trip(st)["id"]


async def _collect(trip_id, instruction):
    events = []
    async for raw in replan_service.stream_replan(trip_id, instruction):
        if raw.startswith("data: "):
            events.append(json.loads(raw[6:].strip()))
    return events


def _events(trip_id, instruction):
    return asyncio.run(_collect(trip_id, instruction))


def test_swap_hotel_proposal_not_applied_until_apply(env, sample_trip):
    events = _events(sample_trip, "Swap hotel to a boutique under $420/night")
    types = [e["type"] for e in events]
    assert "step" in types and "proposal" in types and types[-1] == "done"
    proposal = next(e for e in events if e["type"] == "proposal")
    patch = proposal["patch"]
    assert patch["label"] == "Swap hotel to Casa Fuster Hotel"
    assert patch["ops"][0]["op"] == "swap_hotel"
    assert patch["ops"][0]["fields"]["name"] == "Casa Fuster Hotel"
    assert proposal["preview"]["moneyDelta"] == -320
    assert proposal["preview"]["after"]["budget"]["allIn"] == 3260
    # proposal must NOT mutate stored trip
    assert store.get_trip_state(sample_trip)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    # apply via Patch Engine -> revision 2, budget under
    res = patch_engine.apply_patch(sample_trip, patch)
    assert res["status"] == "applied" and res["revisionSeq"] == 2
    assert checker.compute_budget_summary(res["trip"])["allIn"] == 3260
    assert checker.compute_budget_summary(res["trip"])["remaining"] == 140


def test_locked_hotel_returns_conflict_alternatives(env, sample_trip):
    st = store.get_trip_state(sample_trip)
    st.pop("revisionSeq")
    st["locks"]["hotel"] = True
    store.save_trip(sample_trip, st, label="Lock hotel", source="manual")
    events = _events(sample_trip, "swap hotel")
    err = next(e for e in events if e["type"] == "error")
    assert err["code"] == "locked_conflict"
    assert err["details"]["affected"] == "hotel"
    assert len(err["details"]["alternatives"]) == 2
    assert any(a["action"] == "unlock_and_apply" for a in err["details"]["alternatives"])
    assert store.get_trip_state(sample_trip)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"


def test_cut_budget_15_percent_exact(env, sample_trip):
    events = _events(sample_trip, "Cut budget by 15%")
    proposal = next(e for e in events if e["type"] == "proposal")
    patch = proposal["patch"]
    res = patch_engine.apply_patch(sample_trip, patch)
    summary = checker.compute_budget_summary(res["trip"])
    assert summary["allIn"] == 3043
    assert summary["allIn"] <= round(3580 * 0.85, 2)
    ops = [o["op"] for o in patch["ops"]]
    assert "swap_hotel" in ops and "update_car" in ops and "remove_item" in ops and "update_budget" in ops


def test_kid_friendly_day2_less_walking(env, sample_trip):
    events = _events(sample_trip, "Make Day 2 kid-friendly and less walking")
    proposal = next(e for e in events if e["type"] == "proposal")
    patch = proposal["patch"]
    res = patch_engine.apply_patch(sample_trip, patch)
    day2 = res["trip"]["itinerary"]["days"][1]
    items = {i["id"]: i for i in day2["items"]}
    assert items["d2-park"]["activity"] == "Casa Batlló visit"
    assert "indoor" in items["d2-park"]["tags"] and "kid-friendly" in items["d2-park"]["tags"]
    assert items["d2-beach"]["activity"] == "Barcelona Aquarium"
    assert checker.walking_km_day(res["trip"], day2) == 4.9
    # kid-friendly plan remains feasible (no new schedule blocker)
    findings = checker.run_checks(res["trip"])
    assert not any(f["ruleId"] == "SCHEDULE-OVERLAP" and "Day 2" in f["title"] for f in findings)


def test_add_girona_day_conflict_when_flights_locked_and_ok_when_unlocked(env, sample_trip):
    events = _events(sample_trip, "Add one day in Girona")
    err = next(e for e in events if e["type"] == "error")
    assert err["code"] == "locked_conflict" and err["details"]["affected"] == "flights"
    # unlock flights and retry
    st = store.get_trip_state(sample_trip)
    st.pop("revisionSeq")
    st["locks"]["flights"] = False
    store.save_trip(sample_trip, st, label="Unlock flights", source="manual")
    events2 = _events(sample_trip, "Add one day in Girona")
    proposal = next(e for e in events2 if e["type"] == "proposal")
    res = patch_engine.apply_patch(sample_trip, proposal["patch"])
    assert res["status"] == "applied"
    new_state = res["trip"]
    assert new_state["dateTo"] == "2027-06-17"
    assert len(new_state["itinerary"]["days"]) == 6
    assert new_state["itinerary"]["days"][-1]["title"] == "Girona Overnight"
    assert new_state["selections"]["flight"]["price"] == 720
    assert new_state["selections"]["car"]["days"] == 5


def test_destination_aware_for_budapest_no_girona_or_barcelona_hotels(env):
    st = sample_v2.build_sample_state("t_budapest")
    st["destination"] = "Budapest"
    st["title"] = "Budapest Trip"
    st["selections"]["hotel"]["name"] = "Hotel Parlament"
    st["selections"]["hotel"]["pricePerNight"] = 150
    st["selections"]["hotel"]["total"] = 600
    st["selections"]["hotel"]["nights"] = 4
    store.create_trip(st)
    patch, suggestions = replan_service.build_deterministic_patch(st, "teleport me to Mars")
    assert patch is None
    assert "Add one day in Budapest" in suggestions
    assert not any("Girona" in s for s in suggestions)
    assert not any("Barcelona" in s for s in suggestions)
    hotel_patch, _ = replan_service.build_deterministic_patch(st, "swap hotel")
    assert "Budapest" in hotel_patch["ops"][0]["fields"]["name"]
    assert "Casa Fuster" not in str(hotel_patch)
    add_patch, _ = replan_service.build_deterministic_patch(st, "add one day in Budapest")
    assert add_patch["label"] == "Add one day in Budapest"
    assert "Girona" not in str(add_patch)
    assert "Extra day in Budapest" in str(add_patch)


def test_unknown_instruction_returns_suggestions(env, sample_trip):
    events = _events(sample_trip, "teleport me to Mars")
    err = next(e for e in events if e["type"] == "error")
    assert err["code"] == "unsupported_instruction"
    assert len(err["details"]["suggestions"]) == 4
    assert "Swap hotel" in err["details"]["suggestions"][0]


def _events_mode(trip_id, instruction, mode):
    async def _run():
        out = []
        async for raw in replan_service.stream_replan(trip_id, instruction, mode=mode):
            if raw.startswith("data: "):
                out.append(json.loads(raw[6:].strip()))
        return out
    return asyncio.run(_run())


def test_ai_proposer_valid_patch_is_validated_by_patch_engine(env, sample_trip, monkeypatch):
    monkeypatch.setattr(llm_proposer, "available", lambda: True)
    monkeypatch.setattr(llm_proposer, "model_name", lambda: "test-model")

    async def fake_prop(state, instruction, timeout_sec=25.0, language="en"):
        return {
            "id": "ai1", "tripId": state["id"], "label": "Add rooftop vermouth stop", "source": "ai",
            "summary": "Add a rooftop vermouth stop on Day 1",
            "ops": [{"op": "add_item", "dayIndex": 0, "value": {
                "id": "ai-rooftop", "time": "19:00", "endTime": "20:00", "activity": "Rooftop vermouth stop",
                "location": "Barcelona", "lat": 41.39, "lng": 2.17, "cost": 18, "kind": "food",
                "tags": ["food", "paid"], "notes": "AI proposal"}}],
            "changes": [{"before": "Free evening", "after": "Rooftop vermouth stop", "deltaMoney": 18}],
        }

    monkeypatch.setattr(llm_proposer, "propose_replan_patch", fake_prop)
    events = _events_mode(sample_trip, "Add a rooftop vermouth stop", "ai")
    proposal = next(e for e in events if e["type"] == "proposal")
    assert proposal["proposer"] == "ai" and proposal["model"] == "test-model"
    assert proposal["validatedBy"] == "patch_engine" and proposal["patch"]["source"] == "ai"
    assert proposal["patch"]["ops"][0]["op"] == "add_item"
    res = patch_engine.apply_patch(sample_trip, proposal["patch"])
    assert res["status"] == "applied"
    assert any(i["id"] == "ai-rooftop" for i in res["trip"]["itinerary"]["days"][0]["items"])


def test_ai_proposer_invalid_or_error_falls_back_to_deterministic(env, sample_trip, monkeypatch):
    monkeypatch.setattr(llm_proposer, "available", lambda: True)

    async def invalid(state, instruction, timeout_sec=25.0):
        return {"id": "bad", "tripId": state["id"], "label": "Bad", "source": "ai",
                "summary": "bad", "ops": [{"op": "update_item", "itemId": "d1-arr", "fields": {"cost": -5}}]}

    monkeypatch.setattr(llm_proposer, "propose_replan_patch", invalid)
    events = _events_mode(sample_trip, "Cut budget by 15%", "ai")
    proposal = next(e for e in events if e["type"] == "proposal")
    assert proposal["proposer"] == "deterministic" and proposal["patch"]["source"] == "sample"
    assert "swap_hotel" in [o["op"] for o in proposal["patch"]["ops"]]

    async def boom(state, instruction, timeout_sec=25.0):
        raise RuntimeError("model down")

    monkeypatch.setattr(llm_proposer, "propose_replan_patch", boom)
    events2 = _events_mode(sample_trip, "Swap hotel to a boutique under $420/night", "ai")
    p2 = next(e for e in events2 if e["type"] == "proposal")
    assert p2["proposer"] == "deterministic" and p2["patch"]["label"] == "Swap hotel to Casa Fuster Hotel"

    # locked-item AI patch is rejected by Patch Engine -> deterministic fallback
    async def locked(state, instruction, timeout_sec=25.0):
        return {"id": "locked", "tripId": state["id"], "label": "Edit locked", "source": "ai", "summary": "x",
                "ops": [{"op": "update_item", "itemId": "d1-arr", "fields": {"activity": "Hacked"}}]}

    monkeypatch.setattr(llm_proposer, "propose_replan_patch", locked)
    events3 = _events_mode(sample_trip, "Cut budget by 15%", "ai")
    p3 = next(e for e in events3 if e["type"] == "proposal")
    assert p3["proposer"] == "deterministic" and p3["patch"]["source"] == "sample"


def test_ai_proposer_not_called_in_sample_mode(env, sample_trip, monkeypatch):
    monkeypatch.setattr(llm_proposer, "available", lambda: True)

    async def should_not_run(*a, **k):
        raise AssertionError("LLM proposer must not run in sample mode")

    monkeypatch.setattr(llm_proposer, "propose_replan_patch", should_not_run)
    events = _events_mode(sample_trip, "Cut budget by 15%", "sample")
    proposal = next(e for e in events if e["type"] == "proposal")
    assert proposal["proposer"] == "deterministic"


def test_replan_sse_api_and_legacy_snapshot_apply(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/travel/replan/stream", json={"tripId": sample_trip, "instruction": "swap hotel"})
        assert r.status_code == 200
        assert "text/event-stream" in r.headers.get("content-type", "")
        events = [json.loads(line[6:].strip()) for line in r.text.splitlines() if line.startswith("data: ")]
        proposal = next(e for e in events if e["type"] == "proposal")
        assert events[-1]["type"] == "done"
        # apply with legacySnapshot stored on the same revision
        res = client.post(f"/api/trips/{sample_trip}/patches/apply", json={
            "patch": proposal["patch"], "legacySnapshot": {"phase": 9, "marker": "legacy-view"},
        })
        assert res.status_code == 200
        assert res.json()["trip"]["legacySnapshot"]["marker"] == "legacy-view"
        assert res.json()["revisionSeq"] == 2
        # unknown trip -> 404 JSON error
        r = client.post("/api/travel/replan/stream", json={"tripId": "missing", "instruction": "swap hotel"})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"
        # missing tripId -> 422
        r = client.post("/api/travel/replan/stream", json={"instruction": "swap hotel"})
        assert r.status_code == 422
