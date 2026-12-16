"""TW 4.0 M1.1 access hardening tests for existing trip/settings routes in account mode."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import clock, sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("TRIPWISE_QUICK_LITE", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_guard"), label="Created", source="manual")
    store.create_trip(sample_v2.build_sample_state("t_guard_del"), label="Created", source="manual")
    return tmp_path


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    csrf = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
    if csrf:
        client.headers["X-CSRF-Token"] = csrf
    return r.json()["user"]


def _set_role(trip_id, user_id, role):
    with store.tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?)",
            (trip_id, user_id, role, clock.iso()),
        )


def test_account_mode_guards_trip_settings_and_public_links(env):
    from main import app
    with TestClient(app) as anon, TestClient(app) as owner, TestClient(app) as guest:
        # Local-first no-accounts mode keeps anonymous loopback trust.
        assert anon.get("/api/trips/t_guard").status_code == 200
        assert anon.get("/api/settings").status_code == 200

        owner_user = _sign_in(owner, "owner@example.com")
        guest_user = _sign_in(guest, "guest@example.com")

        # Once accounts exist, anonymous access is denied on protected routes.
        for path in ("/api/trips", "/api/trips/t_guard", "/api/trips/t_guard/export",
                     "/api/settings", "/api/backup", "/api/trips/t_guard/revisions"):
            r = anon.get(path)
            assert r.status_code == 401 and r.json()["error"]["code"] == "auth_required", path
        assert anon.put("/api/trips/t_guard", json={"state": {}}).status_code == 401
        assert anon.delete("/api/trips/t_guard").status_code == 401
        assert anon.get("/api/sample/v2").status_code == 200  # read-only sample preview stays public
        # Hosted/account mode default-denies unmapped API routes for anonymous callers.
        for path in ("/api/agent/capabilities", "/api/travel-info", "/api/evals"):
            r = anon.get(path)
            assert r.status_code in (401, 403), (path, r.status_code)
        assert anon.post("/api/multicity/plan", json={}).status_code == 401
        assert anon.get("/api/currency/snapshot").status_code == 200  # explicit public read-only snapshot
        assert guest.get("/api/travel-info").status_code == 200

        # First signed-in user claims the legacy trip as owner.
        assert owner.get("/api/trips/t_guard").status_code == 200
        assert owner.get("/api/settings").status_code == 200
        assert owner.get("/api/backup").status_code == 200
        state = store.get_trip_state("t_guard")
        state["title"] = "Owner edit"
        assert owner.put("/api/trips/t_guard", json={"state": state}).status_code == 200

        # Trip lists are scoped to owned/member trips (plus unowned legacy/sample trips).
        owner_ids = {t["id"] for t in owner.get("/api/trips").json()["trips"]}
        assert "t_guard" in owner_ids
        guest_ids = {t["id"] for t in guest.get("/api/trips").json()["trips"]}
        assert "t_guard" not in guest_ids
        created_owner = owner.post("/api/trips", json={"title": "Owner new trip"}).json()["trip"]
        created_guest = guest.post("/api/trips", json={"title": "Guest new trip"}).json()["trip"]
        assert created_guest["id"] not in {t["id"] for t in owner.get("/api/trips").json()["trips"]}
        assert created_owner["id"] not in {t["id"] for t in guest.get("/api/trips").json()["trips"]}
        dup = owner.post("/api/trips/t_guard/duplicate", json={"title": "Copy"}).json()["trip"]
        assert guest.get(f"/api/trips/{dup['id']}").status_code == 403
        assert owner.delete(f"/api/trips/{created_owner['id']}").status_code == 204
        assert guest.delete(f"/api/trips/{created_guest['id']}").status_code == 204

        # Non-member signed-in user cannot read or write another user's trip.
        for method, path, body in (
            ("GET", "/api/trips/t_guard", None),
            ("GET", "/api/trips/t_guard/export", None),
            ("GET", "/api/trips/t_guard/revisions", None),
            ("GET", "/api/trips/t_guard/sync?sinceSeq=0", None),
            ("POST", "/api/trips/t_guard/duplicate", {}),
            ("POST", "/api/trips/t_guard/share", {}),
            ("PUT", "/api/trips/t_guard", {"state": state}),
            ("DELETE", "/api/trips/t_guard", None),
        ):
            r = guest.request(method, path, json=body)
            assert r.status_code == 403, (method, path, r.status_code, r.text)
            assert r.json()["error"]["code"] in ("forbidden", "permission_denied")

        # Global evaluation/feedback data is authenticated; reads/deletes are workspace-admin only.
        for path in ("/api/evals", "/api/feedback"):
            assert anon.get(path).status_code == 401
            g = guest.get(path)
            assert g.status_code == 403 and g.json()["error"]["code"] == "permission_denied"
            assert owner.get(path).status_code == 200
        assert guest.post("/api/feedback", json={"rating": "useful", "message": "Useful app"}).status_code == 201
        # Global travel memory mutations and currency refresh are workspace-admin only.
        assert guest.get("/api/memories").status_code == 200
        assert guest.post("/api/memories", json={"key": "guest_pref", "value": "x"}).status_code == 403
        assert owner.post("/api/memories", json={"key": "owner_pref", "value": "y"}).status_code == 201
        assert guest.post("/api/currency/refresh").status_code == 403
        assert anon.get("/api/health/detail").status_code == 401
        assert guest.get("/api/health/detail").status_code == 403
        assert owner.get("/api/health/detail").status_code == 200

        # Body-based travel/read routes also enforce trip membership in account mode.
        for path, body in (
            ("/api/travel/replan/stream", {"tripId": "t_guard", "instruction": "cheap"}),
            ("/api/travel/review/stream", {"tripId": "t_guard"}),
            ("/api/travel/arena/stream", {"tripId": "t_guard"}),
            ("/api/travel/replan-day/stream", {"tripId": "t_guard", "dayIndex": 0, "reason": "rain"}),
            ("/api/travel/decision-demo/stream", {"tripId": "t_guard"}),
            ("/api/travel/scenarios", {"tripId": "t_guard"}),
            ("/api/travel/simulate-day", {"tripId": "t_guard", "dayIndex": 0}),
            ("/api/feedback", {"tripId": "t_guard", "rating": "good", "message": "x"}),
        ):
            r = guest.post(path, json=body)
            assert r.status_code == 403, (path, r.status_code, r.text)
            assert r.json()["error"]["code"] in ("forbidden", "permission_denied")

        # Workspace admin (first account) owns global settings/backup/restore/import.
        for method, path, body in (
            ("GET", "/api/settings", None),
            ("PUT", "/api/settings", {"settings": {"currency": "USD"}}),
            ("GET", "/api/backup", None),
            ("POST", "/api/restore", {"data": {}}),
            ("POST", "/api/trips/import", {"trip": {}}),
            ("POST", "/api/notifications/test", {}),
        ):
            r = guest.request(method, path, json=body)
            assert r.status_code == 403, (method, path, r.status_code, r.text)
            assert r.json()["error"]["code"] == "permission_denied"
        assert owner.put("/api/settings", json={"settings": {"currency": "USD"}}).status_code == 200

        # Editor can write trip content but cannot delete, invite or change roles.
        _set_role("t_guard", guest_user["id"], "editor")
        assert guest.get("/api/trips/t_guard").status_code == 200
        fresh = store.get_trip_state("t_guard")
        fresh["title"] = "Editor edit"
        assert guest.put("/api/trips/t_guard", json={"state": fresh}).status_code == 200
        assert guest.delete("/api/trips/t_guard").status_code == 403
        assert guest.post("/api/trips/t_guard/invites", json={"email": "x@example.com"}).status_code == 403
        assert guest.patch(f"/api/trips/t_guard/members/{owner_user['id']}", json={"role": "viewer"}).status_code == 403
        # Owner can delete a trip.
        assert owner.delete("/api/trips/t_guard_del").status_code == 204
        with pytest.raises(Exception):
            store.get_trip_state("t_guard_del")

        # Viewer is read-only on the existing trip routes.
        _set_role("t_guard", guest_user["id"], "viewer")
        assert guest.get("/api/trips/t_guard").status_code == 200
        assert guest.get("/api/trips/t_guard/export").status_code == 200
        fresh2 = store.get_trip_state("t_guard")
        fresh2["title"] = "Viewer cannot edit"
        assert guest.put("/api/trips/t_guard", json={"state": fresh2}).status_code == 403

        # Public share link and calendar feed token still work without a session.
        share = owner.post("/api/trips/t_guard/share").json()
        assert anon.get(share["url"]).status_code == 200
        cal = owner.get("/api/trips/t_guard/calendar-token").json()
        assert anon.get(f"/api/calendar/{cal['token']}.ics").status_code == 200
