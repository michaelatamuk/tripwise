"""Trip Simulator + Fix Day (Phase H3)."""
from __future__ import annotations

from typing import Any

from services import checker, review_service, store
from services.errors import PatchError, TripWiseError


def _mins(t: str | None) -> int:
    try:
        h, m = str(t).split(":")[:2]
        return int(h) * 60 + int(m)
    except Exception:
        return 9 * 60


def _fmt(m: int) -> str:
    m = m % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def simulate_day(trip_id: str, day_index: int) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    days = (state.get("itinerary") or {}).get("days") or []
    if day_index < 0 or day_index >= len(days):
        raise TripWiseError("dayIndex out of range", code="invalid_schema", status_code=422)
    day = days[day_index]
    items = day.get("items") or []
    mode = "drive" if (state.get("selections") or {}).get("car") else "transit"
    timeline = []
    for it in items:
        if it.get("lat") is None or it.get("lng") is None:
            continue
        timeline.append({"t": it.get("time"), "minutes": _mins(it.get("time")), "lat": it["lat"], "lng": it["lng"],
                         "itemId": it.get("id"), "activity": it.get("activity"), "phase": "arrive"})
    # travel segments between consecutive geo items
    segments = []
    geo_items = [i for i in items if i.get("lat") is not None and i.get("lng") is not None]
    for a, b in zip(geo_items, geo_items[1:]):
        t = checker.travel_minutes(a, b, mode)
        segments.append({"from": a.get("id"), "to": b.get("id"), **t})
    findings = checker.run_checks(state)
    day_ids = {it.get("id") for it in items}
    conflicts = [f for f in findings if f.get("lane") == "logistics" or (set(f.get("affectedItemIds") or []) & day_ids) or f["ruleId"] in ("WEATHER-RISK", "FIT-CONSTRAINT")]
    conflicts = [f for f in conflicts if (set(f.get("affectedItemIds") or []) & day_ids) or (f.get("ruleId") == "SCHEDULE-OVERLAP" and f"Day {day_index + 1}" in f.get("title", ""))]
    return {
        "tripId": trip_id, "dayIndex": day_index, "dayTitle": day.get("title", ""), "date": day.get("date"),
        "timeline": timeline, "segments": segments, "conflicts": conflicts,
        "estimates": {"travelMethod": mode, "speedKmh": checker.DRIVE_SPEED_KMH if mode == "drive" else checker.TRANSIT_SPEED_KMH,
                      "bufferMin": checker.BUFFER_MIN, "label": "Estimated transit & timing — not live traffic"},
    }


def fix_day(trip_id: str, day_index: int, finding_ids: list[str] | None = None,
            base_revision_seq: int | None = None, legacy_snapshot: dict | None = None) -> dict[str, Any]:
    sim = simulate_day(trip_id, day_index)
    candidates = sim["conflicts"]
    if finding_ids:
        ids = set(finding_ids)
        candidates = [f for f in candidates if f["id"] in ids]
    fixable = [f["id"] for f in candidates if f.get("fixable") and f.get("fixPatch")]
    if not fixable:
        raise TripWiseError("No automatic fix available for this day", code="invalid_patch", status_code=422)
    return review_service.apply_review_fixes(trip_id, fixable, base_revision_seq=base_revision_seq,
                                             legacy_snapshot=legacy_snapshot)
