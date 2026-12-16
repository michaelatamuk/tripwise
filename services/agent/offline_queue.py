"""TW 4.0 M4.4 offline local queue replay (idempotent, local captures only).

Supported replayable captures: day transit notes, expense drafts and watch-event
dismissals. External actions (booking/payment/messages/agent approvals) are never
accepted here. Each successful item is recorded in `agent_watch_state` under an
`offline_queue:<itemId>` marker so replays are idempotent.
"""
from __future__ import annotations

import json
import math
from typing import Any

from services import spend_service, store, today_service, watch_service
from services.errors import TripWiseError
from services.agent import watch_state as watch_state_service

SCHEMA_VERSION = "1.0"
MAX_ITEMS = 100
MAX_ITEM_BYTES = 20_000
ALLOWED_TYPES = ("transit_note", "note", "expense_draft", "watch_dismiss")
FORBIDDEN_HINTS = ("book", "pay", "checkout", "purchase", "send", "email", "message",
                   "approve", "apply", "delete", "share", "cancel", "agent")


def _marker_key(item_id: str) -> str:
    return f"offline_queue:{item_id}"


def _invalid(message: str, code: str = "invalid_request") -> TripWiseError:
    return TripWiseError(message, code=code, status_code=422)


def _valid_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    clean = value.strip()
    if not clean or len(clean) > 128:
        return None
    if any(not (c.isalnum() or c in "._:-") for c in clean):
        return None
    return clean


def _sync_item(trip_id: str, kind: str, payload: dict[str, Any], created_at: Any) -> dict[str, Any]:
    if kind in ("transit_note", "note"):
        day_index = payload.get("dayIndex")
        if isinstance(day_index, bool) or not isinstance(day_index, int):
            raise _invalid("dayIndex must be a whole number", "invalid_offline_item")
        note = payload.get("note")
        if not isinstance(note, str):
            raise _invalid("note must be text", "invalid_offline_item")
        today_service.set_transit_note(trip_id, day_index, note[:500])
        return {"dayIndex": day_index, "note": note.strip()[:500]}
    if kind == "expense_draft":
        if isinstance(payload.get("text"), str) and payload["text"].strip():
            res = spend_service.quick_add(trip_id, payload["text"].strip()[:300],
                                          spent_at=payload.get("spentAt"))
            return {"expenses": res.get("expenses") or []}
        raw_amount = payload.get("amount")
        if isinstance(raw_amount, bool):
            raise _invalid("amount must be a number", "invalid_offline_item")
        try:
            amount = float(raw_amount)
        except (TypeError, ValueError):
            raise _invalid("amount must be a number", "invalid_offline_item")
        if not math.isfinite(amount) or amount < 0:
            raise _invalid("amount must be a non-negative number", "invalid_offline_item")
        row = spend_service.add_expense(
            trip_id, amount, str(payload.get("currency") or "USD"),
            str(payload.get("category") or "other")[:40],
            str(payload.get("note") or "")[:500],
            spent_at=payload.get("spentAt"),
            paid_by=str(payload.get("paidBy") or ""),
            split_with=payload.get("splitWith") if isinstance(payload.get("splitWith"), list) else [],
        )
        return {"expenses": [row]}
    if kind == "watch_dismiss":
        event_id = payload.get("eventId")
        if not isinstance(event_id, str) or not event_id.strip():
            raise _invalid("eventId is required", "invalid_offline_item")
        ev = watch_service.dismiss_event(trip_id, event_id.strip())
        return {"eventId": ev["id"], "status": ev["status"]}
    raise _invalid("This offline item type is not supported", "unsupported_offline_item")


def replay_offline_queue(trip_id: str, items: Any) -> dict[str, Any]:
    """Replay queued local captures idempotently; never executes external actions."""
    store.init_db()
    store.get_trip_state(trip_id)
    if not isinstance(items, list):
        raise _invalid("items must be a list")
    if len(items) > MAX_ITEMS:
        raise _invalid("Offline queue is limited to 100 items per replay", "offline_queue_too_large")
    results: list[dict[str, Any]] = []
    counts = {"synced": 0, "duplicate": 0, "failed": 0}
    for raw in items:
        if not isinstance(raw, dict):
            counts["failed"] += 1
            results.append({"id": None, "status": "failed",
                            "error": {"code": "invalid_offline_item", "message": "Queue item must be an object"}})
            continue
        item_id = _valid_id(raw.get("id"))
        if not item_id:
            counts["failed"] += 1
            results.append({"id": raw.get("id"), "status": "failed",
                            "error": {"code": "invalid_offline_item", "message": "A valid item id is required"}})
            continue
        kind = str(raw.get("type") or "").strip().lower()
        payload = raw.get("payload") if isinstance(raw.get("payload"), dict) else {}
        try:
            if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_ITEM_BYTES:
                raise _invalid("Queue item payload is too large", "offline_item_too_large")
        except TripWiseError as exc:
            counts["failed"] += 1
            results.append({"id": item_id, "type": kind, "status": "failed",
                            "error": {"code": exc.code, "message": exc.message}})
            continue
        if kind not in ALLOWED_TYPES:
            hint = any(h in kind for h in FORBIDDEN_HINTS)
            counts["failed"] += 1
            results.append({
                "id": item_id, "type": kind, "status": "failed",
                "error": {"code": "unsupported_offline_item",
                          "message": ("External actions are never queued offline." if hint
                                      else "This offline item type is not supported.")},
            })
            continue
        marker_key = _marker_key(item_id)
        existing = watch_state_service.get_watch_state(trip_id, marker_key)
        if existing and existing.get("lastValue", {}).get("status") == "synced":
            counts["duplicate"] += 1
            results.append({"id": item_id, "type": kind, "status": "synced", "duplicate": True,
                            "result": existing["lastValue"].get("result") or {}})
            continue
        try:
            result = _sync_item(trip_id, kind, payload, raw.get("createdAt"))
            record = {"status": "synced", "type": kind, "result": result,
                      "clientCreatedAt": raw.get("createdAt")}
            watch_state_service.upsert_watch_state(trip_id, marker_key, last_value=record)
            counts["synced"] += 1
            results.append({"id": item_id, "type": kind, "status": "synced",
                            "duplicate": False, "result": result})
        except TripWiseError as exc:
            counts["failed"] += 1
            results.append({"id": item_id, "type": kind, "status": "failed",
                            "error": {"code": exc.code, "message": exc.message}})
        except Exception as exc:  # pragma: no cover - defensive
            counts["failed"] += 1
            results.append({"id": item_id, "type": kind, "status": "failed",
                            "error": {"code": "offline_replay_failed", "message": str(exc)[:200]}})
    return {"schemaVersion": SCHEMA_VERSION, "tripId": trip_id, "counts": counts,
            "results": results, "pending": []}
