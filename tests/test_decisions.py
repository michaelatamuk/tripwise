"""S6 Tradeoff Interrupts tests: pause/resume, timeout, concurrency, max 2 gates."""
import asyncio
import os
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import decisions, sample_v2, store
from services.errors import TripWiseError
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
    store.create_trip(sample_v2.build_sample_state("sample_t_dec"))
    return "sample_t_dec"


def _opts():
    return [{"id": "a", "label": "Option A", "impacts": {"money": 240}}, {"id": "b", "label": "Option B", "impacts": {"money": 0}}]


def test_decision_resume_and_validation(env):
    reg = decisions.DecisionRegistry()
    req = reg.create("t1", "Pick one", _opts(), timeout_sec=5, default_option_id="b")
    assert req["status"] == "pending"
    holder = {}
    def waiter():
        holder["result"] = asyncio.run(reg.wait(req["id"]))
    th = threading.Thread(target=waiter); th.start()
    time.sleep(0.05)
    resolved = reg.resolve(req["id"], "a")
    assert resolved["status"] == "resolved" and resolved["choiceId"] == "a"
    th.join(timeout=2)
    assert holder["result"]["choiceId"] == "a" and holder["result"]["status"] == "resolved"
    with pytest.raises(TripWiseError) as ei:
        reg.resolve(req["id"], "b")
    assert ei.value.status_code == 409 and ei.value.code == "already_resolved"
    with pytest.raises(TripWiseError) as ei2:
        reg.resolve("missing", "a")
    assert ei2.value.status_code == 404 and ei2.value.code == "unknown_decision"
    req_bad = reg.create("t1", "Pick", _opts(), 5, "b")
    with pytest.raises(TripWiseError):
        reg.resolve(req_bad["id"], "zzz")


def test_timeout_chooses_safe_default(env):
    reg = decisions.DecisionRegistry()
    req = reg.create("t1", "Pick", _opts(), timeout_sec=0, default_option_id="b")
    res = asyncio.run(reg.wait(req["id"]))
    assert res["status"] == "timed_out" and res["choiceId"] == "b"


def test_concurrent_decisions_are_isolated_and_max_two_gates():
    reg = decisions.DecisionRegistry()
    r1 = reg.create("t1", "First", _opts(), 5, "b")
    r2 = reg.create("t1", "Second", _opts(), 5, "b")
    reg.resolve(r2["id"], "a"); reg.resolve(r1["id"], "b")
    assert reg.get(r1["id"])["choiceId"] == "b" and reg.get(r2["id"])["choiceId"] == "a"
    budget = decisions.GateBudget(2)
    assert budget.allow() and budget.allow() and not budget.allow()


def test_tradeoff_choices_apply_validated_patches(env, sample_trip):
    gates = decisions.scripted_gates(sample_trip)
    state = store.get_trip_state(sample_trip)
    p1 = decisions.build_gate_patches(state, sample_trip, "gate-flight-budget")
    assert "nonstop-trim-hotel" in p1 and "raise-budget" in p1
    assert "one-stop-keep-hotel" not in p1
    assert all(p["source"] == "decision" and p["tripId"] == sample_trip for p in p1.values())
    reg = decisions.DecisionRegistry()
    req = reg.create(sample_trip, gates[0]["prompt"], gates[0]["options"], 10, "one-stop-keep-hotel", patches=p1)
    assert "_patches" not in req
    res = reg.resolve(req["id"], "nonstop-trim-hotel")
    assert res["applied"]["status"] == "applied" and res["applied"]["revisionSeq"] == 2
    assert res["applied"]["patch"]["source"] == "decision"
    st = store.get_trip_state(sample_trip)
    assert st["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    assert "Casa Fuster" in res["applied"]["summary"]
    # gate 2 is built from the fresh state and applies its own patched revision
    gate2 = gates[1]
    p2 = decisions.build_gate_patches(st, sample_trip, gate2["id"])
    assert "free-park" in p2 and "ticket-sagrada" not in p2
    req2 = reg.create(sample_trip, gate2["prompt"], gate2["options"], 10, gate2["defaultOptionId"], patches=p2)
    res2 = reg.resolve(req2["id"], "free-park")
    assert res2["applied"]["status"] == "applied" and res2["applied"]["revisionSeq"] == 3
    st2 = store.get_trip_state(sample_trip)
    park = next(i for d in st2["itinerary"]["days"] for i in d["items"] if i["id"] == "d2-park")
    assert park["cost"] == 0 and park["activity"].startswith("Free park morning")
    assert st2["budget"]["onsite"] == 660


def test_tradeoff_keep_option_leaves_plan_unchanged_and_raise_budget(env):
    store.create_trip(sample_v2.build_sample_state("t_trade_keep"))
    gates = decisions.scripted_gates("t_trade_keep")
    p1 = decisions.build_gate_patches(store.get_trip_state("t_trade_keep"), "t_trade_keep", "gate-flight-budget")
    reg = decisions.DecisionRegistry()
    req = reg.create("t_trade_keep", gates[0]["prompt"], gates[0]["options"], 5, "one-stop-keep-hotel", patches=p1)
    res = reg.resolve(req["id"], "one-stop-keep-hotel")
    assert "applied" not in res and store.get_trip_state("t_trade_keep")["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    req2 = reg.create("t_trade_keep", gates[0]["prompt"], gates[0]["options"], 5, "one-stop-keep-hotel", patches=p1)
    res2 = reg.resolve(req2["id"], "raise-budget")
    assert res2["applied"]["status"] == "applied" and res2["applied"]["revisionSeq"] == 2
    assert store.get_trip_state("t_trade_keep")["budget"]["total"] == 3640
    # timeout with a default that has no plan-change patch still resolves safely
    req3 = reg.create("t_trade_keep", gates[0]["prompt"], gates[0]["options"], 0, "one-stop-keep-hotel", patches=p1)
    res3 = asyncio.run(reg.wait(req3["id"]))
    assert res3["status"] == "timed_out" and res3["choiceId"] == "one-stop-keep-hotel"


def test_scripted_gates_and_api(env, sample_trip):
    gates = decisions.scripted_gates(sample_trip)
    assert len(gates) == 2
    assert all(2 <= len(g["options"]) <= 3 for g in gates)
    assert all("impacts" in o for g in gates for o in g["options"])
    assert gates[0]["defaultOptionId"] == "one-stop-keep-hotel"
    from main import app
    with TestClient(app) as client:
        # create via registry directly (same singleton as API), resolve by API
        req = decisions.registry.create(sample_trip, "API test", _opts(), 5, "b")
        r = client.post("/api/travel/decisions", json={"id": req["id"], "choiceId": "a"})
        assert r.status_code == 200 and r.json()["decision"]["choiceId"] == "a"
        r = client.post("/api/travel/decisions", json={"id": req["id"], "choiceId": "a"})
        assert r.status_code == 409 and r.json()["error"]["code"] == "already_resolved"
        assert client.post("/api/travel/decisions", json={"id": "nope", "choiceId": "a"}).status_code == 404
        assert client.post("/api/travel/decisions", json={}).status_code == 422
        assert client.post("/api/travel/decision-demo/stream", json={}).status_code == 422
