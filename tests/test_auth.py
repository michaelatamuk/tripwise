"""P4 account foundation tests: email magic link, cookie sessions, logout/delete."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, store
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
    return tmp_path


def test_magic_link_sign_in_me_logout_and_account_delete(env):
    from main import app
    with TestClient(app) as client:
        assert client.get("/api/auth/me").json() == {"authenticated": False, "user": None}
        r = client.post("/api/auth/magic-link", json={"email": "  Traveller@Example.COM "})
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True and data["delivery"] == "dev" and data.get("devToken")
        token = data["devToken"]
        r = client.post("/api/auth/verify", json={"token": token})
        assert r.status_code == 200
        client.headers["X-CSRF-Token"] = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
        assert r.json()["user"]["email"] == "traveller@example.com"
        assert "tw_session" in r.cookies or "tw_session" in client.cookies
        me = client.get("/api/auth/me").json()
        assert me["authenticated"] is True and me["user"]["email"] == "traveller@example.com"
        # one-time token cannot be reused
        assert client.post("/api/auth/verify", json={"token": token}).status_code == 401
        # logout revokes the session
        assert client.post("/api/auth/logout").status_code == 200
        assert client.get("/api/auth/me").json()["authenticated"] is False
        # sign in again and delete the account
        token2 = client.post("/api/auth/magic-link", json={"email": "traveller@example.com"}).json()["devToken"]
        vr2 = client.post("/api/auth/verify", json={"token": token2})
        assert vr2.status_code == 200
        client.headers["X-CSRF-Token"] = vr2.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
        assert client.get("/api/auth/me").json()["authenticated"] is True
        assert client.delete("/api/auth/account").status_code == 200
        assert client.get("/api/auth/me").json()["authenticated"] is False
        conn = store.connect()
        assert conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] == 0
        conn.close()


def test_magic_link_validation_expiry_and_smtp_mode(env, monkeypatch):
    from main import app
    with TestClient(app) as client:
        assert client.post("/api/auth/magic-link", json={"email": "not-an-email"}).status_code == 422
        assert client.post("/api/auth/verify", json={"token": "bogus"}).status_code == 401
        # expired link is rejected
        token = client.post("/api/auth/magic-link", json={"email": "a@example.com"}).json()["devToken"]
        monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:30:00Z")
        r = client.post("/api/auth/verify", json={"token": token})
        assert r.status_code == 401 and "expired" in r.json()["error"]["message"].lower()
        monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
        # with email configured the token is not returned in the API response
        monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
        monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
        monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
        sent = []
        monkeypatch.setattr(notify_service, "_deliver_email", lambda subject, body: sent.append((subject, body)) or (True, "sent"))
        r = client.post("/api/auth/magic-link", json={"email": "b@example.com"})
        assert r.status_code == 200
        data = r.json()
        assert data["delivery"] == "email" and "devToken" not in data
        assert sent and sent[0][0] == "TripWise sign-in link" and "sign in" in sent[0][1]
