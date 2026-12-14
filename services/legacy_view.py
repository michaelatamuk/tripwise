"""Project canonical rich demo trips into the legacy SPA summary snapshot.

The rich sample (``sample_bca_5d``) is the canonical backend trip used by all
TripWise 2.0 engines (Review Board, Booking Inbox, Arena, Today/Watch, ...).
The legacy single-page summary still renders from its original `S` state. This
module builds a faithful read-mostly projection so the real GUI can display the
rich 5-day trip, including its canonical budget totals and confirmed bookings.
"""
from __future__ import annotations

from typing import Any

from services import checker

COUNTRY_BY_DESTINATION = {
    "barcelona": "Spain", "madrid": "Spain", "lisbon": "Portugal", "paris": "France",
    "rome": "Italy", "budapest": "Hungary", "vienna": "Austria", "prague": "Czechia",
    "athens": "Greece", "london": "United Kingdom",
}

DEST_META = {
    "Barcelona": {
        "country": "Spain", "matchScore": 95, "budgetScore": 72, "weatherScore": 88,
        "description": "Coastal Catalan capital with Gaudí architecture, Gothic lanes, beaches and day trips to Girona and Costa Brava.",
        "highlights": ["Sagrada Família", "Gothic Quarter", "Girona & Costa Brava", "Barceloneta Beach"],
    },
}


def is_rich_demo(state: dict[str, Any] | None) -> bool:
    if not isinstance(state, dict):
        return False
    if state.get("demoVariant") == "rich_v2":
        return True
    if state.get("id") == "sample_bca_5d":
        return True
    days = ((state.get("itinerary") or {}).get("days") or [])
    return state.get("title") == "Barcelona & Costa Brava" and len(days) >= 5


def _fmt_duration(start: str | None, end: str | None, fallback: str = "1h 30m") -> str:
    try:
        h1, m1 = (int(x) for x in str(start).split(":")[:2])
        h2, m2 = (int(x) for x in str(end).split(":")[:2])
        mins = max(0, (h2 * 60 + m2) - (h1 * 60 + m1))
        return f"{mins // 60}h {mins % 60:02d}m"
    except Exception:
        return fallback


def _trip_nights(state: dict[str, Any]) -> int:
    from datetime import date
    try:
        return max(0, (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days)
    except Exception:
        return max(0, len(((state.get("itinerary") or {}).get("days") or [])) - 1)


def _confirmed_booking(state: dict[str, Any], kind: str) -> dict[str, Any] | None:
    for b in state.get("bookings") or []:
        if isinstance(b, dict) and b.get("status") == "confirmed" and b.get("type") == kind and b.get("confirmation"):
            return b
    return None


def build_legacy_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    """Build the legacy S summary snapshot for a canonical trip state."""
    dest_name = str(state.get("destination") or "Trip").strip()
    dest_title = dest_name.title() if dest_name.islower() else dest_name
    meta = DEST_META.get(dest_title, {})
    country = meta.get("country") or COUNTRY_BY_DESTINATION.get(dest_title.lower(), "")
    origin = state.get("origin") or ""
    travelers = state.get("travelers") or {}
    adults = int(travelers.get("adults") or 1)
    children = int(travelers.get("children") or 0)
    traveler_count = max(1, adults + children)
    budget = state.get("budget") or {}
    date_from = state.get("dateFrom") or ""
    date_to = state.get("dateTo") or ""
    nights = _trip_nights(state)
    trip_days = nights + 1
    sel = state.get("selections") or {}

    # ── Destinations ────────────────────────────────────────────────
    destinations = [{
        "name": dest_title, "country": country,
        "description": meta.get("description") or f"Your trip to {dest_title}.",
        "matchScore": meta.get("matchScore", 90), "budgetScore": meta.get("budgetScore", 75),
        "weatherScore": meta.get("weatherScore", 82),
        "estFlightCost": 0, "estHotelPerNight": 0,
        "highlights": meta.get("highlights") or [dest_title],
    }]
    selected_dest: int | None = 0

    # ── Flights ─────────────────────────────────────────────────────
    f = sel.get("flight") or {}
    flights: list[dict[str, Any]] = []
    selected_flight: int | None = None
    flights_skipped = not bool(f)
    if f:
        price_total = float(f.get("price") or 0)
        per_person = round(price_total / traveler_count, 2) if price_total else 0
        from_code = f.get("from") or ""
        to_code = f.get("to") or ""
        route = (f"{origin} {from_code}".strip() + " → " + f"{dest_title} {to_code}".strip()).strip()
        ret_route = (f"{dest_title} {to_code}".strip() + " → " + f"{origin} {from_code}".strip()).strip()
        fb = _confirmed_booking(state, "flight")
        fl = {
            "airline": f.get("airline") or "Flight",
            "route": route,
            "departTime": f.get("depart") or "09:00",
            "arriveTime": f.get("arrive") or "11:00",
            "duration": f.get("duration") or _fmt_duration(f.get("depart"), f.get("arrive"), "1h 50m"),
            "stops": int(f.get("stops") or 0),
            "price": per_person,
            "class": f.get("class") or "Economy",
            "pros": f.get("pros") or f"Nonstop flight {f.get('flightNo') or ''} selected.".strip(),
            "flightNumber": f.get("flightNo") or "",
            "returnRoute": ret_route,
            "returnDepartTime": f.get("returnDepart") or "",
            "returnArriveTime": f.get("returnArrive") or "",
            "returnDuration": _fmt_duration(f.get("returnDepart"), f.get("returnArrive"), "2h 10m") if f.get("returnDepart") else "",
        }
        if fb:
            fl["confirmedCode"] = fb.get("confirmation")
        flights = [fl]
        selected_flight = 0
        flights_skipped = False

    # ── Hotels ──────────────────────────────────────────────────────
    h = sel.get("hotel") or {}
    hotels: list[dict[str, Any]] = []
    selected_hotel: int | None = None
    hotels_skipped = not bool(h)
    if h:
        hb = _confirmed_booking(state, "hotel")
        ht = {
            "name": h.get("name") or "Hotel",
            "type": h.get("roomType") or "Hotel",
            "neighborhood": h.get("neighborhood") or "",
            "pricePerNight": float(h.get("pricePerNight") or 0),
            "rating": float(h.get("rating") or 4.6),
            "description": h.get("description") or f"{h.get('name') or 'Hotel'} in {h.get('neighborhood') or dest_title}.",
            "amenities": list(h.get("amenities") or ["Wi-Fi"]),
            "lat": h.get("lat"), "lng": h.get("lng"),
            "matchScore": 90,
        }
        if hb:
            ht["confirmedCode"] = hb.get("confirmation")
        hotels = [ht]
        selected_hotel = 0
        hotels_skipped = False

    # ── Car rental ──────────────────────────────────────────────────
    c = sel.get("car") or {}
    car_rentals: list[dict[str, Any]] = []
    selected_car: int | None = None
    car_skipped = not bool(c)
    if c:
        total = c.get("total")
        if total is None:
            total = float(c.get("pricePerDay") or 0) * int(c.get("days") or trip_days)
        # Legacy computeBudget multiplies pricePerDay by trip days (nights + 1),
        # while the canonical car rental covers `days` (e.g. 4 vs 5): derive the
        # per-day display value from canonical total so the UI math is consistent.
        per_day_display = round(float(total) / max(1, trip_days), 2)
        cr = {
            "company": c.get("company") or "Car rental",
            "carType": (c.get("type") or "Compact").split("·")[0].strip() or "Compact",
            "model": c.get("model") or "",
            "pricePerDay": per_day_display,
            "transmission": c.get("transmission") or "Automatic",
            "features": list(c.get("features") or ["Air Conditioning", "Bluetooth Audio"]),
            "pickupLocation": c.get("pickup") or c.get("pickupLocation") or f"{dest_title} Airport",
            "rating": float(c.get("rating") or 4.3),
        }
        car_rentals = [cr]
        selected_car = 0
        car_skipped = False

    # ── Attractions ─────────────────────────────────────────────────
    attractions: list[dict[str, Any]] = []
    for a in sel.get("attractions") or []:
        if not isinstance(a, dict):
            continue
        total_price = float(a.get("price") or 0)
        unit_price = a.get("unitPrice")
        if unit_price is None:
            unit_price = total_price / traveler_count if total_price else 0
        tags = [str(t) for t in (a.get("tags") or [])]
        attractions.append({
            "name": a.get("name") or "Attraction",
            "type": "Attraction",
            "description": ", ".join(tags) if tags else "Selected attraction",
            "estimatedCost": float(unit_price),
            "duration": a.get("duration") or "1h 30m",
            "rating": 4.7,
            "tips": "Timed entry recommended; arrive 10–15 minutes early.",
            "lat": a.get("lat"), "lng": a.get("lng"),
        })
    selected_attractions = list(range(len(attractions)))

    # ── Itinerary ───────────────────────────────────────────────────
    days: list[dict[str, Any]] = []
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        items = []
        for ii, it in enumerate(day.get("items") or []):
            items.append({
                "id": it.get("id") or f"d{di + 1}-i{ii + 1}",
                "time": it.get("time") or "09:00",
                "endTime": it.get("endTime"),
                "activity": it.get("activity") or "Activity",
                "location": it.get("location") or "",
                "lat": it.get("lat"), "lng": it.get("lng"),
                "cost": float(it.get("cost") or 0),
                "type": "food" if it.get("kind") == "food" else (it.get("type") or "activity"),
                "kind": it.get("kind") or "sight",
                "tags": list(it.get("tags") or []),
                "notes": it.get("notes") or "",
                "locked": bool(it.get("locked")),
            })
        days.append({
            "day": di + 1, "date": day.get("date") or date_from,
            "title": day.get("title") or f"Day {di + 1}", "items": items,
        })

    locks = state.get("locks") or {}
    legacy_locks = {
        "flight": bool(locks.get("flights")), "hotel": bool(locks.get("hotel")),
        "car": bool(locks.get("car")),
    }
    day_locks = {str(int(d)): True for d in (locks.get("days") or []) if isinstance(d, (int, float))}

    summary = checker.compute_budget_summary(state)
    rich_budget = {
        "flights": summary["flights"], "hotels": summary["hotels"], "car": summary["carRental"],
        "attractions": summary["attractions"], "booked": summary["booked"],
        "onSite": summary["onsite"], "cityTax": summary["cityTax"],
        "total": summary["allIn"], "budget": summary["totalBudget"], "remaining": summary["remaining"],
    }

    prefs = state.get("preferences") or {}
    budget_total = budget.get("total", summary["totalBudget"])
    budget_total_str = str(int(budget_total)) if float(budget_total).is_integer() else str(budget_total)
    return {
        "phase": 9, "maxPhase": 9, "serverMode": "sample",
        "profile": {
            "adults": str(adults), "children": str(children), "childAges": "", "specialNeeds": "",
            "origin": origin,
        },
        "budget": {
            "total": budget_total_str,
            "currency": "USD ($)" if (state.get("currency") or "USD") == "USD" else (state.get("currency") or "USD"),
            "dateFrom": date_from, "dateTo": date_to, "flexibility": "±1 week",
        },
        "prefs": {
            "interests": prefs.get("interests") or ["Culture", "Food"],
            "style": prefs.get("style") or "Mid-range comfort",
            "priority": prefs.get("priority") or "Best experience",
            "dietary": prefs.get("dietary") or [],
        },
        "destinations": destinations, "selectedDest": selected_dest,
        "flights": flights, "selectedFlight": selected_flight, "flightsSkipped": flights_skipped,
        "hotels": hotels, "selectedHotel": selected_hotel, "hotelsSkipped": hotels_skipped,
        "carRentals": car_rentals, "selectedCar": selected_car, "carSkipped": car_skipped,
        "attractions": attractions, "selectedAttractions": selected_attractions, "attractionsSkipped": False,
        "itinerary": {"days": days}, "itineraryView": "list",
        "weather": None, "packingChecked": {},
        "_locks": legacy_locks, "_dayLocks": day_locks,
        "_richDemo": True, "_richBudget": rich_budget,
    }


def attach_legacy_view(trip: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a rich demo trip with a fresh legacySnapshot attached."""
    if not is_rich_demo(trip):
        return trip
    out = dict(trip)
    out["legacySnapshot"] = build_legacy_snapshot(trip)
    return out
