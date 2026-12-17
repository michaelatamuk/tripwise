"""Rich 5-day sample demo projection into the legacy GUI summary."""
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import legacy_view, sample_v2, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


def _assert_rich_snapshot(snap, hotel_name="Hotel Arts Barcelona", total=3580, booked=2820, hotel_price=420.0):
    assert snap["phase"] == 9 and snap["serverMode"] == "sample"
    assert snap["destinations"][0]["name"] == "Barcelona" and snap["selectedDest"] == 0
    days = snap["itinerary"]["days"]
    assert len(days) == 5
    assert sum(len(d["items"]) for d in days) == 24
    assert days[0]["day"] == 1 and days[0]["items"][0]["locked"] is True
    assert snap["flights"][0]["airline"] == "Air France" and snap["flights"][0]["price"] == 320.0
    assert snap["selectedFlight"] == 0 and snap["flightsSkipped"] is False
    assert snap["hotels"][0]["name"] == hotel_name
    assert snap["hotels"][0]["pricePerNight"] == hotel_price
    assert snap["carRentals"][0]["pricePerDay"] == 48.0  # 240 / 5 trip days
    assert [a["name"] for a in snap["attractions"]][:2] == ["Sagrada Família", "Park Güell Monumental Zone"]
    assert [a["estimatedCost"] for a in snap["attractions"]] == [52.0, 20.0, 46.0, 12.0]
    assert snap["selectedAttractions"] == [0, 1, 2, 3]
    assert snap["_richDemo"] is True and snap["_locks"]["flight"] is True
    rb = snap["_richBudget"]
    assert rb["booked"] == booked and rb["total"] == total
    assert rb["budget"] == 3400 and rb["remaining"] == round(3400 - total, 2)
    assert rb["cityTax"] == 60 and rb["onSite"] == 700
    assert snap["profile"]["origin"] == "Paris" and snap["profile"]["adults"] == "2"
    assert snap["budget"]["total"] == "3400"


def test_rich_snapshot_projection_and_api_attach(env):
    state = sample_v2.build_sample_state()
    assert state["demoVariant"] == "rich_v2"
    snap = legacy_view.build_legacy_snapshot(state)
    _assert_rich_snapshot(snap)
    assert legacy_view.is_rich_demo(state) is True
    assert legacy_view.attach_legacy_view({"demoVariant": "other"}) == {"demoVariant": "other"}

    from main import app
    with TestClient(app) as client:
        r = client.post("/api/trips/sample?clean=0")
        assert r.status_code == 201
        trip = r.json()["trip"]
        assert trip["id"] == "sample_bca_5d"
        assert "legacySnapshot" in trip
        _assert_rich_snapshot(trip["legacySnapshot"])
        r = client.get("/api/trips/sample_bca_5d")
        assert r.status_code == 200
        _assert_rich_snapshot(r.json()["trip"]["legacySnapshot"])
        # idempotent sample creation returns same trip with a fresh projection
        r2 = client.post("/api/trips/sample?clean=0")
        assert r2.json()["trip"]["id"] == "sample_bca_5d"


def test_rich_snapshot_reflects_review_fix_and_undo(env):
    from main import app
    with TestClient(app) as client:
        client.post("/api/trips/sample?clean=0")
        r = client.post("/api/trips/sample_bca_5d/review/apply",
                        json={"findingIds": ["f-budget"], "baseRevisionSeq": 1})
        assert r.status_code == 200, r.text
        r = client.get("/api/trips/sample_bca_5d")
        snap = r.json()["trip"]["legacySnapshot"]
        _assert_rich_snapshot(snap, hotel_name="Casa Fuster Hotel", total=3260, booked=2500, hotel_price=340.0)
        # undo restores the rich projection too
        r = client.post("/api/trips/sample_bca_5d/undo", json={})
        assert r.status_code == 200
        r = client.get("/api/trips/sample_bca_5d")
        _assert_rich_snapshot(r.json()["trip"]["legacySnapshot"])
