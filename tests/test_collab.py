"""P4 collaboration tests: members, roles and email invites."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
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
    store.create_trip(sample_v2.build_sample_state("t_group"), label="Created")
    return tmp_path


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    csrf = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
    if csrf:
        client.headers["X-CSRF-Token"] = csrf
    return r.json()["user"]


def test_owner_invites_member_and_roles(env):
    from main import app
    with TestClient(app) as owner_client, TestClient(app) as guest_client:
        owner = _sign_in(owner_client, "owner@example.com")
        guest = _sign_in(guest_client, "friend@example.com")
        # signed-out requests are rejected
        with TestClient(app) as anon:
            assert anon.post("/api/trips/t_group/invites", json={"email": "friend@example.com"}).status_code == 401
            assert anon.get("/api/trips/t_group/members").status_code == 401
        r = owner_client.post("/api/trips/t_group/invites", json={"email": "friend@example.com", "role": "editor"})
        assert r.status_code == 200
        invite = r.json()["invite"]
        assert invite["role"] == "editor" and invite.get("devToken")
        # owner becomes owner; pending invite visible
        members = owner_client.get("/api/trips/t_group/members").json()
        assert members["members"] == [{"userId": owner["id"], "email": "owner@example.com", "role": "owner", "addedAt": members["members"][0]["addedAt"]}]
        assert len(members["pendingInvites"]) == 1 and members["pendingInvites"][0]["email"] == "friend@example.com"
        # wrong email cannot accept
        token = invite["devToken"]
        assert owner_client.post("/api/invites/accept", json={"token": token}).status_code == 403
        # guest accepts
        r = guest_client.post("/api/invites/accept", json={"token": token})
        assert r.status_code == 200 and r.json()["role"] == "editor" and r.json()["tripId"] == "t_group"
        assert guest_client.post("/api/invites/accept", json={"token": token}).status_code == 404
        members = owner_client.get("/api/trips/t_group/members").json()
        assert {m["email"]: m["role"] for m in members["members"]} == {"owner@example.com": "owner", "friend@example.com": "editor"}
        # non-owner cannot invite or change roles
        assert guest_client.post("/api/trips/t_group/invites", json={"email": "third@example.com"}).status_code == 403
        assert guest_client.patch(f"/api/trips/t_group/members/{owner['id']}", json={"role": "viewer"}).status_code == 403
        # owner changes role then removes member
        assert owner_client.patch(f"/api/trips/t_group/members/{guest['id']}", json={"role": "viewer"}).status_code == 200
        assert owner_client.delete(f"/api/trips/t_group/members/{guest['id']}").status_code == 200
        members = owner_client.get("/api/trips/t_group/members").json()
        assert [m["email"] for m in members["members"]] == ["owner@example.com"]
        # cannot remove owner or invite existing member
        assert owner_client.delete(f"/api/trips/t_group/members/{owner['id']}").status_code == 422
        assert owner_client.post("/api/trips/t_group/invites", json={"email": "owner@example.com"}).status_code == 409


def test_invite_expiry_and_email_delivery_hides_token(env, monkeypatch):
    from services import notify_service
    from main import app
    with TestClient(app) as client:
        _sign_in(client, "owner@example.com")
        token = client.post("/api/trips/t_group/invites", json={"email": "late@example.com"}).json()["invite"]["devToken"]
        monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-13T10:00:00Z")
        with TestClient(app) as late_client:
            _sign_in(late_client, "late@example.com")
            assert late_client.post("/api/invites/accept", json={"token": token}).status_code == 404
        monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
        monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
        monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
        monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
        sent = []
        monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: sent.append((s, b)) or (True, "sent"))
        r = client.post("/api/trips/t_group/invites", json={"email": "new@example.com", "role": "viewer"})
        data = r.json()["invite"]
        assert data["delivery"] == "email" and "devToken" not in data
        assert sent and "invited" in sent[0][1]
        assert client.post("/api/trips/t_group/invites", json={"email": "new@example.com", "role": "owner"}).status_code == 422
