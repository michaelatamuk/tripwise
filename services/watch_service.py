"""Trip Watch + Recovery Playbook (Phase E3): watches, rows, simulated demo alerts, recovery apply."""
from __future__ import annotations

import json
import time
import uuid
from datetime import date, datetime, timedelta
from typing import Any

from services import clock, patch_engine, store
from services.errors import NotFoundError, PatchError, TripWiseError

FORECAST_WINDOW_DAYS = 15
_LIVE_FORECAST_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
LIVE_FORECAST_TTL_SEC = 600.0


def _get_watch_row(trip_id: str):
    conn = store.connect()
    try:
        return conn.execute("SELECT * FROM watches WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()


def _default_forecast(eligible: bool, status: str) -> dict[str, Any]:
    return {
        "source": "live_forecast", "label": "Live forecast (Open-Meteo)",
        "status": "not_checked" if eligible else "unavailable",
        "summary": ("Live forecast not checked yet — press Check live forecast" if eligible
                    else "Outside 15-day forecast window — live forecast unavailable"),
        "forecastEligible": eligible, "forecastStatus": status, "days": [], "fetchedAt": None,
    }


def _cached_forecast(trip_id: str, eligible: bool, status: str) -> dict[str, Any]:
    if not eligible:
        return _default_forecast(False, status)
    hit = _LIVE_FORECAST_CACHE.get(trip_id)
    if hit:
        return hit[1]
    return _default_forecast(True, status)


def get_watch(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    row = _get_watch_row(trip_id)
    eligible, status = forecast_eligible(state)
    live_forecast = _cached_forecast(trip_id, eligible, status)
    if not row:
        return {"tripId": trip_id, "active": False, "settings": {"precipThreshold": 0.6},
                "lastCheckedAt": None, "forecastEligible": eligible, "forecastStatus": status,
                "liveForecast": live_forecast}
    return {
        "tripId": trip_id, "active": bool(row["active"]),
        "settings": json.loads(row["settings_json"] or "{}"),
        "lastCheckedAt": row["last_checked_at"], "updatedAt": row["updated_at"],
        "forecastEligible": eligible, "forecastStatus": status,
        "liveForecast": live_forecast,
    }


def set_watch(trip_id: str, active: bool, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    now = clock.iso()
    existing = _get_watch_row(trip_id)
    settings_json = json.dumps(settings if settings is not None else (json.loads(existing["settings_json"]) if existing else {"precipThreshold": 0.6}))
    with store.tx() as conn:
        if existing:
            conn.execute("UPDATE watches SET active=?, settings_json=?, updated_at=? WHERE trip_id=?",
                         (1 if active else 0, settings_json, now, trip_id))
        else:
            conn.execute("INSERT INTO watches(id, trip_id, active, settings_json, last_checked_at, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
                         (uuid.uuid4().hex, trip_id, 1 if active else 0, settings_json, None, now, now))
    return get_watch(trip_id)


def forecast_eligible(state: dict[str, Any], now: datetime | None = None) -> tuple[bool, str]:
    """Live alerts only inside the 15-day Open-Meteo forecast window."""
    now = now or clock.now()
    today = now.date()
    try:
        d1 = date.fromisoformat(state["dateFrom"])
        d2 = date.fromisoformat(state["dateTo"])
    except Exception:
        return False, "outside_forecast_window"
    if d2 < today:
        return False, "trip_in_past"
    if d1 > today + timedelta(days=FORECAST_WINDOW_DAYS) or d2 > today + timedelta(days=FORECAST_WINDOW_DAYS):
        return False, "outside_forecast_window"
    return True, "within_forecast_window"


def _coords_for(state: dict[str, Any]) -> tuple[float, float] | None:
    sel = state.get("selections") or {}
    for candidate in (sel.get("hotel") or {}, sel.get("car") or {}):
        if candidate.get("lat") is not None and candidate.get("lng") is not None:
            try:
                return float(candidate["lat"]), float(candidate["lng"])
            except Exception:
                pass
    for day in (state.get("itinerary") or {}).get("days") or []:
        for it in day.get("items") or []:
            if it.get("lat") is not None and it.get("lng") is not None:
                try:
                    return float(it["lat"]), float(it["lng"])
                except Exception:
                    pass
    return None


def _http_get_json(url: str, params: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
    """Single seam for live weather calls (patched in tests)."""
    import httpx
    with httpx.Client(timeout=timeout) as client:
        r = client.get(url, params=params)
        r.raise_for_status()
        return r.json()


def get_live_forecast(trip_id: str, force: bool = False) -> dict[str, Any]:
    """Open-Meteo forecast adapter, only inside the 15-day window; degrades gracefully."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    eligible, status = forecast_eligible(state)
    base = {"source": "live_forecast", "label": "Live forecast (Open-Meteo)",
            "fetchedAt": clock.iso(), "forecastEligible": eligible, "forecastStatus": status}
    if not eligible:
        return {**base, "status": "unavailable", "reason": status, "days": [],
                "summary": "Outside 15-day forecast window — live forecast unavailable"}
    now_ts = time.time()
    if not force and trip_id in _LIVE_FORECAST_CACHE:
        ts, cached = _LIVE_FORECAST_CACHE[trip_id]
        if now_ts - ts < LIVE_FORECAST_TTL_SEC:
            return cached
    coords = _coords_for(state)
    if not coords:
        out = {**base, "status": "unavailable", "reason": "no_coordinates", "days": [],
               "summary": "Live forecast unavailable — no coordinates saved"}
        _LIVE_FORECAST_CACHE[trip_id] = (now_ts, out)
        return out
    lat, lng = coords
    today = clock.now().date()
    start = state.get("dateFrom") or today.isoformat()
    end = state.get("dateTo") or start
    window_end = (today + timedelta(days=FORECAST_WINDOW_DAYS)).isoformat()
    if end > window_end:
        end = window_end
    try:
        data = _http_get_json("https://api.open-meteo.com/v1/forecast", {
            "latitude": lat, "longitude": lng,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weathercode",
            "timezone": "auto", "start_date": start, "end_date": end,
        })
        daily = data.get("daily") or {}
        dates = daily.get("time") or []
        probs = daily.get("precipitation_probability_max") or []
        codes = daily.get("weathercode") or []
        tmax = daily.get("temperature_2m_max") or []
        tmin = daily.get("temperature_2m_min") or []
        days: list[dict[str, Any]] = []
        for idx, d in enumerate(dates):
            prob = probs[idx] if idx < len(probs) and probs[idx] is not None else 0
            days.append({
                "date": d,
                "precipProbability": round(float(prob) / 100.0, 2),
                "weatherCode": codes[idx] if idx < len(codes) else None,
                "maxTemp": tmax[idx] if idx < len(tmax) else None,
                "minTemp": tmin[idx] if idx < len(tmin) else None,
            })
        worst = max(days, key=lambda x: x.get("precipProbability") or 0) if days else None
        peak_prob = float(worst["precipProbability"]) if worst else 0.0
        if worst and peak_prob >= 0.4:
            summary = f"{int(round(peak_prob * 100))}% precipitation on {worst['date']}"
        elif worst and peak_prob > 0:
            summary = f"Low rain risk — max {int(round(peak_prob * 100))}% on {worst['date']}"
        else:
            summary = "No significant rain expected"
        out = {**base, "status": "ok", "provider": "Open-Meteo", "days": days, "summary": summary,
               "peakDate": worst["date"] if worst else None, "peakProbability": peak_prob}
    except Exception as exc:
        if isinstance(exc, (ValueError, TypeError, KeyError, AttributeError, IndexError)):
            out = {**base, "status": "unavailable", "reason": "invalid_response", "days": [],
                   "summary": "Live forecast unavailable — provider returned malformed data"}
        else:
            out = {**base, "status": "unavailable", "reason": "network_error", "days": [],
                   "summary": "Live forecast unavailable — check connection"}
    _LIVE_FORECAST_CACHE[trip_id] = (now_ts, out)
    return out


def _touch_watch_checked(trip_id: str) -> None:
    now = clock.iso()
    existing = _get_watch_row(trip_id)
    with store.tx() as conn:
        if existing:
            conn.execute("UPDATE watches SET last_checked_at=?, updated_at=? WHERE trip_id=?", (now, now, trip_id))
        else:
            conn.execute("INSERT INTO watches(id, trip_id, active, settings_json, last_checked_at, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
                         (uuid.uuid4().hex, trip_id, 0, json.dumps({"precipThreshold": 0.6}), now, now, now))


def run_live_check(trip_id: str) -> dict[str, Any]:
    """Check live forecast for the watched trip and create labeled alerts above threshold."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    forecast = get_live_forecast(trip_id, force=True)
    _touch_watch_checked(trip_id)
    if forecast.get("status") != "ok":
        return {"forecast": forecast, "events": [], "event": None, "created": False, "watch": get_watch(trip_id)}
    row = _get_watch_row(trip_id)
    threshold = float((json.loads(row["settings_json"] or "{}") if row else {}).get("precipThreshold", 0.6))
    from services.agent import shadow as shadow_service
    shadowed = shadow_service.agent_shadow_watches_enabled()
    quiet_suppressed = shadow_service.quiet_hours_suppressed(trip_id) if shadowed else False
    created: list[dict[str, Any]] = []
    would_notify = 0
    open_events = list_events(trip_id, "open")
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        d = day.get("date")
        fday = next((x for x in forecast.get("days") or [] if x["date"] == d), None)
        if not fday or float(fday.get("precipProbability") or 0) < threshold:
            continue
        existing = next((e for e in open_events if (e.get("detail") or {}).get("source") == "live_forecast"
                         and (e.get("detail") or {}).get("dayIndex") == di), None)
        if existing:
            created.append(existing)
            continue
        items = day.get("items") or []
        affected = [it.get("id") for it in items if "outdoor" in (it.get("tags") or [])] or [it.get("id") for it in items[:1]]
        options = _build_recovery_options(items, di, trip_id)
        detail = {
            "source": "live_forecast", "label": "Live forecast (Open-Meteo)",
            "window": d, "probability": fday.get("precipProbability"), "dayIndex": di,
            "affectedItemIds": affected, "options": options,
            "provider": "Open-Meteo", "fetchedAt": forecast.get("fetchedAt"),
            "notifyMode": "shadow" if shadowed else "live",
        }
        title = f"Live forecast: rain likely during Day {di + 1} ({d}) — {day.get('title', 'outdoor plans')}"
        ev = _insert_event(trip_id, "weather_rain", "warning", title, detail)
        if shadowed:
            prob = int(round(float(detail.get("probability") or 0) * 100))
            body = f"{title}. {d} {prob}% precipitation. Open TripWise to review recovery options.".strip()
            shadow_service.record_would_notify(
                trip_id, kind="weather_rain", title=title, body=body,
                meta={"dayIndex": di, "probability": detail.get("probability"),
                      "source": "live_forecast", "eventId": ev.get("id"),
                      "quietHours": quiet_suppressed},
            )
            would_notify += 1
        else:
            _notify(ev)
        created.append(ev)
        open_events.append(ev)
    return {"forecast": forecast, "events": created, "event": created[0] if created else None,
            "created": bool(created), "shadowed": shadowed, "wouldNotify": would_notify,
            "watch": get_watch(trip_id)}


def _event_dict(row) -> dict[str, Any]:
    return {
        "id": row["id"], "tripId": row["trip_id"], "type": row["type"],
        "severity": row["severity"], "title": row["title"],
        "detail": json.loads(row["detail_json"] or "{}"),
        "status": row["status"], "createdAt": row["created_at"], "resolvedAt": row["resolved_at"],
    }


def list_events(trip_id: str, status: str | None = None) -> list[dict[str, Any]]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        if status:
            rows = conn.execute("SELECT * FROM trip_events WHERE trip_id=? AND status=? ORDER BY created_at DESC", (trip_id, status)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM trip_events WHERE trip_id=? ORDER BY created_at DESC", (trip_id,)).fetchall()
        return [_event_dict(r) for r in rows]
    finally:
        conn.close()


def _insert_event(trip_id: str, event_type: str, severity: str, title: str, detail: dict[str, Any]) -> dict[str, Any]:
    eid = uuid.uuid4().hex
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("INSERT INTO trip_events(id, trip_id, type, severity, title, detail_json, status, created_at, resolved_at) VALUES(?,?,?,?,?,?,?,?,?)",
                     (eid, trip_id, event_type, severity, title, json.dumps(detail, ensure_ascii=False), "open", now, None))
        row = conn.execute("SELECT * FROM trip_events WHERE id=?", (eid,)).fetchone()
    return _event_dict(row)


def _simulate_allowed(state: dict[str, Any]) -> bool:
    return str(state.get("id", "")).startswith("sample") or bool(state.get("legacySnapshot"))


def _build_recovery_options(items: list[dict[str, Any]], di: int, trip_id: str) -> list[dict[str, Any]]:
    affected = [it.get("id") for it in items if "outdoor" in (it.get("tags") or []) or "park" in (it.get("activity", "").lower())]
    if not affected:
        affected = [it.get("id") for it in items[:1]]
    options: list[dict[str, Any]] = []
    park = next((it for it in items if it.get("id") == "d2-park" or "park güell" in (it.get("activity") or "").lower()), None)
    if park:
        park_id = park.get("id")
        lunch = next((it for it in items if "lunch" in (it.get("activity") or "").lower()), None)
        ops = [{"op": "update_item", "dayIndex": di, "itemId": park_id, "fields": {
            "activity": "Casa Batlló visit", "location": "Casa Batlló, Passeig de Gràcia",
            "lat": 41.3917, "lng": 2.1649, "cost": 35, "tags": ["indoor", "kid-friendly", "paid"],
            "walkingKm": 0.6, "notes": "Indoor Gaudí house — rain recovery option.",
            "time": "11:15", "endTime": "12:30", "durationMin": 75,
        }}]
        if lunch:
            ops.append({"op": "update_item", "dayIndex": di, "itemId": lunch.get("id"),
                        "fields": {"time": "13:00", "endTime": "14:00", "durationMin": 60}})
        options.append({"id": "swap-indoor", "label": "Swap Park Güell → Casa Batlló (indoor)",
                        "impacts": {"money": -5, "walkingKm": -2.8, "note": "Timed 11:15; lunch 13:00"},
                        "patch": {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Watch recovery: swap to indoor",
                                  "source": "watch", "ops": ops,
                                  "changes": [{"kind": "item", "before": park.get("activity"), "after": "Casa Batlló visit", "deltaMoney": -5}],
                                  "summary": "Swap Park Güell to indoor Casa Batlló"}})
        beach = next((it for it in items if "beach" in (it.get("activity") or "").lower()), None)
        ops_b = [{"op": "update_item", "dayIndex": di, "itemId": park_id, "fields": {"time": "15:00", "endTime": "16:30", "durationMin": 90}}]
        if beach:
            ops_b.append({"op": "remove_item", "dayIndex": di, "itemId": beach.get("id")})
        options.append({"id": "reschedule-afternoon", "label": "Move Park Güell to 15:00 after rain",
                        "impacts": {"money": 0, "note": "Drop beach; ticket rebook note"},
                        "patch": {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Watch recovery: reschedule Park Güell",
                                  "source": "watch", "ops": ops_b,
                                  "changes": [{"kind": "item", "before": "Park Güell 10:15", "after": "Park Güell 15:00–16:30"}],
                                  "summary": "Reschedule Park Güell after the rain window"}})
    else:
        first_id = affected[0] if affected else None
        if first_id:
            options.append({"id": "indoor-backup", "label": "Add an indoor backup block",
                            "impacts": {"money": 0, "note": "Sample recovery"},
                            "patch": {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Watch recovery: indoor backup",
                                      "source": "watch", "ops": [
                                          {"op": "update_item", "dayIndex": di, "itemId": first_id, "fields": {
                                              "notes": ((next((it.get("notes") or "" for it in items if it.get("id") == first_id), "")) + " Rain alert: keep an indoor backup ready.").strip()
                                          }}], "changes": [{"kind": "note", "before": "Outdoor stop", "after": "Indoor backup noted"}],
                                      "summary": "Add indoor backup to the affected stop"}})
    return options


def simulate_alert(trip_id: str, day_index: int = 1, alert_type: str = "rain") -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    if not _simulate_allowed(state):
        raise TripWiseError("Simulated alerts are only available in Preview / Sample trips", code="simulate_not_allowed", status_code=409)
    days = (state.get("itinerary") or {}).get("days") or []
    di = max(0, min(len(days) - 1, int(day_index)))
    day = days[di] if days else {"title": f"Day {di + 1}", "items": []}
    items = day.get("items") or []
    affected = [it.get("id") for it in items if "outdoor" in (it.get("tags") or []) or "park" in (it.get("activity", "").lower())]
    if not affected:
        affected = [it.get("id") for it in items[:1]]
    options = _build_recovery_options(items, di, trip_id)
    detail = {
        "source": "simulated", "label": "Simulated alert (demo)",
        "window": "09:00-12:00", "probability": 0.7, "dayIndex": di,
        "affectedItemIds": affected, "options": options,
    }
    ev = _insert_event(trip_id, "weather_rain", "warning",
                       f"Rain risk during Day {di + 1}: {day.get('title', 'outdoor plans')}", detail)
    _notify(ev)
    return ev


def poll_active_watches(limit: int = 25) -> dict[str, Any]:
    """Background poller entry point: check active watches inside the forecast window."""
    store.init_db()
    conn = store.connect()
    try:
        rows = conn.execute(
            "SELECT w.trip_id FROM watches w WHERE w.active=1 AND NOT EXISTS ("
            "SELECT 1 FROM agent_missions m WHERE m.trip_id=w.trip_id "
            "AND m.kind='watch_weather' AND m.status='active') "
            "ORDER BY w.updated_at LIMIT ?",
            (int(limit),),
        ).fetchall()
    finally:
        conn.close()
    results: list[dict[str, Any]] = []
    for row in rows:
        trip_id = row["trip_id"]
        try:
            state = store.get_trip_state(trip_id)
            eligible, status = forecast_eligible(state)
            if not eligible:
                results.append({"tripId": trip_id, "checked": False, "reason": status})
                continue
            res = run_live_check(trip_id)
            results.append({
                "tripId": trip_id, "checked": True,
                "forecastStatus": (res.get("forecast") or {}).get("status"),
                "summary": (res.get("forecast") or {}).get("summary"),
                "created": bool(res.get("created")),
                "shadowed": bool(res.get("shadowed")),
                "wouldNotify": int(res.get("wouldNotify") or 0),
                "eventId": (res.get("event") or {}).get("id"),
            })
        except Exception as exc:
            results.append({"tripId": trip_id, "checked": False, "error": str(exc)})
    try:
        from services import notify_service
        notify_service.process_outbox()
    except Exception:
        pass
    try:
        from services import calendar_service
        calendar_service.sync_due_connections()
    except Exception:
        pass
    return {
        "checked": len(results),
        "results": results,
        "shadowed": any(bool(r.get("shadowed")) for r in results),
        "wouldNotify": sum(int(r.get("wouldNotify") or 0) for r in results),
    }


def _notify(ev: dict[str, Any]) -> None:
    try:
        from services import notify_service
        d = ev.get("detail") or {}
        prob = int(round(float(d.get("probability") or 0) * 100))
        body = f"{ev.get('title', 'Trip alert')}. {d.get('window', '')} {prob}% precipitation. Open TripWise to review recovery options.".strip()
        notify_service.notify_event(ev.get("tripId", ""), ev.get("id"), ev.get("title", "Trip alert"), body,
                                    {"source": d.get("source"), "dayIndex": d.get("dayIndex"), "probability": d.get("probability")})
    except Exception:
        pass


def _get_event(trip_id: str, event_id: str) -> dict[str, Any]:
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM trip_events WHERE id=? AND trip_id=?", (event_id, trip_id)).fetchone()
        if not row:
            raise NotFoundError("Event not found")
        return _event_dict(row)
    finally:
        conn.close()


def apply_event_option(trip_id: str, event_id: str, option_id: str, base_revision_seq: int | None = None,
                       legacy_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    ev = _get_event(trip_id, event_id)
    opt = next((o for o in (ev.get("detail") or {}).get("options", []) if o.get("id") == option_id), None)
    if not opt:
        raise NotFoundError("Recovery option not found")
    patch = opt.get("patch")
    if not patch:
        raise PatchError("Recovery option has no patch", code="invalid_patch")
    res = patch_engine.apply_patch(trip_id, patch, base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("UPDATE trip_events SET status='resolved', resolved_at=? WHERE id=?", (now, event_id))
    ev_after = _get_event(trip_id, event_id)
    # If the trip's legacySnapshot was replaced by the new snapshot, preserve it in the event result
    res["event"] = ev_after
    res["optionId"] = option_id
    return res


def dismiss_event(trip_id: str, event_id: str) -> dict[str, Any]:
    _get_event(trip_id, event_id)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("UPDATE trip_events SET status='dismissed', resolved_at=? WHERE id=?", (now, event_id))
    return _get_event(trip_id, event_id)
