"""S2/C3 workflow, metrics and Plan Arena tests."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import arena_service, checker, eval_service, sample_v2, store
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
    store.create_trip(sample_v2.build_sample_state("t_arena"))
    return "t_arena"


async def _collect(trip_id=None):
    return [json.loads(raw[6:].strip()) async for raw in arena_service.stream_arena(trip_id) if raw.startswith("data: ")]


def _events(trip_id=None):
    return asyncio.run(_collect(trip_id))


def test_sample_workflow_has_critic_reject_revise_approve(env):
    wf = eval_service.build_sample_workflow()
    assert len(wf) == 9
    critic = [w for w in wf if w["role"] == "critic"]
    assert [c["status"] for c in critic] == ["rejected", "approved"]
    assert "Over budget" in critic[0]["summary"]
    assert "Casa Fuster" in critic[0]["summary"]
    assert wf[0]["agentId"] == "orchestrator"
    assert all(w.get("stepId") and w.get("status") for w in wf)


def test_arena_stream_replay_scorecard_and_missing_metrics(env, sample_trip):
    events = _events(sample_trip)
    wf = [e for e in events if e["type"] == "workflow"]
    assert len(wf) == 9
    arena = next(e for e in events if e["type"] == "arena")
    assert arena["source"] == "replayed" and arena["label"] == "Replayed benchmark"
    deep = arena["scorecard"]["deep"]
    quick = arena["scorecard"]["quick"]
    assert deep["tokens"] == 18400 and deep["criticRevisions"] == 1
    assert quick["tokens"] is None  # never invented when not reported
    assert quick["tokensReported"] is False
    assert "Deep" in arena["deepWin"]
    assert events[-1]["type"] == "done"


def test_record_and_list_runs_metrics(env, sample_trip):
    r1 = eval_service.record_run(trip_id=sample_trip, mode="sample", source="sample",
                                 agents=["orchestrator"], tools_count=2, elapsed_ms=321,
                                 constraints_met=eval_service.evaluate_constraints(store.get_trip_state(sample_trip)))
    assert r1["tokensIn"] is None and r1["tokensReported"] is False and r1["costReported"] is False
    assert r1["constraintsMet"]["budget"] is False  # sample v2 over budget initially
    r2 = eval_service.record_run(trip_id=sample_trip, mode="deep", source="live",
                                 agents=["orchestrator", "critic"], tools_count=5, elapsed_ms=1234,
                                 tokens_in=1000, tokens_out=500, cost_usd=0.12, critic_revisions=1)
    assert r2["tokensReported"] and r2["costReported"]
    runs = store.list_runs(sample_trip)
    assert len(runs) == 2 and {r["mode"] for r in runs} == {"sample", "deep"}


def test_arena_merge_applies_deep_day2_fix_and_rejects_noop(env, sample_trip):
    res = arena_service.merge_arena(sample_trip, {"1": {"source": "deep"}}, base_run_id="arena-deep-fixture")
    assert res["status"] == "applied" and res["revisionSeq"] == 2
    day2 = {i["id"]: i for i in res["trip"]["itinerary"]["days"][1]["items"]}
    assert day2["d2-park"]["time"] == "12:00" and day2["d2-lunch"]["time"] == "14:00"
    assert res["appliedDays"] == ["1:deep"]
    findings = checker.run_checks(res["trip"])
    assert not any(f["ruleId"] == "SCHEDULE-OVERLAP" and "Day 2" in f["title"] for f in findings)
    # repeating the merge is a no-op error
    from services.errors import PatchError
    with pytest.raises(PatchError) as ei:
        arena_service.merge_arena(sample_trip, {"1": {"source": "deep"}})
    assert ei.value.code == "noop"


def test_arena_api(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/travel/arena/stream", json={"tripId": sample_trip})
        assert r.status_code == 200 and "text/event-stream" in r.headers.get("content-type", "")
        events = [json.loads(l[6:].strip()) for l in r.text.splitlines() if l.startswith("data: ")]
        assert any(e["type"] == "arena" for e in events)
        g = client.get(f"/api/trips/{sample_trip}/arena")
        assert g.status_code == 200 and g.json()["source"] == "replayed"
        r = client.post(f"/api/trips/{sample_trip}/arena/merge", json={
            "baseRunId": "arena-deep-fixture",
            "pickByDay": {"1": {"source": "deep"}},
            "baseRevisionSeq": 1,
            "legacySnapshot": {"marker": "arena"},
        })
        assert r.status_code == 200 and r.json()["trip"]["legacySnapshot"]["marker"] == "arena"
