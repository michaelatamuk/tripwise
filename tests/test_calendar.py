"""P3-4 calendar subscription feed + local .ics import/matching tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import calendar_service, offline_pack_service, sample_v2, store
from fastapi.testclient import TestClient

ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//EN
BEGIN:VEVENT
UID:hotel-in-1
SUMMARY:Check in: Hotel Arts Barcelona
DESCRIPTION:Booked with confirmation HA-7Q4K2M
DTSTART:20270613T143000
DTEND:20270613T150000
END:VEVENT
BEGIN:VEVENT
UID:flight-1
SUMMARY:Flight AF-1244 to Barcelona
DESCRIPTION:Confirmation: AF-CONF-1
DTSTART:20270613T094500
DTEND:20270613T113000
END:VEVENT
BEGIN:VEVENT
UID:car-1
SUMMARY:Pick up Europcar Volkswagen Golf
DESCRIPTION:Confirmation: EU-7788
DTSTART:20270613T110000
DTEND:20270613T113000
END:VEVENT
BEGIN:VEVENT
UID:unrelated
SUMMARY:Doctor appointment
DTSTART:20270610T090000
DTEND:20270610T100000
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
    store.init_db()
    st = sample_v2.build_sample_state("t_cal")
    sel = st.setdefault("selections", {})
    sel.setdefault("hotel", {}).update({
        "confirmation": "HA-7Q4K2M", "checkIn": "2027-06-13", "checkOut": "2027-06-16",
        "checkInTime": "15:00", "checkInEndTime": "15:30", "checkOutTime": "10:00", "checkOutEndTime": "10:30",
    })
    sel.setdefault("flight", {}).update({
        "confirmation": "AF-CONF-1", "flightNo": "AF-1244", "date": "2027-06-13",
        "depart": "08:30", "arrive": "10:20", "returnFlightNo": "AF-1245",
        "returnDate": "2027-06-17", "returnDepart": "18:00", "returnArrive": "19:50",
    })
    sel.setdefault("car", {}).update({
        "confirmation": "EU-7788", "pickupTime": "10:00", "pickupEndTime": "10:30",
        "returnTime": "16:00", "returnEndTime": "16:30",
    })
    store.create_trip(st, label="Created")
    return tmp_path


def test_calendar_feed_token_and_headers(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/trips/t_cal/calendar-token")
        assert r.status_code == 200
        token = r.json()["token"]
        assert r.json()["path"] == f"/api/calendar/{token}.ics" and len(token) > 20
        # stable token
        assert client.get("/api/trips/t_cal/calendar-token").json()["token"] == token
        feed = client.get(f"/api/calendar/{token}.ics")
        assert feed.status_code == 200
        assert feed.headers["content-type"].startswith("text/calendar")
        assert "X-WR-CALNAME:" in feed.text and "REFRESH-INTERVAL;VALUE=DURATION:PT6H" in feed.text
        assert "SUMMARY:Check in: Hotel Arts Barcelona" in feed.text
        # unknown token -> 404
        assert client.get("/api/calendar/not-a-real-token.ics").status_code == 404
        # rotate invalidates old link
        new_token = client.post("/api/trips/t_cal/calendar-token/rotate").json()["token"]
        assert new_token != token
        assert client.get(f"/api/calendar/{token}.ics").status_code == 404
        assert client.get(f"/api/calendar/{new_token}.ics").status_code == 200
        # export endpoint also includes refreshed headers
        ics = client.get("/api/trips/t_cal/calendar.ics").text
        assert "X-WR-CALNAME:" in ics and "X-PUBLISHED-TTL:PT6H" in ics


def test_calendar_import_matches_only_after_confirmation(env):
    from main import app
    state_before = store.get_trip_state("t_cal")
    assert state_before["selections"]["hotel"].get("checkInTime") == "15:00"
    assert state_before["selections"]["flight"].get("depart") == "08:30"
    with TestClient(app) as client:
        r = client.post("/api/trips/t_cal/calendar/import", json={"icsText": ICS})
        assert r.status_code == 200
        data = r.json()
        assert data["events"] == 4 and data["matched"] == 3 and data["pending"] == 3
        matches = data["matches"]
        kinds = {m["kind"]: m for m in matches}
        assert set(kinds) == {"hotel", "flight", "car"}
        assert kinds["hotel"]["fields"] == {"hotel": {"checkInTime": "14:30", "checkInEndTime": "15:00"}}
        assert kinds["hotel"]["current"] == {"hotel": {"checkInTime": "15:00", "checkInEndTime": "15:30"}}
        assert kinds["flight"]["fields"] == {"flight": {"depart": "09:45", "arrive": "11:30"}}
        assert kinds["car"]["fields"] == {"car": {"pickupTime": "11:00", "pickupEndTime": "11:30"}}
        # nothing changes until Apply
        unchanged = store.get_trip_state("t_cal")
        assert unchanged["selections"]["hotel"].get("checkInTime") == "15:00"
        assert unchanged["selections"]["flight"].get("depart") == "08:30"
        assert unchanged["selections"]["car"].get("pickupTime") == "10:00"
        # list pending matches
        listed = client.get("/api/trips/t_cal/calendar/matches?status=pending").json()["matches"]
        assert len(listed) == 3
        # re-importing identical file does not create duplicate pending rows
        again = client.post("/api/trips/t_cal/calendar/import", json={"icsText": ICS}).json()
        assert again["matched"] == 0 and again["pending"] == 3
        # apply hotel match only -> revision increments, canonical selection updated
        mid = kinds["hotel"]["id"]
        app_res = client.post(f"/api/trips/t_cal/calendar/matches/{mid}/apply", json={"baseRevisionSeq": 1})
        assert app_res.status_code == 200
        applied = app_res.json()
        assert applied["status"] == "applied" and applied["revisionSeq"] == 2
        after = store.get_trip_state("t_cal")
        assert after["selections"]["hotel"]["checkInTime"] == "14:30"
        assert after["selections"]["hotel"]["checkInEndTime"] == "15:00"
        assert after["selections"]["flight"]["depart"] == "08:30"  # other proposals still pending
        # cannot apply twice; stale revision rejected
        assert client.post(f"/api/trips/t_cal/calendar/matches/{mid}/apply", json={}).status_code == 422
        fid = kinds["flight"]["id"]
        stale = client.post(f"/api/trips/t_cal/calendar/matches/{fid}/apply", json={"baseRevisionSeq": 1})
        assert stale.status_code == 409
        ok = client.post(f"/api/trips/t_cal/calendar/matches/{fid}/apply", json={"baseRevisionSeq": 2})
        assert ok.status_code == 200 and ok.json()["revisionSeq"] == 3
        assert store.get_trip_state("t_cal")["selections"]["flight"]["depart"] == "09:45"
        # dismiss the car proposal -> status dismissed, no time change
        cid = kinds["car"]["id"]
        dis = client.post(f"/api/trips/t_cal/calendar/matches/{cid}/dismiss")
        assert dis.status_code == 200 and dis.json()["match"]["status"] == "dismissed"
        assert store.get_trip_state("t_cal")["selections"]["car"]["pickupTime"] == "10:00"


def test_calendar_import_rejects_bad_input_and_parses_folded_lines(env):
    from main import app
    with TestClient(app) as client:
        assert client.post("/api/trips/t_cal/calendar/import", json={"icsText": "hello"}).status_code == 422
        assert client.post("/api/trips/t_cal/calendar/import", json={"icsText": ""}).status_code == 422
        folded = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:chk-out\nSUMMARY:Check out: Hotel Arts \n"
                  " Barcelona\nDESCRIPTION:Confirmation: HA-7Q4K2M\nDTSTART:20270616T110000\n"
                  "DTEND:20270616T113000\nEND:VEVENT\nEND:VCALENDAR\n")
        events = calendar_service.parse_ics(folded)
        assert len(events) == 1 and events[0]["summary"] == "Check out: Hotel Arts Barcelona"
        res = client.post("/api/trips/t_cal/calendar/import", json={"icsText": folded}).json()
        assert res["matches"][0]["fields"] == {"hotel": {"checkOutTime": "11:00", "checkOutEndTime": "11:30"}}
        # invalid match id -> 404
        assert client.post("/api/trips/t_cal/calendar/matches/nope/apply", json={}).status_code == 404
        # exported calendar can be imported back without crashing
        ics = offline_pack_service.generate_ics("t_cal")
        re_import = client.post("/api/trips/t_cal/calendar/import", json={"icsText": ics})
        assert re_import.status_code == 200
