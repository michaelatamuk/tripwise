"""Re-plan Copilot — deterministic Sample intents + SSE proposal contract (Phase B)."""
from __future__ import annotations

import asyncio
import copy
import re
import uuid
from datetime import date, timedelta
from typing import Any, AsyncIterator

from services import checker, clock, patch_engine, store
from services.errors import LockedConflictError, PatchError, TripWiseError

SUGGESTIONS = [
    "Swap hotel to Casa Fuster",
    "Cut budget by 15%",
    "Make Day 2 kid-friendly and less walking",
    "Add one day in Girona",
]

CASA_FUSTER = {
    "name": "Casa Fuster Hotel", "neighborhood": "Passeig de Gràcia",
    "roomType": "Classic Room", "pricePerNight": 340, "nights": 4, "total": 1360,
    "currency": "USD", "lat": 41.3914, "lng": 2.1647, "rating": 4,
    "amenities": ["Rooftop Pool", "Wi-Fi"],
}

CASA_BATLLO = {
    "activity": "Casa Batlló visit", "location": "Casa Batlló, Passeig de Gràcia",
    "lat": 41.3917, "lng": 2.1649, "cost": 35,
    "tags": ["indoor", "kid-friendly", "paid"], "walkingKm": 0.6,
    "notes": "Indoor Gaudí house with timed entry 11:15; kid-friendly.",
    "time": "11:15", "endTime": "12:30", "durationMin": 75,
}

AQUARIUM = {
    "activity": "Barcelona Aquarium", "location": "Port Vell, Moll d'Espanya",
    "lat": 41.3767, "lng": 2.1866, "cost": 34,
    "tags": ["indoor", "kid-friendly", "paid"], "walkingKm": 1.5,
    "notes": "Indoor aquarium with shark tunnel — kid-friendly rain-proof stop.",
    "time": "15:00", "endTime": "17:00", "durationMin": 120,
}


def _uid() -> str:
    return uuid.uuid4().hex


def _has_item(state: dict[str, Any], item_id: str) -> bool:
    return any(i.get("id") == item_id for d in (state.get("itinerary") or {}).get("days", []) for i in d.get("items", []))


def _find_item(state: dict[str, Any], hints: list[str]) -> tuple[int, str, dict[str, Any]] | None:
    """Find item by id/activity first, then location (works for legacy + v2 trips)."""
    lows = [h.lower() for h in hints]
    days = (state.get("itinerary") or {}).get("days", [])
    for di, day in enumerate(days):
        for item in day.get("items", []):
            blob = f"{item.get('id', '')} {item.get('activity', '')}".lower()
            if any(h in blob for h in lows):
                return di, str(item.get("id")), item
    for di, day in enumerate(days):
        for item in day.get("items", []):
            blob = f"{item.get('location', '')}".lower()
            if any(h in blob for h in lows):
                return di, str(item.get("id")), item
    return None


def _patch(state: dict[str, Any], *, label: str, summary: str, ops: list[dict[str, Any]],
           changes: list[dict[str, Any]] | None = None, warnings: list[str] | None = None) -> dict[str, Any]:
    return {
        "id": _uid(), "tripId": state.get("id", ""), "label": label, "source": "sample",
        "ops": ops, "changes": changes or [], "summary": summary, "warnings": warnings or [],
        "deltas": {"money": 0, "time": 0, "walkingKm": 0},
        "requiresConfirmation": False, "unresolved": [],
    }


def build_deterministic_patch(state: dict[str, Any], instruction: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Return (patch, suggestions). Unknown/unavailable intents return (None, suggestions)."""
    text = re.sub(r"\s+", " ", (instruction or "").strip().lower())
    summary = checker.compute_budget_summary(state)
    sel = state.get("selections") or {}
    hotel = sel.get("hotel") or {}

    def hotel_patch(label: str, text_summary: str) -> dict[str, Any]:
        fields = dict(CASA_FUSTER)
        trip_nights = 0
        try:
            trip_nights = (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days
        except Exception:
            pass
        if trip_nights:
            fields["nights"] = trip_nights
            fields["total"] = round(fields["pricePerNight"] * trip_nights, 2)
        return _patch(
            state, label=label, summary=text_summary,
            ops=[{"op": "swap_hotel", "fields": fields}],
            changes=[{
                "kind": "hotel",
                "before": f"{hotel.get('name', 'Current hotel')} ${hotel.get('pricePerNight', 0)}/night",
                "after": f"Casa Fuster Hotel ${fields['pricePerNight']}/night",
                "deltaMoney": round(fields["total"] - float(hotel.get("total") or 0), 2),
            }],
            warnings=["Flights and locked items are preserved."],
        )

    if not text:
        return None, SUGGESTIONS

    # Swap hotel / boutique / Casa Fuster
    if ("casa fuster" in text or "boutique" in text or "swap hotel" in text
            or "change hotel" in text or "different hotel" in text):
        return hotel_patch("Swap hotel to Casa Fuster Hotel",
                           "Swap Hotel Arts Barcelona ($420/night) to Casa Fuster Hotel ($340/night)"), SUGGESTIONS

    # Cut budget by N% (default 15%)
    if "cut budget" in text or "reduce budget" in text or re.search(r"cheaper|lower cost|save money", text):
        m = re.search(r"(\d+)\s*%", text)
        pct = int(m.group(1)) if m else 15
        ops: list[dict[str, Any]] = [
            {"op": "swap_hotel", "fields": dict(CASA_FUSTER)},
            {"op": "update_car", "fields": {"pricePerDay": 45, "days": int((sel.get("car") or {}).get("days") or 4)}},
        ]
        picasso = _find_item(state, ["picasso"])
        if picasso:
            ops.append({"op": "remove_item", "dayIndex": picasso[0], "itemId": picasso[1]})
        ops.append({"op": "update_budget", "fields": {"onsite": max(0, float((state.get("budget") or {}).get("onsite") or 0) - 157)}})
        return _patch(
            state, label=f"Cut budget by {pct}%",
            summary=f"Trim hotel, car and extras to cut the all-in estimate by ~{pct}%",
            ops=ops,
            changes=[
                {"kind": "hotel", "before": "Hotel Arts $420/night", "after": "Casa Fuster $340/night", "deltaMoney": -320},
                {"kind": "car", "before": "$60/day", "after": "$45/day compact", "deltaMoney": -60},
                {"kind": "itinerary", "before": "Picasso Museum included", "after": "Picasso Museum removed", "deltaMoney": -26},
                {"kind": "budget", "before": "On-site $700", "after": "On-site $543", "deltaMoney": -131},
            ],
            warnings=["If any component is locked, choose a tradeoff alternative."],
        ), SUGGESTIONS

    # Kid-friendly Day 2 + less walking
    if "kid" in text or "child" in text or "less walking" in text or "less walk" in text:
        park = _find_item(state, ["park güell", "park guell"])
        if not park:
            return None, SUGGESTIONS
        ops: list[dict[str, Any]] = []
        changes: list[dict[str, Any]] = []
        ops.append({"op": "update_item", "dayIndex": park[0], "itemId": park[1], "fields": dict(CASA_BATLLO)})
        changes.append({"kind": "item", "before": f"{park[2].get('activity', 'Park Güell')} (outdoor, $40)",
                        "after": "Casa Batlló (indoor, kid-friendly, $35)", "deltaMoney": -5, "deltaWalkingKm": -2.8})
        lunch = _find_item(state, ["lunch at gràcia", "lunch at gracia", "gràcia neighbourhood", "gracia neighbourhood"])
        if lunch:
            ops.append({"op": "update_item", "dayIndex": lunch[0], "itemId": lunch[1],
                        "fields": {"time": "13:00", "endTime": "14:00", "durationMin": 60}})
        beach = _find_item(state, ["barceloneta beach", "beach"])
        if beach:
            ops.append({"op": "update_item", "dayIndex": beach[0], "itemId": beach[1], "fields": dict(AQUARIUM)})
            changes.append({"kind": "item", "before": f"{beach[2].get('activity', 'Beach')} (free, 3.2 km walking)",
                            "after": "Barcelona Aquarium (indoor, kid-friendly, $34, 1.5 km)", "deltaMoney": 34, "deltaWalkingKm": -1.7})
        return _patch(
            state, label="Make Day 2 kid-friendly and less walking",
            summary="Swap Park Güell → Casa Batlló" + (" and beach → Barcelona Aquarium" if beach else "") + " (indoor, kid-friendly, less walking)",
            ops=ops, changes=changes,
            warnings=["Timed Sagrada Família visit is unchanged; flight locks untouched."],
        ), SUGGESTIONS

    # Add one day in Girona
    if ("add" in text and "day" in text) or "extra day" in text or "overnight in girona" in text:
        try:
            d_from = date.fromisoformat(state["dateFrom"])
            d_to = date.fromisoformat(state["dateTo"])
        except Exception:
            return None, SUGGESTIONS
        new_to = d_to + timedelta(days=1)
        new_day = (d_to + timedelta(days=1)).isoformat()
        flight = sel.get("flight") or {}
        car = sel.get("car") or {}
        return _patch(
            state, label="Add one day in Girona",
            summary="Extend the trip by 1 day/night in Girona (+$455 incl. return flight change, car day, hotel, meals, tax)",
            ops=[
                {"op": "update_dates", "fields": {"dateFrom": state["dateFrom"], "dateTo": new_to.isoformat()}},
                {"op": "update_flight", "fields": {"returnDate": new_to.isoformat(), "price": float(flight.get("price") or 0) + 80}},
                {"op": "update_car", "fields": {"days": int(car.get("days") or 4) + 1, "pricePerDay": car.get("pricePerDay", 60)}},
                {"op": "add_day", "value": {
                    "date": new_day, "title": "Girona Overnight", "startTime": "09:30",
                    "items": [
                        {"id": "d6-walk", "time": "09:30", "endTime": "11:00", "activity": "Girona old town morning walk",
                         "location": "Girona Old Town", "lat": 41.9875, "lng": 2.8260, "cost": 0,
                         "kind": "sight", "tags": ["outdoor", "walking", "free"], "notes": "Slow morning in the old town."},
                        {"id": "d6-lunch", "time": "12:30", "endTime": "13:30", "activity": "Lunch in Girona",
                         "location": "Girona Old Town", "lat": 41.9850, "lng": 2.8250, "cost": 45,
                         "kind": "food", "tags": ["food", "vegetarian"], "notes": "Vegetarian options available."},
                    ],
                }},
                {"op": "update_budget", "fields": {"city_tax": float((state.get("budget") or {}).get("city_tax") or 0) + 15}},
            ],
            changes=[
                {"kind": "dates", "before": f"{state['dateFrom']} → {state['dateTo']}", "after": f"{state['dateFrom']} → {new_to.isoformat()}"},
                {"kind": "flight", "before": "Return flight on original day", "after": "+1 day, +$80 change fee", "deltaMoney": 80},
                {"kind": "car", "before": f"{car.get('days', 4)} days", "after": f"{int(car.get('days') or 4) + 1} days", "deltaMoney": float(car.get('pricePerDay') or 60)},
                {"kind": "itinerary", "before": "No extra day", "after": "Girona overnight day (hotel $210 + meals $90)", "deltaMoney": 300},
            ],
            warnings=["Default flights lock will trigger a conflict; unlock flights or choose an alternative."],
        ), SUGGESTIONS

    # Generic cheaper
    if "cheaper" in text or "cheap" in text:
        return hotel_patch("Swap to cheaper hotel", "Swap to Casa Fuster Hotel ($340/night, −$320 total)"), SUGGESTIONS

    return None, SUGGESTIONS


def _sse(obj: dict[str, Any]) -> str:
    import json
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def stream_replan(trip_id: str, instruction: str, mode: str = "sample") -> AsyncIterator[str]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    yield evt("step", name="Understanding request", status="running")
    await asyncio.sleep(0.02)
    yield evt("step", name="Understanding request", status="done")
    yield evt("step", name="Checking locks & constraints", status="running")

    patch, suggestions = build_deterministic_patch(state, instruction)
    if patch is None:
        yield evt("step", name="Checking locks & constraints", status="done")
        yield evt("error", code="unsupported_instruction",
                  message="I could not map that request to a safe plan edit.",
                  details={"suggestions": suggestions}, retryable=False)
        return

    yield evt("step", name="Checking locks & constraints", status="done")
    yield evt("step", name="Validating patch", status="running")
    try:
        proposal = patch_engine.preview_patch(trip_id, patch)
    except LockedConflictError as exc:
        yield evt("step", name="Validating patch", status="done")
        affected = exc.details.get("affected", "item")
        alternatives = [
            {"id": "keep", "label": "Keep locked selection unchanged", "action": "discard"},
            {"id": "unlock", "label": f"Unlock {affected} and apply this change", "action": "unlock_and_apply", "affected": affected},
        ]
        yield evt("error", code="locked_conflict", message=exc.message,
                  details={"affected": affected, "alternatives": alternatives}, retryable=False)
        return
    except PatchError as exc:
        yield evt("step", name="Validating patch", status="done")
        yield evt("error", code=exc.code, message=exc.message,
                  details={"suggestions": suggestions}, retryable=False)
        return
    yield evt("step", name="Validating patch", status="done")
    yield evt("proposal",
              patch=patch,
              summary=patch.get("summary", patch.get("label", "")),
              preview=proposal.get("diff", {}),
              changes=patch.get("changes", []),
              warnings=patch.get("warnings", []),
              alternatives=[])
    yield evt("done", status="proposal_ready")
