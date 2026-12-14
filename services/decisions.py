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
               timeout_sec: int = 30, default_option_id: str | None = None) -> dict[str, Any]:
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
        with self._lock:
            self._pending[did] = entry
        return {k: v for k, v in entry.items() if k != "event"}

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
            entry["event"].set()
            return self._public(entry)

    def _public(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in entry.items() if k != "event"}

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
        with self._lock:
            if not finished and entry["status"] == "pending":
                entry["choiceId"] = entry["defaultOptionId"]
                entry["status"] = "timed_out"
                entry["event"].set()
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
        req = registry.create(trip_id, gate["prompt"], gate["options"], gate["timeoutSec"], gate["defaultOptionId"])
        gate["id"] = req["id"]
        yield evt("decision.request", **req)
        result = await registry.wait(req["id"])
        decisions.append({"id": req["id"], "prompt": gate["prompt"], "choiceId": result.get("choiceId"), "status": result.get("status")})
        yield evt("decision.resolved", id=req["id"], choiceId=result.get("choiceId"), status=result.get("status"),
                  label=next((o["label"] for o in gate["options"] if o["id"] == result.get("choiceId")), ""))
    yield evt("step", name="Tradeoff gates", status="done")
    yield evt("decisions", decisions=decisions, maxGates=MAX_GATES_PER_RUN)
    yield evt("done", status="decisions_complete")
