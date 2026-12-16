"""TW 4.1a post-trip debrief + approval-only learning loop.

Deterministic debrief from saved trip state and logged spending. Suggested
preference memories are never written directly: creating a memory proposal goes
through `memory_proposal` approval/undo lifecycle. Safe local-first, no model
key required.
"""
from __future__ import annotations

from typing import Any

from services import clock, memory_service, spend_service, store
from services.errors import TripWiseError
from services.agent import evidence as evidence_service
from services.agent import proposals as proposal_service


def plural(n: int, singular: str, plural_word: str | None = None) -> str:
    n = int(n or 0)
    return f"{n} {singular if n == 1 else (plural_word or singular + 's')}"


def _trip_is_past(state: dict[str, Any]) -> bool:
    date_to = str(state.get("dateTo") or "")[:10]
    if not date_to:
        return False
    today = clock.iso()[:10]
    return date_to < today


def _suggestions(state: dict[str, Any], spend: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    pref = state.get("preferences") or {}
    budget_total = float(spend.get("budgetTotal") or (state.get("budget") or {}).get("total") or 0)
    actual = float(spend.get("actual") or 0)
    planned = float(spend.get("plannedAllIn") or 0)
    if budget_total > 0 and actual > 0 and actual > planned:
        out.append({
            "key": "post_trip_budget_buffer",
            "value": "Plan a small daily buffer — logged spending exceeded the planned estimate on the last trip",
            "reason": f"Logged expenses ${actual:.0f} exceeded planned ${planned:.0f}.",
            "confidence": 0.75,
        })
    pace = str(pref.get("pace") or "").lower()
    if pace in ("relaxed", "balanced", "packed"):
        out.append({
            "key": "preferred_pace",
            "value": f"Preferred trip pace: {pace}",
            "reason": f"Derived from the saved trip preference pace={pace}.",
            "confidence": 0.7,
        })
    dietary_raw = pref.get("dietary")
    if isinstance(dietary_raw, (list, tuple)):
        dietary = ", ".join(str(x).strip() for x in dietary_raw if str(x).strip())
    elif isinstance(dietary_raw, dict):
        dietary = ", ".join(str(v).strip() for v in dietary_raw.values() if str(v).strip())
    else:
        dietary = str(dietary_raw or "").strip()
    if dietary:
        out.append({
            "key": "dietary_preference",
            "value": f"Dietary preference: {dietary[:120]}",
            "reason": "Derived from the saved trip preferences.",
            "confidence": 0.8,
        })
    if not out:
        out.append({
            "key": "post_trip_review_reminder",
            "value": "Review the plan-vs-actual budget after each trip",
            "reason": "Generic post-trip debrief suggestion; no strong pattern was detected.",
            "confidence": 0.55,
        })
    # Avoid suggesting something already saved and enabled.
    existing = {(m.get("key"), m.get("value")) for m in memory_service.list_memories() if m.get("enabled")}
    return [s for s in out if (s["key"], s["value"]) not in existing]


def build_debrief(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    spend = spend_service.budget_summary(trip_id)
    expenses = spend_service.list_expenses(trip_id)
    days = (state.get("itinerary") or {}).get("days") or []
    items_count = sum(len(d.get("items") or []) for d in days)
    bookings = [b for b in (state.get("bookings") or []) if b.get("status") == "confirmed"]
    actual = float(spend.get("actual") or 0)
    planned = float(spend.get("plannedAllIn") or 0)
    by_cat = spend.get("byCategory") or {}
    top_cat = max(by_cat.items(), key=lambda kv: kv[1])[0] if by_cat else None
    is_past = _trip_is_past(state)
    highlights: list[str] = []
    if is_past:
        if spend.get("budgetTotal"):
            if actual <= float(spend["budgetTotal"]):
                highlights.append(f"Logged spending (${actual:.0f}) stayed within the budget (${float(spend['budgetTotal']):.0f}).")
            else:
                highlights.append(f"Logged spending (${actual:.0f}) exceeded the budget (${float(spend['budgetTotal']):.0f}).")
        if planned > 0:
            highlights.append(f"Planned all-in estimate was ${planned:.0f}; logged actual was ${actual:.0f}.")
        if items_count:
            highlights.append(f"{plural(items_count, 'itinerary item')} across {plural(len(days), 'day')}.")
        if top_cat:
            highlights.append(f"Largest logged expense category: {top_cat} (${float(by_cat[top_cat]):.0f}).")
    else:
        # Upcoming-trip preview: no post-trip spending claims ("$0 stayed within budget").
        if planned > 0:
            highlights.append(f"Planned all-in estimate is ${planned:.0f}; no spending has been logged yet.")
        if items_count:
            highlights.append(f"{plural(items_count, 'itinerary item')} planned across {plural(len(days), 'day')}.")
        if bookings:
            highlights.append(f"{plural(len(bookings), 'booking reference')} saved for this trip.")
        highlights.append("This is a preview — post-trip spend insights become available after the trip.")
    suggestions = _suggestions(state, spend) if is_past or actual > 0 else []
    return {
        "tripId": trip_id,
        "title": state.get("title") or "Trip",
        "destination": state.get("destination") or "",
        "dateFrom": state.get("dateFrom") or "",
        "dateTo": state.get("dateTo") or "",
        "isPast": is_past,
        "generatedAt": clock.iso(),
        "daysCount": len(days),
        "itemsCount": items_count,
        "bookingsCount": len(bookings),
        "expensesCount": len(expenses),
        "spend": {
            "currency": state.get("currency") or "USD",
            "budgetTotal": float(spend.get("budgetTotal") or 0),
            "plannedAllIn": planned,
            "actual": actual,
            "remaining": float(spend.get("remaining") or 0),
            "byCategory": by_cat,
        },
        "highlights": highlights,
        "suggestions": suggestions,
        "note": ("Deterministic preview from saved trip data. Post-trip spend insights appear after the trip; nothing is saved to Travel Memory without your approval."
                 if not is_past else
                 "Deterministic debrief from saved trip data. Suggestions become pending memory proposals and change nothing until you approve them."),
    }


def _find_suggestion(trip_id: str, key: str) -> dict[str, Any]:
    debrief = build_debrief(trip_id)
    suggestion = next((s for s in debrief["suggestions"] if s["key"] == key), None)
    if not suggestion:
        raise TripWiseError("Suggestion not found or already saved", code="not_found", status_code=404)
    return suggestion


def create_memory_proposal(trip_id: str, key: str, *, actor: str | None = None,
                           auth_mode: str | None = None, run_id: str | None = None) -> dict[str, Any]:
    """Create a pending memory_proposal for a debrief suggestion (approval-only)."""
    store.init_db()
    suggestion = _find_suggestion(trip_id, str(key or "").strip())
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    ev = evidence_service.mint_evidence(
        trip_id, provider="post_trip_debrief", source_type="official",
        label="Post-trip debrief suggestion", value=f"{suggestion['key']}: {suggestion['value']}"[:500],
        method="deterministic_debrief", raw={"key": suggestion["key"], "reason": suggestion["reason"],
                                             "confidence": suggestion["confidence"]},
        run_id=run_id,
    )
    patch = {
        "label": f"Remember from trip debrief: {suggestion['key']}",
        "summary": f"Save \"{suggestion['value']}\" as an opt-in travel memory after your approval.",
        "memory": {"key": suggestion["key"], "value": suggestion["value"], "confidence": suggestion["confidence"]},
        "ops": [],
    }
    prop = proposal_service.create_proposal(
        trip_id, patch=patch, kind="memory_proposal", evidence_ids=[ev["id"]],
        base_revision_seq=current_seq, actor=actor, auth_mode=auth_mode, run_id=run_id,
        title=f"Remember: {suggestion['value'][:80]}", summary=patch["summary"],
    )
    return {"proposal": prop, "suggestion": suggestion}
