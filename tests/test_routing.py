"""P6-3 routing/transit adapter tests: live fixture adapter, labelled estimate fallback, Today legs."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, routing_service, sample_v2, store
from fastapi.testclient import TestClient


class FixtureTransitAdapter:
    name = "FixtureTransit"

    def route(self, prev, nxt, mode):
        if mode != "drive":
            raise routing_service.RoutingError("mode not supported by fixture")
        return {"sourceType": "live", "distanceKm": 7.5, "durationMin": 42,
                "checkedAt": "2027-06-05T10:00:00Z", "note": "fixture route"}


class BrokenAdapter:
    name = "BrokenRouting"

    def route(self, prev, nxt, mode):
        raise RuntimeError("provider timeout")


@pytest.fixture(autouse=True)
def _clear_adapters():
    routing_service.clear_adapters()
    yield
    routing_service.clear_adapters()


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("sample_t_route"), label="Created")
    return tmp_path


def test_estimate_modes_are_labelled_and_today_includes_legs(env):
    state = store.get_trip_state("sample_t_route")
    day = routing_service.day_legs(state, 1)
    assert day["mode"] == "drive"  # sample has a selected car
    assert len(day["legs"]) == 4  # 5 stops -> 4 legs
    assert day["liveCount"] == 0 and day["estimateCount"] == 4
    assert all(l["sourceType"] == "estimate" and l["isEstimate"] is True for l in day["legs"])
    assert all("Estimate" in l["sourceLabel"] and "not live" in l["note"].lower() for l in day["legs"])
    assert day["totalKm"] > 0 and day["totalMinutes"] > 0
    # Different modes produce sensible relative durations for the same leg
    a, b = (state["itinerary"]["days"][1]["items"][0], state["itinerary"]["days"][1]["items"][1])
    walk = routing_service.get_leg(a, b, "walk")
    drive = routing_service.get_leg(a, b, "drive")
    rail = routing_service.get_leg(a, b, "rail")
    ferry = routing_service.get_leg(a, b, "ferry")
    bus = routing_service.get_leg(a, b, "bus")
    assert walk["minutes"] > bus["minutes"] > 0 and rail["minutes"] < drive["minutes"] < walk["minutes"]
    assert ferry["minutes"] > 0 and all(x["sourceType"] == "estimate" for x in (walk, drive, rail, ferry, bus))
    # missing coordinates -> labelled estimate, no crash
    nocoord = routing_service.get_leg({"id": "a", "activity": "A"}, {"id": "b", "activity": "B"}, "walk")
    assert nocoord["minutes"] == 0 and "no coordinates" in nocoord["sourceLabel"].lower()
    # Today API includes the same legs payload
    from main import app
    with TestClient(app) as client:
        t = client.get("/api/trips/sample_t_route/today?demoDay=1&demoTime=10:00").json()
        assert len(t["legs"]["legs"]) == 4 and t["legs"]["liveCount"] == 0
        status = client.get("/api/routing/status").json()
        assert status["liveConfigured"] is False and status["providers"] == []
        assert "rail" in status["supportedModes"] and "ferry" in status["supportedModes"]


def test_live_adapter_used_and_schedule_warning_labels_live_vs_fallback(env):
    state = store.get_trip_state("sample_t_route")
    a, b = state["itinerary"]["days"][1]["items"][0], state["itinerary"]["days"][1]["items"][1]
    # no adapter -> estimate
    assert routing_service.get_leg(a, b, "drive")["sourceType"] == "estimate"
    # register fixture adapter -> live route, unsupported mode falls back to estimate
    routing_service.register_adapter(FixtureTransitAdapter())
    live = routing_service.get_leg(a, b, "drive")
    assert live["sourceType"] == "live" and live["minutes"] == 42 and live["distanceKm"] == 7.5
    assert live["provider"] == "FixtureTransit" and "Live route via FixtureTransit" == live["sourceLabel"]
    assert live["isEstimate"] is False
    fallback_mode = routing_service.get_leg(a, b, "walk")
    assert fallback_mode["sourceType"] == "estimate" and "fallbackReason" in fallback_mode
    # checker schedule warning uses live timing and labels evidence source as live_api
    findings = checker.run_checks(state)
    sched = [f for f in findings if f["ruleId"] == "SCHEDULE-OVERLAP"]
    assert sched, "sample day should have a schedule overlap finding"
    f = sched[0]
    assert "Live route via FixtureTransit" in f["detail"] or "via FixtureTransit" in f["detail"]
    ev = next(e for e in f["evidence"] if e["label"] == "Travel + buffer")
    assert ev["source"] == "live_api" and "live" in ev["value"] and "42 min" in ev["value"]
    from main import app
    with TestClient(app) as client:
        assert client.get("/api/routing/status").json()["liveConfigured"] is True
        t = client.get("/api/trips/sample_t_route/today?demoDay=1&demoTime=10:00").json()
        assert t["legs"]["liveCount"] == 4 and t["legs"]["estimateCount"] == 0
    # with adapters cleared, everything is back to labelled estimates
    routing_service.clear_adapters()
    sched_est = [x for x in checker.run_checks(state) if x["ruleId"] == "SCHEDULE-OVERLAP"][0]
    assert "Estimate" in sched_est["detail"]
    ev2 = next(e for e in sched_est["evidence"] if e["label"] == "Travel + buffer")
    assert ev2["source"] == "estimate" and "estimate" in ev2["value"]


def test_broken_adapter_falls_back_to_estimate_without_breaking(env):
    state = store.get_trip_state("sample_t_route")
    a, b = state["itinerary"]["days"][1]["items"][0], state["itinerary"]["days"][1]["items"][1]
    routing_service.register_adapter(BrokenAdapter())
    leg = routing_service.get_leg(a, b, "drive")
    assert leg["sourceType"] == "estimate" and leg["isEstimate"] is True
    assert "BrokenRouting" in leg["fallbackReason"] and "provider timeout" in leg["fallbackReason"]
    day = routing_service.day_legs(state, 1)
    assert day["estimateCount"] == len(day["legs"]) and day["liveCount"] == 0
    assert routing_service.day_legs(state, 99)["legs"] == []
