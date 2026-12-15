"""P6-1 booking handoff deep links, configurable partner tags, audit log."""
import os
import sys
from urllib.parse import parse_qs, urlparse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import handoff_service, sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    for var in ("TRIPWISE_AFFILIATE_HOTEL_TAG", "TRIPWISE_AFFILIATE_FLIGHT_TAG", "TRIPWISE_AFFILIATE_CAR_TAG"):
        monkeypatch.delenv(var, raising=False)
    store.init_db()
    st = sample_v2.build_sample_state("t_hand")
    st["origin"] = "Paris"
    st["destination"] = "Barcelona"
    st["dateFrom"] = "2027-06-13"
    st["dateTo"] = "2027-06-17"
    st["currency"] = "USD"
    st["travelers"] = {"adults": 2, "children": 1}
    sel = st.setdefault("selections", {})
    sel["hotel"] = {
        "name": "Hotel Arts Barcelona", "checkIn": "2027-06-13", "checkOut": "2027-06-17",
        "rooms": 2, "pricePerNight": 420,
    }
    sel["flight"] = {
        "airline": "Air France", "flightNo": "AF-1244", "from": "Paris", "to": "Barcelona",
        "date": "2027-06-13", "returnDate": "2027-06-17", "depart": "08:30", "arrive": "10:20",
    }
    sel["car"] = {
        "company": "Europcar", "model": "Volkswagen Golf", "pickup": "Barcelona Airport",
        "pickupDate": "2027-06-13", "returnDate": "2027-06-17",
    }
    store.create_trip(st, label="Created")
    return tmp_path


def test_booking_links_include_dates_guests_and_honest_default_disclosure(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/trips/t_hand/booking-links")
        assert r.status_code == 200
        data = r.json()
        assert data["partnerTagsConfigured"] is False
        assert [x["kind"] for x in data["links"]] == ["hotel", "flight", "car"]
        links = {x["kind"]: x for x in data["links"]}
        # hotel: dates, guests, children, rooms
        hp = parse_qs(urlparse(links["hotel"]["url"]).query)
        assert "Hotel Arts Barcelona, Barcelona" in hp["ss"][0]
        assert hp["checkin"] == ["2027-06-13"] and hp["checkout"] == ["2027-06-17"]
        assert hp["group_adults"] == ["2"] and hp["group_children"] == ["1"] and hp["no_rooms"] == ["2"]
        assert "aid" not in hp
        # flight: route, dates, travelers, flight number
        fp = parse_qs(urlparse(links["flight"]["url"]).query)
        assert "Paris" in fp["q"][0] and "Barcelona" in fp["q"][0]
        assert "2027-06-13" in fp["q"][0] and "2027-06-17" in fp["q"][0]
        assert "2 adults" in fp["q"][0] and "1 child" in fp["q"][0] and "AF-1244" in fp["q"][0]
        assert fp.get("utm_source") == ["tripwise"] and "utm_campaign" not in fp
        # car: pickup and dates
        cp = parse_qs(urlparse(links["car"]["url"]).query)
        assert cp["pickupLocation"] == ["Barcelona Airport"]
        assert cp["pickupDate"] == ["2027-06-13"] and cp["dropoffDate"] == ["2027-06-17"]
        assert "aid" not in cp
        assert all(x["tagConfigured"] is False for x in data["links"])
        assert all("not adding a partner tracking tag" in x["disclosure"] for x in data["links"])


def test_partner_tags_configured_via_settings_and_env_override(env, monkeypatch):
    from main import app
    with TestClient(app) as client:
        r = client.put("/api/settings", json={"settings": {
            "affiliate_hotel_tag": "hotel-123", "affiliate_flight_tag": "fly-456", "affiliate_car_tag": "car-789",
        }})
        assert r.status_code == 200
        data = client.get("/api/trips/t_hand/booking-links").json()
        assert data["partnerTagsConfigured"] is True
        links = {x["kind"]: x for x in data["links"]}
        hp = parse_qs(urlparse(links["hotel"]["url"]).query)
        assert hp["aid"] == ["hotel-123"]
        fp = parse_qs(urlparse(links["flight"]["url"]).query)
        assert fp["utm_campaign"] == ["fly-456"] and fp["utm_source"] == ["tripwise"]
        cp = parse_qs(urlparse(links["car"]["url"]).query)
        assert cp["aid"] == ["car-789"]
        assert all(x["tagConfigured"] is True for x in data["links"])
        assert "may earn a commission" in links["hotel"]["disclosure"]
        # environment variable overrides saved setting for that partner
        monkeypatch.setenv("TRIPWISE_AFFILIATE_HOTEL_TAG", "env-hotel")
        data2 = client.get("/api/trips/t_hand/booking-links").json()
        hp2 = parse_qs(urlparse(next(x for x in data2["links"] if x["kind"] == "hotel")["url"]).query)
        assert hp2["aid"] == ["env-hotel"]
        # blank setting clears tag -> back to plain link
        client.put("/api/settings", json={"settings": {"affiliate_hotel_tag": "", "affiliate_flight_tag": "", "affiliate_car_tag": ""}})
        monkeypatch.delenv("TRIPWISE_AFFILIATE_HOTEL_TAG")
        data3 = client.get("/api/trips/t_hand/booking-links").json()
        assert data3["partnerTagsConfigured"] is False


def test_booking_link_redirect_logs_audit_without_card_data(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/trips/t_hand/booking-links/hotel/go", follow_redirects=False)
        assert r.status_code == 302
        loc = r.headers["location"]
        assert loc.startswith("https://www.booking.com/searchresults.html?")
        assert "checkin=2027-06-13" in loc and "group_adults=2" in loc and "no_rooms=2" in loc
        hid = r.headers.get("X-TripWise-Handoff-Id")
        assert hid and len(hid) >= 16
        assert r.headers.get("Cache-Control") == "no-store"
        # flight + car also redirect and log
        rf = client.get("/api/trips/t_hand/booking-links/flight/go", follow_redirects=False)
        assert rf.status_code == 302 and rf.headers["location"].startswith("https://www.google.com/travel/flights?")
        rc = client.get("/api/trips/t_hand/booking-links/car/go", follow_redirects=False)
        assert rc.status_code == 302 and rc.headers["location"].startswith("https://www.booking.com/cars/search.html?")
        audit = client.get("/api/trips/t_hand/booking-links/audit").json()["handoffs"]
        assert len(audit) == 3
        assert {a["kind"] for a in audit} == {"hotel", "flight", "car"}
        assert audit[0]["id"] == hid
        # audit rows contain only search params / provider URL, no payment fields
        blob = str(audit).lower()
        for bad in ("card", "cvv", "cvc", "pan", "expiry"):
            assert bad not in blob
        # unknown kind -> 404
        assert client.get("/api/trips/t_hand/booking-links/train/go", follow_redirects=False).status_code == 404


def test_trip_without_selection_has_no_link_and_go_returns_404(env):
    store.create_trip(sample_v2.build_sample_state("t_empty_hand"))
    from main import app
    with TestClient(app) as client:
        data = client.get("/api/trips/t_empty_hand/booking-links")
        assert data.status_code == 200
        # remove selections entirely to check empty state
        st = store.get_trip_state("t_empty_hand")
        st.pop("revisionSeq", None)
        st["selections"] = {}
        store.save_trip("t_empty_hand", st, label="Clear selections", source="manual")
        empty = client.get("/api/trips/t_empty_hand/booking-links").json()
        assert empty["links"] == [] and empty["disclosures"] == []
        assert client.get("/api/trips/t_empty_hand/booking-links/hotel/go", follow_redirects=False).status_code == 404
