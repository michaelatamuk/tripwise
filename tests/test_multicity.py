"""P6-6 multi-city/open-jaw/one-way feasibility + seasonality/crowds/carbon estimates tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import multicity_service, sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_mc"), label="Created")
    return tmp_path


def _payload(**kw):
    p = {
        "origin": "Paris",
        "tripType": "round_trip",
        "returnCity": "Paris",
        "travelers": {"adults": 2, "children": 1},
        "segments": [
            {"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"},
            {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
        ],
    }
    p.update(kw)
    return p


def test_feasible_fixture_multicity_plan_with_labelled_estimates():
    plan = multicity_service.plan_multicity(_payload())
    assert plan["feasible"] is True and plan["issues"] == []
    assert plan["tripType"] == "round_trip" and plan["openJaw"] is False and plan["oneWay"] is False
    assert plan["cities"] == ["Barcelona", "Girona"]
    assert plan["totalNights"] == 4 and plan["totalDays"] == 6 and plan["segments"][0]["nights"] == 2
    legs = plan["transportLegs"]
    assert len(legs) == 3  # Paris -> Barcelona, Barcelona -> Girona, Girona -> Paris
    assert [l["from"] for l in legs] == ["Paris", "Barcelona", "Girona"]
    assert [l["to"] for l in legs] == ["Barcelona", "Girona", "Paris"]
    assert legs[0]["mode"] == "flight" and legs[1]["mode"] == "rail" and legs[2]["mode"] == "flight"
    assert all(l["sourceType"] == "estimate" and l["label"] == "Estimate" for l in legs)
    assert all("not a timetable" in l["note"].lower() or "not a timetable or booking" in l["note"].lower() for l in legs)
    assert all(l["distanceKm"] > 0 and l["co2Kg"] > 0 for l in legs)
    est = plan["estimates"]
    assert est["seasonality"]["month"] == 12 and est["seasonality"]["level"] == "Holiday peak"
    assert est["seasonality"]["sourceType"] == "estimate" and est["seasonality"]["label"] == "Estimate"
    assert est["crowds"]["label"] == "Estimate" and "not live data" in est["crowds"]["note"].lower()
    carbon = est["carbon"]
    assert carbon["label"] == "Estimate" and carbon["sourceType"] == "estimate"
    assert carbon["totalKg"] == round(sum(l["co2Kg"] for l in legs), 1) > 0
    assert carbon["perTravelerKg"] == round(carbon["totalKg"] / 3, 1)
    assert len(carbon["breakdown"]) == 3
    # deterministic apart from random plan id
    plan2 = multicity_service.plan_multicity(_payload())
    a = {k: v for k, v in plan.items() if k != "id"}
    b = {k: v for k, v in plan2.items() if k != "id"}
    assert a == b


def test_open_jaw_one_way_and_infeasible_fixtures():
    oj = multicity_service.plan_multicity(_payload(tripType="open_jaw", returnCity="Rome", origin="Paris"))
    assert oj["feasible"] is True and oj["openJaw"] is True
    assert oj["transportLegs"][-1]["to"] == "Rome" and len(oj["transportLegs"]) == 3
    same_ret = multicity_service.plan_multicity(_payload(tripType="open_jaw", returnCity="Paris"))
    assert same_ret["feasible"] is False and any(i["code"] == "same_return_city" for i in same_ret["issues"])
    missing_ret = multicity_service.plan_multicity(_payload(tripType="open_jaw", returnCity=""))
    assert missing_ret["feasible"] is False and any(i["code"] == "missing_return_city" for i in missing_ret["issues"])
    ow = multicity_service.plan_multicity(_payload(tripType="one_way"))
    assert ow["feasible"] is True and ow["oneWay"] is True
    assert len(ow["transportLegs"]) == 2 and ow["transportLegs"][-1]["to"] == "Girona"
    # overlapping stays
    overlap = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-29"},
        {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
    ]))
    assert overlap["feasible"] is False and any(i["code"] == "overlap" for i in overlap["issues"])
    # bad range, same city, too few cities, missing origin, bad type
    bad_range = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Barcelona", "dateFrom": "2026-12-28", "dateTo": "2026-12-26"},
        {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
    ]))
    assert any(i["code"] == "bad_date_range" for i in bad_range["issues"])
    same_city = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"},
        {"city": "Barcelona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
    ]))
    assert any(i["code"] == "same_city" for i in same_city["issues"])
    one = multicity_service.plan_multicity(_payload(segments=[{"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"}]))
    assert one["feasible"] is False and any(i["code"] == "too_few_cities" for i in one["issues"])
    no_origin = multicity_service.plan_multicity(_payload(origin=""))
    assert any(i["code"] == "missing_origin" for i in no_origin["issues"])
    bad_type = multicity_service.plan_multicity(_payload(tripType="teleport"))
    assert any(i["code"] == "invalid_trip_type" for i in bad_type["issues"])
    # unknown city still feasible but leg estimate labelled unavailable instead of invented
    unknown = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Atlantis", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"},
        {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
    ], returnCity="Paris"))
    assert unknown["feasible"] is True
    assert any(l["label"] == "Estimate unavailable" and l["distanceKm"] is None for l in unknown["transportLegs"])
    # season buckets
    spring = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Barcelona", "dateFrom": "2027-04-10", "dateTo": "2027-04-12"},
        {"city": "Girona", "dateFrom": "2027-04-12", "dateTo": "2027-04-14"},
    ]))
    assert spring["estimates"]["seasonality"]["level"] == "Shoulder season"
    summer = multicity_service.plan_multicity(_payload(segments=[
        {"city": "Barcelona", "dateFrom": "2027-07-10", "dateTo": "2027-07-12"},
        {"city": "Girona", "dateFrom": "2027-07-12", "dateTo": "2027-07-14"},
    ]))
    assert summer["estimates"]["seasonality"]["level"] == "Peak summer"


def test_multicity_api_preview_save_load_delete_and_validation(env):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/multicity/plan", json=_payload())
        assert r.status_code == 200 and r.json()["feasible"] is True
        assert client.get("/api/trips/t_mc/multicity").json()["plan"] is None
        saved = client.post("/api/trips/t_mc/multicity", json=_payload(tripType="open_jaw", returnCity="Rome"))
        assert saved.status_code == 200 and saved.json()["saved"] is True
        loaded = client.get("/api/trips/t_mc/multicity").json()["plan"]
        assert loaded["openJaw"] is True and loaded["returnCity"] == "Rome"
        assert loaded["estimates"]["carbon"]["label"] == "Estimate"
        # infeasible plan rejected with clear issues
        bad = client.post("/api/trips/t_mc/multicity", json=_payload(segments=[{"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"}]))
        assert bad.status_code == 422 and "not feasible" in bad.text.lower()
        # unknown trip 404, delete clears saved plan
        assert client.post("/api/trips/nope/multicity", json=_payload()).status_code == 404
        assert client.delete("/api/trips/t_mc/multicity").json()["deleted"] is True
        assert client.get("/api/trips/t_mc/multicity").json()["plan"] is None


def test_create_trip_from_feasible_multicity_plan_builds_draft_itinerary(env):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/multicity/create-trip", json=_payload(tripType="open_jaw", returnCity="Rome"))
        assert r.status_code == 201
        data = r.json()
        trip = data["trip"]
        tid = trip["id"]
        assert trip["title"] == "Multi-city: Barcelona \u2192 Girona"
        assert trip["destination"] == "Barcelona" and trip["origin"] == "Paris"
        assert trip["dateFrom"] == "2026-12-26" and trip["dateTo"] == "2026-12-30"
        assert trip["currency"] == "USD" and trip["budget"]["total"] == 3000.0
        # no sample hotel/flight leaks into the new multi-city draft
        assert trip["selections"]["hotel"] == {} and trip["selections"]["flight"] == {} and trip["selections"]["car"] == {}
        days = trip["itinerary"]["days"]
        assert len(days) == 4  # 2 nights Barcelona + 2 nights Girona
        assert [d["date"] for d in days] == ["2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29"]
        assert "Barcelona" in days[0]["title"] and "Girona" in days[2]["title"]
        acts0 = [it["activity"] for it in days[0]["items"]]
        assert any("Travel Paris \u2192 Barcelona" in a and "estimate" in a.lower() for a in acts0)
        assert any("Check in in Barcelona" in a and "choose your hotel" in a.lower() for a in acts0)
        acts2 = [it["activity"] for it in days[2]["items"]]
        assert any("Travel Barcelona \u2192 Girona" in a for a in acts2)
        last_acts = [it["activity"] for it in days[-1]["items"]]
        assert any("Depart from Girona \u2192 Rome" in a for a in last_acts)
        assert all(it.get("lat") is None and it.get("cost") == 0 for d in days for it in d["items"])
        assert trip["locks"] == {"flights": False, "hotel": False, "car": False, "items": [], "days": []}
        # the saved multi-city plan is linked to the new trip and is openable as a legacy view
        saved = client.get(f"/api/trips/{tid}/multicity").json()["plan"]
        assert saved["openJaw"] is True and saved["returnCity"] == "Rome"
        assert "legacySnapshot" in trip and trip["legacySnapshot"]
        # appears in My Trips
        listing = client.get("/api/trips").json()["trips"]
        assert any(t["id"] == tid and "Multi-city" in (t.get("title") or "") for t in listing)
        # infeasible plan never creates a trip
        before = len(client.get("/api/trips").json()["trips"])
        bad = client.post("/api/multicity/create-trip", json=_payload(segments=[
            {"city": "Barcelona", "dateFrom": "2026-12-28", "dateTo": "2026-12-26"},
            {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
        ]))
        assert bad.status_code == 422 and len(client.get("/api/trips").json()["trips"]) == before
        # deleting the trip removes the linked plan too
        assert client.delete(f"/api/trips/{tid}").status_code == 204
        assert client.get(f"/api/trips/{tid}/multicity").status_code == 404


def test_multicity_create_ui_hooks_present(env):
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ui = (root / "static/js/multicity.js").read_text(encoding="utf-8")
    assert "mcCreateTrip" in ui and "/multicity/create-trip" in ui and 'id="mcCreateBtn"' in ui
