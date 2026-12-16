"""TW 4.0 M4.4 offline local queue replay tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, spend_service, store, today_service, watch_service
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("sample_queue"), label="Created", source="manual")
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def test_offline_queue_replays_notes_expenses_and_dismissals_idempotently(client):
    event = watch_service.simulate_alert("sample_queue", 1, "rain")
    items = [
        {"id": "note-1", "type": "transit_note", "payload": {"dayIndex": 0, "note": "Metro L3 closed — take bus 24"}},
        {"id": "exp-1", "type": "expense_draft", "payload": {"text": "$12 taxi"}},
        {"id": "exp-2", "type": "expense_draft", "payload": {"amount": 18.5, "currency": "EUR", "category": "food", "note": "Lunch draft"}},
        {"id": "dismiss-1", "type": "watch_dismiss", "payload": {"eventId": event["id"]}},
    ]
    r = client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": items})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["counts"] == {"synced": 4, "duplicate": 0, "failed": 0}
    assert all(x["status"] == "synced" and x["duplicate"] is False for x in data["results"])
    assert today_service.get_today("sample_queue", demo_day=0, demo_time="09:00")["transitNote"] == "Metro L3 closed — take bus 24"
    expenses = spend_service.list_expenses("sample_queue")
    assert len(expenses) == 2
    assert any(e["note"] and "taxi" in e["note"].lower() for e in expenses)
    assert any(e["note"] == "Lunch draft" for e in expenses)
    assert watch_service.list_events("sample_queue", "dismissed")[0]["id"] == event["id"]

    # Replaying identical queue is idempotent: no duplicate expense, note or event mutation.
    r2 = client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": items})
    assert r2.status_code == 200, r2.text
    data2 = r2.json()
    assert data2["counts"] == {"synced": 0, "duplicate": 4, "failed": 0}
    assert all(x["status"] == "synced" and x["duplicate"] is True for x in data2["results"])
    assert len(spend_service.list_expenses("sample_queue")) == 2
    assert today_service.get_today("sample_queue", demo_day=0, demo_time="09:00")["transitNote"] == "Metro L3 closed — take bus 24"


def test_offline_queue_rejects_external_actions_and_reports_failures_per_item(client):
    items = [
        {"id": "bad-book", "type": "book_flight", "payload": {"flight": "AF-1244"}},
        {"id": "bad-pay", "type": "pay_invoice", "payload": {"amount": 100}},
        {"id": "bad-approve", "type": "approve_proposal", "payload": {"proposalId": "prp_1"}},
        {"id": "bad-amount", "type": "expense_draft", "payload": {"amount": "abc"}},
        {"id": "bad-day", "type": "transit_note", "payload": {"dayIndex": 99, "note": "wrong day"}},
        {"id": "good-note", "type": "note", "payload": {"dayIndex": 1, "note": "Carry cash for bus"}},
    ]
    r = client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": items})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["counts"] == {"synced": 1, "duplicate": 0, "failed": 5}
    by_id = {x["id"]: x for x in data["results"]}
    for bad in ("bad-book", "bad-pay", "bad-approve"):
        assert by_id[bad]["status"] == "failed"
        assert by_id[bad]["error"]["code"] == "unsupported_offline_item"
        assert "External actions" in by_id[bad]["error"]["message"]
    assert by_id["bad-amount"]["status"] == "failed" and by_id["bad-amount"]["error"]["code"] == "invalid_offline_item"
    assert by_id["bad-day"]["status"] == "failed"
    assert by_id["good-note"]["status"] == "synced"
    assert len(spend_service.list_expenses("sample_queue")) == 0


def test_offline_queue_validation_limits_and_large_payload(client):
    assert client.post("/api/trips/sample_queue/offline-queue/replay", json={}).status_code == 422
    assert client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": "nope"}).status_code == 422
    too_many = [{"id": f"n{i}", "type": "transit_note", "payload": {"dayIndex": 0, "note": "x"}} for i in range(101)]
    r = client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": too_many})
    assert r.status_code == 422 and r.json()["error"]["code"] == "offline_queue_too_large"
    big = client.post("/api/trips/sample_queue/offline-queue/replay", json={"items": [
        {"id": "big-1", "type": "note", "payload": {"dayIndex": 0, "note": "x" * 25000}},
        {"id": "bad id!", "type": "note", "payload": {"dayIndex": 0, "note": "x"}},
        "not-an-object",
    ]})
    assert big.status_code == 200
    body = big.json()
    assert body["counts"]["synced"] == 0 and body["counts"]["failed"] == 3
    codes = [x["error"]["code"] for x in body["results"]]
    assert "offline_item_too_large" in codes and "invalid_offline_item" in codes
