"""TW 4.0 M3.4 notification controls: quiet hours suppress external channels."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, sample_v2, store, watch_service
from services.agent import brief as brief_service, events as events_service


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
    monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
    monkeypatch.setenv("TRIPWISE_NOTIFY_WEBHOOK_URL", "https://push.example/trip")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("sample_notify_q"), label="Created", source="manual")
    return tmp_path


def test_quiet_hours_suppress_external_notifications_but_keep_in_app_record(env, monkeypatch):
    calls = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: calls.append("email") or (True, "sent"))
    monkeypatch.setattr(notify_service, "_deliver_webhook", lambda s, b, m=None: calls.append("webhook") or (True, "http 200"))
    brief_service.put_brief("sample_notify_q", {"quietHours": {"timezone": "UTC", "start": "09:00", "end": "11:00"}})
    watch_service.simulate_alert("sample_notify_q", 1, "rain")
    rows = notify_service.list_notifications("sample_notify_q")
    assert [r["channel"] for r in rows] == ["in_app"]
    assert rows[0]["status"] == "delivered"
    assert calls == []
    assert notify_service.list_outbox("sample_notify_q") == []
    logs = [e for e in events_service.list_events("sample_notify_q").get("events", [])
            if e["type"] == "notification.deferred_quiet"]
    assert logs and logs[0]["payload"]["channels"] == ["email", "webhook", "push"]

    # Outside quiet hours external channels are delivered normally.
    brief_service.put_brief("sample_notify_q", {"quietHours": {"timezone": "UTC", "start": "22:00", "end": "07:00"}})
    watch_service.simulate_alert("sample_notify_q", 1, "rain")
    rows2 = notify_service.list_notifications("sample_notify_q")
    channels = {r["channel"] for r in rows2}
    assert "email" in channels and "webhook" in channels
    assert set(calls) == {"email", "webhook"}


def test_quiet_hours_timezone_dst(env, monkeypatch):
    calls = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: calls.append("email") or (True, "sent"))
    monkeypatch.setattr(notify_service, "_deliver_webhook", lambda s, b, m=None: calls.append("webhook") or (True, "http 200"))
    # Default quiet 22:00-07:00 UTC would NOT be quiet at 03:00Z, but New York (EDT, UTC-4) is 23:00 -> quiet.
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T03:00:00Z")
    brief_service.put_brief("sample_notify_q", {"quietHours": {"timezone": "America/New_York", "start": "22:00", "end": "07:00"}})
    watch_service.simulate_alert("sample_notify_q", 1, "rain")
    assert calls == []
    assert [r["channel"] for r in notify_service.list_notifications("sample_notify_q")] == ["in_app"]
    # 11:01Z = 07:01 EDT -> allowed again.
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T11:01:00Z")
    watch_service.simulate_alert("sample_notify_q", 1, "rain")
    assert set(calls) == {"email", "webhook"}
