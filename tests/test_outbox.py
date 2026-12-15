"""P3 outbox tests: retry with backoff and per-event/channel dedupe."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, sample_v2, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("TRIPWISE_SMTP_PORT", "587")
    monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
    monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
    monkeypatch.delenv("TRIPWISE_NOTIFY_WEBHOOK_URL", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_out"), label="Created")
    return tmp_path


def test_outbox_retry_backoff_and_dedupe(env, monkeypatch):
    calls = []
    state = {"ok": False, "detail": "smtp down"}
    monkeypatch.setattr(notify_service, "_deliver_email",
                        lambda subject, body: calls.append((subject, body)) or (state["ok"], state["detail"]))
    rows = notify_service.notify_event("t_out", "ev-1", "Rain alert", "Rain likely", {"source": "live"})
    assert any(r["channel"] == "in_app" and r["status"] == "delivered" for r in rows)
    notes = notify_service.list_notifications("t_out")
    assert any(n["channel"] == "email" and n["status"] == "failed" and n["detail"] == "smtp down" for n in notes)
    box = notify_service.list_outbox("t_out")
    assert len(box) == 1 and box[0]["status"] == "pending" and box[0]["attempts"] == 1
    assert len(calls) == 1
    # not due before backoff (60s)
    assert notify_service.process_outbox() == []
    assert notify_service.list_outbox("t_out")[0]["attempts"] == 1
    # duplicate event is deduped (no second outbox row / delivery)
    notify_service.notify_event("t_out", "ev-1", "Rain alert", "Rain likely again", {"source": "live"})
    assert len(notify_service.list_outbox("t_out")) == 1 and len(calls) == 1
    # after backoff retry succeeds and records a sent notification; retry row marked sent
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:01:01Z")
    state["ok"] = True; state["detail"] = "sent"
    made = notify_service.process_outbox()
    assert len(made) == 1 and made[0]["channel"] == "email" and made[0]["status"] == "sent" and len(calls) == 2
    box = notify_service.list_outbox("t_out")
    assert box[0]["status"] == "sent" and box[0]["attempts"] == 2
    notes = notify_service.list_notifications("t_out")
    assert any(n["channel"] == "email" and n["status"] == "sent" for n in notes)
    # a different event sends independently
    notify_service.notify_event("t_out", "ev-2", "Gate changed", "Gate B12", {"source": "manual"})
    assert len(notify_service.list_outbox("t_out")) == 2 and len(calls) == 3
