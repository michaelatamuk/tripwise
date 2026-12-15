"""S5 Offline pack / ICS / Spend Tracker / Travel Memory tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import memory_service, offline_pack_service, sample_v2, spend_service, store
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
    st = sample_v2.build_sample_state("sample_t_s5")
    st["bookings"] = [{"id": "b1", "type": "hotel", "provider": "Hotel Arts Barcelona", "confirmation": "HA-7Q4K2M",
                       "status": "confirmed", "price": 1680, "contact": "+34 932 21 10 00"}]
    store.create_trip(st)
    return "sample_t_s5"


def _parse_events(html_events):
    return html_events


def test_offline_pack_is_self_contained_and_has_key_content(env, sample_trip):
    html = offline_pack_service.generate_offline_pack(sample_trip)
    assert "<!doctype html>" in html.lower()
    assert "Barcelona &amp; Costa Brava" in html or "Barcelona" in html
    assert "HA-7Q4K2M" in html
    assert "offline trip pack" in html.lower() and "snapshot" in html
    assert "<svg" in html  # schematic route map
    assert 'data-testid="offline-pack-schematic"' in html and "<polyline" in html  # route path between saved stops
    assert "Offline route schematic" in html
    assert "tile.openstreetmap.org" not in html  # no external tiles fetched by the offline pack
    assert "Dinner at Barceloneta" in html or "Sagrada Fam" in html
    # no external subresources (scripts/styles/fonts/tiles); only optional anchor link allowed
    low = html.lower()
    assert "<script src=" not in low and "<link" not in low and "@import" not in low
    assert "leaflet" not in low and "unpkg" not in low and "cdn." not in low
    assert "filesize" not in low
    assert len(html.encode("utf-8")) < 2 * 1024 * 1024
    # offline JS state exists and escapes script closing
    assert 'id="tripwise-offline-state"' in html
    # phrases are destination-aware (no mixed Spanish/Hungarian for Barcelona)
    assert "Hola / Bon dia" in html and "Gràcies" in html
    assert "Szia" not in html and "Köszönöm" not in html
    # booking contacts/fallback are shown with confirmation codes
    assert "+34 932 21 10 00" in html and "HA-7Q4K2M" in html
    fallback = offline_pack_service._booking_contact_html({"type": "hotel", "provider": "Hotel X", "confirmation": "HX-1"})
    assert "Contact: use provider app / confirmation email" in fallback


def test_offline_phrases_are_destination_aware(env, sample_trip):
    state = store.get_trip_state(sample_trip)
    barca_phrases = offline_pack_service._phrases_for(state)
    assert any("Hola" in b for _, b in barca_phrases) and all("Szia" not in b for _, b in barca_phrases)
    bud = dict(state)
    bud["destination"] = "Budapest"
    bud["title"] = "Budapest long weekend"
    bud_phrases = offline_pack_service._phrases_for(bud)
    assert any("Szia" in b for _, b in bud_phrases)
    assert any("Mennyibe" in b for _, b in bud_phrases)
    assert all("Hola" not in b and "Sagrada" not in b for _, b in bud_phrases)
    assert offline_pack_service._phrases_for({"destination": "Reykjavik", "title": "Iceland"}) == []


def test_ics_export_has_events_and_crlf(env, sample_trip):
    ics = offline_pack_service.generate_ics(sample_trip)
    assert ics.startswith("BEGIN:VCALENDAR\r\n")
    assert ics.endswith("END:VCALENDAR\r\n")
    assert ics.count("BEGIN:VEVENT") == ics.count("END:VEVENT")
    assert ics.count("BEGIN:VEVENT") >= 28
    assert "SUMMARY:Sagrada" in ics or "SUMMARY:Sagrada Fam" in ics
    assert "SUMMARY:Flight AF-1244" in ics
    assert "SUMMARY:Check in: Hotel Arts Barcelona" in ics
    assert "SUMMARY:Check out: Hotel Arts Barcelona" in ics
    assert "SUMMARY:Pick up Europcar Volkswagen Golf" in ics
    assert "SUMMARY:Return car Europcar Volkswagen Golf" in ics
    assert "DTSTART:" in ics and "DTEND:" in ics and "UID:tripwise-" in ics
    assert "LOCATION:" in ics


def test_spend_quick_add_categories_fx_and_accounting(env, sample_trip):
    drafts = spend_service.parse_expenses_text("Dinner €48 for two, taxi €14")
    assert len(drafts) == 2
    assert drafts[0]["category"] == "food" and drafts[0]["currency"] == "EUR"
    assert drafts[0]["amount"] == 48 and drafts[0]["amountBase"] == round(48 * 1.08, 2)
    assert drafts[1]["category"] == "transport" and drafts[1]["amount"] == 14
    txt2 = spend_service.parse_expenses_text("$25 museum and coffee 4.50 EUR")
    assert any(d["category"] == "activities" and d["amount"] == 25 for d in txt2)
    assert any(d["category"] == "food" and d["amount"] == 4.5 for d in txt2)
    res = spend_service.quick_add(sample_trip, "Dinner €48 for two, taxi €14")
    assert len(res["expenses"]) == 2
    bs = res["budgetSummary"]
    expected_actual = round(48 * 1.08 + 14 * 1.08, 2)
    assert bs["actual"] == expected_actual
    assert bs["remaining"] == round(3400 - expected_actual, 2)
    assert bs["plannedAllIn"] == 3580
    assert bs["daysLeft"] == 5 and bs["dailyAllowance"] == round((3400 - expected_actual) / 5, 2)
    assert bs["forecast"] == 3580
    assert "prepaid is not subtracted twice" in bs["note"]
    # add/update/delete + csv
    e = spend_service.add_expense(sample_trip, 10, "USD", "other", "water")
    assert spend_service.budget_summary(sample_trip)["actual"] == round(expected_actual + 10, 2)
    upd = spend_service.update_expense(sample_trip, e["id"], {"amount": 12, "category": "food"})
    assert upd["amountBase"] == 12.0
    csv_text = spend_service.expenses_csv(sample_trip)
    assert csv_text.splitlines()[0].startswith("id,spent_at,category")
    assert len(csv_text.splitlines()) == 4
    spend_service.delete_expense(sample_trip, e["id"])
    with pytest.raises(TripWiseError):
        spend_service.quick_add(sample_trip, "no amount here")
    # destination-aware saving suggestion uses the trip's own paid stop once spend exceeds budget
    spend_service.add_expense(sample_trip, 4000, "USD", "other", "big splurge")
    bs2 = spend_service.budget_summary(sample_trip)
    assert bs2["suggestion"] and "Barcelona" in bs2["suggestion"] and "Gothic Quarter" in bs2["suggestion"]
    patch = bs2["suggestionPatch"]
    assert patch and bs2["suggestionDelta"] == -60
    assert {op["op"] for op in patch["ops"]} == {"update_item", "update_budget"}
    from services import patch_engine
    preview = patch_engine.preview_patch(sample_trip, patch)
    assert preview["diff"]["moneyDelta"] == -60
    applied = patch_engine.apply_patch(sample_trip, patch, base_revision_seq=1)
    assert applied["status"] == "applied" and applied["diff"]["moneyDelta"] == -60
    new_state = store.get_trip_state(sample_trip)
    gothic = next(it for d in new_state["itinerary"]["days"] for it in d["items"] if it["id"] == "d1-gothic")
    assert gothic["cost"] == 0 and "Free Barcelona walk" in gothic["activity"] and gothic["tags"] == ["free", "walking"]
    assert new_state["budget"]["onsite"] == 640
    bud_state = sample_v2.build_sample_state("bud_s5")
    bud_state["destination"] = "Budapest"
    bud_state["title"] = "Budapest long weekend"
    bud_state["budget"]["total"] = 500
    store.create_trip(bud_state)
    spend_service.add_expense("bud_s5", 600, "USD", "food", "dinner")
    bs3 = spend_service.budget_summary("bud_s5")
    assert bs3["suggestion"] and "Budapest" in bs3["suggestion"] and "Barcelona" not in bs3["suggestion"] and "museum" not in bs3["suggestion"].lower()


def test_memory_seed_crud_apply_and_opt_in(env):
    mems = memory_service.seed_memories()
    assert len(mems) == 4
    defaults = memory_service.apply_to_defaults({})
    assert defaults["skipCarRental"] is True
    assert defaults["earliestActivityTime"] == "09:30"
    assert "vegetarian" in defaults["dietary"]
    assert set(defaults["memoryKeysApplied"]) >= {"avoid_rental_car", "no_activities_before_0930"}
    # disable one memory -> stops applying
    veg = next(m for m in mems if m["key"] == "vegetarian_friendly_dining")
    memory_service.update_memory(veg["id"], {"enabled": False})
    d2 = memory_service.apply_to_defaults({})
    assert "vegetarian" not in (d2.get("dietary") or [])
    # delete -> stops applying
    car = next(m for m in mems if m["key"] == "avoid_rental_car")
    memory_service.delete_memory(car["id"])
    d3 = memory_service.apply_to_defaults({})
    assert "skipCarRental" not in d3
    # opt-in manual add requires key+value
    with pytest.raises(TripWiseError):
        memory_service.create_memory({"key": "x"})
    m = memory_service.create_memory({"key": "window_seat", "value": "Prefer window seats", "confidence": 0.6})
    assert any(x["key"] == "window_seat" for x in memory_service.list_memories())


def test_s5_api_endpoints(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/offline-pack")
        assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")
        assert "attachment" in r.headers.get("content-disposition", "")
        assert "<!doctype html>" in r.text.lower()
        r = client.get(f"/api/trips/{sample_trip}/calendar.ics")
        assert r.status_code == 200 and "text/calendar" in r.headers.get("content-type", "")
        assert "BEGIN:VCALENDAR" in r.text
        r = client.post(f"/api/trips/{sample_trip}/expenses/quick-add", json={"text": "taxi €14"})
        assert r.status_code == 200 and r.json()["expenses"][0]["category"] == "transport"
        exp_id = r.json()["expenses"][0]["id"]
        r = client.get(f"/api/trips/{sample_trip}/expenses")
        assert r.status_code == 200 and len(r.json()["expenses"]) == 1
        r = client.get(f"/api/trips/{sample_trip}/expenses.csv")
        assert r.status_code == 200 and "amount_base_usd" in r.text
        assert client.patch(f"/api/trips/{sample_trip}/expenses/{exp_id}", json={"amount": 16}).status_code == 200
        assert client.delete(f"/api/trips/{sample_trip}/expenses/{exp_id}").status_code == 204
        assert client.post(f"/api/trips/{sample_trip}/expenses/quick-add", json={"text": ""}).status_code == 422
        # memories API (defaults seeded first, then opt-in custom memory)
        r = client.get("/api/memories/defaults")
        assert r.status_code == 200 and "avoid_rental_car" in r.json()["appliedKeys"]
        assert r.json()["defaults"]["earliestActivityTime"] == "09:30"
        r = client.post("/api/memories", json={"key": "early_riser", "value": "Start early"})
        assert r.status_code == 201
        mid = r.json()["memory"]["id"]
        assert client.get("/api/memories").status_code == 200
        assert client.patch(f"/api/memories/{mid}", json={"enabled": False}).status_code == 200
        assert client.delete(f"/api/memories/{mid}").status_code == 204
        # PWA shell assets
        r = client.get("/sw.js")
        assert r.status_code == 200 and "javascript" in r.headers.get("content-type", "")
        assert r.headers.get("service-worker-allowed") == "/"
        assert "tripwise-shell" in r.text and "caches.match" in r.text
        r = client.get("/static/manifest.webmanifest")
        assert r.status_code == 200 and "TripWise" in r.text and "standalone" in r.text
        r = client.get("/static/icons/icon-192.png")
        assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
