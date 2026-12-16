"""P3-5 inbound booking email tests (tokenized endpoint + pasted text)."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import booking_service, notify_service, sample_v2, store
from fastapi.testclient import TestClient

FIX = Path(__file__).resolve().parent.parent / "services" / "fixtures"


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
    store.create_trip(sample_v2.build_sample_state("t_in"), label="Created")
    return tmp_path


def test_inbound_token_ingests_confirmation_and_rotates(env):
    from main import app
    with TestClient(app) as client:
        # token requires sign-in
        assert client.get("/api/trips/t_in/inbound-token").status_code == 401
        tok = client.post("/api/auth/magic-link", json={"email": "owner@example.com"}).json()["devToken"]
        vr = client.post("/api/auth/verify", json={"token": tok})
        assert vr.status_code == 200
        client.headers["X-CSRF-Token"] = vr.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
        r = client.get("/api/trips/t_in/inbound-token")
        assert r.status_code == 200
        data = r.json()
        token = data["token"]
        assert data["path"] == f"/api/inbound/email/{token}" and len(token) > 20
        # inbound delivery itself is authenticated by the unguessable token (no cookie needed)
        text = (FIX / "booking_hotel_arts.txt").read_text(encoding="utf-8")
        with TestClient(app) as anon:
            r = anon.post(f"/api/inbound/email/{token}", json={"subject": "Hotel Arts confirmation", "text": text})
            assert r.status_code == 200
            parsed = r.json()
            assert parsed["ok"] is True and parsed["tripId"] == "t_in"
            assert parsed["bookings"][0]["confirmation"] == "HA-7Q4K2M"
            assert parsed["bookings"][0]["type"] == "hotel"
            assert len(parsed["documents"]) == 1
            # payment data is redacted before storage
            conn = store.connect()
            row = conn.execute("SELECT text_excerpt FROM trip_documents WHERE id=?", (parsed["documents"][0]["id"],)).fetchone()
            conn.close()
            assert "4111" not in row["text_excerpt"]
            # notification logged
            notes = notify_service.list_notifications("t_in")
            assert any("Confirmation email received" in (n.get("title") or "") for n in notes)
            # malformed email is rejected
            assert anon.post(f"/api/inbound/email/{token}", json={"text": "hello, no booking here"}).status_code == 422
            assert anon.post("/api/inbound/email/not-a-real-token", json={"text": text}).status_code == 404
        # rotating invalidates the old token
        new_tok = client.post("/api/trips/t_in/inbound-token/rotate").json()["token"]
        assert new_tok != token
        with TestClient(app) as anon:
            assert anon.post(f"/api/inbound/email/{token}", json={"text": text}).status_code == 404
            assert anon.post(f"/api/inbound/email/{new_tok}", json={"text": text}).status_code == 200
