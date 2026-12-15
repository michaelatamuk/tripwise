"""Deterministic agent mission workflows (TW 4.0 M1.5 start/cont)."""
from __future__ import annotations

import json
import time
import uuid
from datetime import timedelta
from typing import Any

from services import clock, replan_service, store, today_service, watch_service
from services.errors import TripWiseError
from services.agent import catalog, events as events_service, proposals as proposal_service
from services.agent import evidence as evidence_service

SCHEMA_VERSION = "1.0"


def _uid(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:20]


def _start_run(trip_id: str, workflow: str, *, trigger: str = "manual", mode: str = "sample",
               actor: str | None = None, auth_mode: str | None = None,
               mission_id: str | None = None) -> str:
    run_id = _uid("run_")
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_runs(id, mission_id, trip_id, actor_user_id, actor_role, auth_mode, trigger, status, "
            "workflow, mode, started_at, trace_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, mission_id, trip_id, actor, None, auth_mode, trigger, "running", workflow, mode, now,
             json.dumps({"workflowSteps": []})),
        )
    return run_id


def _finish_run(run_id: str, *, status: str, steps: int, tool_calls: int,
                error_code: str | None = None, error_message: str | None = None,
                trace_steps: list[dict[str, Any]] | None = None,
                extra_trace: dict[str, Any] | None = None) -> None:
    now = clock.iso()
    trace = {"schemaVersion": SCHEMA_VERSION, "workflowSteps": trace_steps or []}
    if extra_trace:
        trace.update(extra_trace)
    with store.tx() as conn:
        conn.execute(
            "UPDATE agent_runs SET status=?, finished_at=?, steps=?, tool_calls=?, error_code=?, error_message=?, "
            "trace_json=? WHERE id=?",
            (status, now, steps, tool_calls, error_code, error_message,
             json.dumps(trace, ensure_ascii=False), run_id),
        )


def get_run(run_id: str) -> dict[str, Any]:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        calls = conn.execute(
            "SELECT tool_name, permission, status, evidence_id, result_summary, duration_ms, created_at "
            "FROM agent_tool_calls WHERE run_id=? ORDER BY created_at", (run_id,),
        ).fetchall() if row else []
        proposals = conn.execute(
            "SELECT id, status, kind FROM agent_proposals WHERE run_id=? ORDER BY created_at", (run_id,),
        ).fetchall() if row else []
    finally:
        conn.close()
    if not row:
        raise TripWiseError("Run not found", code="not_found", status_code=404)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "runId": row["id"],
        "missionId": row["mission_id"],
        "tripId": row["trip_id"],
        "workflow": row["workflow"],
        "status": row["status"],
        "mode": row["mode"],
        "startedAt": row["started_at"],
        "finishedAt": row["finished_at"],
        "steps": row["steps"],
        "toolCalls": row["tool_calls"],
        "tokensIn": row["tokens_in"],
        "tokensOut": row["tokens_out"],
        "costUsd": row["cost_usd"],
        "costReported": bool(row["cost_reported"]),
        "error": ({"code": row["error_code"], "message": row["error_message"]}
                  if row["error_code"] or row["error_message"] else None),
        "toolCallsList": [
            {"tool": c["tool_name"], "permission": c["permission"], "status": c["status"],
             "evidenceId": c["evidence_id"], "summary": c["result_summary"], "durationMs": c["duration_ms"]}
            for c in calls
        ],
        "result": {"proposalIds": [p["id"] for p in proposals],
                   "noProposalReason": json.loads(row["trace_json"] or "{}").get("noProposalReason")},
        "trace": json.loads(row["trace_json"] or "{}"),
    }


def _emit(trip_id: str, event_type: str, payload: dict[str, Any]) -> None:
    try:
        events_service.append_event(trip_id, event_type, payload)
    except Exception:
        pass


def run_edit_trip(trip_id: str, instruction: str, *, base_revision_seq: int | None = None,
                  actor: str | None = None, auth_mode: str | None = None,
                  mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic edit_trip workflow: instruction -> patch preview -> verified proposal."""
    store.init_db()
    if not isinstance(instruction, str) or not instruction.strip():
        raise TripWiseError("Tell the agent what to change.", code="invalid_request", status_code=422)
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    if base_revision_seq is not None and int(base_revision_seq) != current_seq:
        raise TripWiseError("The trip changed since this command started", code="stale_proposal",
                            status_code=409, details={"currentRevisionSeq": current_seq})
    run_id = _start_run(trip_id, "edit_trip_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    started = time.perf_counter()
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        patch, notes = replan_service.build_deterministic_patch(state_no_seq, instruction)
        trace_steps.append({"step": "build_patch", "found": bool(patch), "notes": notes or []})
        if not patch:
            reason = " ".join(notes).strip() if notes else "This deterministic command is not supported without a model."
            _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="plan_edit", base_revision_seq=current_seq,
            mission_id=mission_id, run_id=run_id, actor=actor, auth_mode=auth_mode,
        )
        trace_steps.append({"step": "propose_patch", "proposalId": prop["id"]})
        extra = {"elapsedMs": int((time.perf_counter() - started) * 1000)}
        if prop.get("deduped"):
            extra["deduped"] = True
        _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps, extra_trace=extra)
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop}
    except TripWiseError as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code=exc.code, error_message=exc.message, trace_steps=trace_steps)
        _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": exc.code})
        raise
    except Exception as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code="internal_error", error_message=str(exc), trace_steps=trace_steps)
        _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": "internal_error"})
        raise TripWiseError("The agent could not finish this change. Nothing was modified.",
                            code="internal_error", status_code=500) from exc


def run_watch_weather(trip_id: str, *, threshold: float = 0.4, day_index: int | None = None,
                      actor: str | None = None, auth_mode: str | None = None,
                      mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic weather watch: live forecast -> rainy outdoor day -> verified reflow proposal."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    run_id = _start_run(trip_id, "watch_weather_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        weather = catalog.call_tool(trip_id, "get_weather", run_id=run_id)
        trace_steps.append({"step": "get_weather", "available": weather.get("available")})
        if not weather.get("available"):
            reason = f"Live forecast unavailable: {weather.get('reason') or 'unknown'}"
            _finish_run(run_id, status="done", steps=1, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        forecast = weather.get("data") or {}
        days = forecast.get("days") or []
        rainy = [d for d in days if float(d.get("precipProbability") or 0) >= float(threshold)]
        if not rainy:
            reason = f"No day with rain probability ≥ {int(threshold * 100)}% in the forecast window."
            _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        itinerary_days = (state.get("itinerary") or {}).get("days") or []
        by_date = {d.get("date"): i for i, d in enumerate(itinerary_days)}
        target_day = None
        target_index = None
        for d in rainy:
            if d.get("date") in by_date:
                di = by_date[d["date"]]
                if day_index is not None and di != int(day_index):
                    continue
                target_day = d
                target_index = di
                break
        if target_day is None:
            reason = "Rain risk is in the forecast, but no matching itinerary day was found in that window."
            _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        day_obj = itinerary_days[target_index]
        outdoor = any(
            "outdoor" in (it.get("tags") or [])
            for it in (day_obj.get("items") or [])
        )
        if not outdoor:
            reason = f"Day {target_index + 1} is indoors already; no reflow needed for rain."
            _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        patch, why = today_service.build_day_replan_patch(state_no_seq, target_index, "rain")
        trace_steps.append({"step": "build_day_reflow", "dayIndex": target_index, "found": bool(patch), "why": why})
        if not patch:
            reason = why or "No safe rain reflow is available for that day."
            _finish_run(run_id, status="done", steps=3, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        evidence_ids = [e["id"] for e in (weather.get("evidence") or [])]
        title = f"Rain likely on Day {target_index + 1} — swap outdoor stop indoors"
        summary = f"Day {target_index + 1} ({day_obj.get('date')}) has {int(round(float(target_day.get('precipProbability') or 0) * 100))}% rain probability; propose an indoor alternative."
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="day_reflow", evidence_ids=evidence_ids,
            base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
            actor=actor, auth_mode=auth_mode, title=title, summary=summary,
        )
        trace_steps.append({"step": "propose_reflow", "proposalId": prop["id"]})
        _finish_run(run_id, status="done", steps=3, tool_calls=1, trace_steps=trace_steps)
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "rainDay": target_day.get("date")}
    except TripWiseError as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code=exc.code, error_message=exc.message, trace_steps=trace_steps)
        _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": exc.code})
        raise
    except Exception as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code="internal_error", error_message=str(exc), trace_steps=trace_steps)
        _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": "internal_error"})
        raise TripWiseError("The weather watch could not finish. Nothing was modified.",
                            code="internal_error", status_code=500) from exc


def run_today_briefing(trip_id: str, *, demo_day: int | None = None, demo_time: str | None = None,
                       actor: str | None = None, auth_mode: str | None = None,
                       mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic read-only Today briefing (no model, no mutation)."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    run_id = _start_run(trip_id, "today_briefing_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        today = today_service.get_today(trip_id, demo_day=demo_day, demo_time=demo_time)
        trace_steps.append({"step": "read_today", "ok": True})
        next_item = today.get("next") or {}
        now_item = today.get("now") or {}
        briefing = {
            "tripId": trip_id,
            "dayNumber": today.get("dayNumber"),
            "date": today.get("dateLocal"),
            "title": today.get("dayTitle"),
            "next": {"time": next_item.get("time"), "activity": next_item.get("activity"),
                     "location": next_item.get("location"), "status": next_item.get("status")} if next_item else None,
            "now": {"time": now_item.get("time"), "activity": now_item.get("activity")} if now_item else None,
            "remainingBudget": today.get("remainingBudget"),
            "budgetTotal": today.get("budgetTotal"),
            "bookingCodes": today.get("bookingCodes") or [],
            "weatherSummary": today.get("weatherSummary") or {},
            "transitNote": today.get("transitNote") or "",
            "legs": today.get("legs") or [],
        }
        _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                    extra_trace={"briefing": briefing})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
        return {"status": "briefing", "briefing": briefing, "run": get_run(run_id)}
    except TripWiseError as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code=exc.code, error_message=exc.message, trace_steps=trace_steps)
        raise
    except Exception as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code="internal_error", error_message=str(exc), trace_steps=trace_steps)
        raise TripWiseError("Could not build the Today briefing.", code="internal_error", status_code=500) from exc
