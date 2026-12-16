"""Agent mission storage and dispatch (TW 4.0 M1.5/M1.7 start)."""
from __future__ import annotations

import json
import os
import uuid
from datetime import timedelta
from typing import Any

from services import clock, store
from services.errors import NotFoundError, TripWiseError
from services.agent import config as agent_config, events as events_service, workflows

KINDS = (
    "plan_trip", "edit_trip", "watch_weather", "watch_trip_event",
    "today_briefing", "reflow_day", "calendar_update", "memory_proposal",
    "group_consensus", "post_trip_debrief",
)
DEFAULT_LIMITS = {"maxSteps": 6, "maxToolCalls": 8, "maxSeconds": 30, "maxModelCalls": 1}
DEFAULT_SCHEDULE = {"mode": "manual", "everySeconds": None}
DEFAULT_TITLES = {
    "plan_trip": "Plan this trip",
    "edit_trip": "Edit trip",
    "watch_weather": "Watch weather",
    "watch_trip_event": "Watch trip events",
    "today_briefing": "Day briefing",
    "reflow_day": "Re-plan a day",
    "calendar_update": "Update calendar",
    "memory_proposal": "Suggest a travel memory",
    "group_consensus": "Summarize group choices",
    "post_trip_debrief": "Post-trip debrief",
}


def _uid() -> str:
    return "msn_" + uuid.uuid4().hex[:20]


def _row_to_mission(row: Any) -> dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "id": row["id"],
        "tripId": row["trip_id"],
        "kind": row["kind"],
        "title": row["title"],
        "status": row["status"],
        "goal": json.loads(row["goal_json"] or "{}"),
        "schedule": json.loads(row["schedule_json"] or "{}"),
        "budget": json.loads(row["budget_json"] or "{}"),
        "createdBy": row["created_by"],
        "createdAuthMode": row["created_auth_mode"],
        "lastRunAt": row["last_run_at"],
        "nextRunAt": row["next_run_at"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _get_row(mission_id: str):
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM agent_missions WHERE id=?", (mission_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        raise NotFoundError("Mission not found")
    return row


def get_mission(mission_id: str) -> dict[str, Any]:
    return _row_to_mission(_get_row(mission_id))


def list_missions(trip_id: str) -> list[dict[str, Any]]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM agent_missions WHERE trip_id=? ORDER BY created_at DESC", (trip_id,)).fetchall()
    finally:
        conn.close()
    return [_row_to_mission(r) for r in rows]


def _capability_for(kind: str, enabled: bool, auth_mode: str) -> dict[str, Any]:
    caps = agent_config.build_capabilities(enabled, auth_mode)["capabilities"]
    return caps.get(kind) or {"state": "disabled", "reason": "Unknown mission kind", "reasonKey": "agent.reason.unknownKind"}


def create_mission(trip_id: str, *, kind: str, goal: dict[str, Any] | None = None,
                   title: str | None = None, schedule: dict[str, Any] | None = None,
                   budget: dict[str, Any] | None = None,
                   actor: str | None = None, auth_mode: str | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    if kind not in KINDS:
        raise TripWiseError("Unknown mission kind", code="invalid_request", status_code=422)
    mode = auth_mode or "local_anonymous"
    enabled = agent_config.agent_enabled_for(mode)
    cap = _capability_for(kind, enabled, mode)
    if cap.get("state") not in ("enabled", "sample_only", "enabled_setup", "shadow"):
        raise TripWiseError(cap.get("reason") or "This mission is not available here.",
                            code="capability_unavailable", status_code=409,
                            details={"kind": kind, "reasonKey": cap.get("reasonKey"), "reason": cap.get("reason")})
    schedule = schedule if isinstance(schedule, dict) else dict(DEFAULT_SCHEDULE)
    if schedule.get("mode") not in (None, "manual", "while_open", "interval"):
        raise TripWiseError("schedule.mode must be manual, while_open or interval", code="invalid_request", status_code=422)
    if schedule.get("everySeconds") is not None:
        if isinstance(schedule.get("everySeconds"), bool) or not isinstance(schedule.get("everySeconds"), int) or schedule["everySeconds"] < 300:
            raise TripWiseError("schedule.everySeconds must be at least 300", code="invalid_request", status_code=422)
    merged_budget = dict(DEFAULT_LIMITS)
    if isinstance(budget, dict):
        for key in DEFAULT_LIMITS:
            if key in budget and budget[key] is not None:
                if isinstance(budget[key], bool) or not isinstance(budget[key], int):
                    raise TripWiseError(f"budget.{key} must be a whole number", code="invalid_request", status_code=422)
                merged_budget[key] = max(0, budget[key])
    goal = goal if isinstance(goal, dict) else {}
    title = (title or DEFAULT_TITLES[kind]).strip()[:160] or DEFAULT_TITLES[kind]
    mission_id = _uid()
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_missions(id, trip_id, kind, title, status, goal_json, schedule_json, budget_json, "
            "created_by, created_auth_mode, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (mission_id, trip_id, kind, title, "active", json.dumps(goal, ensure_ascii=False),
             json.dumps(schedule, ensure_ascii=False), json.dumps(merged_budget, ensure_ascii=False),
             actor, mode, now, now),
        )
        row = conn.execute("SELECT * FROM agent_missions WHERE id=?", (mission_id,)).fetchone()
    out = _row_to_mission(row)
    try:
        events_service.append_event(trip_id, "mission.updated", {
            "missionId": mission_id, "status": "active", "action": "created",
            "title": out["title"], "kind": out["kind"],
        })
    except Exception:
        pass
    return out


def delete_mission(mission_id: str, *, actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _get_row(mission_id)
    mission = _row_to_mission(row)
    with store.tx() as conn:
        conn.execute("DELETE FROM agent_missions WHERE id=?", (mission_id,))
    try:
        events_service.append_event(mission["tripId"], "mission.updated", {
            "missionId": mission_id, "status": "deleted", "action": "deleted",
            "title": mission["title"], "kind": mission["kind"],
        })
    except Exception:
        pass
    return {"deleted": True, "id": mission_id, "missionId": mission_id, "title": mission["title"]}


def update_mission(mission_id: str, *, status: str | None = None, title: str | None = None,
                   actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _get_row(mission_id)
    mission = _row_to_mission(row)
    if status is None and title is None:
        raise TripWiseError("Provide status or title to update", code="invalid_request", status_code=422)
    if status is not None and status not in ("active", "paused"):
        raise TripWiseError("status must be active or paused", code="invalid_request", status_code=422)
    clean_title = None
    if title is not None:
        clean_title = str(title).strip()[:160]
        if not clean_title:
            raise TripWiseError("title cannot be empty", code="invalid_request", status_code=422)
    now_dt = clock.now()
    now = clock.iso(now_dt)
    next_run_at = mission.get("nextRunAt")
    new_status = status or mission["status"]
    if status == "paused":
        next_run_at = None
    elif status == "active" and mission["status"] != "active":
        schedule = mission.get("schedule") or {}
        mode = schedule.get("mode")
        try:
            every = int(schedule.get("everySeconds") or 0)
        except (TypeError, ValueError):
            every = 0
        next_run_at = clock.iso(now_dt + timedelta(seconds=every)) if mode in ("while_open", "interval") and every >= 300 else None
    with store.tx() as conn:
        conn.execute(
            "UPDATE agent_missions SET status=?, title=?, next_run_at=?, updated_by=?, updated_at=? WHERE id=?",
            (new_status, clean_title or mission["title"], next_run_at, actor, now, mission_id),
        )
        row = conn.execute("SELECT * FROM agent_missions WHERE id=?", (mission_id,)).fetchone()
    out = _row_to_mission(row)
    prev_status = mission["status"]
    if out["status"] == "paused" and prev_status != "paused":
        action = "paused"
    elif out["status"] == "active" and prev_status != "active":
        action = "resumed"
    else:
        action = "updated"
    try:
        events_service.append_event(mission["tripId"], "mission.updated", {
            "missionId": mission_id, "status": out["status"], "action": action,
            "title": out["title"], "kind": out["kind"], "nextRunAt": out["nextRunAt"],
        })
    except Exception:
        pass
    return out


def _daily_run_limit() -> int:
    try:
        return max(1, int(os.environ.get("TRIPWISE_AGENT_RUNS_PER_DAY", "100")))
    except (TypeError, ValueError):
        return 100


def _runs_today(trip_id: str) -> int:
    now = clock.now()
    day_start = clock.iso(now.replace(hour=0, minute=0, second=0, microsecond=0))
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM agent_runs WHERE trip_id=? AND started_at >= ?",
            (trip_id, day_start),
        ).fetchone()
    finally:
        conn.close()
    return int(row["c"] or 0)


def run_mission(mission_id: str, *, actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _get_row(mission_id)
    mission = _row_to_mission(row)
    trip_id = mission["tripId"]
    kind = mission["kind"]
    goal = mission.get("goal") or {}
    limit = _daily_run_limit()
    used = _runs_today(trip_id)
    if used >= limit:
        raise TripWiseError("Daily agent run quota reached for this trip. Try again tomorrow.",
                            code="quota_exceeded", status_code=429,
                            details={"limit": limit, "used": used, "scope": "trip_runs_per_day"})
    common = {"actor": actor, "auth_mode": mission.get("createdAuthMode"), "mission_id": mission_id}
    if kind == "edit_trip":
        instruction = str(goal.get("instruction") or goal.get("text") or "").strip()
        if not instruction:
            raise TripWiseError("Mission goal needs an instruction", code="invalid_request", status_code=422)
        res = workflows.run_edit_trip(trip_id, instruction, **common)
    elif kind == "watch_weather":
        threshold = float(goal.get("threshold") if goal.get("threshold") is not None else 0.4)
        day_index = goal.get("dayIndex")
        res = workflows.run_watch_weather(trip_id, threshold=threshold,
                                          day_index=int(day_index) if day_index is not None else None,
                                          force=bool(goal.get("force")), **common)
    elif kind == "today_briefing":
        res = workflows.run_today_briefing(trip_id, demo_day=goal.get("demoDay"),
                                           demo_time=goal.get("demoTime"), **common)
    elif kind == "plan_trip":
        text = str(goal.get("text") or goal.get("instruction") or "").strip()
        end_to_end = bool(goal.get("endToEnd") or goal.get("fullPlan") or goal.get("mode") == "end_to_end")
        force_sample = True if (goal.get("forceSample") or goal.get("mode") == "sample") else None
        res = workflows.run_plan_trip(
            trip_id, text=text, end_to_end=end_to_end,
            language=str(goal.get("language") or "en"), force_sample=force_sample, **common)
    elif kind == "reflow_day":
        day_index = goal.get("dayIndex")
        if day_index is None:
            raise TripWiseError("Mission goal needs dayIndex", code="invalid_request", status_code=422)
        reason = str(goal.get("reason") or "rain")
        delay_min = goal.get("delayMin")
        res = workflows.run_reflow_day(
            trip_id, day_index=int(day_index), reason=reason,
            instruction=str(goal.get("instruction") or ""),
            delay_min=int(delay_min) if delay_min is not None else None, **common,
        )
    elif kind == "calendar_update":
        res = workflows.run_calendar_update(trip_id, match_id=goal.get("matchId"), **common)
    elif kind == "watch_trip_event":
        res = workflows.run_watch_trip_event(trip_id, event=goal, **common)
    elif kind == "memory_proposal":
        res = workflows.run_memory_proposal(
            trip_id, key=goal.get("key"), value=goal.get("value"),
            text=str(goal.get("text") or goal.get("instruction") or ""), **common,
        )
    elif kind == "group_consensus":
        res = workflows.run_group_consensus(
            trip_id, option_ref=goal.get("optionRef"), choice=goal.get("choice"), **common,
        )
    elif kind == "post_trip_debrief":
        res = workflows.run_post_trip_debrief(
            trip_id, key=goal.get("key"), suggest_memory=bool(goal.get("suggestMemory")), **common,
        )
    else:
        raise TripWiseError("This mission workflow is not available yet.", code="not_implemented", status_code=501)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("UPDATE agent_missions SET last_run_at=?, updated_at=? WHERE id=?", (now, now, mission_id))
        row = conn.execute("SELECT * FROM agent_missions WHERE id=?", (mission_id,)).fetchone()
    return {**res, "mission": _row_to_mission(row)}
