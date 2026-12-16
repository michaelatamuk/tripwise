"""TW 4.0 M1.1 per-route access audit: account mode default-deny + ownership.

Audits every FastAPI /api route against the documented public allowlist and
checks non-member denial on all path-scoped trip routes, plus legacy body-scoped
helpers such as /api/multicity/create-trip.
"""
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
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("TRIPWISE_QUICK_LITE", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_audit"), label="Created", source="manual")
    return tmp_path


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    data = r.json()
    if data.get("csrfToken"):
        client.headers["X-CSRF-Token"] = data["csrfToken"]
    return data["user"]


def _concrete(path: str) -> str:
    repl = {
        "{trip_id}": "t_audit", "{proposal_id}": "prp_audit", "{mission_id}": "msn_audit",
        "{run_id}": "run_audit", "{revision_id}": "rev_audit", "{doc_id}": "doc_audit",
        "{event_id}": "evt_audit", "{expense_id}": "exp_audit", "{memory_id}": "mem_audit",
        "{comment_id}": "cmt_audit", "{match_id}": "mat_audit", "{conn_id}": "con_audit",
        "{feedback_id}": "fb_audit", "{kind}": "hotel", "{user_id}": "usr_audit",
        "{token}": "tok_audit",
    }
    for key, value in repl.items():
        path = path.replace(key, value)
    return path


def _is_public_allowlisted(method: str, path: str) -> bool:
    if path.startswith("/api/auth/"):
        return True
    if path == "/api/sample/v2" and method == "GET":
        return True
    if path.startswith("/api/inbound/email/") or path.startswith("/api/calendar/"):
        return True
    if method in ("GET", "HEAD", "OPTIONS") and path in {
        "/api/config", "/api/geocode", "/api/push/public-key",
        "/api/currency/snapshot", "/api/routing/status",
    }:
        return True
    return False


def test_every_non_public_api_route_is_default_denied_for_anonymous_account_mode(env):
    from main import app
    with TestClient(app) as owner, TestClient(app) as anon:
        _sign_in(owner, "audit-owner@example.com")
        failures = []
        checked = 0
        for route in app.routes:
            methods = sorted(set(getattr(route, "methods", []) or []) - {"HEAD", "OPTIONS"})
            path = getattr(route, "path", "")
            if not path.startswith("/api/") or not methods:
                continue
            if _is_public_allowlisted("GET", path) or _is_public_allowlisted("POST", path):
                continue
            concrete = _concrete(path)
            for method in methods:
                if _is_public_allowlisted(method, path):
                    continue
                kwargs = {"json": {}} if method in ("POST", "PUT", "PATCH") else {}
                r = anon.request(method, concrete, **kwargs)
                checked += 1
                if r.status_code not in (401, 403):
                    failures.append((method, path, r.status_code, r.text[:140]))
        assert checked > 100
        assert failures == []


def test_non_member_is_denied_on_all_trip_scoped_path_routes(env):
    from main import app
    with TestClient(app) as owner, TestClient(app) as guest:
        _sign_in(owner, "audit-owner@example.com")
        _sign_in(guest, "audit-guest@example.com")
        # Owner claims the legacy trip; guest remains a non-member.
        assert owner.get("/api/trips/t_audit").status_code == 200
        failures = []
        checked = 0
        for route in app.routes:
            methods = sorted(set(getattr(route, "methods", []) or []) - {"HEAD", "OPTIONS"})
            path = getattr(route, "path", "")
            if not path.startswith("/api/trips/{trip_id}"):
                continue
            concrete = _concrete(path)
            for method in methods:
                kwargs = {"json": {}} if method in ("POST", "PUT", "PATCH") else {}
                r = guest.request(method, concrete, **kwargs)
                checked += 1
                if r.status_code != 403:
                    failures.append((method, path, r.status_code, r.text[:140]))
        assert checked > 80
        assert failures == []


def test_legacy_multicity_create_trip_assigns_owner_in_account_mode(env):
    from main import app
    payload = {
        "origin": "Paris", "tripType": "round_trip", "returnCity": "Paris",
        "travelers": {"adults": 2, "children": 1},
        "segments": [
            {"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"},
            {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"},
        ],
    }
    with TestClient(app) as owner, TestClient(app) as guest:
        _sign_in(owner, "audit-owner@example.com")
        _sign_in(guest, "audit-guest@example.com")
        r = owner.post("/api/multicity/create-trip", json=payload)
        assert r.status_code == 201, r.text
        trip_id = r.json()["trip"]["id"]
        assert owner.get(f"/api/trips/{trip_id}").status_code == 200
        assert guest.get(f"/api/trips/{trip_id}").status_code == 403
        assert guest.put(f"/api/trips/{trip_id}", json={"state": {}}).status_code == 403
