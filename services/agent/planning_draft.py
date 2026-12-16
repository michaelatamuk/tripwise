"""End-to-end trip draft for the plan_trip mission (M2.1a).

With a model key it drives the existing Quick Planning prompts over
destinations -> flights -> hotels -> car -> attractions -> itinerary; without
a key (or when ``TRIPWISE_AGENT_PLAN_MODE=sample``) it uses the deterministic
Instant Preview planner data. Either path returns one ``apply_plan`` patch
that the agent proposal flow previews, approves and undoes — no hidden mutation.
"""
from __future__ import annotations

import asyncio
import copy
import json
import os
import threading
from datetime import date, timedelta
from typing import Any

from services import sample_service


def _trip_dates(state: dict[str, Any]) -> tuple[date | None, date | None]:
    try:
        return date.fromisoformat(str(state.get("dateFrom"))), date.fromisoformat(str(state.get("dateTo")))
    except Exception:
        return None, None


def _trip_nights(state: dict[str, Any]) -> int:
    start, end = _trip_dates(state)
    if start and end and end > start:
        return (end - start).days
    return 1


def _prefer_cheap(text: str, state: dict[str, Any], brief: dict[str, Any] | None = None) -> bool:
    brief = brief or {}
    low = " ".join([text or "", str(brief.get("goal") or "")]).lower()
    if any(w in low for w in ("cheap", "budget", "save", "afford", "дешев", "бюджет", "эконом", "חסכ", "זול", "省钱", "便宜", "预算")):
        return True
    prefs = state.get("preferences") if isinstance(state.get("preferences"), dict) else {}
    return str(prefs.get("priority") or "").lower() == "save money"


def _pick_destination(destinations: list[dict[str, Any]], *, cheap: bool = False, live: bool = False) -> dict[str, Any]:
    if not destinations:
        return {}
    if not live:
        for d in destinations:
            if "barcelona" in str(d.get("name") or "").lower():
                return copy.deepcopy(d)
        return copy.deepcopy(destinations[0])
    def score(d: dict[str, Any]) -> float:
        return (float(d.get("matchScore") or 0) * 1.5
                + float(d.get("budgetScore") or 0) * (0.5 if cheap else 0.25)
                + float(d.get("weatherScore") or 0) * 0.15
                - float(d.get("estFlightCost") or 0) * (0.005 if cheap else 0))
    return copy.deepcopy(max(destinations, key=score))


def _pick_flight(flights: list[dict[str, Any]], cheap: bool) -> dict[str, Any]:
    if not flights:
        return {}
    def score(f: dict[str, Any]) -> float:
        price = float(f.get("price") or 0)
        stops = float(f.get("stops") or 0)
        return -price * (1.0 if cheap else 0.35) - stops * (0 if cheap else 80) + (20 if stops == 0 else 0)
    return copy.deepcopy(max(flights, key=score))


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
        "depart": str(f.get("departTime") or f.get("depart") or "09:00"),
        "arrive": str(f.get("arriveTime") or f.get("arrive") or "11:00"),
        "duration": str(f.get("duration") or ""),
        "stops": int(f.get("stops") or 0),
        "class": str(f.get("class") or "Economy"),
        "pros": str(f.get("pros") or ""),
        "returnRoute": str(f.get("returnRoute") or ""),
        "returnDate": str(state.get("dateTo") or ""),
        "returnDepart": str(f.get("returnDepartTime") or f.get("returnDepart") or ""),
        "returnArrive": str(f.get("returnArriveTime") or f.get("returnArrive") or ""),
        "returnDuration": str(f.get("returnDuration") or ""),
        "travelers": max(1, n_travelers),
        "price": float(f.get("price") or 0),
        "currency": str(state.get("currency") or "USD"),
    }


def _map_hotel(h: dict[str, Any], state: dict[str, Any], nights: int) -> dict[str, Any]:
    price = float(h.get("pricePerNight") or 0)
    return {
        "name": str(h.get("name") or "Hotel"),
        "type": str(h.get("type") or h.get("roomType") or ""),
        "neighborhood": str(h.get("neighborhood") or ""),
        "roomType": str(h.get("roomType") or h.get("type") or "Standard Room"),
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
        "carType": str(c.get("carType") or c.get("carType") or ""),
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


def _map_itinerary(plan_itin: dict[str, Any], state: dict[str, Any], start: date | None, end: date | None) -> dict[str, Any]:
    src_days = list((plan_itin or {}).get("days") or [])
    if not src_days:
        return {"days": []}
    total_days = 1
    if start and end and end >= start:
        total_days = min(14, (end - start).days + 1)
    days = []
    for di in range(total_days):
        src = src_days[di % len(src_days)]
        day_date = str(src.get("date") or "")
        if not day_date:
            day_date = (start + timedelta(days=di)).isoformat() if start else str(state.get("dateFrom") or "")
        items = []
        for ii, it in enumerate(src.get("items") or []):
            cost = it.get("cost")
            items.append({
                "id": f"d{di + 1}-item{ii + 1}",
                "time": str(it.get("time") or "09:00"),
                "endTime": it.get("endTime"),
                "activity": str(it.get("activity") or "Activity"),
                "location": str(it.get("location") or ""),
                "cost": float(cost) if cost is not None else 0.0,
                "notes": str(it.get("notes") or ""),
                "kind": it.get("kind") if it.get("kind") in ("sight", "food", "stay", "transport", "activity", "free") else "sight",
                "lat": it.get("lat"),
                "lng": it.get("lng"),
                "source": "agent_plan_draft",
            })
        days.append({
            "day": di + 1,
            "date": day_date,
            "title": str(src.get("title") or f"Day {di + 1}"),
            "startTime": str(src.get("startTime") or "08:30"),
            "items": items,
        })
    return {
        "title": str((plan_itin or {}).get("title") or "Trip draft"),
        "summary": str((plan_itin or {}).get("summary") or ""),
        "totalEstimatedCost": float((plan_itin or {}).get("totalEstimatedCost") or 0),
        "budgetBreakdown": copy.deepcopy((plan_itin or {}).get("budgetBreakdown") or {}),
        "days": days,
    }


def _assemble_patch(state: dict[str, Any], *, destination: dict[str, Any], flight_item: dict[str, Any],
                    hotel_item: dict[str, Any], car_item: dict[str, Any], att_items: list[dict[str, Any]],
                    itinerary_item: dict[str, Any], text: str, brief: dict[str, Any] | None,
                    source: str) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    cheap = _prefer_cheap(text, state, brief)
    start, end = _trip_dates(state)
    nights = _trip_nights(state)
    budget_total = 0.0
    try:
        budget_total = float((state.get("budget") or {}).get("total") or 0)
    except (TypeError, ValueError):
        budget_total = 0.0
    destination = destination or {}
    flight = _map_flight(flight_item, state) if flight_item else {}
    hotel = _map_hotel(hotel_item, state, nights) if hotel_item else {}
    skip_car = bool((state.get("preferences") or {}).get("skipCarRental"))
    car = _map_car(car_item, state, nights) if (car_item and not skip_car) else {}
    atts = _map_attractions(att_items)
    itin = _map_itinerary(itinerary_item, state, start, end)
    if not destination or not itin.get("days"):
        return None, {"reason": "The planner draft has no destination/itinerary data."}
    dest_name = str(destination.get("name") or "")
    draft_vals = {
        "destination": dest_name,
        "flight": flight,
        "hotel": hotel,
        "car": car,
        "attractions": atts,
        "itinerary": itin,
        "skipped": {"flights": False, "hotels": False, "car": not bool(car), "attractions": False},
    }
    summary = {
        "destination": dest_name,
        "country": str(destination.get("country") or ""),
        "flight": flight.get("airline") if flight else "",
        "hotel": hotel.get("name") if hotel else "",
        "car": f"{car.get('company', '')} {car.get('model', '')}".strip() if car else "",
        "attractions": [a.get("name") for a in atts],
        "days": len(itin.get("days") or []),
        "totalEstimatedCost": itin.get("totalEstimatedCost"),
        "source": source,
    }
    changes = [
        {"kind": "destination", "before": state.get("destination") or "—", "after": dest_name},
        {"kind": "flight", "before": ((state.get("selections") or {}).get("flight") or {}).get("airline") or "—",
         "after": flight.get("airline") or "—"},
        {"kind": "hotel", "before": ((state.get("selections") or {}).get("hotel") or {}).get("name") or "—",
         "after": hotel.get("name") or "—"},
        {"kind": "attractions", "before": len((state.get("selections") or {}).get("attractions") or []),
         "after": len(atts)},
        {"kind": "itinerary", "before": len(((state.get("itinerary") or {}).get("days") or [])),
         "after": len(itin.get("days") or [])},
    ]
    warning = ("This draft comes from the live planner model. Review every step before accepting."
               if source == "live_planner"
               else "This draft is deterministic Instant Preview data. Review every step before accepting.")
    patch = {
        "label": "Plan full trip from brief",
        "summary": f"Fill a complete draft for {dest_name}: {flight.get('airline', 'flight')}, "
                   f"{hotel.get('name', 'hotel')}, {len(atts)} attraction(s), "
                   f"{len(itin.get('days') or [])} day(s).",
        "ops": [{"op": "apply_plan", "fields": draft_vals}],
        "changes": changes,
        "warnings": [warning],
    }
    return patch, summary


def _generate_sample_draft(state: dict[str, Any], text: str, brief: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    samples = sample_service._SAMPLES
    cheap = _prefer_cheap(text, state, brief)
    start, end = _trip_dates(state)
    nights = _trip_nights(state)
    budget_total = 0.0
    try:
        budget_total = float((state.get("budget") or {}).get("total") or 0)
    except (TypeError, ValueError):
        budget_total = 0.0
    destination_item = _pick_destination(samples.get("destinations") or [], cheap=cheap, live=False)
    flight_item = _pick_flight(samples.get("flights") or [], cheap)
    hotel_item = _pick_hotel(samples.get("hotels") or [], cheap, nights, budget_total)
    car_item = _pick_car(samples.get("carrental") or [])
    att_items = _pick_attractions(samples.get("attractions") or [], cheap)
    itin_item = samples.get("itinerary") or {}
    return _assemble_patch(state, destination=destination_item, flight_item=flight_item, hotel_item=hotel_item,
                           car_item=car_item, att_items=att_items, itinerary_item=itin_item,
                           text=text, brief=brief, source="instant_preview")


def _live_planner_available() -> bool:
    if str(os.environ.get("TRIPWISE_AGENT_PLAN_MODE") or "").strip().lower() == "sample":
        return False
    if any(os.environ.get(k, "").strip() for k in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY")):
        return True
    try:
        from services import openjiuwen_service
        return bool(openjiuwen_service._saved_setting("openjiuwen_api_key")
                    or openjiuwen_service._saved_setting("anthropic_api_key"))
    except Exception:
        return False


def _run_coro(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    box: dict[str, Any] = {}
    def runner():
        try:
            box["value"] = asyncio.run(coro)
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc
    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()
    if "error" in box:
        raise box["error"]
    return box.get("value")


def _live_context(state: dict[str, Any], brief: dict[str, Any], selected: dict[str, Any] | None = None) -> str:
    selected = selected or {}
    travelers = state.get("travelers") if isinstance(state.get("travelers"), dict) else {}
    budget = state.get("budget") if isinstance(state.get("budget"), dict) else {}
    prefs = state.get("preferences") if isinstance(state.get("preferences"), dict) else {}
    lines = [
        f"Traveler Profile: {travelers.get('adults', 1)} adults, {travelers.get('children', 0)} children. "
        f"Departing from: {state.get('origin') or 'not specified'}.",
        f"Budget: {budget.get('total', 0)} {state.get('currency') or budget.get('currency') or 'USD'} total. "
        f"Check-in: {state.get('dateFrom')}, check-out: {state.get('dateTo')}.",
        f"Preferences: goal: {brief.get('goal') or ''}; pace: {brief.get('pace') or ''}; "
        f"interests: {', '.join(str(x) for x in (prefs.get('interests') or []))}; "
        f"style: {prefs.get('priority') or prefs.get('style') or ''}.",
    ]
    if selected.get("destination"):
        d = selected["destination"]
        lines.append(f"Selected Destination: {d.get('name', '')}, {d.get('country', '')}.")
    if selected.get("flight"):
        lines.append("Selected Flight: " + json.dumps(selected["flight"], ensure_ascii=False))
    if selected.get("hotel"):
        lines.append("Selected Hotel: " + json.dumps(selected["hotel"], ensure_ascii=False))
    return "\n".join(lines)


async def _live_task(task: str, state: dict[str, Any], brief: dict[str, Any], user_message: str, language: str) -> Any:
    from services.openjiuwen_service import call_openjiuwen
    from utils.json_parser import extract_json
    from utils.prompts import build_system_prompt
    start, end = _trip_dates(state)
    num_days = min(14, (end - start).days + 1) if start and end and end >= start else 3
    dest_name = str(state.get("destination") or "")
    system = build_system_prompt(
        task=task, currency=str(state.get("currency") or "USD"), dest_name=dest_name,
        num_days=num_days, allow_web_search=False, language=language or "en",
    )
    text = await call_openjiuwen(system, user_message, task)
    parsed = extract_json(str(text))
    if parsed is None:
        raise ValueError(f"The live planner returned unreadable JSON for {task}.")
    return parsed


async def _generate_live_draft_async(state: dict[str, Any], text: str, brief: dict[str, Any] | None,
                                     language: str) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    brief = brief or {}
    cheap = _prefer_cheap(text, state, brief)
    start, end = _trip_dates(state)
    nights = _trip_nights(state)
    budget_total = 0.0
    try:
        budget_total = float((state.get("budget") or {}).get("total") or 0)
    except (TypeError, ValueError):
        budget_total = 0.0
    selected: dict[str, Any] = {}
    context = _live_context(state, brief, selected)
    destinations = await _live_task("destinations", state, brief, context, language)
    if not isinstance(destinations, list) or not destinations:
        raise ValueError("The live planner returned no destinations.")
    destination_item = _pick_destination([d for d in destinations if isinstance(d, dict)], cheap=cheap, live=True)
    selected["destination"] = destination_item
    dest_name = f"{destination_item.get('name', '')}, {destination_item.get('country', '')}".strip(", ")
    state_for_prompt = dict(state)
    state_for_prompt["destination"] = dest_name
    context = _live_context(state_for_prompt, brief, selected)
    flights = await _live_task("flights", state_for_prompt, brief, context, language)
    if not isinstance(flights, list) or not flights:
        raise ValueError("The live planner returned no flights.")
    flight_item = _pick_flight([f for f in flights if isinstance(f, dict)], cheap)
    selected["flight"] = _map_flight(flight_item, state_for_prompt)
    context = _live_context(state_for_prompt, brief, selected)
    hotels = await _live_task("hotels", state_for_prompt, brief, context, language)
    if not isinstance(hotels, list) or not hotels:
        raise ValueError("The live planner returned no hotels.")
    hotel_item = _pick_hotel([h for h in hotels if isinstance(h, dict)], cheap, nights, budget_total)
    selected["hotel"] = _map_hotel(hotel_item, state_for_prompt, nights)
    context = _live_context(state_for_prompt, brief, selected)
    cars = await _live_task("carrental", state_for_prompt, brief, context, language)
    car_item = _pick_car([c for c in cars if isinstance(c, dict)]) if isinstance(cars, list) else {}
    context = _live_context(state_for_prompt, brief, selected)
    attractions = await _live_task("attractions", state_for_prompt, brief, context, language)
    if not isinstance(attractions, list) or not attractions:
        raise ValueError("The live planner returned no attractions.")
    att_items = _pick_attractions([a for a in attractions if isinstance(a, dict)], cheap)
    att_payload = json.dumps(att_items, ensure_ascii=False)
    itinerary = await _live_task("itinerary", state_for_prompt, brief,
                                 context + f"\nSelected attractions: {att_payload}", language)
    if not isinstance(itinerary, dict):
        raise ValueError("The live planner returned no itinerary.")
    return _assemble_patch(state, destination=destination_item, flight_item=flight_item, hotel_item=hotel_item,
                           car_item=car_item, att_items=att_items, itinerary_item=itinerary,
                           text=text, brief=brief, source="live_planner")


def build_end_to_end_plan_patch(state: dict[str, Any], *, text: str = "", brief: dict[str, Any] | None = None,
                                language: str = "en",
                                force_sample: bool | None = None) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Build an ``apply_plan`` patch from the live planner (if configured) or Instant Preview data."""
    use_live = _live_planner_available() if force_sample is None else not force_sample
    if use_live:
        try:
            return _run_coro(_generate_live_draft_async(state, text, brief, language))
        except Exception as exc:
            raise RuntimeError(f"Live planner could not build the trip draft: {exc}") from exc
    return _generate_sample_draft(state, text, brief)
