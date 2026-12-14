"""Deployment guards: optional login, data repair migration and cross-city hotel guard."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import patch_engine, sample_v2, store
from services.errors import TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    return tmp_path


def test_optional_basic_auth_protects_app_but_not_health_or_share(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_ACCESS_PASSWORD", "s3cret")
    monkeypatch.setenv("TRIPWISE_ACCESS_USER", "owner")
    from main import app
    with TestClient(app) as client:
        r = client.get("/")
        assert r.status_code == 401 and "Basic" in r.headers.get("www-authenticate", "")
        r = client.get("/api/config")
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
        assert client.get("/health").status_code == 200
        assert client.get("/s/does-not-exist").status_code == 404
        assert client.get("/", auth=("owner", "wrong")).status_code == 401
        assert client.get("/api/config", auth=("owner", "s3cret")).status_code == 200
        r = client.get("/", auth=("owner", "s3cret"))
        assert r.status_code == 200 and "TripWise" in r.text
        # local open mode remains the default when no password is configured
        monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD")
        assert client.get("/").status_code == 200


def test_security_headers_cors_and_rate_limit(env, monkeypatch):
    from main import app, _RATE_BUCKETS
    _RATE_BUCKETS.clear()
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200 and r.json() == {"status": "ok"}
        assert r.headers.get("x-content-type-options") == "nosniff"
        assert r.headers.get("x-frame-options") == "DENY"
        assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
        # same-origin by default: foreign origin gets no CORS permission
        r = client.get("/api/config", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in r.headers
        # explicit allowlist works for simple and preflight requests
        monkeypatch.setenv("TRIPWISE_CORS_ORIGINS", "https://app.example, https://other.example")
        r = client.get("/api/config", headers={"Origin": "https://app.example"})
        assert r.headers.get("access-control-allow-origin") == "https://app.example"
        r = client.options("/api/config", headers={"Origin": "https://app.example", "Access-Control-Request-Method": "GET"})
        assert r.status_code == 204 and r.headers.get("access-control-allow-origin") == "https://app.example"
        monkeypatch.delenv("TRIPWISE_CORS_ORIGINS")
        # rate limit applies when configured and returns standard error shape
        monkeypatch.setenv("TRIPWISE_RATE_LIMIT_PER_MIN", "2")
        _RATE_BUCKETS.clear()
        assert client.get("/api/config").status_code == 200
        assert client.get("/api/config").status_code == 200
        r = client.get("/api/config")
        assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited"
        assert r.headers.get("retry-after")
        assert client.get("/health").status_code == 200
        monkeypatch.delenv("TRIPWISE_RATE_LIMIT_PER_MIN")
        _RATE_BUCKETS.clear()


def _mismatched_budapest_state():
    st = sample_v2.build_sample_state("t_repair")
    st["destination"] = "Budapest"
    st["title"] = "Budapest, Hungary"
    st["selections"]["hotel"] = {
        "name": "Casa Fuster Hotel", "neighborhood": "Passeig de Gràcia", "roomType": "Classic Room",
        "pricePerNight": 340, "nights": 4, "total": 1360, "currency": "USD",
        "lat": 41.3914, "lng": 2.1647, "rating": 4, "amenities": ["Rooftop Pool", "Wi-Fi"],
    }
    st["legacySnapshot"] = {
        "ht": [{"nm": "Casa Fuster Hotel", "ty": "Classic Room", "nb": "Passeig de Gràcia",
                "pn": 340, "rg": 4, "de": "A Budapest hotel near Parliament.", "am": ["Rooftop Pool", "Wi-Fi"]}],
        "sh": 0,
    }
    st["itinerary"] = {"days": [{"date": st["dateFrom"], "title": "Arrival", "items": [{
        "id": "d1-checkin", "time": "15:00", "endTime": "15:30", "durationMin": 30,
        "activity": "Check in at Hotel Parlament (boutique 4-star, District V)",
        "location": "Hotel Parlament, Honvéd utca 11, 1054 Budapest",
        "lat": 47.5072, "lng": 19.0506, "cost": 115, "kind": "stay", "tags": [], "notes": "",
    }]}]}
    return st


def test_store_repairs_cross_city_sample_hotel_on_startup(env):
    st = _mismatched_budapest_state()
    store.create_trip(st, label="Created", source="manual")
    assert store.get_trip_state("t_repair")["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    store.init_db()  # startup repair migration
    repaired = store.get_trip_state("t_repair")
    hotel = repaired["selections"]["hotel"]
    assert hotel["name"] == "Hotel Parlament"
    assert hotel["pricePerNight"] == 115.0 and hotel["nights"] == 4 and hotel["total"] == 460.0
    assert "lat" not in hotel and "lng" not in hotel
    snap_hotel = repaired["legacySnapshot"]["ht"][0]
    assert snap_hotel["nm"] == "Hotel Parlament" and snap_hotel["pn"] == 115.0
    revs = store.list_revisions("t_repair")
    assert len(revs) == 2 and any(r["label"] == "Fixed hotel for destination" for r in revs)
    # idempotent: a second startup does not create another revision
    store.init_db()
    assert len(store.list_revisions("t_repair")) == 2


def test_patch_engine_rejects_barcelona_sample_hotel_for_other_destinations(env):
    st = _mismatched_budapest_state()
    st["id"] = "t_guard"
    st["selections"]["hotel"]["name"] = "Hotel Parlament"
    store.create_trip(st)
    bad_name = {"id": "p1", "tripId": "t_guard", "label": "swap", "source": "manual",
                "ops": [{"op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340,
                                                         "nights": 4, "total": 1360}}]}
    with pytest.raises(TripWiseError) as ei:
        patch_engine.apply_patch("t_guard", bad_name)
    assert "Barcelona" in ei.value.message
    bad_coords = {"id": "p2", "tripId": "t_guard", "label": "swap", "source": "manual",
                  "ops": [{"op": "swap_hotel", "fields": {"name": "Central Hotel", "lat": 41.3914, "lng": 2.1647}}]}
    with pytest.raises(TripWiseError):
        patch_engine.apply_patch("t_guard", bad_coords)
    assert store.get_trip_state("t_guard")["selections"]["hotel"]["name"] == "Hotel Parlament"
    # ordinary destination-neutral hotel edits still work
    ok = {"id": "p3", "tripId": "t_guard", "label": "price", "source": "manual",
          "ops": [{"op": "swap_hotel", "fields": {"name": "Hotel Parlament", "pricePerNight": 100}}]}
    res = patch_engine.apply_patch("t_guard", ok)
    assert res["trip"]["selections"]["hotel"]["pricePerNight"] == 100
