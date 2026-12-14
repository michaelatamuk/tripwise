"""Tradeoff Interrupts — async decision registry (thread-safe), scripted gates and demo stream (Phase G)."""
from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from typing import Any, AsyncIterator

from services import clock, store
from services.errors import TripWiseError

MAX_GATES_PER_RUN = 2


class GateBudget:
    def __init__(self, limit: int = MAX_GATES_PER_RUN):
        self.limit = limit
        self.count = 0
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            if self.count >= self.limit:
                return False
            self.count += 1
            return True

    def try_take(self) -> bool:
        return self.allow()


class DecisionRegistry:
    def __init__(self):
        self._lock = threading.Lock()
        self._pending: dict[str, dict[str, Any]] = {}

    def create(self, trip_id: str, prompt: str, options: list[dict[str, Any]],
               timeout_sec: int = 30, default_option_id: str | None = None,
               patches: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
        if not options or len(options) < 2 or len(options) > 3:
            raise TripWiseError("Decision requires 2–3 options", code="invalid_schema", status_code=422)
        ids = [str(o.get("id")) for o in options]
        default = default_option_id or ids[0]
        if default not in ids:
            raise TripWiseError("defaultOptionId must be one of the options", code="invalid_schema", status_code=422)
        did = uuid.uuid4().hex
        ev = threading.Event()
        entry = {
            "id": did, "tripId": trip_id, "prompt": prompt,
            "options": options, "timeoutSec": int(timeout_sec),
            "defaultOptionId": default, "status": "pending",
            "choiceId": None, "createdAt": clock.iso(), "event": ev,
        }
        if isinstance(patches, dict) and patches:
            entry["_patches"] = patches
        with self._lock:
            self._pending[did] = entry
        return self._public(entry)

    def _apply_choice(self, entry: dict[str, Any], choice_id: str) -> dict[str, Any] | None:
        patches = entry.get("_patches") or {}
        patch = patches.get(choice_id)
        if not patch:
            return None
        try:
            from services import patch_engine
            res = patch_engine.apply_patch(entry["tripId"], patch)
            return {"status": "applied", "revisionSeq": res.get("revisionSeq"),
                    "summary": res.get("message") or patch.get("summary") or patch.get("label") or "Plan updated",
                    "patch": patch}
        except Exception as exc:
            return {"status": "failed", "error": getattr(exc, "message", None) or str(exc)}

    def resolve(self, decision_id: str, choice_id: str) -> dict[str, Any]:
        with self._lock:
            entry = self._pending.get(decision_id)
            if not entry:
                raise TripWiseError("Unknown decision", code="unknown_decision", status_code=404)
            if entry["status"] != "pending":
                raise TripWiseError("Decision already resolved", code="already_resolved", status_code=409,
                                    details={"status": entry["status"], "choiceId": entry["choiceId"]})
            valid = {str(o.get("id")) for o in entry["options"]}
            if choice_id not in valid:
                raise TripWiseError("Unknown choiceId", code="invalid_schema", status_code=422)
            entry["choiceId"] = choice_id
            entry["status"] = "resolved"
        applied = self._apply_choice(entry, choice_id)
        with self._lock:
            if applied is not None:
                entry["applied"] = applied
            entry["event"].set()
            return self._public(entry)

    def _public(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in entry.items() if k not in ("event", "_patches")}

    def get(self, decision_id: str) -> dict[str, Any] | None:
        with self._lock:
            e = self._pending.get(decision_id)
            return self._public(e) if e else None

    def list_pending(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._public(e) for e in self._pending.values() if e["status"] == "pending"]

    async def wait(self, decision_id: str) -> dict[str, Any]:
        with self._lock:
            entry = self._pending.get(decision_id)
            if not entry:
                raise TripWiseError("Unknown decision", code="unknown_decision", status_code=404)
            ev = entry["event"]
            timeout = int(entry["timeoutSec"])
        finished = await asyncio.to_thread(ev.wait, timeout)
        timed_out = False
        with self._lock:
            if not finished and entry["status"] == "pending":
                entry["choiceId"] = entry["defaultOptionId"]
                entry["status"] = "timed_out"
                timed_out = True
        if timed_out:
            applied = self._apply_choice(entry, entry["choiceId"])
            with self._lock:
                if applied is not None:
                    entry["applied"] = applied
                entry["event"].set()
        with self._lock:
            return self._public(entry)

    def cancel(self, decision_id: str) -> None:
        with self._lock:
            entry = self._pending.get(decision_id)
            if entry and entry["status"] == "pending":
                entry["status"] = "cancelled"
                entry["choiceId"] = None
                entry["event"].set()


registry = DecisionRegistry()


def scripted_gates(trip_id: str) -> list[dict[str, Any]]:
    try:
        state = store.get_trip_state(trip_id)
    except Exception:
        state = {}
    dest_raw = str(state.get("destination") or "").strip()
    dest = dest_raw.title() if dest_raw.islower() else (dest_raw or "your destination")
    blob = f"{state.get('destination', '')} {state.get('title', '')}".lower()
    is_barcelona = "barcelona" in blob or "costa brava" in blob
    if is_barcelona:
        gate2 = {
            "id": "gate-ticket-park", "tripId": trip_id,
            "prompt": "Timed Sagrada ticket ($104) or a free park morning?",
            "options": [
                {"id": "ticket-sagrada", "label": "Keep timed Sagrada ticket", "impacts": {"money": 104, "note": "Guaranteed entry"}},
                {"id": "free-park", "label": "Free park morning", "impacts": {"money": 0, "timeMin": 60, "note": "Saves $104"}},
            ],
            "timeoutSec": 20, "defaultOptionId": "ticket-sagrada",
        }
    else:
        gate2 = {
            "id": "gate-highlight-ticket", "tripId": trip_id,
            "prompt": f"Add a timed {dest} highlight ticket ($40) or keep a free old-town morning?",
            "options": [
                {"id": "ticket-highlight", "label": f"Keep timed {dest} highlight ticket", "impacts": {"money": 40, "note": "Guaranteed entry"}},
                {"id": "free-old-town", "label": "Free old-town morning", "impacts": {"money": 0, "timeMin": 60, "note": "Saves $40"}},
            ],
            "timeoutSec": 20, "defaultOptionId": "free-old-town",
        }
    return [
        {
            "id": "gate-flight-budget", "tripId": trip_id,
            "prompt": f"Nonstop flights to {dest} save ~5 hours but cost $240 more — which tradeoff do you prefer?",
            "options": [
                {"id": "nonstop-trim-hotel", "label": "Nonstop + trim hotel", "impacts": {"money": 240, "timeMin": -300, "note": "Needs hotel trims to stay near budget"}},
                {"id": "one-stop-keep-hotel", "label": "1-stop + keep hotel", "impacts": {"money": 0, "timeMin": 300, "note": "Keeps budget and hotel"}},
                {"id": "raise-budget", "label": "Raise budget by $240", "impacts": {"money": 240, "timeMin": -300, "note": "Explicit budget override"}},
            ],
            "timeoutSec": 20, "defaultOptionId": "one-stop-keep-hotel",
        },
        gate2,
    ]


def _free_stop_patch(state: dict[str, Any], trip_id: str, gate_id: str) -> dict[str, Any] | None:
    onsite_old = float((state.get("budget") or {}).get("onsite") or 0)
    dest = str(state.get("destination") or "your destination").strip() or "your destination"
    if gate_id == "gate-ticket-park":
        label, hints = "Tradeoff: free park morning", ["park güell", "park guell", "park"]
        replacement = "Free park morning (no timed ticket)"
        note = "Free park morning chosen instead of a timed park ticket."
        before, after = "Timed park ticket", "Free park morning"
    else:
        label, hints = f"Tradeoff: free {dest} morning", ["old town", "walking tour", "city walk", "cathedral"]
        replacement = f"Free {dest} old-town morning"
        note = f"Free {dest} old-town morning chosen instead of a paid highlight ticket."
        before, after = "Paid highlight ticket", "Free old-town morning"
    savings = 40.0
    ops: list[dict[str, Any]] = []
    chosen = None
    for day in (state.get("itinerary") or {}).get("days") or []:
        for it in day.get("items") or []:
            if it.get("locked"):
                continue
            text = f"{it.get('activity', '')} {it.get('location', '')}".lower()
            if any(h in text for h in hints):
                chosen = it
                ops.append({"op": "update_item", "itemId": it.get("id"), "fields": {
                    "activity": replacement, "cost": 0, "tags": ["outdoor", "free", "walking"], "notes": note,
                }})
                break
        if chosen:
            break
    if not ops and onsite_old < savings:
        return None
    if onsite_old >= savings:
        ops.append({"op": "update_budget", "fields": {"onsite": round(onsite_old - savings, 2), "notes": note}})
    return {
        "id": uuid.uuid4().hex, "tripId": trip_id, "label": label, "source": "decision",
        "summary": f"{replacement} (−${savings:.0f})", "ops": ops,
        "changes": [{"before": before, "after": after, "deltaMoney": -savings}],
    }


def build_gate_patches(state: dict[str, Any], trip_id: str, gate_id: str) -> dict[str, dict[str, Any]]:
    """Scoped Patch Engine proposals for tradeoff choices (only choices that change the plan)."""
    patches: dict[str, dict[str, Any]] = {}
    if gate_id == "gate-flight-budget":
        from services import replan_service
        hotel_patch, _ = replan_service.build_deterministic_patch(state, "swap hotel")
        if hotel_patch:
            hotel = (state.get("selections") or {}).get("hotel") or {}
            new_h = ((hotel_patch.get("ops") or [{}])[0]).get("fields") or {}
            delta = 0.0
            try:
                delta = round((float(new_h.get("pricePerNight") or hotel.get("pricePerNight") or 0)
                               - float(hotel.get("pricePerNight") or 0))
                              * float(new_h.get("nights") or hotel.get("nights") or 1), 2)
            except Exception:
                pass
            patches["nonstop-trim-hotel"] = {
                **hotel_patch, "id": uuid.uuid4().hex, "tripId": trip_id, "source": "decision",
                "label": "Tradeoff: nonstop + trim hotel",
                "summary": f"Nonstop flights chosen; trimmed hotel to {new_h.get('name') or 'a cheaper stay'}",
                "changes": [{"before": hotel.get("name") or "Current hotel",
                             "after": new_h.get("name") or "Trimmed hotel", "deltaMoney": delta}],
            }
        total = float((state.get("budget") or {}).get("total") or 0)
        if total > 0:
            patches["raise-budget"] = {
                "id": uuid.uuid4().hex, "tripId": trip_id, "source": "decision",
                "label": "Tradeoff: raise budget by $240",
                "summary": "Raise the trip budget by $240 for nonstop flights",
                "ops": [{"op": "update_budget", "fields": {
                    "total": round(total + 240, 2),
                    "notes": "Budget raised by $240 for nonstop flights (Tradeoff choice).",
                }}],
                "changes": [{"before": f"${total:.0f} budget", "after": f"${total + 240:.0f} budget", "deltaMoney": 0}],
            }
    elif gate_id in ("gate-ticket-park", "gate-highlight-ticket"):
        patch = _free_stop_patch(state, trip_id, gate_id)
        if patch:
            patches["free-park" if gate_id == "gate-ticket-park" else "free-old-town"] = patch
    return patches


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def stream_decision_demo(trip_id: str, gates_limit: int = 2) -> AsyncIterator[str]:
    store.init_db()
    store.get_trip_state(trip_id)
    budget = GateBudget(min(MAX_GATES_PER_RUN, max(1, int(gates_limit))))
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    decisions = []
    yield evt("step", name="Tradeoff gates", status="running")
    for gate in scripted_gates(trip_id):
        if not budget.try_take():
            break
        gate_key = gate["id"]
        patches = build_gate_patches(store.get_trip_state(trip_id), trip_id, gate_key)
        req = registry.create(trip_id, gate["prompt"], gate["options"], gate["timeoutSec"], gate["defaultOptionId"], patches=patches)
        gate["id"] = req["id"]
        yield evt("decision.request", **req)
        result = await registry.wait(req["id"])
        decisions.append({"id": req["id"], "prompt": gate["prompt"], "choiceId": result.get("choiceId"),
                          "status": result.get("status"), "applied": result.get("applied")})
        yield evt("decision.resolved", id=req["id"], choiceId=result.get("choiceId"), status=result.get("status"),
                  label=next((o["label"] for o in gate["options"] if o["id"] == result.get("choiceId")), ""),
                  applied=result.get("applied"))
    yield evt("step", name="Tradeoff gates", status="done")
    yield evt("decisions", decisions=decisions, maxGates=MAX_GATES_PER_RUN)
    yield evt("done", status="decisions_complete")
