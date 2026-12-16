"""TW 4.0 M5.4 malformed provider data and watch failure honesty tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store, watch_service
from services.agent import workflows


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("sample_watch_fail"), label="Created", source="manual")
    return tmp_path


def test_malformed_forecast_is_reported_honestly_and_creates_no_proposal(env, monkeypatch):
    watch_service._LIVE_FORECAST_CACHE.clear()
    monkeypatch.setattr(watch_service, "_http_get_json", lambda *a, **k: {
        "daily": {"time": ["2027-06-12"], "precipitation_probability_max": ["not-a-number"]},
    })
    forecast = watch_service.get_live_forecast("sample_watch_fail", force=True)
    assert forecast["status"] == "unavailable"
    assert forecast["reason"] == "invalid_response"
    assert "malformed" in forecast["summary"].lower() and forecast["days"] == []
    res = workflows.run_watch_weather("sample_watch_fail", threshold=0.4, force=True)
    assert res["status"] == "no_proposal"
    assert "malformed" in res["reason"].lower()
    assert store.get_trip_state("sample_watch_fail")["revisionSeq"] == 1


def test_network_failure_keeps_network_error_reason(env, monkeypatch):
    watch_service._LIVE_FORECAST_CACHE.clear()

    def boom(*a, **k):
        raise RuntimeError("offline")

    monkeypatch.setattr(watch_service, "_http_get_json", boom)
    forecast = watch_service.get_live_forecast("sample_watch_fail", force=True)
    assert forecast["status"] == "unavailable" and forecast["reason"] == "network_error"
    res = workflows.run_watch_weather("sample_watch_fail", threshold=0.4, force=True)
    assert res["status"] == "no_proposal" and "connection" in res["reason"].lower()


def test_outside_forecast_window_reason_is_plain_language(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-01-01T10:00:00Z")
    watch_service._LIVE_FORECAST_CACHE.clear()
    forecast = watch_service.get_live_forecast("sample_watch_fail", force=True)
    assert forecast["status"] == "unavailable" and forecast["reason"] == "outside_forecast_window"
    res = workflows.run_watch_weather("sample_watch_fail", threshold=0.4, force=True)
    assert res["status"] == "no_proposal"
    assert "outside the 15-day live forecast window" in res["reason"].lower()
    assert "outside_forecast_window" not in res["reason"]
