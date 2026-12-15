"""P3 manual flight-status fallback tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_SMTP_HOST", raising=False)
    monkeypatch.delenv("TRIPWISE_NOTIFY_EMAIL_TO", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_flight"), label="Created")
    return tmp_path


def test_manual_flight_status_saves_defaults_and_logs_notification(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/trips/t_flight/flight-status")
        assert r.status_code == 200
        data = r.json()
        assert data["set"] is False and data["status"] == "unknown"
        assert data["airline"] == "Air France" and data["flightNo"] == "AF-1244"
        # delayed without minutes gets a sensible default
        r = client.put("/api/trips/t_flight/flight-status", json={"status": "delayed", "gate": "B12", "terminal": "2E"})
        assert r.status_code == 200
        st = r.json()
        assert st["set"] is True and st["status"] == "delayed" and st["delayMin"] == 30
        assert st["gate"] == "B12" and st["terminal"] == "2E" and st["source"] == "manual"
        # update to gate change and cancel
        r = client.put("/api/trips/t_flight/flight-status", json={"status": "gate_changed", "gate": "C4"})
        assert r.json()["status"] == "gate_changed" and r.json()["delayMin"] == 0 and r.json()["gate"] == "C4"
        r = client.put("/api/trips/t_flight/flight-status", json={"status": "cancelled", "note": "airline email"})
        assert r.json()["status"] == "cancelled"
        assert client.get("/api/trips/t_flight/flight-status").json()["note"] == "airline email"
        # invalid values rejected
        assert client.put("/api/trips/t_flight/flight-status", json={"status": "teleported"}).status_code == 422
        assert client.put("/api/trips/t_flight/flight-status", json={"status": "delayed", "delayMin": -5}).status_code == 422
        assert client.put("/api/trips/t_flight/flight-status", json={"status": "delayed", "delayMin": 2000}).status_code == 422
        # in-app notifications logged (not live airline data)
        notes = notify_service.list_notifications("t_flight")
        assert len(notes) >= 3 and any("delayed" in (n.get("title") or "").lower() for n in notes)
