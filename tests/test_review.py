"""S2 Trip Review Board backend tests."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, review_service, sample_v2, store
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
    assert findings_evt["source"] == "Local checks + cached review"
    ids = {f["id"] for f in findings_evt["findings"]}
    assert {"f-budget", "f-weather-d2-d2-park", "f-evidence-estimates"} <= ids
    assert findings_evt["scoreBefore"] < 100
    assert findings_evt["applyableCount"] >= 5
    assert all(findings_evt["narratives"][l] for l in findings_evt["lanes"])
    assert events[-1]["type"] == "done"
    # read-only: no revision created
    assert store.get_trip_state(sample_trip)["revisionSeq"] == 1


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
