"""Deterministic end-to-end trip draft for the plan_trip mission (M2.1a).

Runs the same Instant Preview planner data the wizard uses (destinations ->
flights -> hotels -> car -> attractions -> itinerary) over the trip's dates
and builds one verified patch (``apply_plan``) that the agent proposal flow
can preview, approve and undo. No network calls and no hidden mutation.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta
from typing import Any

from services import sample_service


def _trip_dates(state: dict[str, Any]) -> tuple[date | None, date | None]:
    try:
        return date.fromisoformat(str(state.get("dateFrom"))), date.fromisoformat(str(state.get("dateTo")))
    except Exception:
        return None, None


def _prefer_cheap(text: str, state: dict[str, Any]) -> bool:
    low = (text or "").lower()
    if any(w in low for w in ("cheap", "budget", "save", "afford", "дешев", "бюджет", "эконом", "חסכ", "זול", "省钱", "便宜", "预算")):
        return True
    prefs = state.get("preferences") if isinstance(state.get("preferences"), dict) else {}
    return str(prefs.get("priority") or "").lower() == "save money"


def _pick_destination(destinations: list[dict[str, Any]]) -> dict[str, Any]:
    # Sample downstream data is built for Barcelona; live/deterministic draft uses the same sample set.
    for d in destinations:
        if "barcelona" in str(d.get("name") or "").lower():
            return copy.deepcopy(d)
    return copy.deepcopy(destinations[0]) if destinations else {}


def _pick_flight(flights: list[dict[str, Any]], cheap: bool) -> dict[str, Any]:
    if not flights:
        return {}
    def score(f: dict[str, Any]) -> float:
        price = float(f.get("price") or 0)
        stops = float(f.get("stops") or 0)
        return -price * (1.0 if cheap else 0.35) - stops * (0 if cheap else 80) + (20 if stops == 0 else 0)
    best = max(flights, key=score)
    return copy.deepcopy(best)


def _pick_hotel(hotels: list[dict[str, Any]], cheap: bool, nights: int, total_budget: float) -> dict[str, Any]:
    if not hotels:
        return {}
    def score(h: dict[str, Any]) -> float:
        price = float(h.get("pricePerNight") or 0)
        rating = float(h.get("rating") or 0)
        match = float(h.get("matchScore") or 0)
        sc = match * 0.7 + rating * 12 - price * (0.25 if cheap else 0.05)
        if total_budget > 0 and price * max(1, nights) > total_budget * 0.55:
            sc -= 15
        return sc
    return copy.deepcopy(max(hotels, key=score))


def _pick_car(cars: list[dict[str, Any]]) -> dict[str, Any]:
    if not cars:
        return {}
    return copy.deepcopy(min(cars, key=lambda c: float(c.get("pricePerDay") or 0)))


def _pick_attractions(attractions: list[dict[str, Any]], cheap: bool) -> list[dict[str, Any]]:
    ranked = sorted(
        attractions,
        key=lambda a: float(a.get("rating") or 0) * 10 - (float(a.get("estimatedCost") or 0) * 0.6 if cheap else 0),
        reverse=True,
    )
    return [copy.deepcopy(a) for a in ranked[: min(3, len(ranked))]]


def _map_flight(f: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    route = str(f.get("route") or "")
    parts = route.split("→")
    origin = parts[0].strip() if len(parts) > 1 else str(state.get("origin") or "")
    destination = parts[1].strip() if len(parts) > 1 else str(state.get("destination") or "")
    travelers = state.get("travelers") if isinstance(state.get("travelers"), dict) else {}
    n_travelers = int(travelers.get("adults") or 1) + int(travelers.get("children") or 0)
    return {
        "airline": str(f.get("airline") or "Flight"),
        "flightNo": str(f.get("flightNo") or f"TW-{abs(hash(str(f.get('airline') or 'F'))) % 900 + 100}"),
        "route": route,
        "from": origin,
        "to": destination,
        "date": str(state.get("dateFrom") or ""),
        "depart": str(f.get("departTime") or "09:00"),
        "arrive": str(f.get("arriveTime") or "11:00"),
        "duration": str(f.get("duration") or ""),
        "stops": int(f.get("stops") or 0),
        "class": str(f.get("class") or "Economy"),
        "pros": str(f.get("pros") or ""),
        "returnRoute": str(f.get("returnRoute") or ""),
        "returnDate": str(state.get("dateTo") or ""),
        "returnDepart": str(f.get("returnDepartTime") or ""),
        "returnArrive": str(f.get("returnArriveTime") or ""),
        "returnDuration": str(f.get("returnDuration") or ""),
        "travelers": max(1, n_travelers),
        "price": float(f.get("price") or 0),
        "currency": str(state.get("currency") or "USD"),
    }


def _map_hotel(h: dict[str, Any], state: dict[str, Any], nights: int) -> dict[str, Any]:
    price = float(h.get("pricePerNight") or 0)
    return {
        "name": str(h.get("name") or "Hotel"),
        "type": str(h.get("type") or ""),
        "neighborhood": str(h.get("neighborhood") or ""),
        "roomType": str(h.get("type") or "Standard Room"),
        "pricePerNight": price,
        "nights": max(1, nights),
        "total": round(price * max(1, nights), 2),
        "currency": str(state.get("currency") or "USD"),
        "rating": float(h.get("rating") or 0),
        "description": str(h.get("description") or ""),
        "amenities": list(h.get("amenities") or []),
        "checkIn": str(state.get("dateFrom") or ""),
        "checkOut": str(state.get("dateTo") or ""),
    }


def _map_car(c: dict[str, Any], state: dict[str, Any], nights: int) -> dict[str, Any]:
    days = max(1, nights)
    price = float(c.get("pricePerDay") or 0)
    return {
        "company": str(c.get("company") or "Car rental"),
        "carType": str(c.get("carType") or ""),
        "model": str(c.get("model") or ""),
        "pricePerDay": price,
        "days": days,
        "total": round(price * days, 2),
        "pickupLocation": str(c.get("pickupLocation") or ""),
        "pickupDate": str(state.get("dateFrom") or ""),
        "returnDate": str(state.get("dateTo") or ""),
        "transmission": str(c.get("transmission") or ""),
        "features": list(c.get("features") or []),
        "rating": float(c.get("rating") or 0),
        "currency": str(state.get("currency") or "USD"),
    }


def _map_attractions(atts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for idx, a in enumerate(atts):
        out.append({
            "id": str(a.get("id") or f"att-{idx + 1}"),
            "name": str(a.get("name") or "Attraction"),
            "type": str(a.get("type") or ""),
            "description": str(a.get("description") or ""),
            "estimatedCost": float(a.get("estimatedCost") or 0),
            "duration": str(a.get("duration") or ""),
            "rating": float(a.get("rating") or 0),
            "tips": str(a.get("tips") or ""),
            "url": str(a.get("url") or ""),
            "lat": a.get("lat"),
            "lng": a.get("lng"),
        })
    return out


def _map_itinerary(sample_itin: dict[str, Any], state: dict[str, Any], start: date | None, end: date | None) -> dict[str, Any]:
    src_days = list((sample_itin or {}).get("days") or [])
    if not src_days:
        return {"days": []}
    total_days = 1
    if start and end and end >= start:
        total_days = min(14, (end - start).days + 1)
    days = []
    for di in range(total_days):
        src = src_days[di % len(src_days)]
        day_date = (start + timedelta(days=di)).isoformat() if start else str(state.get("dateFrom") or "")
        items = []
        for ii, it in enumerate(src.get("items") or []):
            cost = it.get("cost")
            items.append({
                "id": f"d{di + 1}-item{ii + 1}",
                "time": str(it.get("time") or "09:00"),
                "activity": str(it.get("activity") or "Activity"),
                "location": str(it.get("location") or ""),
                "cost": float(cost) if cost is not None else 0.0,
                "notes": str(it.get("notes") or ""),
                "lat": it.get("lat"),
                "lng": it.get("lng"),
                "source": "agent_plan_draft",
            })
        days.append({
            "day": di + 1,
            "date": day_date,
            "title": str(src.get("title") or f"Day {di + 1}"),
            "startTime": "08:30",
            "items": items,
        })
    return {
        "title": str((sample_itin or {}).get("title") or "Trip draft"),
        "summary": str((sample_itin or {}).get("summary") or ""),
        "totalEstimatedCost": float((sample_itin or {}).get("totalEstimatedCost") or 0),
        "budgetBreakdown": copy.deepcopy((sample_itin or {}).get("budgetBreakdown") or {}),
        "days": days,
    }


def build_end_to_end_plan_patch(state: dict[str, Any], *, text: str = "", brief: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Build an ``apply_plan`` patch from the existing Instant Preview planner data."""
    brief = brief if isinstance(brief, dict) else {}
    goal = " ".join(x for x in [text or "", str(brief.get("goal") or "")] if x)
    cheap = _prefer_cheap(goal, state)
    samples = sample_service._SAMPLES
    destinations = samples.get("destinations") or []
    flights = samples.get("flights") or []
    hotels = samples.get("hotels") or []
    cars = samples.get("carrental") or []
    attractions = samples.get("attractions") or []
    itinerary = samples.get("itinerary") or {}
    start, end = _trip_dates(state)
    nights = 1
    if start and end and end > start:
        nights = (end - start).days
    destination = _pick_destination(destinations)
    flight = _map_flight(_pick_flight(flights, cheap), state)
    budget_total = 0.0
    try:
        budget_total = float((state.get("budget") or {}).get("total") or 0)
    except (TypeError, ValueError):
        budget_total = 0.0
    hotel = _map_hotel(_pick_hotel(hotels, cheap, nights, budget_total), state, nights)
    car = _map_car(_pick_car(cars), state, nights) if not (state.get("preferences") or {}).get("skipCarRental") else {}
    atts = _map_attractions(_pick_attractions(attractions, cheap))
    itin = _map_itinerary(itinerary, state, start, end)
    if not destination or not itin.get("days"):
        return None, {"reason": "The planner draft has no destination/itinerary data."}
    draft = {
        "destination": str(destination.get("name") or ""),
        "flight": flight,
        "hotel": hotel,
        "car": car,
        "attractions": atts,
        "itinerary": itin,
        "skipped": {"flights": False, "hotels": False, "car": not bool(car), "attractions": False},
        "summary": {
            "destination": str(destination.get("name") or ""),
            "country": str(destination.get("country") or ""),
            "flight": flight.get("airline") if flight else "",
            "hotel": hotel.get("name") if hotel else "",
            "car": f"{car.get('company', '')} {car.get('model', '')}".strip() if car else "",
            "attractions": [a.get("name") for a in atts],
            "days": len(itin.get("days") or []),
            "totalEstimatedCost": itin.get("totalEstimatedCost"),
        },
    }
    changes = [
        {"kind": "destination", "before": state.get("destination") or "—", "after": draft["destination"]},
        {"kind": "flight", "before": ((state.get("selections") or {}).get("flight") or {}).get("airline") or "—",
         "after": draft["flight"].get("airline") or "—"},
        {"kind": "hotel", "before": ((state.get("selections") or {}).get("hotel") or {}).get("name") or "—",
         "after": draft["hotel"].get("name") or "—"},
        {"kind": "attractions", "before": len((state.get("selections") or {}).get("attractions") or []),
         "after": len(draft["attractions"])},
        {"kind": "itinerary", "before": len(((state.get("itinerary") or {}).get("days") or [])),
         "after": len(draft["itinerary"].get("days") or [])},
    ]
    patch = {
        "label": "Plan full trip from brief",
        "summary": f"Fill a complete draft for {draft['destination']}: {draft['flight'].get('airline', 'flight')}, "
                   f"{draft['hotel'].get('name', 'hotel')}, {len(draft['attractions'])} attraction(s), "
                   f"{len(draft['itinerary'].get('days') or [])} day(s).",
        "ops": [{"op": "apply_plan", "fields": draft}],
        "changes": changes,
        "warnings": ["This draft is deterministic Instant Preview data. Review every step before accepting."],
    }
    return patch, draft
