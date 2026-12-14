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
