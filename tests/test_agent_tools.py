"""TW 4.0 read-only tool catalog and deterministic edit_trip workflow tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import flight_status_service, sample_v2, store, watch_service
from services.agent import catalog, proposals as proposal_service, workflows
from services.errors import TripWiseError


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    store.init_db()
    return tmp_path


def _sample_trip(trip_id="t_tools"):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    return trip_id


def test_catalog_is_read_only_and_validates_args(env):
    tools = catalog.list_tools()
    names = {t["name"] for t in tools}
    assert {"get_trip", "get_weather", "get_quotes", "get_flight_status", "get_routing",
            "get_official_sources", "get_bookings", "get_spend", "get_travel_memory", "get_group",
            "get_debrief", "get_providers"} == names
    assert all(t["kind"] == "read" and t["permission"] == "read" for t in tools)
    assert not any(k in n for n in names for k in ("apply", "propose", "delete", "update", "fetch_url"))
    tid = _sample_trip("t_tools_ro")
    with pytest.raises(TripWiseError) as exc:
        catalog.call_tool(tid, "apply_patch", {})
    assert exc.value.code == "invalid_tool"
    with pytest.raises(TripWiseError):
        catalog.call_tool(tid, "get_trip", {"unexpected": True})
    with pytest.raises(TripWiseError):
        catalog.call_tool("missing-trip", "get_trip", {})


def test_all_read_tools_never_mutate_trip_or_proposals(env, monkeypatch):
    import json
    tid = _sample_trip("t_tools_no_mutate")
    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "unavailable", "reason": "no_coordinates", "days": [], "summary": "unavailable",
    })
    before = json.dumps(store.get_trip_state(tid), sort_keys=True)
    for name in sorted(t["name"] for t in catalog.list_tools()):
        args = {"dayIndex": 0} if name == "get_routing" else {}
        res = catalog.call_tool(tid, name, args)
        assert "available" in res
    after = json.dumps(store.get_trip_state(tid), sort_keys=True)
    assert after == before
    assert proposal_service.list_proposals(tid) == []


def test_get_bookings_redacts_payment_data(env):
    import json
    tid = _sample_trip("t_tools_redact")
    st = store.get_trip_state(tid)
    st.pop("revisionSeq", None)
    st["bookings"] = [{
        "id": "b1", "type": "hotel", "provider": "Hotel Arts", "confirmation": "CONF-1",
        "status": "confirmed", "cardNumber": "4111 1111 1111 1111", "cvv": "123",
        "note": "Paid with 4111-1111-1111-1111, CVV: 456",
    }]
    store.save_trip(tid, st, label="Seed sensitive booking", source="manual")
    res = catalog.call_tool(tid, "get_bookings")
    text = json.dumps(res)
    assert "4111" not in text and "CONF-1" in text
    booking = res["data"]["bookings"][0]
    assert "cardNumber" not in booking and "cvv" not in booking
    assert "REDACTED" in booking["note"]


def test_catalog_local_tools(env):
    tid = _sample_trip("t_tools_local")
    trip = catalog.call_tool(tid, "get_trip")
    assert trip["available"] is True and trip["data"]["days"][0]["date"] == "2027-06-12"
    assert len(trip["data"]["days"]) == 5 and trip["data"]["locks"]["flights"] is True

    bookings = catalog.call_tool(tid, "get_bookings")
    assert bookings["available"] is True and "booking" in bookings["summary"].lower()
    spend = catalog.call_tool(tid, "get_spend")
    assert spend["available"] is True and spend["data"]["budgetTotal"] == 3400
    memory = catalog.call_tool(tid, "get_travel_memory")
    assert memory["available"] is True and "memories" in memory["data"]
    group = catalog.call_tool(tid, "get_group")
    assert group["available"] is True and "memberCount" in group["data"]
    debrief = catalog.call_tool(tid, "get_debrief")
    assert debrief["available"] is True and "suggestions" in debrief["data"]
    providers = catalog.call_tool(tid, "get_providers")
    assert providers["available"] is True and providers["data"]["liveData"]["anyConfigured"] is False

    official = catalog.call_tool(tid, "get_official_sources")
    assert official["available"] is True and official["evidence"]
    ev = official["evidence"][0]
    assert ev["sourceType"] == "official" and ev["provider"] == "travel_info_service"
    assert "Spain" in official["data"]["profile"]["country"]


def test_weather_tool_honesty_and_live_evidence(env, monkeypatch):
    tid = _sample_trip("t_tools_weather")
    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "unavailable", "forecastEligible": False, "forecastStatus": "outside_window",
        "reason": "outside_window", "summary": "Outside forecast window", "days": [],
    })
    unavailable = catalog.call_tool(tid, "get_weather")
    assert unavailable["available"] is False and unavailable["evidence"] == []
    assert unavailable["reason"] == "outside_window"

    monkeypatch.setattr(watch_service, "get_live_forecast", lambda trip_id, force=False: {
        "status": "ok", "provider": "Open-Meteo", "fetchedAt": "2027-06-05T10:00:00Z",
        "source": "live_forecast", "forecastEligible": True, "days": [
            {"date": "2027-06-13", "precipProbability": 0.7, "maxTemp": 22, "minTemp": 14},
        ], "summary": "70% precipitation on 2027-06-13", "peakDate": "2027-06-13", "peakProbability": 0.7,
    })
    live = catalog.call_tool(tid, "get_weather")
    assert live["available"] is True and live["evidence"]
    ev = live["evidence"][0]
    assert ev["sourceType"] == "live" and ev["sourceUrl"].startswith("https://api.open-meteo.com/")
    assert "70%" in ev["value"] and ev["expiresAt"]


def test_flight_status_routing_quotes_tools(env):
    tid = _sample_trip("t_tools_more")
    # manual flight status is not set yet and must not claim live
    unset = catalog.call_tool(tid, "get_flight_status")
    assert unset["available"] is False and unset["reason"] == "not_set"
    flight_status_service.set_status(tid, "delayed", delay_min=45, gate="B12")
    fs = catalog.call_tool(tid, "get_flight_status")
    assert fs["available"] is True and fs["evidence"]
    ev = fs["evidence"][0]
    assert ev["sourceType"] == "official" and ev["method"] == "manual_entry"
    assert "delayed" in fs["summary"].lower()

    routing = catalog.call_tool(tid, "get_routing", {"dayIndex": 0, "mode": "walk"})
    assert routing["available"] is True and routing["evidence"]
    assert routing["evidence"][0]["sourceType"] == "estimate"
    with pytest.raises(TripWiseError):
        catalog.call_tool(tid, "get_routing", {"dayIndex": 99})

    quotes = catalog.call_tool(tid, "get_quotes")
    assert quotes["available"] is False and quotes["reason"] == "provider_not_configured"


def test_edit_trip_workflow_creates_verified_proposal_without_mutation(env):
    tid = _sample_trip("t_workflow")
    res = workflows.run_edit_trip(tid, "Swap hotel to a boutique under $420/night", auth_mode="local_anonymous")
    assert res["status"] == "proposal_created"
    prop = res["proposal"]
    assert prop["status"] == "pending" and prop["kind"] == "plan_edit"
    assert prop["confidence"] == "low"  # no external evidence attached
    run = res["run"]
    assert run["status"] == "done" and run["workflow"] == "edit_trip_v1"
    assert run["costReported"] is False and run["costUsd"] is None
    assert any(c["tool"] == "get_trip" for c in run["toolCallsList"])
    assert prop["id"] in run["result"]["proposalIds"]
    # no mutation before approval
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    # approving the created proposal applies it
    approved = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                                  base_revision_seq=prop["baseRevisionSeq"], actor="local")
    assert approved["status"] == "approved"
    st = store.get_trip_state(tid)
    assert st["selections"]["hotel"]["name"] == "Casa Fuster Hotel"

    # unsupported command produces an honest no-proposal result, no new revision
    before = store.get_trip_state(tid)["revisionSeq"]
    res2 = workflows.run_edit_trip(tid, "Paint the hotel purple")
    assert res2["status"] == "no_proposal" and res2["proposal"] is None
    assert res2["reason"]
    assert store.get_trip_state(tid)["revisionSeq"] == before


def test_edit_workflow_stale_base_revision(env):
    tid = _sample_trip("t_workflow_stale")
    with pytest.raises(TripWiseError) as exc:
        workflows.run_edit_trip(tid, "Swap hotel to a boutique under $420/night", base_revision_seq=99)
    assert exc.value.code == "stale_proposal"
