"""S4 Today / day re-plan / Trip Watch tests."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, notify_service, sample_v2, store, today_service, watch_service
from services.errors import PatchError, TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


@pytest.fixture()
def sample_trip(env):
    store.create_trip(sample_v2.build_sample_state("sample_t_watch"))
    return "sample_t_watch"


async def _collect_day(trip_id, day_index, reason):
    return [json.loads(raw[6:].strip()) async for raw in today_service.stream_replan_day(trip_id, day_index, reason) if raw.startswith("data: ")]


def _day_events(trip_id, di, reason):
    return asyncio.run(_collect_day(trip_id, di, reason))


def test_today_demo_day_statuses(env, sample_trip):
    t = today_service.get_today(sample_trip, demo_day=1, demo_time="10:00")
    assert t["dayNumber"] == 2 and t["dayIndex"] == 1
    assert t["demoClock"] is True
    statuses = {i["id"]: i["status"] for i in t["items"]}
    assert statuses["d2-sagrada"] == "now" or statuses["d2-sagrada"] == "done"
    assert statuses["d2-park"] == "upcoming"
    assert t["next"] is not None and t["next"]["id"] == "d2-sagrada"
    assert t["remainingBudget"] == -180
    # fake now outside trip -> demo fallback day 0 flagged demoClock
    t0 = today_service.get_today(sample_trip)
    assert t0["dayIndex"] == 0 and t0["demoClock"] is True


def test_day_replan_rules_and_preview(env, sample_trip):
    # rain -> indoor swap
    evs = _day_events(sample_trip, 1, "rain")
    p = next(e for e in evs if e["type"] == "proposal")
    res = __import__("services").patch_engine.apply_patch(sample_trip, p["patch"])
    d2 = {i["id"]: i for i in res["trip"]["itinerary"]["days"][1]["items"]}
    assert d2["d2-park"]["activity"] == "Casa Batlló visit"
    assert "indoor" in d2["d2-park"]["tags"]
    # skip walking removes beach on fresh trip
    store.create_trip(sample_v2.build_sample_state("t_walk"))
    evs = _day_events("t_walk", 1, "skip_walking")
    p = next(e for e in evs if e["type"] == "proposal")
    res = __import__("services").patch_engine.apply_patch("t_walk", p["patch"])
    assert "d2-beach" not in {i["id"] for i in res["trip"]["itinerary"]["days"][1]["items"]}
    # cut cost halves top paid item
    store.create_trip(sample_v2.build_sample_state("t_cut"))
    evs = _day_events("t_cut", 1, "cut_cost")
    p = next(e for e in evs if e["type"] == "proposal")
    assert p["changes"][0]["deltaMoney"] < 0
    res = __import__("services").patch_engine.apply_patch("t_cut", p["patch"])
    assert res["status"] == "applied"
    # flight delay shifts two timed items
    store.create_trip(sample_v2.build_sample_state("t_delay"))
    evs = _day_events("t_delay", 1, "flight_delay")
    p = next(e for e in evs if e["type"] == "proposal")
    assert any(o["op"] == "update_item" for o in p["patch"]["ops"])
    # unknown reason -> error
    evs = _day_events(sample_trip, 1, "alien_invasion")
    err = next(e for e in evs if e["type"] == "error")
    assert err["code"] == "unsupported_instruction"


def test_watch_set_toggle_and_forecast_window(env, sample_trip):
    w = watch_service.get_watch(sample_trip)
    assert w["active"] is False
    # sample starts 2027-06-12 with fake now 2027-06-05 -> inside 15-day forecast window
    assert w["forecastEligible"] is True and w["forecastStatus"] == "within_forecast_window"
    w2 = watch_service.set_watch(sample_trip, True, {"precipThreshold": 0.7})
    assert w2["active"] is True and w2["settings"]["precipThreshold"] == 0.7
    assert watch_service.get_watch(sample_trip)["active"] is True
    st = store.get_trip_state(sample_trip)
    # move dates outside the 15-day forecast window -> guard blocks live alerts
    st.pop("revisionSeq")
    st["dateFrom"] = "2027-08-10"; st["dateTo"] = "2027-08-14"
    store.save_trip(sample_trip, st, label="Dates outside window", source="manual")
    w3 = watch_service.get_watch(sample_trip)
    assert w3["forecastEligible"] is False and w3["forecastStatus"] == "outside_forecast_window"


def test_simulated_alert_apply_recovery_and_dismiss(env, sample_trip):
    watch_service.set_watch(sample_trip, True)
    ev = watch_service.simulate_alert(sample_trip, 1, "rain")
    assert ev["detail"]["source"] == "simulated" and ev["detail"]["label"] == "Simulated alert (demo)"
    assert len(ev["detail"]["options"]) == 2
    assert any("Park Güell" in a or "park" in a.lower() for a in ["d2-park"])
    evs = watch_service.list_events(sample_trip)
    assert len(evs) == 1 and evs[0]["status"] == "open"
    res = watch_service.apply_event_option(sample_trip, ev["id"], "swap-indoor", base_revision_seq=1, legacy_snapshot={"marker": "watch"})
    assert res["status"] == "applied" and res["revisionSeq"] == 2
    d2 = {i["id"]: i for i in res["trip"]["itinerary"]["days"][1]["items"]}
    assert d2["d2-park"]["activity"] == "Casa Batlló visit"
    assert res["event"]["status"] == "resolved"
    assert res["trip"]["legacySnapshot"]["marker"] == "watch"
    assert watch_service.list_events(sample_trip, "open") == []
    # create and dismiss another alert
    ev2 = watch_service.simulate_alert(sample_trip, 1, "rain")
    d = watch_service.dismiss_event(sample_trip, ev2["id"])
    assert d["status"] == "dismissed"


def test_simulate_not_allowed_for_non_preview(env):
    store.create_trip(sample_v2.build_sample_state("t_real"))
    st = store.get_trip_state("t_real")
    st.pop("revisionSeq")
    st["id"] = "t_real"; st["legacySnapshot"] = {}
    store.save_trip("t_real", st, label="no legacy", source="manual")
    with pytest.raises(TripWiseError) as ei:
        watch_service.simulate_alert("t_real", 1, "rain")
    assert ei.value.code == "simulate_not_allowed"


def test_live_forecast_adapter_creates_labeled_alert(env, sample_trip, monkeypatch):
    watch_service._LIVE_FORECAST_CACHE.clear()
    calls = []

    def fake_get(url, params, timeout=5.0):
        calls.append((url, params))
        return {"daily": {
            "time": ["2027-06-12", "2027-06-13", "2027-06-14", "2027-06-15", "2027-06-16"],
            "temperature_2m_max": [26, 24, 25, 27, 28], "temperature_2m_min": [18, 17, 18, 19, 20],
            "precipitation_probability_max": [10, 80, 20, 5, 0], "weathercode": [0, 61, 2, 1, 0],
        }}

    monkeypatch.setattr(watch_service, "_http_get_json", fake_get)
    watch_service.set_watch(sample_trip, True, {"precipThreshold": 0.6})
    res = watch_service.run_live_check(sample_trip)
    f = res["forecast"]
    assert f["source"] == "live_forecast" and f["status"] == "ok" and f["provider"] == "Open-Meteo"
    assert f["peakProbability"] == 0.8 and f["peakDate"] == "2027-06-13"
    assert calls and "open-meteo.com" in calls[0][0]
    assert res["created"] is True
    ev = res["event"]
    assert ev["detail"]["source"] == "live_forecast" and ev["detail"]["label"] == "Live forecast (Open-Meteo)"
    assert ev["detail"]["dayIndex"] == 1 and ev["detail"]["probability"] == 0.8
    assert len(ev["detail"]["options"]) == 2
    # repeated check reuses the open live event instead of duplicating it
    res2 = watch_service.run_live_check(sample_trip)
    assert len(res2["events"]) == 1 and res2["events"][0]["id"] == ev["id"]
    open_live = [e for e in watch_service.list_events(sample_trip, "open") if e["detail"].get("source") == "live_forecast"]
    assert len(open_live) == 1
    w = watch_service.get_watch(sample_trip)
    assert w["liveForecast"]["status"] == "ok" and w["lastCheckedAt"] is not None


def test_live_forecast_degrades_and_respects_window(env, sample_trip, monkeypatch):
    watch_service._LIVE_FORECAST_CACHE.clear()

    def boom(*a, **k):
        raise RuntimeError("offline")

    monkeypatch.setattr(watch_service, "_http_get_json", boom)
    res = watch_service.run_live_check(sample_trip)
    assert res["created"] is False and res["events"] == []
    assert res["forecast"]["status"] == "unavailable" and res["forecast"]["reason"] == "network_error"

    watch_service._LIVE_FORECAST_CACHE.clear()
    st = store.get_trip_state(sample_trip)
    st.pop("revisionSeq")
    st["dateFrom"] = "2027-08-10"; st["dateTo"] = "2027-08-14"
    store.save_trip(sample_trip, st, label="outside window", source="manual")
    called = []
    monkeypatch.setattr(watch_service, "_http_get_json", lambda *a, **k: called.append(1) or {})
    res2 = watch_service.run_live_check(sample_trip)
    assert res2["forecast"]["status"] == "unavailable" and res2["forecast"]["reason"] == "outside_forecast_window"
    assert called == []
    assert watch_service.get_watch(sample_trip)["liveForecast"]["status"] == "unavailable"

    # clear-sky API path: ok forecast, no alert
    store.create_trip(sample_v2.build_sample_state("t_live_dry"))
    monkeypatch.setattr(watch_service, "_http_get_json", lambda url, params, timeout=5.0: {"daily": {
        "time": ["2027-06-12", "2027-06-13", "2027-06-14", "2027-06-15", "2027-06-16"],
        "precipitation_probability_max": [10, 10, 10, 10, 10],
        "temperature_2m_max": [25] * 5, "temperature_2m_min": [15] * 5, "weathercode": [0] * 5,
    }})
    watch_service._LIVE_FORECAST_CACHE.clear()
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/trips/t_live_dry/watch/check")
        assert r.status_code == 200
        data = r.json()
        assert data["forecast"]["status"] == "ok" and data["created"] is False and data["events"] == []
        assert "Low rain risk" in data["forecast"]["summary"]
        assert client.get("/api/trips/t_live_dry/watch").json()["liveForecast"]["status"] == "ok"


def test_watch_poller_checks_only_active_and_isolates_errors(env, sample_trip, monkeypatch):
    watch_service._LIVE_FORECAST_CACHE.clear()

    def fake_get(url, params, timeout=5.0):
        return {"daily": {
            "time": ["2027-06-12", "2027-06-13", "2027-06-14", "2027-06-15", "2027-06-16"],
            "precipitation_probability_max": [10, 85, 10, 10, 10],
            "temperature_2m_max": [25] * 5, "temperature_2m_min": [15] * 5, "weathercode": [0, 61, 0, 0, 0],
        }}

    monkeypatch.setattr(watch_service, "_http_get_json", fake_get)
    watch_service.set_watch(sample_trip, True, {"precipThreshold": 0.6})
    res = watch_service.poll_active_watches()
    assert res["checked"] == 1 and res["results"][0]["checked"] is True
    assert res["results"][0]["created"] is True and res["results"][0]["forecastStatus"] == "ok"
    live_events = [e for e in watch_service.list_events(sample_trip, "open") if e["detail"].get("source") == "live_forecast"]
    assert len(live_events) == 1
    # inactive watches are skipped
    watch_service.set_watch(sample_trip, False)
    assert watch_service.poll_active_watches()["checked"] == 0
    # one failing trip does not break polling for others
    watch_service.set_watch(sample_trip, True)
    monkeypatch.setattr(watch_service, "run_live_check", lambda tid: (_ for _ in ()).throw(RuntimeError("boom")))
    res2 = watch_service.poll_active_watches()
    assert res2["checked"] == 1 and res2["results"][0]["checked"] is False and "boom" in res2["results"][0]["error"]


def test_watch_notifications_in_app_email_and_webhook(env, sample_trip, monkeypatch):
    monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
    monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
    monkeypatch.setenv("TRIPWISE_NOTIFY_WEBHOOK_URL", "https://push.example/trip")
    calls = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda subject, body: calls.append(("email", subject)) or (True, "sent"))
    monkeypatch.setattr(notify_service, "_deliver_webhook", lambda subject, body, meta=None: calls.append(("webhook", subject)) or (True, "http 200"))
    watch_service.set_watch(sample_trip, True, {"precipThreshold": 0.6})
    watch_service.simulate_alert(sample_trip, 1, "rain")
    rows = notify_service.list_notifications(sample_trip)
    by_channel = {r["channel"]: r for r in rows}
    assert by_channel["in_app"]["status"] == "delivered"
    assert by_channel["email"]["status"] == "sent" and by_channel["webhook"]["status"] == "sent"
    assert {c[0] for c in calls} == {"email", "webhook"} and all("Rain risk" in c[1] for c in calls)
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{sample_trip}/notifications")
        assert r.status_code == 200
        data = r.json()
        assert len(data["notifications"]) >= 3
        assert data["channels"]["email"]["configured"] is True and data["channels"]["webhook"]["configured"] is True
        assert data["channels"]["in_app"]["configured"] is True
    # delivery failure is recorded without breaking the alert
    monkeypatch.setattr(notify_service, "_deliver_email", lambda subject, body: (False, "smtp down"))
    watch_service.simulate_alert(sample_trip, 1, "rain")
    failed = [r for r in notify_service.list_notifications(sample_trip) if r["channel"] == "email" and r["status"] == "failed"]
    assert failed and failed[0]["detail"] == "smtp down"
    # no channels configured -> in-app only
    monkeypatch.delenv("TRIPWISE_SMTP_HOST", raising=False)
    monkeypatch.delenv("TRIPWISE_NOTIFY_WEBHOOK_URL", raising=False)
    assert notify_service.channels_status()["email"]["configured"] is False
    rows_before = len(notify_service.list_notifications(sample_trip))
    watch_service.simulate_alert(sample_trip, 1, "rain")
    rows_after = notify_service.list_notifications(sample_trip)
    assert len(rows_after) == rows_before + 1 and rows_after[0]["channel"] == "in_app"


def test_settings_notifications_and_connection_test(env, sample_trip, monkeypatch):
    from main import app
    with TestClient(app) as client:
        r = client.put("/api/settings", json={"settings": {
            "notify_email_to": "me@example.com", "smtp_host": "smtp.test", "smtp_from": "bot@example.com",
            "smtp_password": "secret", "notify_webhook_url": "https://push.example/x", "notify_webhook_token": "hooktoken1234",
        }})
        assert r.status_code == 200
        saved = r.json()["settings"]
        assert saved["smtp_password"]["masked"].endswith("cret") and saved["notify_webhook_token"]["masked"].endswith("1234")
        assert notify_service.channels_status()["email"]["configured"] is True
        assert notify_service.channels_status()["webhook"]["configured"] is True
        sent = []
        monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: sent.append("email") or (True, "sent"))
        monkeypatch.setattr(notify_service, "_deliver_webhook", lambda s, b, m=None: sent.append("webhook") or (True, "http 200"))
        r = client.post("/api/notifications/test", json={"tripId": sample_trip})
        assert r.status_code == 200 and r.json()["ok"] is True
        chans = {x["channel"]: x for x in r.json()["notifications"]}
        assert chans["email"]["status"] == "sent" and chans["webhook"]["status"] == "sent"
        assert set(sent) == {"email", "webhook"}
        import routers.trips as rt
        monkeypatch.setattr(rt, "_probe_quick_connection", lambda base, key, model: (True, 42, "Connection OK"))
        r = client.post("/api/settings/test-connection", json={
            "mode": "quick", "openjiuwen_api_key": "sk-test", "openjiuwen_model": "test-model",
            "openjiuwen_base_url": "https://api.example/anthropic",
        })
        assert r.status_code == 200 and r.json()["ok"] is True and r.json()["latencyMs"] == 42
        r = client.post("/api/settings/test-connection", json={"mode": "sample"})
        assert r.json()["ok"] is True
        assert client.put("/api/settings", json={"settings": {"openjiuwen_api_key": "sk-saved"}}).status_code == 200
        r = client.post("/api/settings/test-connection", json={"mode": "quick"})
        assert r.status_code == 200 and r.json()["ok"] is True  # saved key is used
        monkeypatch.setattr(rt, "_probe_quick_connection", lambda base, key, model: (False, 10, "API key rejected (401)"))
        r = client.post("/api/settings/test-connection", json={"mode": "quick"})
        assert r.json()["ok"] is False and "401" in r.json()["message"]


def test_today_watch_api(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{sample_trip}/today", params={"demoDay": 1, "demoTime": "10:00"})
        assert r.status_code == 200 and r.json()["dayNumber"] == 2
        r = client.put(f"/api/trips/{sample_trip}/watch", json={"active": True})
        assert r.status_code == 200 and r.json()["active"] is True
        r = client.post(f"/api/trips/{sample_trip}/watch/simulate", json={"dayIndex": 1, "type": "rain"})
        assert r.status_code == 200
        ev_id = r.json()["event"]["id"]
        r = client.post(f"/api/trips/{sample_trip}/events/{ev_id}/apply", json={"optionId": "swap-indoor", "baseRevisionSeq": 1})
        assert r.status_code == 200 and r.json()["event"]["status"] == "resolved"
        r = client.post("/api/travel/replan-day/stream", json={"tripId": sample_trip, "dayIndex": 1, "reason": "rain"})
        assert r.status_code == 200 and "text/event-stream" in r.headers.get("content-type", "")
        # unknown trip / bad event
        assert client.post(f"/api/trips/{sample_trip}/events/nope/dismiss").status_code == 404
