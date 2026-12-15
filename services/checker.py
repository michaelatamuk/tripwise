"""Deterministic Checker / Evidence Kernel: budget, schedule, hours, weather, fit, evidence."""
from __future__ import annotations

import math
from datetime import date
from typing import Any

from services import clock, evidence

# Curated official-source snapshot (sample dataset)
OPENING_HOURS = {
    "mercat_del_born": {
        "name": "Mercat del Born",
        "closedWeekdays": [0],  # Monday
        "sourceUrl": "https://www.barcelonaturisme.com/wv3/en/page/72/mercat-del-born.html",
        "checkedAt": "2026-11-01T00:00:00Z",
        "note": "Closed Mondays (curated official snapshot)",
    },
}

WALK_SPEED_KMH = 4.5
DRIVE_SPEED_KMH = 18.0
TRANSIT_SPEED_KMH = 18.0
PARKING_MIN = 15
BUFFER_MIN = 10
WAIT_MIN = 10
WALK_ROUTE_FACTOR = 1.15
PACE_LIMIT_KM = 7.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _minutes(hhmm: str) -> int:
    h, m = str(hhmm).split(":")
    return int(h) * 60 + int(m)


def _fmt_minutes(total: int) -> str:
    total = int(round(total))
    return f"{total // 60:02d}:{total % 60:02d}"


def travel_minutes(prev: dict[str, Any], nxt: dict[str, Any], mode: str = "drive") -> dict[str, Any]:
    """Travel leg from routing adapters when live, else a clearly labelled estimate."""
    from services import routing_service
    leg = routing_service.get_leg(prev, nxt, mode)
    return {"distanceKm": leg["distanceKm"], "minutes": leg["minutes"], "mode": leg["mode"],
            "sourceType": leg.get("sourceType", "estimate"),
            "provider": leg.get("provider", ""),
            "sourceLabel": leg.get("sourceLabel", "Estimate (straight-line distance)")}


def _transport_mode(state: dict[str, Any]) -> str:
    car = (state.get("selections") or {}).get("car")
    return "drive" if car else "transit"


def walking_km_day(state: dict[str, Any], day: dict[str, Any]) -> float:
    total = sum(float(i.get("walkingKm") or 0) for i in (day.get("items") or []))
    return round(total, 1)


def compute_budget_summary(state: dict[str, Any]) -> dict[str, Any]:
    from services import currency_service
    sel = state.get("selections") or {}
    flight = sel.get("flight") or {}
    hotel = sel.get("hotel") or {}
    car = sel.get("car") or {}
    attractions = sel.get("attractions") or []
    b = state.get("budget") or {}
    trip_currency = currency_service.normalize_code(b.get("currency") or state.get("currency") or "USD")

    def _to_trip(amount: Any, item: dict[str, Any] | None = None) -> float:
        code = currency_service.normalize_code((item or {}).get("currency") or trip_currency, trip_currency)
        return currency_service.convert(amount, code, trip_currency)

    flight_total = _to_trip(float(flight.get("price") or 0), flight)
    hotel_amount = float(hotel.get("total") if hotel.get("total") is not None
                         else (hotel.get("pricePerNight") or 0) * (hotel.get("nights") or 0))
    hotel_total = _to_trip(hotel_amount, hotel)
    car_amount = float(car.get("total") if car.get("total") is not None
                       else (car.get("pricePerDay") or 0) * (car.get("days") or 0))
    car_total = _to_trip(car_amount, car)
    att_total = 0.0
    for a in attractions:
        if isinstance(a, dict):
            price = float(a.get("price") if a.get("price") is not None else 0)
            att_total += _to_trip(price, a)
    att_total = round(att_total, 2)
    selected = round(flight_total + hotel_total + car_total + att_total, 2)
    # Onsite spending and city tax are entered in the trip's budget currency.
    onsite = float(b.get("onsite") or 0)
    city_tax = float(b.get("city_tax") or 0)
    total_budget = float(b.get("total") or 0)
    all_in = round(selected + onsite + city_tax, 2)
    remaining = round(total_budget - all_in, 2)
    over = round(max(0.0, all_in - total_budget), 2)
    pct = round((all_in / total_budget) * 100) if total_budget else 0
    return {
        "currency": trip_currency,
        "flights": round(flight_total, 2), "hotels": round(hotel_total, 2),
        "carRental": round(car_total, 2), "attractions": round(att_total, 2),
        "booked": round(flight_total + hotel_total + car_total + att_total, 2),
        "onsite": round(onsite, 2), "cityTax": round(city_tax, 2),
        "selected": selected, "allIn": all_in, "totalBudget": total_budget,
        "remaining": remaining, "over": over, "percentUsed": pct,
        "status": "over" if over > 0 else ("tight" if pct >= 90 else "under"),
    }


def _patch(label: str, source: str, ops: list[dict[str, Any]], summary: str = "", **kw: Any) -> dict[str, Any]:
    return {"id": f"fix-{label.lower().replace(' ', '-')}", "label": label, "source": source,
            "ops": ops, "summary": summary, **kw}


def run_checks(state: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    summary = compute_budget_summary(state)
    now = clock.iso()
    is_sample = evidence.is_sample_state(state)

    # 1. Budget math
    if summary["over"] > 0:
        fix_patch = None
        if is_sample:
            fix_patch = _patch(
                "Swap hotel to Casa Fuster", "review",
                [{"op": "swap_hotel", "fields": {
                    "name": "Casa Fuster Hotel", "neighborhood": "Passeig de Gràcia",
                    "roomType": "Classic Room", "pricePerNight": 340, "nights": 4, "total": 1360,
                    "currency": "USD", "lat": 41.3914, "lng": 2.1647, "rating": 4,
                    "amenities": ["Rooftop Pool", "Wi-Fi"],
                }}],
                summary="Hotel Arts $420/night → Casa Fuster $340/night (−$320)",
            )
        findings.append({
            "id": "f-budget", "ruleId": "BUDGET-MATH", "lane": "budget", "severity": "blocker",
            "title": f"Over budget by ${summary['over']:.0f} after city tax",
            "detail": f"All-in estimate is ${summary['allIn']:.0f} vs budget ${summary['totalBudget']:.0f}; city tax (${summary['cityTax']:.0f}) is missing from the selected bookings estimate.",
            "evidence": [
                {"label": "All-in estimate", "value": summary["allIn"], "source": "deterministic"},
                {"label": "Budget", "value": summary["totalBudget"], "source": "user_input"},
                {"label": "City tax omitted", "value": summary["cityTax"], "source": "deterministic"},
                {"label": "Over by", "value": summary["over"], "source": "deterministic"},
            ],
            "affectedItemIds": [], "fixable": bool(fix_patch), "fixPatch": fix_patch,
            "disabledReason": None if fix_patch else "Trim a pricey item or raise the budget in Manage trip",
        })

    # 2. Schedule / travel feasibility
    mode = _transport_mode(state)
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        items = day.get("items") or []
        for a, b in zip(items, items[1:]):
            if not a.get("endTime") or not b.get("time"):
                continue
            if a.get("lat") is None or b.get("lat") is None:
                continue
            t = travel_minutes(a, b, mode)
            arrive = _minutes(a["endTime"]) + t["minutes"]
            next_start = _minutes(b["time"])
            if arrive > next_start + 1:
                missed = round(arrive - next_start)
                fix_ops = []
                if is_sample and b.get("id") == "d2-park":
                    fix_ops = [
                        {"op": "update_item", "dayIndex": di, "itemId": "d2-park",
                         "fields": {"time": "12:00", "endTime": "13:30", "durationMin": 90}},
                        {"op": "update_item", "dayIndex": di, "itemId": "d2-lunch",
                         "fields": {"time": "14:00", "endTime": "15:00", "durationMin": 60}},
                        {"op": "update_item", "dayIndex": di, "itemId": "d2-beach",
                         "fields": {"time": "16:00", "endTime": "18:00", "durationMin": 120}},
                    ]
                findings.append({
                    "id": f"f-schedule-d{di + 1}-{b.get('id', 'next')}",
                    "ruleId": "SCHEDULE-OVERLAP", "lane": "logistics",
                    "severity": "blocker" if a.get("cost", 0) > 0 or b.get("cost", 0) > 0 else "warning",
                    "title": f"Day {di + 1}: {b.get('activity', 'next stop')} starts before you can arrive",
                    "detail": (f"{a.get('activity')} ends at {a['endTime']}; {t['distanceKm']} km by {t['mode']} takes ~{round(t['minutes'])} min "
                               f"({t.get('sourceLabel', 'Estimate')}); you arrive ~{_fmt_minutes(arrive)} vs {b['time']} ({missed} min late)."),
                    "evidence": [
                        {"label": "Previous item ends", "value": a["endTime"], "source": "deterministic"},
                        {"label": "Distance", "value": f"{t['distanceKm']} km", "source": "deterministic"},
                        {"label": "Travel + buffer", "value": f"{round(t['minutes'])} min ({t['mode']}, {'live' if t.get('sourceType') == 'live' else 'estimate'})",
                         "source": "live_api" if t.get("sourceType") == "live" else "estimate"},
                        {"label": "Arrival vs entry", "value": f"{_fmt_minutes(arrive)} vs {b['time']}", "source": "deterministic"},
                    ],
                    "affectedItemIds": [a.get("id"), b.get("id")],
                    "fixable": bool(fix_ops),
                    "fixPatch": _patch(
                        "Fix Day 2 Gaudí timing", "review", fix_ops,
                        summary=f"Move Park Güell entry to 12:00–13:30, lunch 14:00–15:00, beach 16:00–18:00 (arrival {_fmt_minutes(arrive)})",
                    ) if fix_ops else None,
                    "disabledReason": None if fix_ops else "Move the timed ticket manually",
                })

    # 3. Opening hours (curated official snapshot)
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        try:
            day_date = date.fromisoformat(str(day.get("date")))
        except Exception:
            continue
        weekday = day_date.weekday()
        for item in day.get("items") or []:
            key = item.get("placeKey")
            if key in OPENING_HOURS and weekday in OPENING_HOURS[key]["closedWeekdays"]:
                snap = OPENING_HOURS[key]
                fix_ops = []
                if is_sample and item.get("id") == "d3-born":
                    fix_ops = [{"op": "update_item", "dayIndex": di, "itemId": "d3-born", "fields": {
                        "activity": "Santa Maria del Mar visit", "location": "Santa Maria del Mar, El Born",
                        "lat": 41.3835, "lng": 2.1819, "cost": 0,
                        "tags": ["indoor", "free"], "placeKey": None,
                        "notes": "Free Gothic basilica; replaces Mercat del Born closed on Mondays.",
                        "time": "14:30", "endTime": "16:00", "durationMin": 90,
                    }}]
                findings.append({
                    "id": f"f-hours-d{di + 1}-{item.get('id')}", "ruleId": "OPENING-HOURS",
                    "lane": "logistics", "severity": "blocker",
                    "title": f"Day {di + 1}: {item.get('activity')} is closed on {day_date.strftime('%A')}",
                    "detail": f"{snap['name']} is closed Mondays per curated official snapshot ({snap['checkedAt']}).",
                    "evidence": [
                        {"label": "Venue", "value": snap["name"], "source": "curated_official",
                         "sourceUrl": snap["sourceUrl"], "checkedAt": snap["checkedAt"]},
                        {"label": "Visit day", "value": day_date.strftime("%A %Y-%m-%d"), "source": "deterministic"},
                    ],
                    "affectedItemIds": [item.get("id")],
                    "fixable": bool(fix_ops),
                    "fixPatch": _patch(
                        "Swap Mercat del Born to Santa Maria del Mar", "review", fix_ops,
                        summary="Swap closed Monday market for free Santa Maria del Mar",
                    ) if fix_ops else None,
                    "disabledReason": None if fix_ops else "Choose another indoor stop",
                })

    # 4. Weather risk (simulated fixture in Sample, clearly labelled)
    wx = state.get("weatherSnapshot") or {}
    wx_day = wx.get("dayIndex")
    if wx.get("precipitationProbability", 0) >= 0.6 and isinstance(wx_day, int):
        days = (state.get("itinerary") or {}).get("days") or []
        if 0 <= wx_day < len(days):
            for item in days[wx_day].get("items") or []:
                if "outdoor" in (item.get("tags") or []):
                    fix_ops = []
                    if is_sample and item.get("id") == "d2-park":
                        fix_ops = [
                            {"op": "update_item", "dayIndex": wx_day, "itemId": "d2-park", "fields": {
                                "activity": "Casa Batlló visit", "location": "Casa Batlló, Passeig de Gràcia",
                                "lat": 41.3917, "lng": 2.1649, "cost": 35,
                                "tags": ["indoor", "kid-friendly", "paid"], "walkingKm": 0.6,
                                "notes": "Indoor Gaudí house with timed entry 11:15; rain-safe.",
                                "time": "11:15", "endTime": "12:30", "durationMin": 75,
                            }},
                            {"op": "update_item", "dayIndex": wx_day, "itemId": "d2-lunch",
                             "fields": {"time": "13:00", "endTime": "14:00", "durationMin": 60}},
                        ]
                    findings.append({
                        "id": f"f-weather-d{wx_day + 1}-{item.get('id')}", "ruleId": "WEATHER-RISK",
                        "lane": "weather", "severity": "warning",
                        "title": f"Day {wx_day + 1}: rain risk during {item.get('activity')}",
                        "detail": f"{round(wx.get('precipitationProbability', 0) * 100)}% precipitation during {wx.get('window', 'the visit')} on an outdoor stop. Source: {wx.get('label', 'simulated weather fixture')}.",
                        "evidence": [
                            {"label": "Precipitation probability", "value": f"{round(wx.get('precipitationProbability', 0) * 100)}%", "source": "simulated"},
                            {"label": "Window", "value": wx.get("window", ""), "source": "simulated"},
                            {"label": "Fixture", "value": wx.get("label", "simulated weather fixture"), "source": "simulated"},
                        ],
                        "affectedItemIds": [item.get("id")],
                        "fixable": bool(fix_ops),
                        "fixPatch": _patch(
                            "Swap Park Güell to indoor Casa Batlló", "review", fix_ops,
                            summary="Park Güell ($40 outdoor) → Casa Batlló ($35 indoor, timed 11:15; lunch 13:00–14:00)",
                        ) if fix_ops else None,
                        "disabledReason": None if fix_ops else "Choose an indoor alternative",
                    })
                    break  # one weather finding per simulated window

    # 5. Fit: walking pace + dietary
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        km = walking_km_day(state, day)
        if km > PACE_LIMIT_KM:
            fix_ops = []
            if is_sample and any(i.get("id") == "d2-beach" for i in day.get("items") or []):
                fix_ops = [{"op": "remove_item", "itemId": "d2-beach", "dayIndex": di}]
            findings.append({
                "id": f"f-fit-walk-d{di + 1}", "ruleId": "FIT-CONSTRAINT", "lane": "fit",
                "severity": "warning",
                "title": f"Day {di + 1}: walking ~{km} km exceeds moderate pace ({PACE_LIMIT_KM:.0f} km)",
                "detail": f"Estimated walking from route legs is ~{km} km with {len(day.get('items') or [])} stops; moderate travellers may be tired.",
                "evidence": [
                    {"label": "Estimated walking", "value": f"{km} km", "source": "deterministic"},
                    {"label": "Daily limit", "value": f"{PACE_LIMIT_KM:.0f} km", "source": "user_input"},
                ],
                "affectedItemIds": [i.get("id") for i in day.get("items") or []],
                "fixable": bool(fix_ops),
                "fixPatch": _patch(
                    "Drop free beach walk", "review", fix_ops,
                    summary="Remove free Barceloneta Beach stop (−~3.9 km walking)",
                ) if fix_ops else None,
                "disabledReason": None if fix_ops else "Choose another low-walking alternative",
            })
    dietary = [d.lower() for d in ((state.get("preferences") or {}).get("dietary") or [])]
    if "vegetarian" in dietary:
        for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
            for item in day.get("items") or []:
                notes = (item.get("notes") or "").lower()
                if item.get("kind") == "food" and "no vegetarian" in notes:
                    fix_ops = []
                    if is_sample and item.get("id") == "d3-dinner":
                        fix_ops = [{"op": "update_item", "dayIndex": di, "itemId": "d3-dinner", "fields": {
                            "activity": "Dinner at vegetarian-friendly El Born restaurant",
                            "location": "El Born", "lat": 41.3855, "lng": 2.1836, "cost": 55,
                            "tags": ["food", "vegetarian"],
                            "notes": "Vegetarian tasting menu available.",
                        }}]
                    findings.append({
                        "id": f"f-diet-d{di + 1}-{item.get('id')}", "ruleId": "FIT-CONSTRAINT", "lane": "fit",
                        "severity": "warning",
                        "title": f"Day {di + 1}: dinner has no vegetarian main",
                        "detail": f"Traveller preference includes vegetarian food; {item.get('activity')} notes say there is no vegetarian main course.",
                        "evidence": [
                            {"label": "Preference", "value": "vegetarian", "source": "user_input"},
                            {"label": "Venue note", "value": "No vegetarian main course on the menu", "source": "user_input"},
                        ],
                        "affectedItemIds": [item.get("id")],
                        "fixable": bool(fix_ops),
                        "fixPatch": _patch(
                            "Swap Day 3 dinner", "review", fix_ops,
                            summary="Swap to vegetarian-friendly El Born restaurant (same $55)",
                        ) if fix_ops else None,
                        "disabledReason": None if fix_ops else "Pick another restaurant",
                    })

    # 6. Evidence / provenance
    claims = evidence.build_claims(state)
    estimates = [c for c in claims if c.get("sourceType") in ("estimate", "unknown")]
    if estimates:
        if is_sample:
            detail = "Flight, hotel and attraction prices are sample estimates in this sample trip — not live fares or availability."
            disabled_reason = "Live provider confirmation is not available in this sample trip (sample prices only)."
        else:
            detail = ("Prices in this plan are estimates from the planner, not live fares or confirmed availability. "
                      "Check final prices with the airline, hotel or ticket provider before booking.")
            disabled_reason = None
        findings.append({
            "id": "f-evidence-estimates", "ruleId": "EVIDENCE", "lane": "evidence",
            "severity": "info",
            "title": f"{len(estimates)} prices or availability details are estimates, not live quotes",
            "detail": detail,
            "evidence": [{"label": c.get("label") or c["field"], "value": c["value"], "source": "estimate"} for c in estimates[:4]],
            "affectedItemIds": [],
            "fixable": False,
            "fixPatch": None,
            "disabledReason": disabled_reason,
        })

    return findings


def score_findings(findings: list[dict[str, Any]]) -> int:
    """Simple review score: 100 minus weighted open issues."""
    weight = {"blocker": 18, "warning": 10, "info": 3}
    return max(0, 100 - sum(weight.get(f.get("severity", "info"), 3) for f in findings))
