"""TW 4.0 proactive planning guardrails tests (M2.1b start)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
from services.agent import planning_guard
from services.errors import TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _sample_draft():
    st = sample_v2.build_sample_state("t_guard")
    # only the draft fields the wizard sends
    return {
        "origin": st["origin"], "destination": st["destination"],
        "dateFrom": st["dateFrom"], "dateTo": st["dateTo"], "travelers": st["travelers"],
        "budget": {"total": st["budget"]["total"], "currency": st["budget"]["currency"]},
        "selections": st["selections"], "itinerary": st["itinerary"], "locks": st["locks"],
    }


def test_budget_overrun_advisory_and_dismiss_key(env):
    draft = _sample_draft()
    draft["budget"]["total"] = 2000  # selections alone already exceed this draft budget
    first = planning_guard.advisories_for_draft({"step": "hotels", "draft": draft})
    assert first["schemaVersion"] == "1.0" and first["step"] == "hotels"
    rule_ids = [a["ruleId"] for a in first["advisories"]]
    assert "budget_over" in rule_ids
    adv = next(a for a in first["advisories"] if a["ruleId"] == "budget_over")
    assert adv["severity"] == "warning" and "over" in adv["message"].lower()
    assert adv["dismissKey"].startswith("dis_")
    assert adv["action"]["kind"] == "find_cheaper"
    # dismiss hides it
    second = planning_guard.advisories_for_draft({"step": "hotels", "draft": draft, "dismissed": [adv["dismissKey"]]})
    assert "budget_over" not in [a["ruleId"] for a in second["advisories"]]
    # material change (different hotel price) re-surfaces with new dismiss key
    draft2 = _sample_draft()
    draft2["budget"]["total"] = 1000
    third = planning_guard.advisories_for_draft({"step": "hotels", "draft": draft2, "dismissed": [adv["dismissKey"]]})
    b3 = next(a for a in third["advisories"] if a["ruleId"] == "budget_over")
    assert b3["dismissKey"] != adv["dismissKey"]


def test_hotel_nights_mismatch_advisory(env):
    draft = _sample_draft()
    draft["selections"]["hotel"] = {"name": "Casa Fuster", "nights": 2, "total": 680}
    res = planning_guard.advisories_for_draft({"step": "hotels", "draft": draft})
    adv = next(a for a in res["advisories"] if a["ruleId"] == "hotel_nights")
    assert adv["severity"] == "warning" and "hotel is for 2 night" in adv["message"].lower()
    assert adv["action"]["step"] == "hotels"


def test_pace_attractions_advisory_and_max_two_visible(env):
    draft = _sample_draft()
    draft["budget"]["total"] = 100000  # silence budget warning
    draft["selections"]["attractions"] = [{"id": f"a{i}", "name": f"Stop {i}", "cost": 10} for i in range(16)]
    res = planning_guard.advisories_for_draft({"step": "attractions", "draft": draft})
    ids = [a["ruleId"] for a in res["advisories"]]
    assert "pace_attractions" in ids
    assert len(res["advisories"]) <= 2
    adv = next(a for a in res["advisories"] if a["ruleId"] == "pace_attractions")
    assert "16 attractions" in adv["message"] and adv["severity"] == "warning"
    # add hotel mismatch + budget overrun too -> 2 visible and hiddenCount tracks the rest
    draft["budget"]["total"] = 1000
    draft["selections"]["hotel"] = {"name": "X", "nights": 1, "total": 100}
    draft["selections"]["flight"] = {"airline": "X", "total": 9000}
    res2 = planning_guard.advisories_for_draft({"step": "attractions", "draft": draft})
    assert len(res2["advisories"]) == 2 and res2["hiddenCount"] >= 0
    assert res2["totalActive"] == 3 and res2["hiddenCount"] == 1


def test_advisory_step_validation_and_api_no_mutation(env, client):
    with pytest.raises(TripWiseError):
        planning_guard.advisories_for_draft({"step": "unknown", "draft": {}})
    with pytest.raises(TripWiseError):
        planning_guard.advisories_for_draft({"step": "hotels", "draft": []})

    draft = _sample_draft()
    r = client.post("/api/travel/planning-advisories", json={"step": "destinations", "draft": draft})
    assert r.status_code == 200
    body = r.json()
    assert body["step"] == "destinations" and isinstance(body["advisories"], list)
    # endpoint is pure: no trips or agent events created
    conn = store.connect()
    try:
        assert conn.execute("SELECT COUNT(*) AS c FROM trips").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM agent_events").fetchone()["c"] == 0
    finally:
        conn.close()
    bad = client.post("/api/travel/planning-advisories", json={"step": "nope", "draft": draft})
    assert bad.status_code == 422
