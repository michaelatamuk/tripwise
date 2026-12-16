"""P4-4 sync protocol tests: revision-based pull/push with conflict detection."""
import copy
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
    state = sample_v2.build_sample_state("t_sync")
    # versioned trip lives in the library; sample fixture source is irrelevant for sync tests
    state["selections"]["hotel"]["name"] = "Hotel Arts Barcelona"
    store.create_trip(state, label="Created", source="manual")
    return tmp_path


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    csrf = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
    if csrf:
        client.headers["X-CSRF-Token"] = csrf


def test_sync_pull_push_conflict_and_permissions(env):
    from main import app
    with TestClient(app) as device_a, TestClient(app) as device_b, TestClient(app) as anon:
        _sign_in(device_a, "owner@example.com")
        # anonymous requests rejected
        assert anon.get("/api/trips/t_sync/sync").status_code == 401
        assert anon.post("/api/trips/t_sync/sync", json={"state": {}}).status_code == 401
        # first pull bootstraps owner and returns initial revision
        r = device_a.get("/api/trips/t_sync/sync?sinceSeq=0")
        assert r.status_code == 200
        data = r.json()
        assert data["role"] == "owner" and data["revisionSeq"] == 1
        assert [c["seq"] for c in data["changes"]] == [1]
        state = copy.deepcopy(store.get_trip_state("t_sync"))
        state["title"] = "Barcelona - edited on device A"
        r = device_a.post("/api/trips/t_sync/sync", json={"baseRevisionSeq": 1, "state": state, "label": "Device A edit"})
        assert r.status_code == 200 and r.json()["status"] == "synced" and r.json()["revisionSeq"] == 2
        assert store.get_trip_state("t_sync")["title"] == "Barcelona - edited on device A"
        # pull since revision 1 shows only the new change
        pull = device_a.get("/api/trips/t_sync/sync?sinceSeq=1").json()
        assert [c["seq"] for c in pull["changes"]] == [2] and pull["changes"][0]["label"] == "Device A edit"
        # stale device B pushes against revision 1 -> conflict with server state
        stale = copy.deepcopy(state)
        stale["title"] = "Barcelona - stale edit"
        _sign_in(device_b, "owner@example.com")
        r = device_b.post("/api/trips/t_sync/sync", json={"baseRevisionSeq": 1, "state": stale})
        assert r.status_code == 409
        err = r.json()["error"]
        assert err["code"] == "sync_conflict"
        assert err["details"]["serverRevisionSeq"] == 2
        assert err["details"]["serverState"]["title"] == "Barcelona - edited on device A"
        # device B retries against current revision -> succeeds as revision 3
        fresh = err["details"]["serverState"]
        fresh["title"] = "Barcelona - device B merged"
        r = device_b.post("/api/trips/t_sync/sync", json={"baseRevisionSeq": 2, "state": fresh})
        assert r.status_code == 200 and r.json()["revisionSeq"] == 3
        # invalid payload rejected
        assert device_b.post("/api/trips/t_sync/sync", json={"baseRevisionSeq": 3}).status_code == 422
        # viewer cannot push
        conn = store.connect()
        uid = conn.execute("SELECT id FROM users WHERE email='owner@example.com'").fetchone()["id"]
        conn.execute("UPDATE trip_members SET role='viewer' WHERE trip_id='t_sync' AND user_id=?", (uid,))
        conn.close()
        r = device_a.post("/api/trips/t_sync/sync", json={"baseRevisionSeq": 3, "state": fresh})
        assert r.status_code == 403
