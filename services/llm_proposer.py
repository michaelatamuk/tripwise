"""Optional LLM proposer for Re-plan Copilot.

The model only *proposes* a structured patch. Every proposal is validated by
the deterministic Patch Engine (schema, locks, budget, dates) before it can
reach the user; any error, timeout, missing API key or invalid patch silently
falls back to TripWise's deterministic intents.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import uuid
from typing import Any

SYSTEM_PROMPT = """You are TripWise's Re-plan Copilot proposer.
You receive the current trip state as JSON and a user request. Propose a minimal,
destination-aware edit as STRICT JSON only (no markdown, no prose):
{"label": "short title", "summary": "one sentence", "ops": [ ... ], "changes": [{"before": "...", "after": "...", "deltaMoney": 0}]}

Allowed ops:
- {"op":"update_item","itemId":"...","fields":{"activity":"...","time":"HH:MM","endTime":"HH:MM","location":"...","cost":0,"tags":[],"notes":"..."}}
- {"op":"remove_item","itemId":"..."}
- {"op":"add_item","dayIndex":0,"value":{"id":"new-id","time":"HH:MM","endTime":"HH:MM","activity":"...","location":"...","cost":0,"kind":"sight","tags":[],"notes":""}}
- {"op":"update_budget","fields":{"onsite":0,"city_tax":0}}
- {"op":"swap_hotel","fields":{"name":"...","neighborhood":"...","pricePerNight":0,"nights":0,"total":0,"roomType":"..."}}
- {"op":"update_car","fields":{"pricePerDay":0,"days":0}}
- {"op":"update_flight","fields":{"price":0,"returnDate":"YYYY-MM-DD"}}

Rules:
- Never change locked items, locked days, or locked hotel/flight/car selections.
- Keep times valid HH:MM, costs >= 0, and stay in the trip's destination (do not inject other cities' landmarks).
- Prefer 1-3 ops. Return JSON only."""


def available() -> bool:
    if os.environ.get("TRIPWISE_DISABLE_LLM_PROPOSER", "").strip().lower() in ("1", "true", "yes", "on"):
        return False
    try:
        from services.openjiuwen_service import _resolve_api_key
        return bool(_resolve_api_key())
    except Exception:
        return False


def model_name() -> str:
    try:
        from config import settings
        return settings.openjiuwen_model or "model"
    except Exception:
        return "model"


def _compact_state(state: dict[str, Any]) -> dict[str, Any]:
    days = []
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        days.append({
            "dayIndex": di, "date": day.get("date"), "title": day.get("title"),
            "startTime": day.get("startTime"),
            "items": [{
                "id": it.get("id"), "time": it.get("time"), "endTime": it.get("endTime"),
                "activity": it.get("activity"), "location": it.get("location"),
                "cost": it.get("cost"), "kind": it.get("kind"),
                "tags": it.get("tags") or [], "notes": it.get("notes") or "",
                "locked": bool(it.get("locked")),
            } for it in day.get("items") or []],
        })
    sel = state.get("selections") or {}
    return {
        "title": state.get("title"), "origin": state.get("origin"),
        "destination": state.get("destination"), "dateFrom": state.get("dateFrom"),
        "dateTo": state.get("dateTo"), "travelers": state.get("travelers"),
        "budget": state.get("budget"), "locks": state.get("locks"),
        "selections": {k: sel.get(k) for k in ("flight", "hotel", "car", "attractions") if sel.get(k)},
        "days": days,
    }


def _lang_clause(language: str | None) -> str:
    lang = str(language or "en").strip().lower()
    names = {"ru": "Russian", "he": "Hebrew", "zh": "Simplified Chinese"}
    if lang in names:
        return (f" Write all user-facing text values (label, summary, changes descriptions) in {names[lang]}."
                " Keep JSON keys and op names in English.")
    return ""


def _parse_json(text: str) -> Any:
    if not text:
        return None
    try:
        from utils.json_parser import extract_json
        parsed = extract_json(str(text))
        return parsed
    except Exception:
        return None


async def _call_model(system_prompt: str, user_message: str) -> str:
    from services.openjiuwen_service import call_openjiuwen
    return await call_openjiuwen(system_prompt, user_message, "replan_proposer")


async def propose_scenario(state: dict[str, Any], existing_labels: list[str] | None = None,
                            timeout_sec: float = 20.0, language: str = "en") -> dict[str, Any] | None:
    """Optional AI alternative scenario for Scenario Compare (validated by Patch Engine)."""
    system = (
        "You are TripWise's Scenario proposer. Given a trip state and existing scenario names, propose ONE distinct "
        "alternative scenario as strict JSON: {\"label\":\"...\",\"summary\":\"...\",\"ops\":[...],\"changes\":[...]}. "
        "Use allowed plan ops (update_budget, update_item, swap_hotel, update_car, add_item, remove_item). Never touch "
        "locked items/days or locked hotel/flight/car. Keep the trip's destination. Return JSON only."
    )
    user = "Existing scenarios: " + json.dumps(existing_labels or [], ensure_ascii=False) + "\n\nTrip state:\n" + json.dumps(_compact_state(state), ensure_ascii=False)
    try:
        text = await asyncio.wait_for(_call_model(system + _lang_clause(language), user), timeout=timeout_sec)
    except Exception:
        return None
    obj = _parse_json(text)
    if not isinstance(obj, dict):
        return None
    ops = obj.get("ops")
    if not isinstance(ops, list) or not ops or len(ops) > 20:
        return None
    label = str(obj.get("label") or "AI alternative")[:80]
    return {
        "id": uuid.uuid4().hex, "tripId": str(state.get("id") or ""), "label": label, "source": "ai",
        "ops": ops, "changes": obj.get("changes") if isinstance(obj.get("changes"), list) else [],
        "summary": str(obj.get("summary") or label)[:240],
    }


async def propose_review_fix(state: dict[str, Any], finding: dict[str, Any], timeout_sec: float = 20.0,
                             language: str = "en") -> dict[str, Any] | None:
    """Optional AI alternative fix for a Review Board finding (validated by Patch Engine)."""
    if not finding:
        return None
    system = (
        "You are TripWise's Review Board fix proposer. Given a trip state and one finding, return ONLY strict JSON "
        "for a minimal safe fix: {\"label\":\"...\",\"summary\":\"...\",\"ops\":[...],\"changes\":[...]}. "
        "Use the same allowed ops as the Re-plan proposer; never touch locked items/days or locked hotel/flight/car. "
        "Keep the trip's destination. Return JSON only."
    )
    user = "Finding:\n" + json.dumps(finding, ensure_ascii=False) + "\n\nTrip state:\n" + json.dumps(_compact_state(state), ensure_ascii=False)
    try:
        text = await asyncio.wait_for(_call_model(system + _lang_clause(language), user), timeout=timeout_sec)
    except Exception:
        return None
    obj = _parse_json(text)
    if not isinstance(obj, dict):
        return None
    ops = obj.get("ops")
    if not isinstance(ops, list) or not ops or len(ops) > 20:
        return None
    label = str(obj.get("label") or f"AI fix for {finding.get('title', 'finding')}")[:120]
    return {
        "id": uuid.uuid4().hex, "tripId": str(state.get("id") or ""), "label": label,
        "source": "ai", "ops": ops,
        "changes": obj.get("changes") if isinstance(obj.get("changes"), list) else [],
        "summary": str(obj.get("summary") or label)[:240],
    }


async def propose_replan_patch(state: dict[str, Any], instruction: str, timeout_sec: float = 25.0,
                               language: str = "en") -> dict[str, Any] | None:
    """Ask the model for a patch proposal. Returns None on any failure."""
    if not instruction or not str(instruction).strip():
        return None
    user_message = (
        "Current trip state (JSON):\n" + json.dumps(_compact_state(state), ensure_ascii=False)
        + "\n\nUser request: " + str(instruction).strip()
    )
    try:
        text = await asyncio.wait_for(_call_model(SYSTEM_PROMPT + _lang_clause(language), user_message), timeout=timeout_sec)
    except Exception:
        return None
    obj = _parse_json(text)
    if not isinstance(obj, dict):
        return None
    ops = obj.get("ops")
    if not isinstance(ops, list) or not ops or len(ops) > 20:
        return None
    changes = obj.get("changes")
    if not isinstance(changes, list):
        changes = []
    label = str(obj.get("label") or "AI-suggested change")[:120]
    summary = str(obj.get("summary") or label)[:240]
    return {
        "id": uuid.uuid4().hex,
        "tripId": str(state.get("id") or ""),
        "label": label,
        "source": "ai",
        "ops": ops,
        "changes": changes,
        "summary": summary,
    }
