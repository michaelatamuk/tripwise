"""TW 4.0 M3.4 shadow watch mode: would-notify logs without external notifications."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, sample_v2, store, watch_service
from services.agent import brief as brief_service, events as events_service, shadow as shadow_service


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("TRIPWISE_QUICK_LITE", raising=False)
    store.init_db()
    return tmp_path


def _fake_rain(*_a, **_k):
    return {"daily": {
        "time": ["2027-06-12", "2027-06-13", "2027-06-14", "2027-06-15", "2027-06-16"],
        "precipitation_probability_max": [10, 82, 10, 10, 10],
        "temperature_2m_max": [25] * 5, "temperature_2m_min": [15] * 5, "weathercode": [0, 61, 0, 0, 0],
    }}


def _trip(trip_id):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    watch_service.set_watch(trip_id, True, {"precipThreshold": 0.6})
    watch_service._LIVE_FORECAST_CACHE.clear()
    return trip_id


def test_shadow_weather_watch_logs_would_notify_without_sending(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_SHADOW_WATCHES", "1")
    monkeypatch.setattr(watch_service, "_http_get_json", _fake_rain)
    tid = _trip("t_shadow_weather")
    assert shadow_service.agent_shadow_watches_enabled() is True
    res = watch_service.run_live_check(tid)
    assert res["created"] is True and res["shadowed"] is True and res["wouldNotify"] == 1
    assert notify_service.list_notifications(tid) == []
    ev = res["event"]
    assert ev["detail"]["notifyMode"] == "shadow"
    logs = [e for e in events_service.list_events(tid).get("events", []) if e["type"] == "shadow.would_notify"]
    assert len(logs) == 1
    payload = logs[0]["payload"]
    assert payload["kind"] == "weather_rain"
    assert "rain likely" in payload["title"].lower()
    assert payload["meta"]["dayIndex"] == 1 and payload["meta"]["probability"] == 0.82
    # repeated poll does not duplicate the alert or shadow log
    again = watch_service.run_live_check(tid)
    assert again["created"] is True and again["wouldNotify"] == 0
    assert len([e for e in events_service.list_events(tid).get("events", []) if e["type"] == "shadow.would_notify"]) == 1


def test_shadow_disabled_sends_normal_notification(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_SHADOW_WATCHES", "0")
    monkeypatch.setattr(watch_service, "_http_get_json", _fake_rain)
    tid = _trip("t_shadow_off")
    res = watch_service.run_live_check(tid)
    assert res["shadowed"] is False and res["wouldNotify"] == 0
    rows = notify_service.list_notifications(tid)
    assert rows and rows[0]["channel"] == "in_app" and rows[0]["status"] == "delivered"
    assert not [e for e in events_service.list_events(tid).get("events", []) if e["type"] == "shadow.would_notify"]


def test_shadow_mode_off_on_free_host_agent_disabled(env, monkeypatch):
    monkeypatch.delenv("TRIPWISE_AGENT_ENABLED", raising=False)
    monkeypatch.delenv("TRIPWISE_AGENT_SHADOW_WATCHES", raising=False)
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setattr(watch_service, "_http_get_json", _fake_rain)
    assert shadow_service.agent_shadow_watches_enabled() is False
    tid = _trip("t_shadow_render")
    res = watch_service.run_live_check(tid)
    assert res["shadowed"] is False
    assert notify_service.list_notifications(tid)


def test_shadow_log_marks_quiet_hours_and_poll_aggregates(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_SHADOW_WATCHES", "1")
    monkeypatch.setattr(watch_service, "_http_get_json", _fake_rain)
    tid = _trip("t_shadow_quiet")
    brief_service.put_brief(tid, {"quietHours": {"timezone": "UTC", "start": "09:00", "end": "11:00"}})
    res = watch_service.run_live_check(tid)
    logs = [e for e in events_service.list_events(tid).get("events", []) if e["type"] == "shadow.would_notify"]
    assert logs and logs[0]["payload"]["meta"]["quietHours"] is True
    assert not notify_service.list_notifications(tid)

    tid2 = _trip("t_shadow_poll")
    polled = watch_service.poll_active_watches()
    assert polled["shadowed"] is True and polled["wouldNotify"] >= 1
    mine = next(r for r in polled["results"] if r["tripId"] == tid2)
    assert mine["shadowed"] is True and mine["wouldNotify"] == 1
