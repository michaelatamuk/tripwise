"""TW 4.0 deterministic mission workflows: plan_trip, reflow_day, calendar_update, watch_trip_event."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import calendar_service, flight_status_service, sample_v2, store
from services.agent import evidence as evidence_service, proposals as proposal_service
from fastapi.testclient import TestClient

ICS_HOTEL = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//EN
BEGIN:VEVENT
UID:hotel-in-1
SUMMARY:Check in: Hotel Arts Barcelona
DESCRIPTION:Booked with confirmation HA-7Q4K2M
DTSTART:20270613T143000
DTEND:20270613T150000
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _trip(trip_id):
    state = sample_v2.build_sample_state(trip_id)
    store.create_trip(state, label="Created", source="manual")
    return trip_id


def _run_mission(client, trip_id, kind, goal):
    r = client.post(f"/api/trips/{trip_id}/agent/missions", json={"kind": kind, "goal": goal})
    assert r.status_code == 200, r.text
    mission = r.json()["mission"]
    return client.post(f"/api/agent/missions/{mission['id']}/run", json={})


def test_plan_trip_sample_preset_creates_verified_proposal_without_mutation(client):
    tid = _trip("t_plan_preset")
    rr = _run_mission(client, tid, "plan_trip", {"text": "Swap hotel to a boutique"})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "plan_edit" and prop["status"] == "pending"
    assert data["run"]["workflow"] == "plan_trip_v1"
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Hotel Arts Barcelona"
    ap = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                            base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    assert store.get_trip_state(tid)["selections"]["hotel"]["name"] == "Casa Fuster Hotel"


def test_plan_trip_end_to_end_draft_proposal_apply_and_undo(client):
    state = sample_v2.build_sample_state("t_plan_full")
    state["selections"] = {"flight": {}, "hotel": {}, "car": {}, "attractions": []}
    state["itinerary"] = {"days": []}
    state["destination"] = ""
    state["title"] = "Draft trip"
    store.create_trip(state, label="Created", source="manual")
    rr = _run_mission(client, "t_plan_full", "plan_trip",
                      {"endToEnd": True, "forceSample": True, "text": "5 relaxed days, local food"})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "plan_edit" and prop["status"] == "pending"
    assert prop["patch"]["ops"][0]["op"] == "apply_plan"
    assert data["run"]["workflow"] == "plan_trip_v1"
    assert data["draft"]["destination"] == "Barcelona"
    # no mutation before approval
    before = store.get_trip_state("t_plan_full")
    assert not (before.get("itinerary") or {}).get("days")
    assert not (before.get("selections") or {}).get("hotel")
    ap = proposal_service.approve_proposal(
        prop["id"], preview_hash=prop["previewHash"], base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    after = store.get_trip_state("t_plan_full")
    assert after["destination"] == "Barcelona"
    assert after["selections"]["flight"]["airline"]
    assert after["selections"]["hotel"]["name"]
    assert after["selections"]["car"]["model"]
    assert len(after["selections"]["attractions"]) >= 2
    assert len((after["itinerary"] or {}).get("days") or []) >= 2
    assert all(it.get("id") for d in after["itinerary"]["days"] for it in d.get("items") or [])
    undone = proposal_service.undo_proposal(prop["id"])
    assert undone["status"] == "undone"
    restored = store.get_trip_state("t_plan_full")
    assert not (restored.get("itinerary") or {}).get("days")
    assert not (restored.get("selections") or {}).get("hotel")


def test_plan_trip_end_to_end_live_model_path(client, monkeypatch):
    from services.agent import planning_draft

    async def fake_live_task(task, state, brief, user_message, language):
        if task == "destinations":
            return [{"name": "Porto", "country": "Portugal", "matchScore": 92, "budgetScore": 85,
                     "weatherScore": 80, "estFlightCost": 120, "estHotelPerNight": 110,
                     "description": "Riverside city", "highlights": ["Ribeira"]}]
        if task == "flights":
            return [{"airline": "TAP Air Portugal", "route": "Paris CDG → Porto OPO", "departTime": "09:10",
                     "arriveTime": "10:40", "duration": "2h 30m", "stops": 0, "price": 145,
                     "class": "Economy", "pros": "Direct", "returnRoute": "Porto OPO → Paris CDG",
                     "returnDepartTime": "17:00", "returnArriveTime": "20:30", "returnDuration": "2h 30m"}]
        if task == "hotels":
            return [{"name": "Porto Ribeira Boutique", "type": "Boutique Hotel", "neighborhood": "Ribeira",
                     "pricePerNight": 120, "rating": 4.8, "matchScore": 93, "amenities": ["Breakfast"]}]
        if task == "carrental":
            return [{"company": "Guerin", "model": "Fiat 500", "carType": "Compact", "pricePerDay": 32,
                     "pickupLocation": "Porto Airport", "transmission": "Manual", "features": ["AC"], "rating": 4.2}]
        if task == "attractions":
            return [{"name": "Livraria Lello", "type": "Landmark", "description": "Historic bookshop",
                     "estimatedCost": 8, "duration": "1 hour", "rating": 4.8, "tips": "Go early", "url": ""}]
        return {"title": "Porto Days", "summary": "Two days by the Douro.",
                "totalEstimatedCost": 680, "days": [
                    {"day": 1, "title": "Ribeira", "items": [
                        {"time": "09:00", "activity": "Ribeira walk", "location": "Porto", "cost": 0,
                         "notes": "Start by the river", "lat": 41.14, "lng": -8.61}]}]}

    monkeypatch.setattr(planning_draft, "_live_planner_available", lambda: True)
    monkeypatch.setattr(planning_draft, "_live_task", fake_live_task)
    state = sample_v2.build_sample_state("t_plan_live")
    state["selections"] = {"flight": {}, "hotel": {}, "car": {}, "attractions": []}
    state["itinerary"] = {"days": []}
    state["destination"] = ""
    state["title"] = "Draft trip"
    store.create_trip(state, label="Created", source="manual")
    rr = _run_mission(client, "t_plan_live", "plan_trip",
                      {"endToEnd": True, "text": "Long weekend in Porto", "language": "en"})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    assert data["draft"]["source"] == "live_planner"
    assert data["draft"]["destination"] == "Porto"
    prop = data["proposal"]
    assert prop["evidenceIds"]
    ev = evidence_service.get_evidence("t_plan_live", prop["evidenceIds"][0])
    assert ev["provider"] == "model_planner" and ev["method"] == "live_model_planner_steps"
    ap = proposal_service.approve_proposal(
        prop["id"], preview_hash=prop["previewHash"], base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    after = store.get_trip_state("t_plan_live")
    assert after["destination"] == "Porto"
    assert after["selections"]["hotel"]["name"] == "Porto Ribeira Boutique"
    assert after["selections"]["flight"]["airline"] == "TAP Air Portugal"
    assert (after["itinerary"]["days"][0]["items"][0]["activity"]) == "Ribeira walk"


def test_plan_trip_no_change_is_honest_no_proposal(client):
    tid = _trip("t_plan_none")
    rr = _run_mission(client, tid, "plan_trip", {"text": "keep everything as is"})
    assert rr.status_code == 200
    data = rr.json()
    assert data["status"] == "no_proposal" and data["proposal"] is None
    assert data["reason"]
    assert data["run"]["status"] == "done"
    assert store.get_trip_state(tid)["revisionSeq"] == 1


def test_reflow_day_rain_estimate_proposal_and_validation(client):
    tid = _trip("t_reflow_day")
    rr = _run_mission(client, tid, "reflow_day", {"dayIndex": 1, "reason": "rain"})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "day_reflow"
    assert prop["evidenceIds"]
    ev = evidence_service.get_evidence(tid, prop["evidenceIds"][0])
    assert ev["sourceType"] == "estimate" and ev["method"] == "deterministic_replan"
    # no mutation before approval
    state = store.get_trip_state(tid)
    activities = [it.get("activity") for d in state["itinerary"]["days"] for it in d["items"]]
    assert any("Park G" in (a or "") for a in activities)
    ap = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                            base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    state2 = store.get_trip_state(tid)
    activities2 = [it.get("activity") for d in state2["itinerary"]["days"] for it in d["items"]]
    assert "Casa Batll" in " ".join(a or "" for a in activities2)

    bad_day = _run_mission(client, tid, "reflow_day", {"dayIndex": 99, "reason": "rain"})
    assert bad_day.status_code == 422
    bad_reason = _run_mission(client, tid, "reflow_day", {"dayIndex": 1, "reason": "meteor"})
    assert bad_reason.status_code == 422


def test_calendar_update_workflow_uses_pending_match_and_requires_approval(client):
    tid = _trip("t_cal_agent")
    state = store.get_trip_state(tid)
    state["selections"]["hotel"].update({
        "confirmation": "HA-7Q4K2M", "checkIn": "2027-06-13", "checkOut": "2027-06-16",
        "checkInTime": "15:00", "checkInEndTime": "15:30",
    })
    store.save_trip(tid, state, label="Seed confirmation", source="manual")
    # no pending matches yet -> honest no_proposal
    rr0 = _run_mission(client, tid, "calendar_update", {})
    assert rr0.status_code == 200 and rr0.json()["status"] == "no_proposal"
    imported = calendar_service.import_ics(tid, ICS_HOTEL)
    assert imported["pending"] == 1
    match = imported["matches"][0]
    rr = _run_mission(client, tid, "calendar_update", {"matchId": match["id"]})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "calendar_update"
    ev = evidence_service.get_evidence(tid, prop["evidenceIds"][0])
    assert ev["provider"] == "local_calendar" and ev["method"] == "calendar_match"
    assert store.get_trip_state(tid)["selections"]["hotel"]["checkInTime"] == "15:00"
    ap = proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                            base_revision_seq=prop["baseRevisionSeq"])
    assert ap["status"] == "approved"
    after = store.get_trip_state(tid)
    assert after["selections"]["hotel"]["checkInTime"] == "14:30"
    assert after["selections"]["hotel"]["checkInEndTime"] == "15:00"
    # Approving the agent proposal also consumes the pending calendar match.
    assert calendar_service.list_matches(tid, "pending") == []
    assert calendar_service.list_matches(tid, "applied")[0]["id"] == match["id"]
    rerun = _run_mission(client, tid, "calendar_update", {})
    assert rerun.status_code == 200 and rerun.json()["status"] == "no_proposal"
    # Undo restores the trip AND reopens the calendar match for an explicit refresh.
    undone = proposal_service.undo_proposal(prop["id"])
    assert undone["status"] == "undone"
    assert store.get_trip_state(tid)["selections"]["hotel"]["checkInTime"] == "15:00"
    assert calendar_service.list_matches(tid, "pending")[0]["id"] == match["id"]


def test_calendar_update_stale_match_blocks_approval_and_reject_dismisses_match(client):
    from services.errors import TripWiseError
    tid = _trip("t_cal_stale")
    state = store.get_trip_state(tid)
    state["selections"]["hotel"].update({
        "confirmation": "HA-7Q4K2M", "checkIn": "2027-06-13", "checkOut": "2027-06-16",
        "checkInTime": "15:00", "checkInEndTime": "15:30",
    })
    store.save_trip(tid, state, label="Seed confirmation", source="manual")
    m1 = calendar_service.import_ics(tid, ICS_HOTEL)["matches"][0]
    p1 = _run_mission(client, tid, "calendar_update", {"matchId": m1["id"]}).json()["proposal"]
    calendar_service.dismiss_match(tid, m1["id"])
    try:
        proposal_service.approve_proposal(p1["id"], preview_hash=p1["previewHash"],
                                          base_revision_seq=p1["baseRevisionSeq"])
        raise AssertionError("stale calendar match approval should fail")
    except TripWiseError as exc:
        assert exc.code == "stale_proposal" and exc.status_code == 409
    assert proposal_service.get_proposal(p1["id"])["status"] == "stale"
    assert store.get_trip_state(tid)["selections"]["hotel"]["checkInTime"] == "15:00"

    # Rejecting a calendar proposal dismisses the linked pending match.
    tid2 = _trip("t_cal_reject")
    st2 = store.get_trip_state(tid2)
    st2["selections"]["hotel"].update({
        "confirmation": "HA-7Q4K2M", "checkIn": "2027-06-13", "checkOut": "2027-06-16",
        "checkInTime": "15:00", "checkInEndTime": "15:30",
    })
    store.save_trip(tid2, st2, label="Seed confirmation", source="manual")
    m2 = calendar_service.import_ics(tid2, ICS_HOTEL)["matches"][0]
    p2 = _run_mission(client, tid2, "calendar_update", {"matchId": m2["id"]}).json()["proposal"]
    rej = proposal_service.reject_proposal(p2["id"], reason="Keep current time")
    assert rej["status"] == "rejected"
    assert calendar_service.list_matches(tid2, "pending") == []
    assert calendar_service.list_matches(tid2, "dismissed")[0]["id"] == m2["id"]


def test_watch_trip_event_flight_delay_and_manual_event(client):
    tid = _trip("t_watch_event")
    no_status = _run_mission(client, tid, "watch_trip_event", {"eventType": "flight_delay"})
    assert no_status.status_code == 200 and no_status.json()["status"] == "no_proposal"
    flight_status_service.set_status(tid, "delayed", delay_min=90, gate="B12")
    rr = _run_mission(client, tid, "watch_trip_event", {"eventType": "flight_delay", "dayIndex": 0})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "day_reflow"
    ev = evidence_service.get_evidence(tid, prop["evidenceIds"][0])
    assert ev["provider"] == "manual_user" and ev["sourceType"] == "official"
    assert "90" in prop["summary"] or "90" in prop["title"]

    manual = _run_mission(client, tid, "watch_trip_event", {
        "eventType": "manual", "reason": "rain", "dayIndex": 1, "description": "Museum closed",
    })
    assert manual.status_code == 200, manual.text
    mdata = manual.json()
    assert mdata["status"] == "proposal_created"
    mev = evidence_service.get_evidence(tid, mdata["proposal"]["evidenceIds"][0])
    assert mev["method"] == "manual_entry" and mev["sourceType"] == "official"

    malformed = _run_mission(client, tid, "watch_trip_event", {
        "eventType": "manual", "reason": "rain", "dayIndex": 88,
    })
    assert malformed.status_code == 422


def test_reflow_day_closed_reason_and_locked_day_guard(client):
    tid = _trip("t_reflow_closed")
    rr = _run_mission(client, tid, "reflow_day", {"dayIndex": 1, "reason": "closed"})
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "day_reflow"
    assert "closed" in prop["title"].lower() or "closed" in prop["why"].lower()
    ops = prop["patch"]["ops"]
    assert any(op["op"] == "update_item" and "alternative" in (op.get("fields", {}).get("activity") or "").lower()
               for op in ops)
    # Locked day cannot be re-flowed; honest no_proposal and no mutation.
    state = store.get_trip_state(tid)
    state.pop("revisionSeq", None)
    state.setdefault("locks", {})["days"] = [2]
    store.save_trip(tid, state, label="Lock day 3", source="manual")
    locked = _run_mission(client, tid, "reflow_day", {"dayIndex": 2, "reason": "closed"})
    assert locked.status_code == 200
    lbody = locked.json()
    assert lbody["status"] == "no_proposal" and "protected" in lbody["reason"].lower()
    assert store.get_trip_state(tid)["itinerary"]["days"][2]["items"][0].get("activity") != "closed"


def test_watch_trip_event_booking_mismatch_creates_booking_fix_proposal(client):
    tid = _trip("t_booking_mismatch")
    st = store.get_trip_state(tid)
    st["selections"]["hotel"]["confirmation"] = "OLD-CONF"
    st["bookings"] = [{"id": "bk1", "type": "hotel", "provider": "Hotel Arts Barcelona",
                       "confirmation": "NEW-CONF", "status": "confirmed"}]
    st.pop("revisionSeq", None)
    store.save_trip(tid, st, label="Seed booking", source="manual")
    rr = _run_mission(client, tid, "watch_trip_event", {
        "eventType": "booking_mismatch", "bookingType": "hotel",
    })
    assert rr.status_code == 200, rr.text
    data = rr.json()
    assert data["status"] == "proposal_created"
    prop = data["proposal"]
    assert prop["kind"] == "booking_fix"
    assert prop["patch"]["ops"][0]["op"] == "update_hotel"
    assert prop["patch"]["ops"][0]["fields"]["confirmation"] == "NEW-CONF"
    ev = evidence_service.get_evidence(tid, prop["evidenceIds"][0])
    assert ev["provider"] == "booking_inbox" and ev["sourceType"] == "official"
    assert ev["method"] == "local_booking"
    proposal_service.approve_proposal(prop["id"], preview_hash=prop["previewHash"],
                                      base_revision_seq=prop["baseRevisionSeq"])
    assert store.get_trip_state(tid)["selections"]["hotel"]["confirmation"] == "NEW-CONF"
    again = _run_mission(client, tid, "watch_trip_event", {
        "eventType": "booking_mismatch", "bookingType": "hotel",
    })
    assert again.status_code == 200 and again.json()["status"] == "no_proposal"
