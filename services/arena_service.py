"""Plan Arena — replay benchmark fixture, scorecard, merge via Patch Engine (Phase C3)."""
from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator

from services import clock, eval_service, patch_engine, store
from services.errors import PatchError, TripWiseError


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


def load_arena_runs(trip_id: str | None = None) -> dict[str, Any]:
    deep = eval_service.load_fixture("arena_deep_run.json")
    quick = eval_service.load_fixture("arena_quick_run.json")
    if trip_id:
        deep["tripId"] = trip_id
        quick["tripId"] = trip_id
    scorecard = {
        "deep": {
            "elapsedMs": deep.get("elapsedMs"), "tokens": (deep.get("tokensIn") or 0) + (deep.get("tokensOut") or 0) if deep.get("tokensReported") else None,
            "costUsd": deep.get("costUsd") if deep.get("costReported") else None,
            "tokensReported": deep.get("tokensReported", False),
            "criticRevisions": deep.get("criticRevisions", 0),
            "constraintsMet": deep.get("constraintsMet", {}),
        },
        "quick": {
            "elapsedMs": quick.get("elapsedMs"), "tokens": None,
            "costUsd": quick.get("costUsd") if quick.get("costReported") else None,
            "tokensReported": quick.get("tokensReported", False),
            "criticRevisions": quick.get("criticRevisions", 0),
            "constraintsMet": quick.get("constraintsMet", {}),
        },
    }
    deep_win = "Deep Planning caught the budget/schedule issues with a critic revision; Quick Planning was faster but missed budget and schedule constraints."
    return {"runs": [deep, quick], "scorecard": scorecard, "deepWin": deep_win,
            "source": "replayed", "label": "Replayed benchmark"}


async def stream_arena(trip_id: str | None = None) -> AsyncIterator[str]:
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    yield evt("step", name="Running Quick and Deep benchmark", status="running")
    await asyncio.sleep(0.01)
    for idx, w in enumerate(eval_service.build_sample_workflow()):
        yield evt("workflow", **w)
    arena = load_arena_runs(trip_id)
    # Keep metrics honest: fixture tokens only when tokensReported.
    yield evt("step", name="Running Quick and Deep benchmark", status="done")
    yield evt("arena", **arena)
    yield evt("done", status="arena_ready")


def merge_arena(trip_id: str, pick_by_day: dict[str, Any], base_run_id: str | None = None,
                base_revision_seq: int | None = None, legacy_snapshot: dict | None = None) -> dict[str, Any]:
    """Merge chosen days from replay runs through Patch Engine.

    Canonical demo: choosing Deep for Day 2 (index 1) applies the Deep schedule fix
    (Park Güell 12:00–13:30, lunch 14:00–15:00, beach 16:00–18:00). Other days keep base.
    """
    if not isinstance(pick_by_day, dict):
        raise TripWiseError("pickByDay must be an object", code="invalid_schema", status_code=422)
    state = store.get_trip_state(trip_id)
    ops: list[dict[str, Any]] = []
    applied_days: list[str] = []
    for key, pick in pick_by_day.items():
        try:
            di = int(key)
        except Exception:
            continue
        source = pick.get("source") if isinstance(pick, dict) else str(pick)
        if di == 1 and source == "deep":
            items = {i.get("id"): i for i in (state.get("itinerary", {}).get("days", [{}] * 2)[1].get("items") or [])}
            if "d2-park" in items and not (items["d2-park"].get("time") == "12:00" and items["d2-park"].get("endTime") == "13:30"):
                ops.extend([
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-park", "fields": {"time": "12:00", "endTime": "13:30", "durationMin": 90}},
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-lunch", "fields": {"time": "14:00", "endTime": "15:00", "durationMin": 60}},
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-beach", "fields": {"time": "16:00", "endTime": "18:00", "durationMin": 120}},
                ])
                applied_days.append("1:deep")
    if not ops:
        raise PatchError("No mergeable differences for the selected days", code="noop")
    patch = {
        "id": "arena-merge", "tripId": trip_id, "label": "Merge Plan Arena days",
        "source": "scenario", "ops": ops,
        "changes": [{"kind": "day", "before": "Quick schedule (conflict)", "after": "Deep schedule merged (Day 2 fixed)"}],
        "summary": "Merge Deep Planning fix for Day 2",
    }
    res = patch_engine.apply_patch(trip_id, patch, base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
    res["appliedDays"] = applied_days
    res["baseRunId"] = base_run_id
    return res
