"""P5-5 multi-currency normalization, offline FX snapshot, metric/imperial units tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, currency_service, sample_v2, spend_service, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_fx"), label="Created")
    return tmp_path


def test_currency_snapshot_and_normalization():
    snap = currency_service.snapshot()
    assert snap["base"] == "USD" and snap["live"] is False and snap["asOf"]
    assert "not live FX" in snap["source"]
    assert set(["USD", "EUR", "GBP", "ILS", "JPY", "CNY", "INR", "KRW", "SGD", "AED"]).issubset(set(snap["currencies"]))
    assert snap["rates"]["USD"] == 1.0 and snap["rates"]["EUR"] == 1.08
    assert currency_service.normalize_code("EUR (€)") == "EUR"
    assert currency_service.normalize_code("usd") == "USD"
    assert currency_service.normalize_code("USD ($)") == "USD"
    assert currency_service.normalize_code("XXX") == "USD"
    assert currency_service.convert(100, "USD", "USD") == 100.0
    assert currency_service.convert(108, "USD", "EUR") == 100.0
    assert currency_service.convert(100, "EUR", "USD") == 108.0
    assert currency_service.convert(1000, "JPY", "EUR") == round(1000 * 0.0067 / 1.08, 2)
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/currency/snapshot")
        assert r.status_code == 200 and r.json()["base"] == "USD" and r.json()["live"] is False


def test_budget_summary_normalizes_provider_currency_to_trip_currency(env):
    # Default sample: all USD, unchanged totals and currency code normalized
    s = store.get_trip_state("t_fx")
    base = checker.compute_budget_summary(s)
    assert base["currency"] == "USD" and base["allIn"] == 3580.0 and base["remaining"] == -180.0
    # Switch trip + budget to EUR while provider items remain USD
    st = store.get_trip_state("t_fx")
    st.pop("revisionSeq", None)
    st["currency"] = "EUR"
    st["budget"]["currency"] = "EUR (€)"  # display string from the budget picker should normalize
    st["budget"]["total"] = 3400
    for a in st["selections"]["attractions"]:
        a.setdefault("currency", "USD")  # provider currency explicitly kept while trip currency changes
    eur = checker.compute_budget_summary(st)
    assert eur["currency"] == "EUR"
    # USD bookings convert at 1.08; onsite + city tax are entered in the trip budget currency (EUR)
    base_selected = base["selected"]
    expected_selected_eur = round(base["flights"] / 1.08 + base["hotels"] / 1.08 + base["carRental"] / 1.08 + base["attractions"] / 1.08, 2)
    assert abs(eur["selected"] - expected_selected_eur) <= 0.02
    assert eur["allIn"] == round(eur["selected"] + float(st["budget"]["onsite"]) + float(st["budget"]["city_tax"]), 2)
    assert eur["allIn"] != base_selected  # converted, not raw USD mix
    assert eur["flights"] == round(float(st["selections"]["flight"]["price"]) / 1.08, 2)
    assert eur["hotels"] == round(float(st["selections"]["hotel"]["total"]) / 1.08, 2)
    assert eur["attractions"] == round(sum(round(float(a["price"]) / 1.08, 2) for a in st["selections"]["attractions"]), 2)
    assert abs((eur["totalBudget"] - eur["allIn"]) - eur["remaining"]) < 0.02
    # Mixed provider currencies normalize with the same snapshot
    mixed = store.get_trip_state("t_fx")
    mixed["budget"]["currency"] = "GBP"
    mixed["budget"]["total"] = 3000
    mixed["selections"]["hotel"]["currency"] = "USD"
    mixed["selections"]["hotel"]["total"] = 1000
    mixed["selections"]["flight"]["currency"] = "EUR"
    mixed["selections"]["flight"]["price"] = 500
    mixed["selections"]["car"]["total"] = 0
    mixed["selections"]["attractions"] = []
    m = checker.compute_budget_summary(mixed)
    assert m["currency"] == "GBP"
    expected_hotel = round(1000 / 1.27, 2)
    expected_flight = round(500 * 1.08 / 1.27, 2)
    assert m["hotels"] == expected_hotel and m["flights"] == expected_flight
    assert m["allIn"] == round(expected_hotel + expected_flight + float(mixed["budget"]["onsite"]) + float(mixed["budget"]["city_tax"]), 2)


def test_spend_service_uses_full_offline_rate_table(env):
    draft = spend_service.parse_expenses_text("Lunch 480 JPY, taxi 20 EUR, museum 25 USD")
    by_note = {d["note"]: d for d in draft}
    lunch = next(d for d in draft if "Lunch" in d["note"])
    assert lunch["amount"] == 480 and lunch["amountBase"] == round(480 * 0.0067, 2)
    taxi = next(d for d in draft if "taxi" in d["note"])
    assert taxi["amountBase"] == round(20 * 1.08, 2)
    exp = spend_service.add_expense("t_fx", 100, "GBP", "food", "Afternoon tea")
    assert exp["amountBase"] == 127.0
    exp2 = spend_service.add_expense("t_fx", 1000, "ILS", "food", "Market snack")
    assert exp2["amountBase"] == 270.0
    exp3 = spend_service.add_expense("t_fx", 50, "ZZZ", "other", "Unknown currency falls back")
    assert exp3["currency"] == "USD" and exp3["amountBase"] == 50.0


def test_units_setting_persists_and_ui_hooks_present(env):
    from main import app
    with TestClient(app) as client:
        r = client.put("/api/settings", json={"settings": {"unit_system": "imperial"}})
        assert r.status_code == 200 and r.json()["settings"]["unit_system"] == "imperial"
        assert client.get("/api/settings").json()["settings"]["unit_system"] == "imperial"
        client.put("/api/settings", json={"settings": {"unit_system": "metric"}})
        assert client.get("/api/settings").json()["settings"]["unit_system"] == "metric"
    helpers = (store.__file__.replace("store.py", "") + "../../static/js/helpers.js")
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    h = (root / "static/js/helpers.js").read_text(encoding="utf-8")
    assert "function formatDistanceKm" in h and "0.621371" in h and "tw_units" in h
    live = (root / "static/js/live_trip.js").read_text(encoding="utf-8")
    assert "formatDistanceKm(l.distanceKm)" in live and "today-legs" in live
    sm = (root / "static/js/settings_modal.js").read_text(encoding="utf-8")
    assert "settingsUnitSystem" in sm and "setUnitSystem" in sm
    budget = (root / "static/js/phase_renderer_budget.js").read_text(encoding="utf-8")
    assert "currency-fx-note" in budget and "offline reference snapshot" in budget
    optimizer = (root / "static/js/optimizer.js").read_text(encoding="utf-8")
    assert "formatDistanceKm" in optimizer
    # P5-5 client-side normalization mirrors the offline snapshot and canonical mapping no longer hardcodes USD
    assert "const FX_SNAPSHOT" in h and "function _convertCcy" in h and "function _normalizeCcy" in h
    assert '"offline reference snapshot (not live fx rates)"' in h.lower()
    for code in ("USD", "EUR", "GBP", "ILS", "JPY", "CNY", "INR", "KRW", "SGD", "AED"):
        assert code + ":" in h.split("const FX_SNAPSHOT", 1)[1].split("};", 1)[0]
    assert "_convToTrip" in h and "_richBudget" in h
    ts = (root / "static/js/trip_store.js").read_text(encoding="utf-8")
    assert "const tripCcy =" in ts and ts.count("currency: tripCcy") >= 6 and 'currency: "USD"' not in ts
