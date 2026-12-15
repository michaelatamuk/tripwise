"""P6-6 multi-city / open-jaw / one-way planning with labelled estimates.

Deterministic feasibility checks + straight-line transport legs + rough
seasonality, crowds and carbon estimates. Every estimate is explicitly labelled
and is not a booking/timetable/official emissions figure.
"""
from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any

from services import clock, routing_service, store
from services.errors import TripWiseError

CITY_COORDS: dict[str, tuple[float, float]] = {
    "barcelona": (41.3874, 2.1686), "girona": (41.9794, 2.8214), "madrid": (40.4168, -3.7038),
    "paris": (48.8566, 2.3522), "budapest": (47.4979, 19.0402), "rome": (41.9028, 12.4964),
    "lisbon": (38.7223, -9.1393), "vienna": (48.2082, 16.3738), "prague": (50.0755, 14.4378),
    "london": (51.5074, -0.1278), "athens": (37.9838, 23.7275), "amsterdam": (52.3676, 4.9041),
    "berlin": (52.5200, 13.4050), "milan": (45.4642, 9.1900), "venice": (45.4408, 12.3155),
    "florence": (43.7696, 11.2558), "valencia": (39.4699, -0.3763), "seville": (37.3891, -5.9845),
    "munich": (48.1351, 11.5820), "zurich": (47.3769, 8.5417), "brussels": (50.8503, 4.3517),
    "copenhagen": (55.6761, 12.5683), "stockholm": (59.3293, 18.0686), "warsaw": (52.2297, 21.0122),
    "krakow": (50.0647, 19.9450), "istanbul": (41.0082, 28.9784), "tokyo": (35.6762, 139.6503),
    "new york": (40.7128, -74.0060), "tel aviv": (32.0853, 34.7818), "jerusalem": (31.7683, 35.2137),
    "beijing": (39.9042, 116.4074), "shanghai": (31.2304, 121.4737), "dubai": (25.2048, 55.2708),
}
TRIP_TYPES = {"round_trip": "Round trip", "open_jaw": "Open-jaw (different return city)", "one_way": "One-way"}
# rough average emissions, kg CO2 per passenger-km (clearly estimate-grade)
EMISSION_KG_PER_KM = {"rail": 0.014, "flight": 0.255, "bus": 0.027, "ferry": 0.019, "car": 0.170}
_ROUTE_FACTOR = 1.15


def _coord(city: str) -> tuple[float, float] | None:
    return CITY_COORDS.get(str(city or "").strip().lower())


def _parse_date(s: Any) -> date | None:
    try:
        return date.fromisoformat(str(s or "").strip())
    except Exception:
        return None


def _validate(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    p = payload if isinstance(payload, dict) else {}
    origin = str(p.get("origin") or "").strip()
    if not origin:
        issues.append({"code": "missing_origin", "field": "origin", "message": "Enter the starting city."})
    trip_type = str(p.get("tripType") or "round_trip").strip().lower()
    if trip_type not in TRIP_TYPES:
        issues.append({"code": "invalid_trip_type", "field": "tripType", "message": "Trip type must be round_trip, open_jaw or one_way."})
        trip_type = "round_trip"
    return_city = str(p.get("returnCity") or "").strip()
    if trip_type == "open_jaw":
        if not return_city:
            issues.append({"code": "missing_return_city", "field": "returnCity", "message": "Open-jaw needs a different return city."})
        elif origin and return_city.lower() == origin.lower():
            issues.append({"code": "same_return_city", "field": "returnCity", "message": "Open-jaw return city must differ from the starting city; use round_trip instead."})
    segments_in = p.get("segments") if isinstance(p.get("segments"), list) else []
    if len(segments_in) < 2:
        issues.append({"code": "too_few_cities", "field": "segments", "message": "Add at least two city stays for a multi-city trip."})
    if len(segments_in) > 8:
        issues.append({"code": "too_many_segments", "field": "segments", "message": "Keep the plan to 8 city stays or fewer."})
    clean: list[dict[str, Any]] = []
    prev_to: date | None = None
    prev_city = ""
    for i, seg in enumerate(segments_in):
        if not isinstance(seg, dict):
            issues.append({"code": "invalid_segment", "field": f"segments[{i}]", "message": f"Stay {i + 1} is invalid."})
            continue
        city = str(seg.get("city") or "").strip()
        if not city:
            issues.append({"code": "missing_city", "field": f"segments[{i}].city", "message": f"Enter a city for stay {i + 1}."})
        if city and prev_city and city.lower() == prev_city.lower():
            issues.append({"code": "same_city", "field": f"segments[{i}].city", "message": f"Stay {i + 1} repeats {city}; multi-city stays should move to a new city."})
        d_from = _parse_date(seg.get("dateFrom"))
        d_to = _parse_date(seg.get("dateTo"))
        if not d_from or not d_to:
            issues.append({"code": "invalid_dates", "field": f"segments[{i}]", "message": f"Stay {i + 1} needs valid start and end dates."})
        else:
            if d_to <= d_from:
                issues.append({"code": "bad_date_range", "field": f"segments[{i}]", "message": f"Stay {i + 1} end date must be after its start date."})
            if prev_to and d_from < prev_to:
                issues.append({"code": "overlap", "field": f"segments[{i}].dateFrom", "message": f"Stay {i + 1} overlaps the previous stay (starts before {prev_to.isoformat()})."})
            prev_to = d_to
        prev_city = city or prev_city
        clean.append({"city": city, "dateFrom": seg.get("dateFrom") or "", "dateTo": seg.get("dateTo") or "",
                      "nights": max(0, (d_to - d_from).days) if d_from and d_to and d_to > d_from else 0})
    if clean:
        try:
            first = date.fromisoformat(clean[0]["dateFrom"])
            if (prev_to - first).days > 60:
                issues.append({"code": "too_long", "field": "segments", "message": "Multi-city plans longer than 60 days need separate trips."})
        except Exception:
            pass
    travelers = p.get("travelers") if isinstance(p.get("travelers"), dict) else {}
    try:
        adults = max(1, min(20, int(travelers.get("adults") or 1)))
    except Exception:
        adults = 1
    try:
        children = max(0, min(20, int(travelers.get("children") or 0)))
    except Exception:
        children = 0
    meta = {"origin": origin, "tripType": trip_type, "returnCity": return_city or origin,
            "adults": adults, "children": children, "travelers": adults + children, "segments": clean}
    return clean, issues, meta


def _leg(a_city: str, b_city: str, adults: int, children: int) -> tuple[dict[str, Any], float | None]:
    a, b = _coord(a_city), _coord(b_city)
    travelers = max(1, adults + children)
    if not a or not b:
        return ({"from": a_city, "to": b_city, "mode": "unknown", "distanceKm": None, "minutes": None,
                 "co2Kg": None, "sourceType": "estimate", "label": "Estimate unavailable",
                 "note": "City coordinates not in the offline table — check distance and transport separately."}, None)
    raw = routing_service.haversine_km(a[0], a[1], b[0], b[1])
    km = round(raw * _ROUTE_FACTOR, 1)
    if km < 1:
        return ({"from": a_city, "to": b_city, "mode": "local", "distanceKm": 0.0, "minutes": 0,
                 "co2Kg": 0.0, "sourceType": "estimate", "label": "Estimate",
                 "note": "Same area — local transfer not estimated."}, 0.0)
    mode = "rail" if km < 600 else "flight"
    if mode == "rail":
        minutes = round(km / 90.0 * 60 + 25)
    else:
        minutes = round(km / 700.0 * 60 + 150)
    co2_per_person = round(km * EMISSION_KG_PER_KM[mode], 1)
    co2_total = round(co2_per_person * travelers, 1)
    return ({"from": a_city, "to": b_city, "mode": mode, "distanceKm": km, "minutes": minutes,
             "co2Kg": co2_total, "co2KgPerTraveler": co2_per_person,
             "sourceType": "estimate", "label": "Estimate",
             "note": "Rough straight-line distance and average speed/emissions — not a timetable or booking."}, co2_total)


def plan_multicity(payload: dict[str, Any]) -> dict[str, Any]:
    segments, issues, meta = _validate(payload)
    origin, trip_type, return_city = meta["origin"], meta["tripType"], meta["returnCity"]
    adults, children = meta["adults"], meta["children"]
    legs: list[dict[str, Any]] = []
    carbon_values: list[float] = []
    if not issues:
        route_cities = [origin] + [s["city"] for s in segments]
        if trip_type != "one_way":
            route_cities.append(return_city)
        # drop duplicate same-city hops (e.g. origin == first city)
        for a, b in zip(route_cities, route_cities[1:]):
            if a.strip().lower() == b.strip().lower():
                continue
            leg, co2 = _leg(a, b, adults, children)
            legs.append(leg)
            if co2 is not None:
                carbon_values.append(co2)
    feasible = not issues
    total_nights = sum(int(s.get("nights") or 0) for s in segments)
    total_days = total_nights + len(segments) if segments else 0
    month = 1
    if segments:
        first = _parse_date(segments[0].get("dateFrom"))
        if first:
            month = first.month
    month_names = ["January", "February", "March", "April", "May", "June", "July", "August",
                   "September", "October", "November", "December"]
    if month in (7, 8):
        season_level, season_note = "Peak summer", "School holidays and hot weather usually mean higher prices and crowds."
    elif month == 12:
        season_level, season_note = "Holiday peak", "Late-December holidays usually bring higher prices and busy sights."
    elif month in (4, 5, 9, 10):
        season_level, season_note = "Shoulder season", "Spring/autumn usually has moderate crowds and milder weather."
    else:
        season_level, season_note = "Lower season", "Outside common holiday peaks, though local events can still make cities busy."
    estimate_note = "Rough estimate only — check official tourism, weather and transport sources before booking."
    co2_total = round(sum(carbon_values), 1) if carbon_values else 0.0
    carbon = {
        "totalKg": co2_total if feasible else 0.0,
        "perTravelerKg": round(co2_total / max(1, adults + children), 1) if feasible else 0.0,
        "breakdown": [{"from": l["from"], "to": l["to"], "mode": l["mode"], "co2Kg": l["co2Kg"]} for l in legs],
        "sourceType": "estimate", "label": "Estimate",
        "note": "Rough average emission factors per passenger-km (rail vs short-haul flight); not an official carbon calculator.",
    }
    plan = {
        "id": uuid.uuid4().hex,
        "feasible": feasible, "issues": issues, "origin": origin, "tripType": trip_type,
        "tripTypeLabel": TRIP_TYPES[trip_type], "returnCity": return_city,
        "openJaw": trip_type == "open_jaw", "oneWay": trip_type == "one_way",
        "segments": segments, "cities": [s["city"] for s in segments],
        "totalNights": total_nights, "totalDays": total_days,
        "travelers": {"adults": adults, "children": children, "total": adults + children},
        "transportLegs": legs if feasible else [],
        "estimates": {
            "seasonality": {"month": month, "monthName": month_names[month - 1], "level": season_level,
                            "note": season_note + " " + estimate_note, "sourceType": "estimate", "label": "Estimate"},
            "crowds": {"level": season_level, "note": "Crowd levels tend to follow season and local holidays; not live data. " + estimate_note,
                       "sourceType": "estimate", "label": "Estimate"},
            "carbon": carbon,
        },
        "summary": (f"{len(segments)} city stay(s), {total_nights} night(s), {total_days} day(s) — "
                    + ("feasible." if feasible else f"{len(issues)} issue(s) to fix.")),
    }
    return plan


def save_plan(trip_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    plan = plan_multicity(payload)
    if not plan["feasible"]:
        raise TripWiseError("Multi-city plan is not feasible", code="invalid_schema", status_code=422,
                            details={"issues": plan["issues"]})
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_multicity(trip_id, plan_json, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO UPDATE SET plan_json=excluded.plan_json, updated_at=excluded.updated_at",
            (trip_id, json.dumps(plan, ensure_ascii=False), now, now),
        )
    return {"saved": True, "plan": plan}


def get_plan(trip_id: str) -> dict[str, Any] | None:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT plan_json FROM trip_multicity WHERE trip_id=?", (trip_id,)).fetchone()
        return json.loads(row["plan_json"]) if row else None
    finally:
        conn.close()


def delete_plan(trip_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM trip_multicity WHERE trip_id=?", (trip_id,))
        deleted = cur.rowcount
    return {"deleted": bool(deleted), "tripId": trip_id}


def build_trip_state(plan: dict[str, Any]) -> dict[str, Any]:
    """Build a canonical draft trip state from a feasible multi-city plan."""
    import copy
    from datetime import timedelta
    from services import sample_v2
    if not plan or not plan.get("feasible"):
        raise TripWiseError("Multi-city plan must be feasible before creating a trip", code="invalid_schema", status_code=422)
    segments = plan.get("segments") or []
    if not segments:
        raise TripWiseError("Multi-city plan has no city stays", code="invalid_schema", status_code=422)
    base = sample_v2.build_sample_state("")
    city_names = [s["city"] for s in segments]
    first_date = segments[0]["dateFrom"]
    last_date = segments[-1]["dateTo"]
    travelers = plan.get("travelers") or {}
    adults = max(1, int(travelers.get("adults") or 1))
    children = max(0, int(travelers.get("children") or 0))
    legs_by_to: dict[str, list[dict[str, Any]]] = {}
    for leg in plan.get("transportLegs") or []:
        legs_by_to.setdefault(str(leg.get("to") or "").strip().lower(), []).append(leg)
    days: list[dict[str, Any]] = []
    day_no = 0
    for seg in segments:
        city = seg["city"]
        d0 = date.fromisoformat(seg["dateFrom"])
        d1 = date.fromisoformat(seg["dateTo"])
        nights = max(1, (d1 - d0).days)
        for n in range(nights):
            day_no += 1
            cur = (d0 + timedelta(days=n)).isoformat()
            title = f"{city} — day {n + 1} of {nights}"
            items: list[dict[str, Any]] = []
            if n == 0:
                for leg in legs_by_to.get(city.lower(), []):
                    items.append({
                        "id": f"mc-d{day_no}-arrive", "time": "08:00", "endTime": "09:30", "durationMin": 90,
                        "activity": f"Travel {leg['from']} → {leg['to']} by {leg['mode']} (estimate)",
                        "location": leg["to"], "lat": None, "lng": None, "cost": 0.0, "kind": "transport",
                        "tags": ["transport", "estimate"], "notes": "Estimated travel leg from your multi-city plan — check times and book separately.",
                        "locked": False, "booked": False, "source": "manual",
                    })
                items.append({
                    "id": f"mc-d{day_no}-checkin", "time": "15:00", "endTime": "15:30", "durationMin": 30,
                    "activity": f"Check in in {city} — choose your hotel", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "stay", "tags": ["stay", "draft"],
                    "notes": "Hotel placeholder created from the multi-city plan — pick a real stay before booking.",
                    "locked": False, "booked": False, "source": "manual",
                })
                items.append({
                    "id": f"mc-d{day_no}-dinner", "time": "19:30", "endTime": "21:00", "durationMin": 90,
                    "activity": f"Dinner in {city} — choose a place", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "food", "tags": ["food", "draft"],
                    "notes": "Placeholder — replace with a real restaurant you like.", "locked": False, "booked": False, "source": "manual",
                })
            else:
                items.append({
                    "id": f"mc-d{day_no}-explore", "time": "09:30", "endTime": "12:30", "durationMin": 180,
                    "activity": f"Explore {city} — add your sights", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "sight", "tags": ["sight", "draft"],
                    "notes": "Placeholder — add attractions, opening hours and tickets.", "locked": False, "booked": False, "source": "manual",
                })
                items.append({
                    "id": f"mc-d{day_no}-lunch", "time": "13:00", "endTime": "14:00", "durationMin": 60,
                    "activity": f"Lunch in {city}", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "food", "tags": ["food", "draft"],
                    "notes": "Placeholder — choose a place.", "locked": False, "booked": False, "source": "manual",
                })
                items.append({
                    "id": f"mc-d{day_no}-afternoon", "time": "15:00", "endTime": "17:30", "durationMin": 150,
                    "activity": f"Afternoon in {city} — add a sight or walk", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "activity", "tags": ["activity", "draft"],
                    "notes": "Placeholder — add what you want to see.", "locked": False, "booked": False, "source": "manual",
                })
                items.append({
                    "id": f"mc-d{day_no}-dinner", "time": "19:30", "endTime": "21:00", "durationMin": 90,
                    "activity": f"Dinner in {city} — choose a place", "location": city,
                    "lat": None, "lng": None, "cost": 0.0, "kind": "food", "tags": ["food", "draft"],
                    "notes": "Placeholder — replace with a real restaurant.", "locked": False, "booked": False, "source": "manual",
                })
            days.append({"date": cur, "title": title, "startTime": "08:00", "items": items})
    # Add a final departure note on the last day.
    if days:
        ret = (plan.get("returnCity") or plan.get("origin") or "").strip()
        if plan.get("tripType") != "one_way" and ret:
            ret_legs = legs_by_to.get(ret.lower()) or []
            note = f"Depart from {segments[-1]['city']} → {ret}" + (" by " + ret_legs[-1]["mode"] + " (estimate)" if ret_legs else "")
            days[-1]["items"].append({
                "id": f"mc-d{len(days)}-depart", "time": "18:00", "endTime": "19:30", "durationMin": 90,
                "activity": note, "location": segments[-1]["city"], "lat": None, "lng": None, "cost": 0.0,
                "kind": "transport", "tags": ["transport", "estimate"],
                "notes": "Return travel placeholder from your multi-city plan — choose and book your flight/train.",
                "locked": False, "booked": False, "source": "manual",
            })
            days[-1]["items"].sort(key=lambda it: str(it.get("time") or ""))
    base.update({
        "title": "Multi-city: " + " → ".join(city_names),
        "status": "draft",
        "origin": plan.get("origin") or "",
        "destination": city_names[0],
        "dateFrom": first_date, "dateTo": last_date,
        "travelers": {"adults": adults, "children": children},
        "currency": "USD",
        "budget": {"total": 3000.0, "currency": "USD", "city_tax": 0.0, "onsite": 0.0,
                   "notes": "Draft budget for a multi-city plan — adjust after choosing real transport and hotels."},
        "selections": {"flight": {}, "hotel": {}, "car": {}, "attractions": []},
        "itinerary": {"days": days},
        "locks": {"flights": False, "hotel": False, "car": False, "items": [], "days": []},
        "bookings": [], "documents": [], "claims": [], "expenses": [], "memoriesApplied": [],
        "preferences": {}, "weatherSnapshot": {}, "demoClock": None, "dayNotes": [],
    })
    base.pop("id", None)
    base.pop("legacySnapshot", None)
    base.pop("revisionSeq", None)
    base.pop("createdAt", None)
    base.pop("updatedAt", None)
    base.pop("demoVariant", None)
    return base


def create_trip_from_plan(payload: dict[str, Any]) -> dict[str, Any]:
    from services import legacy_view
    plan = plan_multicity(payload)
    if not plan["feasible"]:
        raise TripWiseError("Multi-city plan is not feasible", code="invalid_schema", status_code=422,
                            details={"issues": plan["issues"]})
    state = build_trip_state(plan)
    state["legacySnapshot"] = legacy_view.build_legacy_snapshot(state)
    trip = store.create_trip(state, label="Created from multi-city plan", source="manual")
    trip_id = trip["id"]
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_multicity(trip_id, plan_json, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO UPDATE SET plan_json=excluded.plan_json, updated_at=excluded.updated_at",
            (trip_id, json.dumps(plan, ensure_ascii=False), now, now),
        )
    fresh = store.get_trip_state(trip_id)
    return {"trip": legacy_view.attach_legacy_view(fresh), "plan": plan}
