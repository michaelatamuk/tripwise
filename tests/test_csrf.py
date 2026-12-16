"""TW 4.0 M1.9 CSRF double-submit protection for cookie-authenticated account mode."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
from services.agent import proposals as proposal_service
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_csrf"), label="Created", source="manual")
    return tmp_path


def _sign_in(client, email="csrf@example.com"):
    tok = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": tok})
    assert r.status_code == 200
    return r.json()


def test_csrf_required_for_browser_cookie_mutations_and_double_submit_works(env):
    from main import app
    with TestClient(app) as c:
        state = store.get_trip_state("t_csrf")
        state["title"] = "Local edit before accounts"
        # Local-first mode (no account sign-in yet) does not require CSRF.
        r0 = c.put("/api/trips/t_csrf", json={"state": state}, headers={"Origin": "http://testserver"})
        assert r0.status_code == 200

        info = _sign_in(c)
        token = info["csrfToken"]
        assert token and c.cookies.get("tw_csrf") == token
        fresh = store.get_trip_state("t_csrf")

        # Non-browser clients without Origin/Referer are NOT exempt once they use
        # a session cookie: missing CSRF header is rejected even without Origin.
        r_nb_missing = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="No origin no token")})
        assert r_nb_missing.status_code == 403 and r_nb_missing.json()["error"]["code"] == "csrf_required"
        assert store.get_trip_state("t_csrf")["title"] == "Local edit before accounts"

        # A non-browser client that explicitly sends the double-submit header works.
        r_nb_ok = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="No origin edit")},
                        headers={"X-CSRF-Token": token})
        assert r_nb_ok.status_code == 200
        fresh = store.get_trip_state("t_csrf")

        # Browser same-origin mutation without the double-submit header is rejected.
        r_missing = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="Missing token")},
                          headers={"Origin": "http://testserver"})
        assert r_missing.status_code == 403 and r_missing.json()["error"]["code"] == "csrf_required"
        assert store.get_trip_state("t_csrf")["title"] == "No origin edit"

        # Wrong token rejected; cross-origin rejected even with token.
        r_wrong = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="Wrong token")},
                        headers={"Origin": "http://testserver", "X-CSRF-Token": "wrong"})
        assert r_wrong.status_code == 403 and r_wrong.json()["error"]["code"] == "csrf_required"
        r_cross = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="Cross site")},
                        headers={"Origin": "http://evil.example", "X-CSRF-Token": token})
        assert r_cross.status_code == 403 and r_cross.json()["error"]["code"] == "csrf_required"

        # Same-origin with matching header succeeds.
        r_ok = c.put("/api/trips/t_csrf", json={"state": dict(fresh, title="CSRF ok")},
                     headers={"Origin": "http://testserver", "X-CSRF-Token": token})
        assert r_ok.status_code == 200 and store.get_trip_state("t_csrf")["title"] == "CSRF ok"

        # GET requests are not blocked.
        assert c.get("/api/trips/t_csrf", headers={"Origin": "http://testserver"}).status_code == 200

        # Agent mutation API is covered too.
        prop = proposal_service.create_proposal("t_csrf", kind="plan_edit", patch={
            "label": "Swap hotel", "summary": "Swap hotel", "ops": [{
                "op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360},
            }],
        })
        r_agent_missing = c.post(f"/api/agent/proposals/{prop['id']}/reject", json={"reason": "x"},
                                 headers={"Origin": "http://testserver"})
        assert r_agent_missing.status_code == 403 and r_agent_missing.json()["error"]["code"] == "csrf_required"
        r_agent_ok = c.post(f"/api/agent/proposals/{prop['id']}/reject", json={"reason": "x"},
                            headers={"Origin": "http://testserver", "X-CSRF-Token": token})
        assert r_agent_ok.status_code == 200


def test_logout_requires_csrf_in_browser_and_clears_tokens(env):
    from main import app
    with TestClient(app) as c:
        token = _sign_in(c, "logout@example.com")["csrfToken"]
        r_bad = c.post("/api/auth/logout", headers={"Origin": "http://testserver"})
        assert r_bad.status_code == 403 and r_bad.json()["error"]["code"] == "csrf_required"
        r_ok = c.post("/api/auth/logout", headers={"Origin": "http://testserver", "X-CSRF-Token": token})
        assert r_ok.status_code == 200
        assert not c.cookies.get("tw_csrf")


def test_frontend_csrf_fetch_wrapper_is_loaded_early():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "/static/js/csrf.js?v=321" in html
    assert html.index("/static/js/csrf.js") < html.index("/static/js/live_trip.js")
    sw = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
    assert "tripwise-shell-v294" in sw and "'/static/js/csrf.js'" in sw
    js = (ROOT / "static" / "js" / "csrf.js").read_text(encoding="utf-8")
    assert "X-CSRF-Token" in js and "tw_csrf" in js and "READ_METHODS.includes(method)" in js
