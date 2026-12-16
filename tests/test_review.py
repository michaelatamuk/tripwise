"""S2 Trip Review Board backend tests."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, evidence, llm_proposer, patch_engine, review_service, sample_v2, scenario_service, store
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
    store.create_trip(sample_v2.build_sample_state("t_review"))
    return "t_review"


async def _collect(trip_id):
    return [json.loads(raw[6:].strip()) async for raw in review_service.stream_review(trip_id) if raw.startswith("data: ")]


def _events(trip_id):
    return asyncio.run(_collect(trip_id))


def test_review_stream_has_lanes_workflow_and_narratives(env, sample_trip):
    events = _events(sample_trip)
    wf = [e for e in events if e["type"] == "workflow"]
    assert len(wf) == 7
    assert {w["agentId"] for w in wf} >= {"orchestrator", "budget_reviewer", "logistics_reviewer", "weather_reviewer", "fit_reviewer", "evidence_reviewer", "review_judge"}
    findings_evt = next(e for e in events if e["type"] == "findings")
    assert set(findings_evt["lanes"].keys()) == {"budget", "logistics", "weather", "fit", "evidence"}
    assert findings_evt["source"] == "Local checks · sample review (no AI)"
    ids = {f["id"] for f in findings_evt["findings"]}
    assert {"f-budget", "f-weather-d2-d2-park", "f-evidence-estimates"} <= ids
    assert findings_evt["scoreBefore"] < 100
    assert findings_evt["applyableCount"] >= 5
    assert all(findings_evt["narratives"][l] for l in findings_evt["lanes"])
    assert events[-1]["type"] == "done"
    # read-only: no revision created
    assert store.get_trip_state(sample_trip)["revisionSeq"] == 1


def _events_mode(trip_id, mode):
    async def _run():
        return [json.loads(raw[6:].strip()) async for raw in review_service.stream_review(trip_id, mode=mode) if raw.startswith("data: ")]
    return asyncio.run(_run())


def test_ai_review_proposals_are_validated_and_invalid_ones_ignored(env, sample_trip, monkeypatch):
    monkeypatch.setattr(llm_proposer, "available", lambda: True)
    monkeypatch.setattr(llm_proposer, "model_name", lambda: "test-model")

    async def fake(state, finding, timeout_sec=20.0, language="en"):
        if finding["id"] == "f-budget":
            return {"id": "ai-review", "tripId": state["id"], "label": "AI hotel trim", "source": "ai",
                    "summary": "Trim hotel to stay within budget", "changes": [],
                    "ops": [{"op": "swap_hotel", "fields": {
                        "name": "Boutique Value Stay", "neighborhood": "Eixample",
                        "pricePerNight": 320, "nights": 4, "total": 1280, "currency": "USD"}}]}
        return {"id": "bad", "tripId": state["id"], "label": "Bad", "source": "ai", "summary": "bad",
                "ops": [{"op": "update_item", "itemId": "d1-arr", "fields": {"activity": "Hacked"}}]}

    monkeypatch.setattr(llm_proposer, "propose_review_fix", fake)
    events = _events_mode(sample_trip, "auto")
    findings_evt = next(e for e in events if e["type"] == "findings")
    assert findings_evt["aiSuggestions"] == 1
    fbudget = next(f for f in findings_evt["findings"] if f["id"] == "f-budget")
    assert fbudget["aiFix"]["validatedBy"] == "patch_engine" and fbudget["aiFix"]["model"] == "test-model"
    assert fbudget["aiFix"]["patch"]["source"] == "ai"
    assert not any(f.get("aiFix") for f in findings_evt["findings"] if f["id"] != "f-budget")
    res = patch_engine.apply_patch(sample_trip, fbudget["aiFix"]["patch"], base_revision_seq=1)
    assert res["revisionSeq"] == 2 and res["trip"]["selections"]["hotel"]["name"] == "Boutique Value Stay"


def test_ai_review_proposals_not_called_in_sample_mode(env, sample_trip, monkeypatch):
    monkeypatch.setattr(llm_proposer, "available", lambda: True)

    async def should_not_run(*a, **k):
        raise AssertionError("AI review proposer must not run in sample mode")

    monkeypatch.setattr(llm_proposer, "propose_review_fix", should_not_run)
    events = _events(sample_trip)
    findings_evt = next(e for e in events if e["type"] == "findings")
    assert not any(f.get("aiFix") for f in findings_evt["findings"])


def _live_budapest_state(trip_id="live_budapest"):
    st = sample_v2.build_sample_state(trip_id)
    st.update({
        "title": "Budapest, Hungary", "destination": "Budapest, Hungary",
        "origin": "Tel Aviv", "legacySnapshot": {}, "weatherSnapshot": {},
        "budget": {"total": 2000, "currency": "USD", "city_tax": 0, "onsite": 300, "notes": ""},
        "selections": {
            "flight": {"airline": "Wizz Air", "flightNo": "W6 123", "from": "TLV", "to": "BUD",
                       "price": 420, "currency": "USD"},
            "hotel": {"name": "Danube Boutique Hotel", "pricePerNight": 120, "nights": 3,
                      "total": 360, "currency": "USD", "roomType": "Double Room"},
            "car": {},
            "attractions": [{"id": "att-bath", "name": "Széchenyi Thermal Bath", "price": 60, "unitPrice": 30,
                             "currency": "USD"}],
        },
        "itinerary": {"days": [{"date": "2027-07-01", "title": "Day 1", "items": [
            {"id": "b1-walk", "time": "10:00", "endTime": "11:00", "durationMin": 60,
             "activity": "Walk along the Danube", "location": "Pest", "cost": 0, "kind": "sight",
             "tags": [], "source": "manual", "notes": ""},
        ]}]},
    })
    return st


def test_live_trip_review_is_not_labelled_instant_preview_or_barcelona(env):
    st = _live_budapest_state("live_review_1")
    store.create_trip(st, label="Live trip", source="manual")
    review = review_service.build_review(store.get_trip_state("live_review_1"), mode=None)
    assert review["reviewMode"] == "trip"
    assert review["source"] == "Local checks on this trip"
    ev = next(f for f in review["findings"] if f["id"] == "f-evidence-estimates")
    assert "Instant Preview" not in ev["detail"] and "sample" not in ev["detail"].lower()
    assert not ev["disabledReason"]
    assert "not connected" not in json.dumps(ev).lower()
    assert ev["detail"].startswith("Prices in this plan are estimates from the planner, not live fares or confirmed availability.")
    assert "Check final prices with the airline, hotel or ticket provider before booking." in ev["detail"]
    blob = json.dumps(review["narratives"], ensure_ascii=False)
    for bcn in ("Casa Fuster", "Sagrada", "Park Güell", "Casa Batlló", "Mercat del Born"):
        assert bcn not in blob
    claims = evidence.build_claims(store.get_trip_state("live_review_1"))
    fields = [c["field"] for c in claims]
    assert fields == ["flights.price", "hotel.price", "hotel.availability", "attractions.att-bath.price"]
    assert evidence.coverage(claims)["total"] == 4
    # live trip over budget must not offer the Barcelona sample hotel swap
    over = _live_budapest_state("live_review_over")
    over["budget"]["total"] = 500
    store.create_trip(over, label="Live over budget", source="manual")
    f_budget = next(f for f in review_service.build_review(store.get_trip_state("live_review_over"))["findings"]
                    if f["id"] == "f-budget")
    assert f_budget["fixable"] is False and f_budget["fixPatch"] is None
    assert "Casa Fuster" not in json.dumps(f_budget)
    # live scenarios keep the trip's own hotel and never mention Barcelona landmarks
    variants = scenario_service.build_scenarios("live_review_1")["variants"]
    vblob = json.dumps(variants, ensure_ascii=False)
    assert "Danube Boutique Hotel" in vblob and "Hotel Arts" not in vblob
    for bcn in ("Casa Fuster", "Sagrada", "Park Güell", "Girona"):
        assert bcn not in vblob


def test_apply_safe_fixes_improves_score_and_clears_blockers(env, sample_trip):
    review = review_service.build_review(store.get_trip_state(sample_trip))
    fix_ids = [f["id"] for f in review["findings"] if f.get("fixable") and f.get("fixPatch")]
    res = review_service.apply_review_fixes(sample_trip, fix_ids)
    assert res["status"] == "applied" and res["revisionSeq"] == 2
    trip = res["trip"]
    # budget under after swapping hotel to Casa Fuster
    summary = checker.compute_budget_summary(trip)
    assert summary["allIn"] == 3260 and summary["over"] == 0
    # Day 2 afternoon indoor swing + timing fixed + market swapped + vegetarian dinner
    d2 = {i["id"]: i for i in trip["itinerary"]["days"][1]["items"]}
    assert d2["d2-park"]["activity"] == "Casa Batlló visit"
    assert d2["d2-lunch"]["time"] == "13:00"
    d3 = {i["id"]: i for i in trip["itinerary"]["days"][2]["items"]}
    assert d3["d3-born"]["activity"] == "Santa Maria del Mar visit"
    assert "vegetarian" in d3["d3-dinner"]["tags"]
    assert "d2-beach" not in d2  # fit fix removed beach
    assert res["scoreAfter"] > 0
    assert res["applied"] == fix_ids
    # remaining checks have no blockers
    remaining = checker.run_checks(trip)
    assert not any(f["severity"] == "blocker" for f in remaining)
    assert not any(f["ruleId"] == "SCHEDULE-OVERLAP" for f in remaining)
    assert not any(f["ruleId"] == "WEATHER-RISK" for f in remaining)
    assert not any(f["ruleId"] == "OPENING-HOURS" for f in remaining)


def test_locked_findings_disabled_and_skipped(env, sample_trip):
    st = store.get_trip_state(sample_trip)
    st.pop("revisionSeq")
    st["locks"]["hotel"] = True
    st["locks"]["items"] = ["d2-park"]
    store.save_trip(sample_trip, st, label="Locks", source="manual")
    review = review_service.build_review(store.get_trip_state(sample_trip))
    by_id = {f["id"]: f for f in review["findings"]}
    assert by_id["f-budget"]["fixable"] is False
    assert "locked" in by_id["f-budget"]["disabledReason"].lower()
    assert by_id["f-weather-d2-d2-park"]["fixable"] is False
    # Applying only fixable still succeeds and skips locked
    fix_ids = [f["id"] for f in review["findings"] if f.get("fixable")]
    res = review_service.apply_review_fixes(sample_trip, fix_ids + ["f-budget"])
    assert "f-budget" in [s["id"] for s in res["skipped"]]
    assert "f-budget" not in res["applied"]
    assert res["trip"]["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"


def test_review_api_and_errors(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/travel/review/stream", json={"tripId": sample_trip})
        assert r.status_code == 200 and "text/event-stream" in r.headers.get("content-type", "")
        events = [json.loads(l[6:].strip()) for l in r.text.splitlines() if l.startswith("data: ")]
        fe = next(e for e in events if e["type"] == "findings")
        fix_ids = [f["id"] for f in fe["findings"] if f.get("fixable")]
        r = client.post(f"/api/trips/{sample_trip}/review/apply", json={"findingIds": fix_ids, "baseRevisionSeq": 1, "legacySnapshot": {"marker": "review-ui"}})
        assert r.status_code == 200
        j = r.json()
        assert j["status"] == "applied" and j["revisionSeq"] == 2
        assert j["trip"]["legacySnapshot"]["marker"] == "review-ui"
        assert j["scoreAfter"] >= 0
        # empty selection 422
        r = client.post(f"/api/trips/{sample_trip}/review/apply", json={"findingIds": []})
        assert r.status_code == 422
        # unknown finding 404
        r = client.post(f"/api/trips/{sample_trip}/review/apply", json={"findingIds": ["nope"]})
        assert r.status_code == 404
        # missing tripId 422
        r = client.post("/api/travel/review/stream", json={})
        assert r.status_code == 422
