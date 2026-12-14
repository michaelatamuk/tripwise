"""Trip Watch + Recovery Playbook (Phase E3): watches, rows, simulated demo alerts, recovery apply."""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta
from typing import Any

from services import clock, patch_engine, store
from services.errors import NotFoundError, PatchError, TripWiseError

FORECAST_WINDOW_DAYS = 15


def _get_watch_row(trip_id: str):
    conn = store.connect()
    try:
        return conn.execute("SELECT * FROM watches WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()


def get_watch(trip_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    row = _get_watch_row(trip_id)
    eligible, status = forecast_eligible(store.get_trip_state(trip_id))
    if not row:
        return {"tripId": trip_id, "active": False, "settings": {"precipThreshold": 0.6},
                "lastCheckedAt": None, "forecastEligible": eligible, "forecastStatus": status}
    return {
        "tripId": trip_id, "active": bool(row["active"]),
        "settings": json.loads(row["settings_json"] or "{}"),
        "lastCheckedAt": row["last_checked_at"], "updatedAt": row["updated_at"],
        "forecastEligible": eligible, "forecastStatus": status,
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
    detail = {
        "source": "simulated", "label": "Simulated alert (demo)",
        "window": "09:00-12:00", "probability": 0.7, "dayIndex": di,
        "affectedItemIds": affected, "options": options,
    }
    ev = _insert_event(trip_id, "weather_rain", "warning",
                       f"Rain risk during Day {di + 1}: {day.get('title', 'outdoor plans')}", detail)
    return ev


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
