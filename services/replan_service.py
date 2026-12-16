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

def _destination_name(state: dict[str, Any]) -> str:
    raw = str(state.get("destination") or state.get("title") or "your destination").strip()
    return raw.title() if raw.islower() else raw


def _is_barcelona(state: dict[str, Any]) -> bool:
    blob = f"{state.get('destination', '')} {state.get('title', '')}".lower()
    return "barcelona" in blob or "costa brava" in blob


def _suggestions(state: dict[str, Any]) -> list[str]:
    dest = _destination_name(state)
    add = "Add one day in Girona" if _is_barcelona(state) else f"Add one day in {dest}"
    return [
        "Swap hotel to a boutique",
        "Cut budget by 15%",
        "Make Day 2 kid-friendly and less walking",
        add,
    ]


SUGGESTIONS = [
    "Swap hotel to a boutique",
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
    dest_name = _destination_name(state)
    suggestions = _suggestions(state)

    def hotel_fields() -> dict[str, Any]:
        trip_nights = 0
        try:
            trip_nights = (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days
        except Exception:
            pass
        if _is_barcelona(state):
            fields = dict(CASA_FUSTER)
        else:
            cur = float(hotel.get("pricePerNight") or 120)
            new_price = max(40.0, round(cur * 0.8))
            fields = {
                "name": f"Boutique stay in {dest_name}", "neighborhood": f"{dest_name} center",
                "roomType": "Classic Room", "pricePerNight": new_price,
                "currency": hotel.get("currency") or state.get("currency") or "USD",
                "lat": hotel.get("lat"), "lng": hotel.get("lng"), "rating": 4,
                "amenities": ["Central location", "Wi-Fi", "Breakfast available"],
            }
        if trip_nights:
            fields["nights"] = trip_nights
            fields["total"] = round(float(fields["pricePerNight"]) * trip_nights, 2)
        return fields

    def hotel_patch(label: str, text_summary: str) -> dict[str, Any]:
        fields = hotel_fields()
        return _patch(
            state, label=label, summary=text_summary,
            ops=[{"op": "swap_hotel", "fields": fields}],
            changes=[{
                "kind": "hotel",
                "before": f"{hotel.get('name', 'Current hotel')} ${hotel.get('pricePerNight', 0)}/night",
                "after": f"{fields['name']} ${fields['pricePerNight']}/night",
                "deltaMoney": round(float(fields["total"]) - float(hotel.get("total") or 0), 2),
            }],
            warnings=["Flights and locked items are preserved."],
        )

    if not text:
        return None, suggestions

    # Swap hotel / boutique / Casa Fuster
    if ("casa fuster" in text or "boutique" in text or "swap hotel" in text
            or "change hotel" in text or "different hotel" in text):
        if _is_barcelona(state):
            return hotel_patch("Swap hotel to Casa Fuster Hotel",
                               "Swap Hotel Arts Barcelona ($420/night) to Casa Fuster Hotel ($340/night)"), suggestions
        f = hotel_fields()
        return hotel_patch(f"Swap hotel to a boutique stay in {dest_name}",
                           f"Swap {hotel.get('name', 'current hotel')} to a central boutique stay in {dest_name} (${f['pricePerNight']}/night)"), suggestions

    # Cut budget by N% (default 15%)
    if "cut budget" in text or "reduce budget" in text or re.search(r"cheaper|lower cost|save money", text):
        m = re.search(r"(\d+)\s*%", text)
        pct = int(m.group(1)) if m else 15
        hfields = hotel_fields()
        ops: list[dict[str, Any]] = [
            {"op": "swap_hotel", "fields": hfields},
        ]
        changes: list[dict[str, Any]] = [{
            "kind": "hotel",
            "before": f"{hotel.get('name', 'Hotel')} ${hotel.get('pricePerNight', 0)}/night",
            "after": f"{hfields['name']} ${hfields['pricePerNight']}/night",
            "deltaMoney": round(float(hfields["total"]) - float(hotel.get("total") or 0), 2),
        }]
        car = sel.get("car") or {}
        if car:
            cur_pd = float(car.get("pricePerDay") or 60)
            new_pd = max(20.0, round(cur_pd * 0.75))
            ops.append({"op": "update_car", "fields": {"pricePerDay": new_pd, "days": int(car.get("days") or 4)}})
            changes.append({"kind": "car", "before": f"${cur_pd:.0f}/day", "after": f"${new_pd:.0f}/day compact",
                            "deltaMoney": round((new_pd - cur_pd) * int(car.get("days") or 4), 2)})
        picasso = _find_item(state, ["picasso"])
        if picasso:
            ops.append({"op": "remove_item", "dayIndex": picasso[0], "itemId": picasso[1]})
            changes.append({"kind": "itinerary", "before": "Picasso Museum included", "after": "Picasso Museum removed", "deltaMoney": -26})
        onsite_old = float((state.get("budget") or {}).get("onsite") or 0)
        onsite_cut = 157.0 if (_is_barcelona(state) and onsite_old >= 700) else round(onsite_old * 0.2, 2)
        if onsite_cut > 0:
            ops.append({"op": "update_budget", "fields": {"onsite": max(0.0, onsite_old - onsite_cut)}})
            changes.append({"kind": "budget", "before": f"On-site ${onsite_old:.0f}", "after": f"On-site ${max(0.0, onsite_old - onsite_cut):.0f}",
                            "deltaMoney": -round(onsite_cut, 2)})
        return _patch(
            state, label=f"Cut budget by {pct}%",
            summary=f"Trim hotel, car and extras to cut the all-in estimate by ~{pct}%",
            ops=ops, changes=changes,
            warnings=["If any component is locked, choose a tradeoff alternative."],
        ), suggestions

    # Kid-friendly Day 2 + less walking
    if "kid" in text or "child" in text or "less walking" in text or "less walk" in text:
        park = _find_item(state, ["park güell", "park guell"])
        if park:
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
            ), suggestions
        # Destination-agnostic fallback: remove the longest walking/outdoor stop on Day 2
        days = (state.get("itinerary") or {}).get("days") or []
        target_day = 1 if len(days) > 1 else 0
        pick = None
        if days:
            for idx, it in enumerate(days[target_day].get("items") or []):
                blob = f"{it.get('activity', '')} {it.get('tags', '')} {it.get('notes', '')}".lower()
                if any(k in blob for k in ("walk", "outdoor", "hiking", "tour", "beach")):
                    pick = (target_day, idx, it)
                    break
        if not pick:
            return None, suggestions
        di, _, item = pick
        return _patch(
            state, label=f"Make Day {di + 1} kid-friendly and less walking",
            summary=f"Remove the longest walking stop on Day {di + 1} in {dest_name} and keep the day lighter",
            ops=[{"op": "remove_item", "dayIndex": di, "itemId": item.get("id")}],
            changes=[{"kind": "item", "before": item.get("activity", "Walking stop"), "after": "Removed for a lighter day",
                      "deltaMoney": -float(item.get("cost") or 0), "deltaWalkingKm": -2.0}],
            warnings=["Timed/paid bookings may need separate confirmation."],
        ), suggestions

    # Add one day (Girona for Barcelona trips, otherwise destination-aware extra day)
    if ("add" in text and "day" in text) or "extra day" in text or "overnight in girona" in text:
        try:
            d_to = date.fromisoformat(state["dateTo"])
        except Exception:
            return None, suggestions
        new_to = d_to + timedelta(days=1)
        new_day = new_to.isoformat()
        flight = sel.get("flight") or {}
        car = sel.get("car") or {}
        is_girona = _is_barcelona(state) and ("girona" in text or "add one day" in text or "extra day" in text)
        if is_girona:
            day_title, stop_name, stop_loc, stop_lat, stop_lng = "Girona Overnight", "Girona old town morning walk", "Girona Old Town", 41.9875, 2.8260
            summary_txt = "Extend the trip by 1 day/night in Girona (+$455 incl. return flight change, car day, hotel, meals, tax)"
        else:
            day_title = f"Extra day in {dest_name}"
            stop_name = f"{dest_name} old town morning walk"
            stop_loc = dest_name
            stop_lat = hotel.get("lat") if hotel.get("lat") is not None else (state.get("selections") or {}).get("hotel", {}).get("lat")
            stop_lng = hotel.get("lng") if hotel.get("lng") is not None else (state.get("selections") or {}).get("hotel", {}).get("lng")
            summary_txt = f"Extend the trip by 1 extra day in {dest_name} (+ flight change, car day, meals, tax)"
        ops = [{"op": "update_dates", "fields": {"dateFrom": state["dateFrom"], "dateTo": new_to.isoformat()}}]
        if flight:
            ops.append({"op": "update_flight", "fields": {"returnDate": new_to.isoformat(), "price": float(flight.get("price") or 0) + 80}})
        if car:
            ops.append({"op": "update_car", "fields": {"days": int(car.get("days") or 4) + 1, "pricePerDay": car.get("pricePerDay", 60)}})
        ops.append({"op": "add_day", "value": {
            "date": new_day, "title": day_title, "startTime": "09:30",
            "items": [
                {"id": f"d{len((state.get('itinerary') or {}).get('days') or []) + 1}-walk", "time": "09:30", "endTime": "11:00",
                 "activity": stop_name, "location": stop_loc, "lat": stop_lat, "lng": stop_lng, "cost": 0,
                 "kind": "sight", "tags": ["outdoor", "walking", "free"], "notes": f"Slow morning exploring {dest_name}."},
                {"id": f"d{len((state.get('itinerary') or {}).get('days') or []) + 1}-lunch", "time": "12:30", "endTime": "13:30",
                 "activity": f"Lunch in {dest_name}", "location": dest_name, "lat": stop_lat, "lng": stop_lng, "cost": 45,
                 "kind": "food", "tags": ["food", "vegetarian"], "notes": "Vegetarian options available."},
            ],
        }})
        ops.append({"op": "update_budget", "fields": {"city_tax": float((state.get("budget") or {}).get("city_tax") or 0) + 15}})
        changes = [
            {"kind": "dates", "before": f"{state['dateFrom']} → {state['dateTo']}", "after": f"{state['dateFrom']} → {new_to.isoformat()}"},
        ]
        if flight:
            changes.append({"kind": "flight", "before": "Return flight on original day", "after": "+1 day, +$80 change fee", "deltaMoney": 80})
        if car:
            changes.append({"kind": "car", "before": f"{car.get('days', 4)} days", "after": f"{int(car.get('days') or 4) + 1} days", "deltaMoney": float(car.get('pricePerDay') or 60)})
        changes.append({"kind": "itinerary", "before": "No extra day", "after": day_title + " (meals $45 incl.)", "deltaMoney": 45})
        return _patch(
            state, label=f"Add one day in {'Girona' if is_girona else dest_name}",
            summary=summary_txt, ops=ops, changes=changes,
            warnings=["Default flights lock will trigger a conflict; unlock flights or choose an alternative."],
        ), suggestions

    # Generic cheaper
    if "cheaper" in text or "cheap" in text:
        if _is_barcelona(state):
            return hotel_patch("Swap to cheaper hotel", "Swap to Casa Fuster Hotel ($340/night, −$320 total)"), suggestions
        f = hotel_fields()
        return hotel_patch(f"Swap to a cheaper boutique stay in {dest_name}",
                           f"Swap to a central boutique stay in {dest_name} (${f['pricePerNight']}/night)"), suggestions

    return None, suggestions


def _sse(obj: dict[str, Any]) -> str:
    import json
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def stream_replan(trip_id: str, instruction: str, mode: str = "sample",
                        language: str = "en") -> AsyncIterator[str]:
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

    patch: dict[str, Any] | None = None
    suggestions: list[str] = []
    proposal: dict[str, Any] | None = None
    ai_used = False

    # Optional LLM proposer: only in ai/auto mode when an API key is configured.
    # Anything it returns must pass the same Patch Engine preview/validation as
    # deterministic intents; invalid output or errors silently fall back.
    if mode in ("ai", "auto"):
        try:
            from services import llm_proposer
        except Exception:
            llm_proposer = None
        if llm_proposer is not None and llm_proposer.available():
            yield evt("step", name="AI proposer (validated patch)", status="running")
            try:
                candidate = await llm_proposer.propose_replan_patch(state, instruction, language=language)
                if candidate:
                    proposal = patch_engine.preview_patch(trip_id, candidate)
                    patch = candidate
                    ai_used = True
            except Exception:
                patch = None
                proposal = None
                ai_used = False
            yield evt("step", name="AI proposer (validated patch)", status="done",
                      summary=("AI patch validated by Patch Engine" if ai_used else "AI proposer unavailable — deterministic fallback"))

    yield evt("step", name="Checking locks & constraints", status="running")
    if patch is None:
        patch, suggestions = build_deterministic_patch(state, instruction)
        if patch is None:
            yield evt("step", name="Checking locks & constraints", status="done")
            yield evt("error", code="unsupported_instruction",
                      message="I could not map that request to a safe plan edit.",
                      details={"suggestions": suggestions}, retryable=False)
            return
    yield evt("step", name="Checking locks & constraints", status="done")
    yield evt("step", name="Validating patch", status="running")
    if proposal is None:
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
              alternatives=[],
              proposer=("ai" if ai_used else "deterministic"),
              model=(llm_proposer.model_name() if ai_used and llm_proposer is not None else None),
              validatedBy="patch_engine")
    yield evt("done", status="proposal_ready")
