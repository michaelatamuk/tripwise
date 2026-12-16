"""Today / Live Companion + day re-plan rules (Phase E1/E2)."""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date, datetime, timedelta
from typing import Any, AsyncIterator

from services import checker, clock, patch_engine, store
from services.errors import PatchError, TripWiseError


def _minutes(hhmm: str | None) -> int | None:
    if not hhmm:
        return None
    try:
        h, m = str(hhmm).split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return None


def get_today(trip_id: str, at: str | None = None, demo_day: int | None = None,
              demo_time: str | None = None) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    days = (state.get("itinerary") or {}).get("days") or []
    if not days:
        raise TripWiseError("Trip has no itinerary days", code="invalid_schema", status_code=422)
    now = clock.parse_iso(at) if at else clock.now()
    demo = demo_day is not None or at is not None
    today_iso = now.date().isoformat()
    day_dates = [d.get("date") for d in days if d.get("date")]
    trip_start = str(state.get("dateFrom") or (day_dates[0] if day_dates else "") or "")
    trip_end = str(state.get("dateTo") or (day_dates[-1] if day_dates else "") or "")
    if trip_start and today_iso < trip_start:
        trip_phase = "before"
    elif trip_end and today_iso > trip_end:
        trip_phase = "after"
    else:
        trip_phase = "active"
    if demo_day is not None:
        di = max(0, min(len(days) - 1, int(demo_day)))
    else:
        today_iso = now.date().isoformat()
        di = next((i for i, d in enumerate(days) if d.get("date") == today_iso), None)
        if di is None:
            di = 0
            demo = True
    day = days[di]
    cur_min = _minutes(demo_time) if demo_time else (now.hour * 60 + now.minute if demo_day is None and at is None else 9 * 60)
    items = []
    next_item = None
    for it in day.get("items") or []:
        start = _minutes(it.get("time"))
        end = _minutes(it.get("endTime")) or ((start or 0) + int(it.get("durationMin") or 60))
        if it.get("doneAt") or (start is not None and end is not None and end <= cur_min):
            status = "done"
        elif start is not None and start <= cur_min < end:
            status = "now"
        elif start is not None and start > cur_min:
            status = "upcoming"
        else:
            status = "upcoming"
        row = {**it, "status": status}
        items.append(row)
        if status in ("now", "upcoming") and next_item is None:
            next_item = row
    if next_item is None:
        next_item = next((i for i in items if i["status"] == "upcoming"), None) or (items[-1] if items else None)
    bookings = [b for b in (state.get("bookings") or []) if b.get("status") == "confirmed"]
    budget = checker.compute_budget_summary(state)
    transit_note = ""
    try:
        conn = store.connect()
        try:
            row = conn.execute("SELECT note FROM trip_day_notes WHERE trip_id=? AND day_index=?",
                               (trip_id, di)).fetchone()
            transit_note = row["note"] if row else ""
        finally:
            conn.close()
    except Exception:
        transit_note = ""
    try:
        from services import routing_service
        legs_payload = routing_service.day_legs(state, di)
    except Exception:
        legs_payload = {"dayIndex": di, "mode": "", "legs": [], "totalKm": 0.0, "totalMinutes": 0.0,
                        "liveCount": 0, "estimateCount": 0, "modeNote": ""}
    return {
        "tripId": trip_id, "destination": state.get("destination", ""),
        "nowLocal": (f"{(cur_min // 60):02d}:{(cur_min % 60):02d}"),
        "dateLocal": day.get("date"),
        "dayIndex": di, "dayNumber": di + 1, "dayTitle": day.get("title", ""),
        "demoClock": bool(demo),
        "isToday": (not demo) and day.get("date") == today_iso,
        "tripPhase": trip_phase,
        "tripStart": trip_start, "tripEnd": trip_end,
        "now": next((i for i in items if i["status"] == "now"), None),
        "next": next_item, "items": items,
        "bookingCodes": [{"type": b.get("type"), "provider": b.get("provider"), "confirmation": b.get("confirmation")} for b in bookings],
        "remainingBudget": budget["remaining"], "allIn": budget["allIn"], "budgetTotal": budget["totalBudget"],
        "weatherSummary": state.get("weatherSnapshot") or {},
        "packingChecked": state.get("packingChecked") or {},
        "transitNote": transit_note,
        "legs": legs_payload,
    }


def set_transit_note(trip_id: str, day_index: int, note: str) -> dict[str, Any]:
    """Save a short transit note for one day (e.g. metro closure, ticket tip)."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    days = (state.get("itinerary") or {}).get("days") or []
    try:
        di = int(day_index)
    except Exception as exc:
        raise TripWiseError("dayIndex must be an integer", code="invalid_schema", status_code=422) from exc
    if di < 0 or di >= len(days):
        raise TripWiseError("dayIndex is out of range", code="invalid_schema", status_code=422)
    clean = str(note or "").strip()[:500]
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_day_notes(trip_id, day_index, note, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id, day_index) DO UPDATE SET note=excluded.note, updated_at=excluded.updated_at",
            (trip_id, di, clean, now),
        )
    return {"dayIndex": di, "note": clean, "updatedAt": now}


def build_day_replan_patch(state: dict[str, Any], day_index: int, reason: str, instruction: str = "",
                           delay_min: int | None = None) -> tuple[dict[str, Any] | None, str]:
    days = (state.get("itinerary") or {}).get("days") or []
    if day_index < 0 or day_index >= len(days):
        return None, ""
    day = days[day_index]
    items = day.get("items") or []
    r = (reason or "").lower()
    ops: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    why = ""
    if r in ("rain", "weather"):
        park = next((it for it in items if (it.get("id") == "d2-park") or "park güell" in (it.get("activity") or "").lower()), None)
        if park:
            di = day_index
            park_id = park.get("id")
            ops.append({"op": "update_item", "dayIndex": di, "itemId": park_id, "fields": {
                "activity": "Casa Batlló visit", "location": "Casa Batlló, Passeig de Gràcia",
                "lat": 41.3917, "lng": 2.1649, "cost": 35,
                "tags": ["indoor", "kid-friendly", "paid"], "walkingKm": 0.6,
                "notes": "Indoor Gaudí house — rain-safe alternative.", "time": "11:15", "endTime": "12:30", "durationMin": 75,
            }})
            lunch = next((it for it in items if "lunch" in (it.get("activity") or "").lower()), None)
            if lunch and lunch.get("id") != "d2-lunch" or lunch:
                ops.append({"op": "update_item", "dayIndex": di, "itemId": lunch.get("id"), "fields": {
                    "time": "13:00", "endTime": "14:00", "durationMin": 60}})
            changes.append({"kind": "item", "before": park.get("activity", "Outdoor stop"),
                            "after": "Casa Batlló visit (indoor)", "deltaMoney": -5, "deltaWalkingKm": -2.8})
            why = "Rain risk during the outdoor stop — moved indoors and shifted lunch to keep the schedule feasible."
        else:
            outdoor = next((it for it in items if "outdoor" in (it.get("tags") or []) or "walk" in (it.get("activity") or "").lower()), None)
            if not outdoor:
                return None, "No outdoor stop found on this day."
            ops.append({"op": "update_item", "dayIndex": day_index, "itemId": outdoor.get("id"), "fields": {
                "activity": f"{outdoor.get('activity', 'Stop')} — indoor alternative",
                "tags": sorted(set([t for t in (outdoor.get("tags") or []) if t != "outdoor"] + ["indoor"])),
                "notes": ((outdoor.get("notes") or "") + " Moved indoors for rain risk.").strip(),
            }})
            changes.append({"kind": "item", "before": outdoor.get("activity", "Outdoor stop"),
                            "after": f"{outdoor.get('activity', 'Stop')} — indoor alternative", "deltaMoney": 0})
            why = "Rain expected during the outdoor stop — switched to an indoor option."
    elif r in ("flight_delay", "delay"):
        try:
            delay = int(delay_min) if delay_min is not None else 120
        except (TypeError, ValueError):
            delay = 120
        if delay < 15 or delay > 720:
            delay = 120
        shifted = []
        for it in items:
            t = _minutes(it.get("time"))
            if t is not None and shifted and len(shifted) < 2:
                new_t = t + delay
                if new_t < 24 * 60:
                    itend = _minutes(it.get("endTime"))
                    fields = {"time": f"{(new_t // 60):02d}:{(new_t % 60):02d}"}
                    if itend is not None:
                        ne = itend + delay
                        if ne < 24 * 60:
                            fields["endTime"] = f"{(ne // 60):02d}:{(ne % 60):02d}"
                    ops.append({"op": "update_item", "dayIndex": day_index, "itemId": it.get("id"), "fields": fields})
                    shifted.append(it)
            if t is not None:
                shifted.append(it)
        if not ops:
            first = next((it for it in items if _minutes(it.get("time")) is not None), None)
            if first:
                t = _minutes(first.get("time"))
                nt = min(23 * 60 + 59, t + delay)
                ops.append({"op": "update_item", "dayIndex": day_index, "itemId": first.get("id"),
                            "fields": {"time": f"{(nt // 60):02d}:{(nt % 60):02d}"}})
        human_delay = f"{delay} minutes" if delay < 120 or delay % 60 else f"{delay // 60} hours"
        changes.append({"kind": "timing", "before": "Original afternoon schedule",
                        "after": f"Arrival +{delay} min — check-in/dinner shifted, add buffer"})
        why = f"Arrival delayed by ~{human_delay} — shifted arrival, check-in and evening plans with extra buffer."
    elif r in ("closed", "closure", "venue_closed"):
        locks = state.get("locks") or {}
        day_locked = day_index in (locks.get("days") or [])
        locked_ids = set(locks.get("items") or [])
        cand = None
        if not day_locked:
            for it in items:
                if it.get("locked") or it.get("id") in locked_ids:
                    continue
                kind = str(it.get("kind") or "").lower()
                tags = [str(t).lower() for t in (it.get("tags") or [])]
                if kind in ("transport", "meal") or "transport" in tags or "meal" in tags:
                    continue
                cand = it
                break
        if not cand:
            return None, "All usable stops on this day are protected; no closed-stop reflow is available."
        old_activity = cand.get("activity", "Stop")
        new_activity = f"{old_activity} — flexible alternative"
        ops.append({"op": "update_item", "dayIndex": day_index, "itemId": cand.get("id"), "fields": {
            "activity": new_activity,
            "notes": ((cand.get("notes") or "") + " Original venue reported closed; substituted with a nearby flexible option.").strip(),
        }})
        changes.append({"kind": "item", "before": old_activity, "after": new_activity,
                        "deltaMoney": 0, "deltaWalkingKm": 0})
        why = "Venue reported closed — swapped the affected stop for a flexible alternative while keeping locks and timing."
    elif r in ("skip_walking", "skip walking", "tired"):
        walk_item = next((it for it in items if "beach" in (it.get("activity") or "").lower() or "walking tour" in (it.get("activity") or "").lower()), None)
        if walk_item is None:
            walk_item = next((it for it in items if "walking" in (it.get("tags") or []) or "walk" in (it.get("activity") or "").lower()), None)
        if not walk_item:
            return None, "No walking stop found on this day."
        ops.append({"op": "remove_item", "dayIndex": day_index, "itemId": walk_item.get("id")})
        changes.append({"kind": "item", "before": walk_item.get("activity", "Walking stop"), "after": "Removed — taxi/café break instead",
                        "deltaMoney": 18, "deltaWalkingKm": -2.5})
        why = "Skipping the long walking stop and keeping a relaxed café/taxi pause."
    elif r in ("cut_cost", "cheaper", "cut today's cost"):
        cand = sorted([it for it in items if float(it.get("cost") or 0) > 0 and it.get("kind") != "transport"], key=lambda x: -float(x.get("cost") or 0))
        if not cand:
            return None, "No paid activity found to trim on this day."
        top = cand[0]
        ops.append({"op": "update_item", "dayIndex": day_index, "itemId": top.get("id"), "fields": {"cost": round(float(top.get("cost") or 0) * 0.5, 2),
                    "notes": ((top.get("notes") or "") + " Trimmed to a cheaper option.").strip()}})
        changes.append({"kind": "item", "before": f"{top.get('activity')} (${top.get('cost')})",
                        "after": f"{top.get('activity')} — cheaper option (${round(float(top.get('cost')) * 0.5, 2)})",
                        "deltaMoney": -round(float(top.get("cost") or 0) * 0.5, 2)})
        why = "Trimmed today's biggest paid activity to reduce spend."
    else:
        return None, "Unsupported disruption reason."

    patch = {
        "id": uuid.uuid4().hex, "tripId": state.get("id", ""),
        "label": f"Day {day_index + 1} re-plan ({reason})", "source": "day-replan",
        "ops": ops, "changes": changes, "why": why,
        "summary": why, "warnings": [], "deltas": {"money": 0, "time": 0, "walkingKm": 0},
    }
    return patch, why


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def stream_replan_day(trip_id: str, day_index: int, reason: str, instruction: str = "",
                            delay_min: int | None = None) -> AsyncIterator[str]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    if (str(reason or "").lower() in ("flight_delay", "delay")) and delay_min is None:
        try:
            from services import flight_status_service
            fs = flight_status_service.get_status(trip_id)
            if fs.get("set") and fs.get("status") == "delayed" and int(fs.get("delayMin") or 0) >= 15:
                delay_min = int(fs.get("delayMin"))
        except Exception:
            delay_min = None
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    yield evt("step", name="Understanding disruption", status="running")
    await asyncio.sleep(0.01)
    yield evt("step", name="Understanding disruption", status="done")
    yield evt("step", name="Building day patch", status="running")
    patch, why = build_day_replan_patch(state, int(day_index), reason, instruction, delay_min=delay_min)
    if patch is None:
        yield evt("step", name="Building day patch", status="done")
        yield evt("error", code="unsupported_instruction", message=why or "Could not build a day patch", details={"suggestions": ["rain", "flight_delay", "skip_walking", "cut_cost"]}, retryable=False)
        return
    try:
        preview = patch_engine.preview_patch(trip_id, patch)
    except TripWiseError as exc:
        yield evt("step", name="Building day patch", status="done")
        yield evt("error", code=exc.code, message=exc.message, details=exc.details, retryable=False)
        return
    yield evt("step", name="Building day patch", status="done")
    yield evt("proposal", patch=patch, summary=why, why=why, preview=preview.get("diff", {}), changes=patch.get("changes", []), warnings=[])
    yield evt("done", status="proposal_ready")
