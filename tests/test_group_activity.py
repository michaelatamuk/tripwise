"""P4 group activity tests: comments feed and group votes."""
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
    store.create_trip(sample_v2.build_sample_state("t_act"), label="Created")
    return tmp_path


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    csrf = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
    if csrf:
        client.headers["X-CSRF-Token"] = csrf
    return r.json()["user"]


def _make_group(owner_client, guest_client):
    owner = _sign_in(owner_client, "owner@example.com")
    guest = _sign_in(guest_client, "guest@example.com")
    inv = owner_client.post("/api/trips/t_act/invites", json={"email": "guest@example.com", "role": "editor"}).json()["invite"]
    assert guest_client.post("/api/invites/accept", json={"token": inv["devToken"]}).status_code == 200
    return owner, guest


def test_group_comments_add_list_delete_permissions(env):
    from main import app
    with TestClient(app) as oc, TestClient(app) as gc, TestClient(app) as anon:
        owner, guest = _make_group(oc, gc)
        assert anon.get("/api/trips/t_act/comments").status_code == 401
        r = oc.post("/api/trips/t_act/comments", json={"body": "  Let's stay near the river  "})
        assert r.status_code == 201
        c1 = r.json()["comment"]
        assert c1["body"] == "Let's stay near the river" and c1["email"] == "owner@example.com"
        r = gc.post("/api/trips/t_act/comments", json={"body": "Agreed, closer to the market!"})
        assert r.status_code == 201
        c2 = r.json()["comment"]
        comments = gc.get("/api/trips/t_act/comments").json()["comments"]
        assert [c["body"] for c in comments] == ["Agreed, closer to the market!", "Let's stay near the river"]
        assert comments[0]["mine"] is True and comments[1]["mine"] is False
        # empty/too long comment rejected
        assert gc.post("/api/trips/t_act/comments", json={"body": "   "}).status_code == 422
        assert gc.post("/api/trips/t_act/comments", json={"body": "x" * 1001}).status_code == 422
        # guest cannot delete owner's comment, but owner can delete guest's
        assert gc.delete(f"/api/trips/t_act/comments/{c1['id']}").status_code == 403
        assert oc.delete(f"/api/trips/t_act/comments/{c2['id']}").status_code == 204
        assert gc.delete(f"/api/trips/t_act/comments/{c2['id']}").status_code == 404
        assert len(oc.get("/api/trips/t_act/comments").json()["comments"]) == 1


def test_group_votes_upsert_winner_and_tie(env):
    from main import app
    with TestClient(app) as oc, TestClient(app) as gc, TestClient(app) as anon:
        _make_group(oc, gc)
        assert anon.get("/api/trips/t_act/votes").status_code == 401
        r = oc.post("/api/trips/t_act/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"})
        assert r.status_code == 200 and r.json()["topic"]["winner"] == "Hotel Arts" and r.json()["topic"]["totalVotes"] == 1
        # changing your vote replaces it (one vote per person per topic)
        r = oc.post("/api/trips/t_act/votes", json={"optionRef": "hotel", "choice": "Casa Fuster"})
        assert r.json()["topic"]["totalVotes"] == 1 and r.json()["topic"]["winner"] == "Casa Fuster"
        # tie when guest votes the other option
        r = gc.post("/api/trips/t_act/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"})
        topic = r.json()["topic"]
        assert topic["tie"] is True and topic["winner"] is None
        assert {x["choice"]: x["count"] for x in topic["counts"]} == {"Hotel Arts": 1, "Casa Fuster": 1}
        # second topic is independent
        gc.post("/api/trips/t_act/votes", json={"optionRef": "day2", "choice": "Museum morning"})
        topics = oc.get("/api/trips/t_act/votes").json()["topics"]
        assert [t["optionRef"] for t in topics] == ["day2", "hotel"]
        assert topics[0]["winner"] == "Museum morning"
        assert oc.post("/api/trips/t_act/votes", json={"optionRef": "", "choice": "x"}).status_code == 422
        assert oc.post("/api/trips/t_act/votes", json={"optionRef": "hotel", "choice": ""}).status_code == 422
