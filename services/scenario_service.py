"""Scenario comparison + budget optimizer (Phase H1)."""
from __future__ import annotations

import uuid
from typing import Any

from services import checker, patch_engine, store
from services.errors import PatchError, TripWiseError

CASA_FUSTER = {
    "name": "Casa Fuster Hotel", "neighborhood": "Passeig de Gràcia", "roomType": "Classic Room",
    "pricePerNight": 340, "nights": 4, "total": 1360, "currency": "USD",
    "lat": 41.3914, "lng": 2.1647, "rating": 4, "amenities": ["Rooftop Pool", "Wi-Fi"],
}


def _days(state: dict[str, Any]) -> int:
    try:
        from datetime import date
        return max(0, (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days)
    except Exception:
        return 0


def _hotel_fields(state: dict[str, Any]) -> dict[str, Any]:
    if "barcelona" in f"{state.get('destination','')} {state.get('title','')}".lower():
        f = dict(CASA_FUSTER)
    else:
        hotel = (state.get("selections") or {}).get("hotel") or {}
        cur = float(hotel.get("pricePerNight") or 120)
        f = {
            "name": f"Boutique stay in {state.get('destination') or 'destination'}",
            "neighborhood": "central", "roomType": "Classic Room",
            "pricePerNight": max(40, round(cur * 0.8)), "currency": "USD",
            "lat": hotel.get("lat"), "lng": hotel.get("lng"), "rating": 4,
            "amenities": ["Central location", "Wi-Fi"],
        }
    nights = _days(state) or 4
    f["nights"] = nights
    f["total"] = round(float(f["pricePerNight"]) * nights, 2)
    return f


def _find_picasso(state: dict[str, Any]):
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        for it in day.get("items") or []:
            if "picasso" in (it.get("activity") or "").lower():
                return di, it.get("id")
    return None


def build_scenarios(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    base_summary = checker.compute_budget_summary(state)
    base_all_in = base_summary["allIn"]
    sel = state.get("selections") or {}
    car = sel.get("car") or {}
    hf = _hotel_fields(state)

    # VALUE: cheaper hotel + cheaper car + drop Picasso if present
    v_ops = [{"op": "swap_hotel", "fields": hf}]
    if car:
        v_ops.append({"op": "update_car", "fields": {"pricePerDay": max(20, round(float(car.get("pricePerDay") or 60) * 0.75)), "days": int(car.get("days") or 4)}})
    pic = _find_picasso(state)
    if pic:
        v_ops.append({"op": "remove_item", "dayIndex": pic[0], "itemId": pic[1]})
        v_ops.append({"op": "update_budget", "fields": {"onsite": max(0.0, float((state.get("budget") or {}).get("onsite") or 0) - 26)}})
    value_patch = {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Value scenario", "source": "scenario",
                   "ops": v_ops, "summary": "Cheaper hotel and car, drop optional paid stop", "changes": []}

    # BALANCED: hotel swap only (fix budget without losing activities)
    balanced_patch = {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Balanced scenario", "source": "scenario",
                      "ops": [{"op": "swap_hotel", "fields": hf}],
                      "summary": "Swap to a cheaper hotel, keep all activities and the car", "changes": []}

    # EXPERIENCE: keep current hotel, add a paid signature experience
    current_hotel = (sel.get("hotel") or {}).get("name") or "current hotel"
    exp_id = "exp-signature-" + uuid.uuid4().hex[:6]
    exp_patch = {"id": uuid.uuid4().hex, "tripId": trip_id, "label": "Experience scenario", "source": "scenario",
                 "ops": [
                     {"op": "add_item", "dayIndex": 0, "value": {
                         "id": exp_id, "time": "19:00", "endTime": "21:00",
                         "activity": f"Signature local evening in {state.get('destination') or 'the city'}",
                         "location": state.get("destination") or "City centre", "lat": None, "lng": None,
                         "cost": 70, "kind": "food", "tags": ["food", "paid"], "notes": "Adds a memorable evening experience."}},
                     {"op": "update_budget", "fields": {"onsite": float((state.get("budget") or {}).get("onsite") or 0) + 70}},
                 ],
                 "summary": f"Keep {current_hotel} and add a signature evening experience (+$70)", "changes": []}

    variants = []
    for vid, label, patch, pace, hotel_class, highlights in [
        ("value", "Value", value_patch, "relaxed", "Boutique / 4★", ["Lowest all-in cost", "Central boutique hotel", "Compact car"]),
        ("balanced", "Balanced", balanced_patch, "moderate", "Boutique / 4★", ["Under budget", "Keeps all activities", "Keeps car"]),
        ("experience", "Experience", exp_patch, "active", f"{current_hotel} / current", ["Signature experience", "Original hotel", "Full itinerary"]),
    ]:
        try:
            preview = patch_engine.preview_patch(trip_id, patch)
            trip_after = preview["trip"]
            cost = checker.compute_budget_summary(trip_after)["allIn"]
            findings_after = checker.run_checks(trip_after)
            health = checker.score_findings(findings_after)
        except TripWiseError:
            cost = base_all_in
            health = checker.score_findings(checker.run_checks(state))
        variants.append({
            "variantId": vid, "label": label, "allInCost": cost,
            "budgetDelta": round(cost - float((state.get("budget") or {}).get("total") or 0), 2),
            "pace": pace, "hotelClass": hotel_class, "highlights": highlights,
            "healthScore": health, "patch": patch,
        })
    return {"variants": variants, "baseAllIn": base_all_in, "budgetTotal": float((state.get("budget") or {}).get("total") or 0)}


_AI_SCENARIO_CACHE: dict[str, dict[str, Any]] = {}


async def build_scenarios_with_ai(trip_id: str, language: str = "en") -> dict[str, Any]:
    """Deterministic scenarios plus an optional AI-proposed one (validated by Patch Engine)."""
    from services import llm_proposer
    data = build_scenarios(trip_id)
    data["aiAvailable"] = bool(llm_proposer.available())
    if not data["aiAvailable"]:
        return data
    state = store.get_trip_state(trip_id)
    cand = await llm_proposer.propose_scenario(state, [v["label"] for v in data["variants"]], language=language)
    if cand:
        try:
            prev = patch_engine.preview_patch(trip_id, cand)
            cost = checker.compute_budget_summary(prev["trip"])["allIn"]
            health = checker.score_findings(checker.run_checks(prev["trip"]))
            budget_total = float((state.get("budget") or {}).get("total") or 0)
            data["variants"].append({
                "variantId": "ai", "label": cand.get("label") or "AI idea", "allInCost": cost,
                "budgetDelta": round(cost - budget_total, 2), "pace": "custom",
                "hotelClass": "AI-proposed", "highlights": [cand.get("summary") or "AI scenario", "Validated by Patch Engine"],
                "healthScore": health, "patch": cand, "proposer": "ai",
                "model": llm_proposer.model_name(),
            })
            _AI_SCENARIO_CACHE[trip_id] = cand
        except Exception:
            pass
    return data


def choose_scenario(trip_id: str, variant_id: str, base_revision_seq: int | None = None,
                    legacy_snapshot: dict | None = None) -> dict[str, Any]:
    if variant_id == "ai":
        patch = _AI_SCENARIO_CACHE.get(trip_id)
        if not patch:
            raise TripWiseError("AI scenario is no longer available — regenerate scenarios first", code="not_found", status_code=404)
        return patch_engine.apply_patch(trip_id, patch, base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
    data = build_scenarios(trip_id)
    variant = next((v for v in data["variants"] if v["variantId"] == variant_id), None)
    if not variant:
        raise TripWiseError("Unknown scenario variant", code="not_found", status_code=404)
    return patch_engine.apply_patch(trip_id, variant["patch"], base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)


def optimize_budget(trip_id: str, max_budget: float) -> dict[str, Any]:
    if max_budget <= 0:
        raise TripWiseError("Budget must be > 0", code="invalid_schema", status_code=422)
    data = build_scenarios(trip_id)
    fitting = [v for v in data["variants"] if v["allInCost"] <= max_budget]
    fitting.sort(key=lambda v: v["allInCost"])
    return {"maxBudget": max_budget, "fittingVariants": [{"variantId": v["variantId"], "label": v["label"], "allInCost": v["allInCost"]} for v in fitting],
            "suggestion": ("Choose " + fitting[-1]["label"] if fitting else "No variant fits — lower the hotel/car or drop paid stops")}
