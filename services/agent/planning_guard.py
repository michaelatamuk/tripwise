"""Deterministic proactive planning guardrails for wizard option steps 3–7 (M2.1b).

Pure function over the draft planning state: no DB writes, no network, no model.
Returns at most two visible advisories with deterministic dismiss keys.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

from services import clock
from services.errors import TripWiseError

SCHEMA_VERSION = "1.0"
VALID_STEPS = ("destinations", "flights", "hotels", "car", "attractions", "itinerary")
SEVERITY_ORDER = {"warning": 0, "tip": 1}
MAX_VISIBLE = 2


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        n = float(value)
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None


def _pick_money(item: Any, *, nights: int | None = None, days: int | None = None,
                travelers: int = 1) -> float | None:
    if not isinstance(item, dict):
        return None
    for key in ("total", "totalPrice", "priceTotal", "amount"):
        n = _num(item.get(key))
        if n is not None and key != "price":
            return n
    per_night = _num(item.get("pricePerNight") or item.get("nightlyPrice"))
    if per_night is not None and nights:
        return round(per_night * nights, 2)
    per_day = _num(item.get("pricePerDay") or item.get("dailyPrice"))
    if per_day is not None and days:
        return round(per_day * days, 2)
    price = _num(item.get("price"))
    if price is not None:
        if item.get("perPerson") or item.get("perPersonPrice"):
            return round(price * max(1, travelers), 2)
        return price
    return None


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _dismiss_key(step: str, rule_id: str, material: Any) -> str:
    key = f"{step}:{rule_id}:{_canonical(material)}"
    return "dis_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


def _advisory(step: str, rule_id: str, *, severity: str, title: str, message: str,
              material: Any, source_type: str = "estimate", action: dict[str, Any] | None = None,
              evidence_label: str = "Estimate from selections") -> dict[str, Any]:
    return {
        "id": "adv_" + rule_id,
        "ruleId": rule_id,
        "severity": severity,
        "title": title,
        "message": message,
        "sourceType": source_type,
        "evidenceLabel": evidence_label,
        "action": action,
        "dismissKey": _dismiss_key(step, rule_id, material),
    }


def advisories_for_draft(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise TripWiseError("Request body must be an object", code="invalid_request", status_code=422)
    step = str(payload.get("step") or "").strip().lower()
    if step not in VALID_STEPS:
        raise TripWiseError("Unknown planning step", code="invalid_request", status_code=422,
                            details={"allowed": list(VALID_STEPS)})
    draft = payload.get("draft")
    if not isinstance(draft, dict):
        raise TripWiseError("draft must be an object", code="invalid_request", status_code=422)
    dismissed_raw = payload.get("dismissed") if isinstance(payload.get("dismissed"), list) else []
    dismissed = {str(x) for x in dismissed_raw[:200] if isinstance(x, str)}

    date_from = _parse_date(draft.get("dateFrom"))
    date_to = _parse_date(draft.get("dateTo"))
    nights = None
    days = None
    if date_from and date_to and date_to >= date_from:
        nights = max(1, (date_to - date_from).days)
        days = (date_to - date_from).days + 1
    itinerary_days = ((draft.get("itinerary") or {}).get("days") if isinstance(draft.get("itinerary"), dict) else None) or []
    if not days and itinerary_days:
        days = len(itinerary_days)
        nights = max(1, days - 1)
    days = days or 1
    nights = nights or 1
    travelers = draft.get("travelers") if isinstance(draft.get("travelers"), dict) else {}
    traveler_count = max(1, int(_num(travelers.get("adults")) or 1) + int(_num(travelers.get("children")) or 0))
    budget = draft.get("budget") if isinstance(draft.get("budget"), dict) else {}
    total_budget = _num(budget.get("total"))
    currency = str(budget.get("currency") or draft.get("currency") or "USD").upper()[:8]
    selections = draft.get("selections") if isinstance(draft.get("selections"), dict) else {}

    advisories: list[dict[str, Any]] = []

    # ── Budget guard (estimate from current selections) ──────────────────────
    parts: list[tuple[str, float]] = []
    for key, item in (("flight", selections.get("flight")), ("hotel", selections.get("hotel")), ("car", selections.get("car"))):
        cost = _pick_money(item, nights=nights, days=days, travelers=traveler_count)
        if cost is not None:
            parts.append((key, round(cost, 2)))
    attractions = selections.get("attractions") if isinstance(selections.get("attractions"), list) else []
    attr_costs = []
    for idx, item in enumerate(attractions):
        cost = _pick_money(item, nights=nights, days=days, travelers=traveler_count)
        if cost is not None:
            attr_costs.append((f"attraction:{item.get('id', idx) if isinstance(item, dict) else idx}", round(cost, 2)))
    parts.extend(attr_costs)
    estimated = round(sum(v for _, v in parts), 2)
    if total_budget is not None and total_budget > 0 and parts and estimated > total_budget:
        over = round(estimated - total_budget, 2)
        material = {"budget": total_budget, "currency": currency, "parts": sorted(parts)}
        advisories.append(_advisory(
            step, "budget_over", severity="warning",
            title="Selections go over budget",
            message=f"Selected options add up to about {currency} {estimated:,.0f}, which is {currency} {over:,.0f} over your {currency} {total_budget:,.0f} budget.",
            material=material, source_type="estimate",
            action={"kind": "find_cheaper", "label": "Find cheaper options"},
        ))

    # ── Date / hotel nights sanity ──────────────────────────────────────────
    hotel = selections.get("hotel") if isinstance(selections.get("hotel"), dict) else {}
    if hotel:
        h_nights = _num(hotel.get("nights"))
        h_in = _parse_date(hotel.get("checkIn") or hotel.get("check_in"))
        h_out = _parse_date(hotel.get("checkOut") or hotel.get("check_out"))
        mismatches = []
        if h_nights is not None and date_from and date_to and int(h_nights) != nights:
            mismatches.append(f"hotel is for {int(h_nights)} night(s), trip is {nights}")
        if h_in and date_from and h_in != date_from:
            mismatches.append(f"check-in {h_in.isoformat()} vs trip start {date_from.isoformat()}")
        if h_out and date_to and h_out != date_to:
            mismatches.append(f"check-out {h_out.isoformat()} vs trip end {date_to.isoformat()}")
        if mismatches:
            material = {"from": draft.get("dateFrom"), "to": draft.get("dateTo"),
                        "nights": hotel.get("nights"), "checkIn": hotel.get("checkIn"), "checkOut": hotel.get("checkOut")}
            advisories.append(_advisory(
                step, "hotel_nights", severity="warning",
                title="Dates don't line up",
                message="Dates don't match: " + "; ".join(mismatches) + ".",
                material=material, source_type="estimate",
                action={"kind": "open_step", "step": "hotels", "label": "Review stay"},
            ))

    # ── Pace / too many attractions for available days ──────────────────────
    if len(attractions) > max(2, days * 2):
        over_by = len(attractions) - days * 2
        material = {"days": days, "attractions": [a.get("id") or a.get("name") if isinstance(a, dict) else a for a in attractions]}
        advisories.append(_advisory(
            step, "pace_attractions", severity="warning" if len(attractions) > days * 3 else "tip",
            title="A lot to fit into your days",
            message=f"You picked {len(attractions)} attractions for {days} day(s) — that is {over_by} more than a comfortable 2 per day." if over_by > 0 else f"You picked {len(attractions)} attractions for {days} day(s).",
            material=material, source_type="estimate",
            action={"kind": "open_step", "step": "attractions", "label": "Review attractions"},
        ))

    # ── Filtering: dismissal key + severity ordering + max 2 visible ────────
    active = [a for a in advisories if a["dismissKey"] not in dismissed]
    order = {rule: i for i, rule in enumerate(("budget_over", "hotel_nights", "pace_attractions"))}
    active.sort(key=lambda a: (SEVERITY_ORDER.get(a["severity"], 9), order.get(a["ruleId"], 99)))
    visible = active[:MAX_VISIBLE]
    return {
        "schemaVersion": SCHEMA_VERSION,
        "step": step,
        "advisories": visible,
        "hiddenCount": max(0, len(active) - len(visible)),
        "totalActive": len(active),
        "generatedAt": clock.iso(),
    }
