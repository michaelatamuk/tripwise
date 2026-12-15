"""P3-4 calendar connections: read-only .ics URL fetch, list, sync, due auto-refresh."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import calendar_service, sample_v2, store
from fastapi.testclient import TestClient

ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:hotel-in-conn
SUMMARY:Check in: Hotel Arts Barcelona
DESCRIPTION:Confirmation: HA-7Q4K2M
DTSTART:20270613T143000
DTEND:20270613T150000
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("TRIPWISE_CALENDAR_ALLOW_LOCAL", raising=False)
    store.init_db()
    st = sample_v2.build_sample_state("t_calconn")
    sel = st.setdefault("selections", {})
    sel.setdefault("hotel", {}).update({
        "confirmation": "HA-7Q4K2M", "checkIn": "2027-06-13", "checkOut": "2027-06-16",
        "checkInTime": "15:00", "checkInEndTime": "15:30", "checkOutTime": "10:00", "checkOutEndTime": "10:30",
    })
    store.create_trip(st, label="Created")
    return tmp_path


def test_calendar_connection_add_sync_list_delete(env, monkeypatch):
    from main import app
    fetched = []
    def fake_fetch(url):
        fetched.append(url)
        return ICS
    monkeypatch.setattr(calendar_service, "_fetch_calendar_text", fake_fetch)
    with TestClient(app) as client:
        assert client.get("/api/trips/t_calconn/calendar/connections").json()["connections"] == []
        r = client.post("/api/trips/t_calconn/calendar/connections", json={
            "name": "My booking feed", "url": "https://example.com/calendar.ics", "autoRefresh": True})
        assert r.status_code == 201
        data = r.json()
        assert data["ok"] is True and fetched == ["https://example.com/calendar.ics"]
        c = data["connection"]
        assert c["name"] == "My booking feed" and c["autoRefresh"] is True
        assert c["lastStatus"] == "ok" and c["lastEvents"] == 1 and c["lastMatches"] == 1
        assert c["lastFetchedAt"] != "" and c["lastError"] == ""
        # pending proposal created from the fetched feed
        pending = client.get("/api/trips/t_calconn/calendar/matches?status=pending").json()["matches"]
        assert len(pending) == 1 and pending[0]["fields"]["hotel"]["checkInTime"] == "14:30"
        conns = client.get("/api/trips/t_calconn/calendar/connections").json()["connections"]
        assert len(conns) == 1 and conns[0]["id"] == c["id"]
        # manual sync now works and does not duplicate pending match
        s = client.post(f"/api/trips/t_calconn/calendar/connections/{c['id']}/sync", json={})
        assert s.status_code == 200 and s.json()["ok"] is True
        assert len(fetched) == 2
        pending2 = client.get("/api/trips/t_calconn/calendar/matches?status=pending").json()["matches"]
        assert len(pending2) == 1
        # delete removes connection
        d = client.delete(f"/api/trips/t_calconn/calendar/connections/{c['id']}")
        assert d.status_code == 200 and d.json()["deleted"] is True
        assert client.get("/api/trips/t_calconn/calendar/connections").json()["connections"] == []
        assert client.delete(f"/api/trips/t_calconn/calendar/connections/{c['id']}").status_code == 404


def test_connection_url_validation_blocks_local_and_private_without_opt_in(env, monkeypatch):
    from main import app
    with TestClient(app) as client:
        for bad in ("", "ftp://example.com/a.ics", "file:///etc/passwd", "http://localhost/cal.ics",
                    "http://127.0.0.1:3025/api/calendar/x.ics", "http://192.168.1.10/cal.ics",
                    "http://169.254.169.254/latest/meta-data", "http://printer.local/cal.ics"):
            r = client.post("/api/trips/t_calconn/calendar/connections", json={"url": bad})
            assert r.status_code == 422, bad
        # local feeds allowed only when explicitly opted in
        monkeypatch.setenv("TRIPWISE_CALENDAR_ALLOW_LOCAL", "1")
        monkeypatch.setattr(calendar_service, "_fetch_calendar_text", lambda url: ICS)
        r = client.post("/api/trips/t_calconn/calendar/connections", json={"url": "http://localhost:3025/api/calendar/x.ics"})
        assert r.status_code == 201 and r.json()["ok"] is True
        # unknown trip rejected
        assert client.post("/api/trips/nope/calendar/connections", json={"url": "https://example.com/a.ics"}).status_code == 404


def test_connection_fetch_failure_recorded_and_auto_refresh_due_only(env, monkeypatch):
    from main import app
    calls = []
    def flaky(url):
        calls.append(url)
        if len(calls) == 1:
            raise RuntimeError("feed timeout")
        return ICS
    monkeypatch.setattr(calendar_service, "_fetch_calendar_text", flaky)
    with TestClient(app) as client:
        r = client.post("/api/trips/t_calconn/calendar/connections", json={"name": "Flaky", "url": "https://example.com/flaky.ics"})
        assert r.status_code == 201
        data = r.json()
        assert data["ok"] is False and "feed timeout" in data["error"]
        c = data["connection"]
        assert c["lastStatus"] == "error" and "feed timeout" in c["lastError"] and c["lastFetchedAt"] != ""
        # retry sync succeeds and clears error
        s = client.post(f"/api/trips/t_calconn/calendar/connections/{c['id']}/sync", json={}).json()
        assert s["ok"] is True and s["connection"]["lastStatus"] == "ok" and s["connection"]["lastError"] == ""
        # auto-refresh due: fresh connection skipped within max age, old one refreshed
        again = calendar_service.sync_due_connections(trip_id="t_calconn", max_age_minutes=360)
        assert again["checked"] == 0  # just fetched
        conn = calendar_service.list_connections("t_calconn")[0]
        with store.tx() as conn_db:
            conn_db.execute("UPDATE trip_calendar_connections SET last_fetched_at=? WHERE id=?", ("2020-01-01T00:00:00Z", conn["id"]))
        before_calls = len(calls)
        due = calendar_service.sync_due_connections(trip_id="t_calconn", max_age_minutes=360)
        assert due["checked"] == 1 and due["results"][0]["ok"] is True and len(calls) == before_calls + 1
        # autoRefresh off is skipped
        with store.tx() as conn_db:
            conn_db.execute("UPDATE trip_calendar_connections SET auto_refresh=0, last_fetched_at=? WHERE id=?", ("2020-01-01T00:00:00Z", conn["id"]))
        assert calendar_service.sync_due_connections(trip_id="t_calconn")["checked"] == 0


def test_calendar_connection_ui_hooks_present(env):
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    s = (root / "static/js/trip_tools.js").read_text(encoding="utf-8")
    for marker in ("id=\"calConnections\"", "addCalendarConnection", "syncCalendarConnection", "deleteCalendarConnection",
                   "calendar/connections", "data-testid=\"calendar-connection\""):
        assert marker in s
