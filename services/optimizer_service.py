"""P6-4 route-order and budget optimizers with explainable, reviewable proposals.

All proposals are deterministic patches: nothing changes until the traveler
applies them. Route distance is a straight-line estimate from saved coordinates
(labelled estimate, not live routing).
"""
from __future__ import annotations

import itertools
import uuid
from typing import Any

from services import checker, patch_engine, store
from services.errors import PatchError, TripWiseError

_FLEX_KINDS = {"sight", "activity", "food"}


def _dist(a: dict[str, Any], b: dict[str, Any]) -> float:
    if a.get("lat") is None or a.get("lng") is None or b.get("lat") is None or b.get("lng") is None:
        return 0.0
    return checker.haversine_km(float(a["lat"]), float(a["lng"]), float(b["lat"]), float(b["lng"]))


def _path_km(items: list[dict[str, Any]]) -> float:
    return round(sum(_dist(a, b) for a, b in zip(items, items[1:])), 3)


def _best_order(block: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], float]:
    """Brute force small blocks (<=6 stops); greedy nearest-neighbour otherwise. Deterministic tie-break."""
    original = _path_km(block)
    if len(block) <= 6:
        best_items = list(block)
        best_km = original
        best_ids = tuple(str(it.get("id")) for it in block)
        for perm in itertools.permutations(block):
            km = _path_km(list(perm))
            ids = tuple(str(it.get("id")) for it in perm)
            if km < best_km - 1e-9 or (abs(km - best_km) <= 1e-9 and ids < best_ids):
                best_items = list(perm)
                best_km = km
                best_ids = ids
        return best_items, best_km
    # Greedy nearest neighbour from the first stop, then compare with original.
    remaining = list(block[1:])
    route = [block[0]]
    while remaining:
        nxt = min(remaining, key=lambda x: (_dist(route[-1], x), str(x.get("id"))))
        route.append(nxt)
        remaining.remove(nxt)
    km = _path_km(route)
    return (route, km) if km < original - 1e-9 else (list(block), original)


def build_day_route_proposal(state: dict[str, Any], day_index: int) -> dict[str, Any]:
    days = (state.get("itinerary") or {}).get("days") or []
    if day_index < 0 or day_index >= len(days):
        raise TripWiseError("dayIndex is out of range", code="invalid_schema", status_code=422)
    locks = state.get("locks") or {}
    if day_index in (locks.get("days") or []):
        return {"status": "no_change", "dayIndex": day_index,
                "summary": f"Day {day_index + 1} is locked, so its stop order was not changed.",
                "savedKm": 0.0}
    day = days[day_index]
    items = list(day.get("items") or [])
    new_items = list(items)
    slot_updates: dict[str, dict[str, Any]] = {}
    changes: list[dict[str, Any]] = []
    before_total = 0.0
    after_total = 0.0
    blocks: list[tuple[int, int]] = []
    i = 0
    while i < len(items):
        it = items[i]
        flexible = (it.get("kind") in _FLEX_KINDS and not it.get("locked") and not it.get("booked")
                    and it.get("lat") is not None and it.get("lng") is not None)
        if not flexible:
            i += 1
            continue
        j = i
        block = []
        while j < len(items):
            x = items[j]
            if not (x.get("kind") in _FLEX_KINDS and not x.get("locked") and not x.get("booked")
                    and x.get("lat") is not None and x.get("lng") is not None):
                break
            block.append(x)
            j += 1
        if len(block) >= 2:
            blocks.append((i, j))
            orig_km = _path_km(block)
            best, best_km = _best_order(block)
            if best_km < orig_km - 0.005:
                new_items[i:j] = best
                before_total += orig_km
                after_total += best_km
                # Time windows stay exactly as planned; stops are assigned to those windows in the new order.
                for pos, item in enumerate(best):
                    slot = block[pos]
                    fields: dict[str, Any] = {}
                    if slot.get("time") and slot.get("time") != item.get("time"):
                        fields["time"] = slot.get("time")
                    if slot.get("endTime") and slot.get("endTime") != item.get("endTime"):
                        fields["endTime"] = slot.get("endTime")
                    if slot.get("durationMin") is not None and slot.get("durationMin") != item.get("durationMin"):
                        fields["durationMin"] = slot.get("durationMin")
                    if fields:
                        slot_updates[str(item.get("id"))] = fields
                changes.append({
                    "kind": "route",
                    "before": " → ".join(str(x.get("activity") or x.get("id")) for x in block),
                    "after": " → ".join(str(x.get("activity") or x.get("id")) for x in best),
                    "deltaWalkingKm": round(-(orig_km - best_km), 2),
                })
        i = j
    if not changes:
        return {"status": "no_change", "dayIndex": day_index,
                "summary": "This day's stop order already looks efficient — no shorter order found.",
                "savedKm": 0.0, "beforeKm": 0.0, "afterKm": 0.0}
    ops: list[dict[str, Any]] = [
        {"op": "reorder_items", "dayIndex": day_index, "value": [it.get("id") for it in new_items]},
    ]
    for it in new_items:
        f = slot_updates.get(str(it.get("id")))
        if f:
            ops.append({"op": "update_item", "dayIndex": day_index, "itemId": it.get("id"), "fields": f})
    saved = max(0.0, round(before_total - after_total, 2))
    why = (f"Reordered stops on Day {day_index + 1} to cut the estimated travel distance by {saved:.2f} km. "
           f"The same time windows are kept, and locked or booked stops stay in place.")
    patch = {
        "id": uuid.uuid4().hex, "tripId": state.get("id", ""),
        "label": f"Optimize route order (Day {day_index + 1})", "source": "optimizer",
        "ops": ops, "changes": changes, "why": why, "summary": why,
        "warnings": ["Travel distance is a straight-line estimate from saved coordinates, not live transit routing."],
        "deltas": {"money": 0, "time": 0, "walkingKm": round(-saved, 2)},
    }
    return {"status": "proposal", "dayIndex": day_index, "proposal": patch, "summary": why, "why": why,
            "changes": changes, "beforeKm": round(before_total, 2), "afterKm": round(after_total, 2),
            "savedKm": saved, "estimated": True}


def _attraction_locked(state: dict[str, Any], name: str) -> bool:
    low = str(name or "").strip().lower()
    if not low:
        return False
    first = low.split()[0]
    for day in (state.get("itinerary") or {}).get("days") or []:
        for it in day.get("items") or []:
            if not (it.get("locked") or it.get("booked")):
                continue
            act = str(it.get("activity") or "").lower()
            if low in act or (len(first) >= 4 and first in act):
                return True
    return False


def build_budget_proposal(state: dict[str, Any]) -> dict[str, Any]:
    summary = checker.compute_budget_summary(state)
    currency = summary.get("currency") or "USD"
    over = float(summary.get("over") or 0)
    if over <= 0:
        return {"status": "no_change",
                "summary": f"Plan is already within budget — {currency} {summary.get('remaining', 0):.0f} remaining. No trims needed.",
                "over": 0.0, "savings": 0.0}
    atts = (state.get("selections") or {}).get("attractions") or []
    candidates: list[dict[str, Any]] = []
    for a in atts:
        if not isinstance(a, dict):
            continue
        try:
            price = float(a.get("price") if a.get("price") is not None else 0)
        except (TypeError, ValueError):
            price = 0.0
        if price <= 0 or _attraction_locked(state, str(a.get("name") or "")):
            continue
        candidates.append(a)
    candidates.sort(key=lambda a: (-float(a.get("price") or 0), str(a.get("name") or ""), str(a.get("id") or "")))
    chosen: list[dict[str, Any]] = []
    saved = 0.0
    for a in candidates:
        if saved >= over:
            break
        chosen.append(a)
        saved += float(a.get("price") or 0)
    if not chosen or saved + 1e-9 < over:
        return {"status": "no_change",
                "summary": (f"Could not find enough optional paid attractions to cover the {currency} {over:.0f} overage. "
                            "Try changing the hotel or car, or raise the budget."),
                "over": round(over, 2), "savings": round(saved, 2)}
    ops: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    for a in chosen:
        aid = a.get("id") or ""
        name = str(a.get("name") or "Attraction")
        price = float(a.get("price") or 0)
        ops.append({"op": "remove_attraction", "itemId": str(aid), "value": {"id": aid, "name": name}})
        changes.append({"kind": "attraction", "before": f"{name} ({currency} {price:.0f})",
                        "after": "Removed optional paid stop", "deltaMoney": -price})
    new_all_in = round(float(summary.get("allIn") or 0) - saved, 2)
    new_remaining = round(float(summary.get("totalBudget") or 0) - new_all_in, 2)
    why = (f"Removed {len(chosen)} optional paid attraction(s) saving {currency} {saved:.0f} to bring the plan "
           f"from {currency} {over:.0f} over budget to {currency} {new_remaining:.0f} remaining. "
           "Locked or booked stops are not touched.")
    patch = {
        "id": uuid.uuid4().hex, "tripId": state.get("id", ""),
        "label": "Trim optional paid stops to fit budget", "source": "optimizer",
        "ops": ops, "changes": changes, "why": why, "summary": why,
        "warnings": ["Prices are estimates; check current prices before booking."],
        "deltas": {"money": round(-saved, 2), "time": 0, "walkingKm": 0},
    }
    return {"status": "proposal", "proposal": patch, "summary": why, "why": why, "changes": changes,
            "over": round(over, 2), "savings": round(saved, 2), "newAllIn": new_all_in,
            "newRemaining": new_remaining, "currency": currency}


def preview_route(trip_id: str, day_index: int) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    res = build_day_route_proposal(state, int(day_index))
    if res.get("status") == "proposal":
        prev = patch_engine.preview_patch(trip_id, res["proposal"])
        res["preview"] = prev.get("diff", {})
    return res


def preview_budget(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    res = build_budget_proposal(state)
    if res.get("status") == "proposal":
        prev = patch_engine.preview_patch(trip_id, res["proposal"])
        res["preview"] = prev.get("diff", {})
    return res
