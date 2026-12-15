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


async def _collect(trip_id=None, language="en"):
    return [json.loads(raw[6:].strip()) async for raw in arena_service.stream_arena(trip_id, language=language) if raw.startswith("data: ")]


def _events(trip_id=None):
    return asyncio.run(_collect(trip_id))


def _plan(title, total_cost, days=5):
    return json.dumps({
        "title": title,
        "summary": f"Summary for {title}",
        "totalEstimatedCost": total_cost,
        "days": [
            {"day": i + 1, "title": f"Day {i + 1} in Barcelona", "items": [
                {"time": "09:00", "activity": f"Morning walk {i + 1}", "location": "Barcelona", "cost": 10},
                {"time": "12:00", "activity": f"Lunch {i + 1}", "location": "Barcelona", "cost": 20},
            ]}
            for i in range(days)
        ],
    })


def test_sample_workflow_has_critic_reject_revise_approve(env):
    wf = eval_service.build_sample_workflow()
    assert len(wf) == 9
    critic = [w for w in wf if w["role"] == "critic"]
    assert [c["status"] for c in critic] == ["rejected", "approved"]
    assert "Over budget" in critic[0]["summary"]
    assert "Casa Fuster" in critic[0]["summary"]
    assert wf[0]["agentId"] == "orchestrator"
    assert all(w.get("stepId") and w.get("status") for w in wf)


def test_arena_live_stream_real_results_checks_and_runs(env, sample_trip, monkeypatch):
    async def fake_quick(system_prompt, user_message):
        assert "Barcelona" in user_message and "2027" in user_message or "dates" in user_message
        return {"text": _plan("Quick live plan", 3200), "tokensIn": None, "tokensOut": None,
                "totalTokens": None, "costUsd": None, "toolCalls": 0,
                "model": "fake-quick-model", "engine": "openJiuwen Native"}

    async def fake_deep(system_prompt, user_message):
        return {"text": _plan("Deep live plan", 3600), "tokensIn": 1000, "tokensOut": 500,
                "totalTokens": 1500, "costUsd": 0.12, "toolCalls": 3,
                "model": "agent", "engine": "JiuwenSwarm"}

    monkeypatch.setattr(arena_service, "_quick_completion", fake_quick)
    monkeypatch.setattr(arena_service, "_deep_completion", fake_deep)

    events = _events(sample_trip)
    assert any(e["type"] == "step" and e["status"] == "running" for e in events)
    arena = next(e for e in events if e["type"] == "arena")
    assert arena["source"] == "live" and arena["live"] is True and arena["label"] == "Live run on this trip"
    q = arena["scorecard"]["quick"]
    d = arena["scorecard"]["deep"]
    assert q["status"] == "ok" and d["status"] == "ok"
    assert q["tokens"] is None and q["tokensReported"] is False  # never invented
    assert d["tokens"] == 1500 and d["tokensReported"] is True and d["costUsd"] == 0.12
    assert d["toolCalls"] == 3
    assert q["constraintsMet"] == {"validJson": True, "coversDays": True, "withinBudget": True}
    assert d["constraintsMet"] == {"validJson": True, "coversDays": True, "withinBudget": False}
    assert arena["results"]["quick"]["parsed"] is True
    assert arena["results"]["quick"]["title"] == "Quick live plan"
    assert len(arena["results"]["quick"]["days"]) == 5
    assert "Morning walk 1" in arena["results"]["quick"]["days"][0]["items"]
    assert arena["results"]["deep"]["totalEstimatedCost"] == 3600
    assert arena["verdict"]["kind"] == "quick_more"
    assert "Quick Planning passed more checks" in arena["deepWin"]
    assert events[-1]["type"] == "done"
    runs = store.list_runs(sample_trip)
    assert {r["mode"] for r in runs} == {"quick", "deep"}
    assert all(r["source"] == "live" for r in runs)


def test_arena_live_reports_unavailable_engines_without_fake_data(env, sample_trip, monkeypatch):
    async def no_quick(system_prompt, user_message):
        raise arena_service.ArenaEngineError("missing_key", "Quick Planning has no model API key.", unavailable=True)

    async def no_deep(system_prompt, user_message):
        raise arena_service.ArenaEngineError("gateway_unavailable", "Deep Planning needs a local JiuwenSwarm gateway.", unavailable=True)

    monkeypatch.setattr(arena_service, "_quick_completion", no_quick)
    monkeypatch.setattr(arena_service, "_deep_completion", no_deep)

    events = _events(sample_trip)
    arena = next(e for e in events if e["type"] == "arena")
    q = arena["scorecard"]["quick"]
    d = arena["scorecard"]["deep"]
    assert q["status"] == "unavailable" and q["code"] == "missing_key"
    assert d["status"] == "unavailable" and d["code"] == "gateway_unavailable"
    assert q["tokens"] is None and d["tokens"] is None
    assert q["elapsedMs"] is not None and d["elapsedMs"] is not None
    assert arena["results"] == {"quick": None, "deep": None}
    assert arena["verdict"]["kind"] == "none"
    assert "18400" not in json.dumps(arena)
    assert "Replayed benchmark" not in json.dumps(arena)
    assert store.list_runs(sample_trip) == []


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


def test_arena_api(env, sample_trip, monkeypatch):
    from main import app

    async def fake_quick(system_prompt, user_message):
        return {"text": _plan("Quick API plan", 3200), "tokensIn": None, "tokensOut": None,
                "totalTokens": None, "costUsd": None, "toolCalls": 0,
                "model": "fake-quick", "engine": "openJiuwen Native"}

    async def fake_deep(system_prompt, user_message):
        return {"text": _plan("Deep API plan", 3300), "tokensIn": 200, "tokensOut": 100,
                "totalTokens": 300, "costUsd": 0.03, "toolCalls": 2,
                "model": "agent", "engine": "JiuwenSwarm"}

    monkeypatch.setattr(arena_service, "_quick_completion", fake_quick)
    monkeypatch.setattr(arena_service, "_deep_completion", fake_deep)
    with TestClient(app) as client:
        r = client.post("/api/travel/arena/stream", json={"tripId": sample_trip, "language": "en"})
        assert r.status_code == 200 and "text/event-stream" in r.headers.get("content-type", "")
        events = [json.loads(l[6:].strip()) for l in r.text.splitlines() if l.startswith("data: ")]
        arena = next(e for e in events if e["type"] == "arena")
        assert arena["source"] == "live" and arena["live"] is True
        assert arena["results"]["deep"]["title"] == "Deep API plan"
        g = client.get(f"/api/trips/{sample_trip}/arena")
        assert g.status_code == 200 and g.json()["source"] == "live"
        assert len(g.json()["storedRuns"]) == 2
        r = client.post(f"/api/trips/{sample_trip}/arena/merge", json={
            "baseRunId": "arena-deep-fixture",
            "pickByDay": {"1": {"source": "deep"}},
            "baseRevisionSeq": 1,
            "legacySnapshot": {"marker": "arena"},
        })
        assert r.status_code == 200 and r.json()["trip"]["legacySnapshot"]["marker"] == "arena"
