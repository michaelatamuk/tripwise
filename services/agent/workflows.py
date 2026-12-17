"""Deterministic agent mission workflows (TW 4.0 M1.5 start/cont)."""
from __future__ import annotations

import json
import time
import uuid
from datetime import timedelta
from typing import Any

from services import (
    calendar_service, checker, clock, group_negotiation_service, memory_service,
    post_trip_debrief, replan_service, store, today_service, watch_service,
)
from services.errors import TripWiseError
from services.agent import brief as brief_service
from services.agent import planning_draft
from services.agent import catalog, events as events_service, proposals as proposal_service
from services.agent import evidence as evidence_service, watch_state as watch_state_service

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
        if event_type in ("run.done", "run.failed") and payload.get("runId"):
            conn = store.connect()
            try:
                row = conn.execute(
                    "SELECT r.mission_id, m.title, m.kind FROM agent_runs r "
                    "LEFT JOIN agent_missions m ON m.id=r.mission_id WHERE r.id=?",
                    (payload["runId"],),
                ).fetchone()
            finally:
                conn.close()
            if row:
                if row["mission_id"]:
                    payload = {**payload, "missionId": row["mission_id"]}
                if row["title"]:
                    payload = {**payload, "missionTitle": row["title"]}
                if row["kind"]:
                    payload = {**payload, "missionKind": row["kind"]}
        events_service.append_event(trip_id, event_type, payload)
    except Exception:
        pass


def _patch_notes_reason(notes: Any, fallback: str) -> str:
    items = [str(n).strip() for n in (notes or []) if str(n).strip()]
    if not items:
        return fallback
    if len(items) > 1:
        return "I couldn't match that to a trip change.\nTry one of these commands:\n• " + "\n• ".join(x.rstrip(".") for x in items)
    return items[0]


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
            reason = _patch_notes_reason(notes, "This deterministic command is not supported without a model.")
            _finish_run(run_id, status="done", steps=2, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [], "missionKind": "edit_trip", "missionTitle": instruction.strip()[:120], "chat": mission_id is None})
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
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]], "missionKind": "edit_trip", "missionTitle": instruction.strip()[:120], "chat": mission_id is None})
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


WATCH_WEATHER_KEY = "weather_rain_v1"


def run_watch_weather(trip_id: str, *, threshold: float = 0.4, day_index: int | None = None,
                      force: bool = False,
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
        cooldown_until = None if force else watch_state_service.cooldown_remaining(trip_id, WATCH_WEATHER_KEY)
        if cooldown_until:
            trace_steps.append({"step": "cooldown", "until": cooldown_until})
            reason = f"Weather watch is cooling down until {cooldown_until}."
            return _no_proposal(trip_id, run_id, reason, trace_steps, 0)
        weather = catalog.call_tool(trip_id, "get_weather", run_id=run_id)
        trace_steps.append({"step": "get_weather", "available": weather.get("available")})
        if not weather.get("available"):
            raw_reason = str(weather.get("reason") or "unknown")
            hints = {
                "outside_forecast_window": "this trip is outside the 15-day live forecast window",
                "no_coordinates": "no coordinates are saved for this trip yet",
                "network_error": "the forecast service could not be reached — check the connection",
                "invalid_response": "the forecast provider returned malformed data",
            }
            reason = f"Live forecast unavailable: {hints.get(raw_reason, raw_reason)}."
            watch_state_service.upsert_watch_state(
                trip_id, WATCH_WEATHER_KEY, last_value={"status": "unavailable",
                                                        "reason": weather.get("reason")},
            )
            _finish_run(run_id, status="done", steps=1, tool_calls=1, trace_steps=trace_steps,
                        extra_trace={"noProposalReason": reason})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        forecast = weather.get("data") or {}
        days = forecast.get("days") or []
        rainy = [d for d in days if float(d.get("precipProbability") or 0) >= float(threshold)]
        if not rainy:
            reason = f"No day with rain probability ≥ {int(threshold * 100)}% in the forecast window."
            watch_state_service.upsert_watch_state(
                trip_id, WATCH_WEATHER_KEY, last_value={"status": "clear", "threshold": threshold},
            )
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
        watch_state_service.start_cooldown(
            trip_id, WATCH_WEATHER_KEY,
            value={"date": target_day.get("date"), "dayIndex": target_index,
                   "probability": target_day.get("precipProbability"), "proposalId": prop["id"]},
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
            "isToday": bool(today.get("isToday")),
            "tripPhase": today.get("tripPhase") or "",
            "tripStart": today.get("tripStart") or "",
            "demoClock": bool(today.get("demoClock")),
            "next": {"time": next_item.get("time"), "activity": next_item.get("activity"),
                     "location": next_item.get("location"), "status": next_item.get("status")} if next_item else None,
            "now": {"time": now_item.get("time"), "activity": now_item.get("activity")} if now_item else None,
            "remainingBudget": today.get("remainingBudget"),
            "budgetTotal": today.get("budgetTotal"),
            "bookingCodes": today.get("bookingCodes") or [],
            "weatherSummary": today.get("weatherSummary") or {},
            "transitNote": today.get("transitNote") or "",
            "legs": today.get("legs") or [],
            "alerts": [
                {"id": e.get("id"), "title": e.get("title"), "severity": e.get("severity"),
                 "source": (e.get("detail") or {}).get("source")}
                for e in watch_service.list_events(trip_id, "open")[:5]
            ],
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


def _fail_run(trip_id: str, run_id: str, trace_steps: list[dict[str, Any]], tool_calls: int,
              exc: Exception, fallback_message: str) -> None:
    if isinstance(exc, TripWiseError):
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=tool_calls,
                    error_code=exc.code, error_message=exc.message, trace_steps=trace_steps)
        _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": exc.code})
        raise exc
    _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=tool_calls,
                error_code="internal_error", error_message=str(exc), trace_steps=trace_steps)
    _emit(trip_id, "run.failed", {"runId": run_id, "status": "failed", "errorCode": "internal_error"})
    raise TripWiseError(fallback_message, code="internal_error", status_code=500) from exc


def _no_proposal(trip_id: str, run_id: str, reason: str, trace_steps: list[dict[str, Any]],
                 tool_calls: int) -> dict[str, Any]:
    _finish_run(run_id, status="done", steps=len(trace_steps) or 1, tool_calls=tool_calls,
                trace_steps=trace_steps, extra_trace={"noProposalReason": reason})
    _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": []})
    return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}


def run_plan_trip(trip_id: str, *, text: str = "", end_to_end: bool = False,
                  language: str = "en", force_sample: bool | None = None,
                  actor: str | None = None, auth_mode: str | None = None,
                  mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic sample-mode plan_trip: brief/goal -> planner draft proposal.

    With ``end_to_end=True`` it fills a complete draft over the existing
    destinations -> flights -> hotels -> car -> attractions -> itinerary planner
    data and returns one verified ``apply_plan`` proposal (still approval-only).
    """
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    run_id = _start_run(trip_id, "plan_trip_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        brief = brief_service.get_brief(trip_id)
        goal_text = (text or brief.get("goal") or "").strip()
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        if end_to_end:
            patch, draft = planning_draft.build_end_to_end_plan_patch(
                state_no_seq, text=text, brief=brief, language=language, force_sample=force_sample)
            trace_steps.append({"step": "plan_full_draft", "steps": 6, "found": bool(patch)})
            if not patch:
                reason = str(draft.get("reason") or "The planner draft is empty.")
                return _no_proposal(trip_id, run_id, reason, trace_steps, 1)
            source = "live_planner" if draft.get("source") == "live_planner" else "instant_preview"
            ev = evidence_service.mint_evidence(
                trip_id, provider=("model_planner" if source == "live_planner" else "deterministic_planner"),
                source_type="estimate",
                label="Trip draft",
                value=f"{draft.get('destination', '')}: {len(draft.get('itinerary', {}).get('days') or [])} day(s)",
                method=("live_model_planner_steps" if source == "live_planner" else "instant_preview_planner_steps"),
                raw={"destination": draft.get("destination"),
                     "summary": draft,
                     "source": source,
                     "steps": ["destinations", "flights", "hotels", "carrental", "attractions", "itinerary"]},
                run_id=run_id,
            )
            prop = proposal_service.create_proposal(
                trip_id, patch=patch, kind="plan_edit", evidence_ids=[ev["id"]],
                base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
                actor=actor, auth_mode=auth_mode, title="Plan full trip from brief",
            )
            trace_steps.append({"step": "propose_plan", "proposalId": prop["id"],
                                "endToEnd": True, "source": source})
            _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=1,
                        trace_steps=trace_steps,
                        extra_trace={"endToEnd": True, "source": source,
                                     "deduped": bool(prop.get("deduped"))})
            _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
            return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                    "draft": {**draft, "source": source}}
        patch, notes = replan_service.build_deterministic_patch(state_no_seq, goal_text)
        trace_steps.append({"step": "plan_from_brief", "hadText": bool(goal_text), "found": bool(patch)})
        if not patch:
            # If the brief carries a hard budget and the current selection is over it, use the
            # existing deterministic budget-trimming planner instead of inventing options.
            budget = brief.get("budget") or {}
            try:
                brief_total = float(budget.get("total") or 0)
            except (TypeError, ValueError):
                brief_total = 0.0
            estimate = float(checker.compute_budget_summary(state_no_seq).get("estimatedTotal") or 0)
            if brief_total > 0 and estimate > brief_total:
                patch, notes = replan_service.build_deterministic_patch(state_no_seq, "cut budget 15%")
                trace_steps.append({"step": "trim_to_brief_budget", "briefBudget": brief_total,
                                    "estimate": estimate, "found": bool(patch)})
        if not patch:
            reason = _patch_notes_reason(notes, "The trip already matches this brief; no change proposed.")
            return _no_proposal(trip_id, run_id, reason, trace_steps, 1)
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="plan_edit", base_revision_seq=current_seq,
            mission_id=mission_id, run_id=run_id, actor=actor, auth_mode=auth_mode,
            title="Plan trip from brief",
        )
        trace_steps.append({"step": "propose_plan", "proposalId": prop["id"]})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=1,
                    trace_steps=trace_steps, extra_trace={"deduped": bool(prop.get("deduped"))})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 1, exc, "The planning run could not finish. Nothing was modified.")


_REFLOW_REASON_ALIASES = {
    "rain": "rain", "weather": "rain",
    "delay": "delay", "flight_delay": "delay",
    "closed": "closed", "closure": "closed", "venue_closed": "closed",
    "tired": "skip_walking", "skip_walking": "skip_walking", "skip walking": "skip_walking",
    "cheaper": "cut_cost", "cut_cost": "cut_cost", "cut today's cost": "cut_cost",
}


def run_reflow_day(trip_id: str, *, day_index: int | None = None, reason: str = "rain",
                   instruction: str = "", delay_min: int | None = None,
                   actor: str | None = None, auth_mode: str | None = None,
                   mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic reflow_day: simulator/replan estimate -> verified day reflow proposal."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    if isinstance(day_index, bool) or not isinstance(day_index, int):
        raise TripWiseError("dayIndex must be a whole number", code="invalid_request", status_code=422)
    days = (state.get("itinerary") or {}).get("days") or []
    if day_index < 0 or day_index >= len(days):
        raise TripWiseError("dayIndex is outside this trip's itinerary", code="invalid_request", status_code=422)
    reason_norm = _REFLOW_REASON_ALIASES.get(str(reason or "").strip().lower())
    if not reason_norm:
        raise TripWiseError("reason must be rain, delay, closed, skip_walking or cut_cost",
                            code="invalid_request", status_code=422)
    run_id = _start_run(trip_id, "reflow_day_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        delay_value = delay_min
        if delay_value is None and reason_norm == "delay":
            delay_value = 90
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        patch, why = today_service.build_day_replan_patch(
            state_no_seq, day_index, reason_norm, instruction=instruction,
            delay_min=delay_value,
        )
        trace_steps.append({"step": "build_day_reflow", "dayIndex": day_index,
                            "reason": reason_norm, "found": bool(patch)})
        if not patch:
            return _no_proposal(trip_id, run_id,
                                why or "No safe reflow is available for that day.", trace_steps, 1)
        ev = evidence_service.mint_evidence(
            trip_id, provider="local_replan", source_type="estimate",
            label=f"Day {day_index + 1} reflow estimate ({reason_norm})",
            value=why, method="deterministic_replan",
            raw={"dayIndex": day_index, "reason": reason_norm, "delayMin": delay_value,
                 "date": (days[day_index] or {}).get("date")},
            run_id=run_id,
        )
        title = f"Re-plan Day {day_index + 1} ({reason_norm.replace('_', ' ')})"
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="day_reflow", evidence_ids=[ev["id"]],
            base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
            actor=actor, auth_mode=auth_mode, title=title, summary=why,
        )
        trace_steps.append({"step": "propose_reflow", "proposalId": prop["id"]})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=1,
                    trace_steps=trace_steps, extra_trace={"dayIndex": day_index, "reason": reason_norm})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "dayIndex": day_index, "reason": reason_norm}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 1, exc, "The day reflow could not finish. Nothing was modified.")


_CALENDAR_OP = {"hotel": "update_hotel", "flight": "update_flight", "car": "update_car"}


def run_calendar_update(trip_id: str, *, match_id: str | None = None, actor: str | None = None,
                        auth_mode: str | None = None, mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic calendar_update: pending calendar match -> verified timing patch proposal."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    run_id = _start_run(trip_id, "calendar_update_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        matches = calendar_service.list_matches(trip_id, "pending")
        match = next((m for m in matches if m["id"] == match_id), None) if match_id else (matches[0] if matches else None)
        trace_steps.append({"step": "read_calendar_matches", "pending": len(matches),
                            "selected": match["id"] if match else None})
        if not match:
            return _no_proposal(trip_id, run_id,
                                "No pending calendar match with a time change was found.", trace_steps, 1)
        ops: list[dict[str, Any]] = []
        for section, fields in (match.get("fields") or {}).items():
            op_name = _CALENDAR_OP.get(section)
            if op_name and isinstance(fields, dict) and fields:
                ops.append({"op": op_name, "fields": fields})
        if not ops:
            return _no_proposal(trip_id, run_id,
                                "That calendar match has no supported trip timing fields.", trace_steps, 1)
        ev = evidence_service.mint_evidence(
            trip_id, provider="local_calendar", source_type="official",
            label=f"Calendar match — {match.get('kind')}: {match.get('summary') or ''}".strip(),
            value=json.dumps(match.get("fields") or {}, ensure_ascii=False, sort_keys=True),
            method="calendar_match",
            raw={"matchId": match["id"], "kind": match.get("kind"),
                 "eventStart": match.get("eventStart"), "eventEnd": match.get("eventEnd"),
                 "current": match.get("current") or {}},
            run_id=run_id,
        )
        patch = {
            "id": uuid.uuid4().hex, "tripId": trip_id,
            "label": f"Calendar update — {match.get('kind')}",
            "source": "agent", "ops": ops, "warnings": [],
        }
        title = f"Update {match.get('kind')} times from calendar"
        summary = f"Calendar event \"{match.get('summary') or 'confirmed booking'}\" lists a different time than the trip."
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="calendar_update", evidence_ids=[ev["id"]],
            base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
            actor=actor, auth_mode=auth_mode, title=title, summary=summary,
        )
        watch_state_service.upsert_watch_state(
            trip_id, f"calendar_proposal:{prop['id']}",
            last_value={"matchId": match["id"], "proposalId": prop["id"], "kind": "calendar_update"},
        )
        trace_steps.append({"step": "propose_calendar_update", "proposalId": prop["id"],
                            "matchId": match["id"]})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=1,
                    trace_steps=trace_steps, extra_trace={"matchId": match["id"]})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "matchId": match["id"]}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 1, exc, "The calendar update could not finish. Nothing was modified.")


_BOOKING_OP = {"hotel": "update_hotel", "flight": "update_flight", "car": "update_car"}


def _run_booking_mismatch(trip_id: str, state: dict[str, Any], current_seq: int, goal: dict[str, Any],
                          run_id: str, trace_steps: list[dict[str, Any]], actor: str | None,
                          auth_mode: str | None, mission_id: str | None) -> dict[str, Any]:
    bookings_tool = catalog.call_tool(trip_id, "get_bookings", run_id=run_id)
    bookings = ((bookings_tool.get("data") or {}).get("bookings") or [])
    trace_steps.append({"step": "get_bookings", "bookings": len(bookings)})
    wanted = str(goal.get("bookingType") or goal.get("kind") or "").strip().lower()
    sel = state.get("selections") or {}
    mismatch = None
    for b in bookings:
        btype = str((b or {}).get("type") or "").strip().lower()
        if btype not in _BOOKING_OP or str((b or {}).get("status") or "") != "confirmed":
            continue
        if wanted and btype != wanted:
            continue
        confirmation = str(b.get("confirmation") or "").strip()
        if not confirmation:
            continue
        current = str((sel.get(btype) or {}).get("confirmation") or "").strip()
        if current != confirmation:
            mismatch = (b, btype, confirmation, current)
            break
    if not mismatch:
        return _no_proposal(trip_id, run_id,
                            "No confirmed booking confirmation mismatch was found.", trace_steps, 2)
    booking, btype, confirmation, current = mismatch
    ev = evidence_service.mint_evidence(
        trip_id, provider="booking_inbox", source_type="official",
        label=f"Booking confirmation — {btype}",
        value=f"{booking.get('provider') or btype}: {confirmation}"[:500],
        method="local_booking",
        raw={"bookingId": booking.get("id"), "type": btype, "provider": booking.get("provider"),
             "confirmation": confirmation, "previousConfirmation": current},
        run_id=run_id,
    )
    op_name = _BOOKING_OP[btype]
    patch = {
        "id": uuid.uuid4().hex, "tripId": trip_id,
        "label": f"Fix {btype} confirmation from booking inbox",
        "source": "agent", "ops": [{"op": op_name, "fields": {"confirmation": confirmation}}],
        "warnings": [],
    }
    title = f"Fix {btype} confirmation to match your booking"
    summary = (f"Your confirmed {btype} booking lists {confirmation}, "
               f"but the trip currently shows {current or 'no confirmation'}.")
    prop = proposal_service.create_proposal(
        trip_id, patch=patch, kind="booking_fix", evidence_ids=[ev["id"]],
        base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
        actor=actor, auth_mode=auth_mode, title=title, summary=summary,
    )
    trace_steps.append({"step": "propose_booking_fix", "proposalId": prop["id"], "bookingType": btype})
    _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=2, trace_steps=trace_steps)
    _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
    return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
            "bookingType": btype, "confirmation": confirmation}


def run_watch_trip_event(trip_id: str, *, event: dict[str, Any] | None = None,
                         actor: str | None = None, auth_mode: str | None = None,
                         mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic watch_trip_event: manual flight delay or manual trip event -> reflow proposal."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    goal = event if isinstance(event, dict) else {}
    run_id = _start_run(trip_id, "watch_trip_event_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        event_type = str(goal.get("eventType") or goal.get("type") or "flight_delay").strip().lower()
        if event_type in ("booking_mismatch", "booking_fix", "booking"):
            return _run_booking_mismatch(trip_id, state, current_seq, goal, run_id, trace_steps,
                                         actor, auth_mode, mission_id)
        days = (state.get("itinerary") or {}).get("days") or []
        raw_day = goal.get("dayIndex")
        day_index = 0 if raw_day is None else raw_day
        if isinstance(day_index, bool) or not isinstance(day_index, int) or day_index < 0 or day_index >= len(days):
            raise TripWiseError("dayIndex is outside this trip's itinerary", code="invalid_request", status_code=422)
        evidence_ids: list[str] = []
        reason_norm: str | None = None
        delay_value: int | None = None
        title = ""
        summary = ""
        if event_type in ("flight_delay", "flight", "delay"):
            flight = catalog.call_tool(trip_id, "get_flight_status", run_id=run_id)
            trace_steps.append({"step": "get_flight_status", "available": flight.get("available")})
            status = (flight.get("data") or {}) if flight.get("available") else {}
            if not flight.get("available"):
                return _no_proposal(trip_id, run_id,
                                    "No manual flight status is recorded yet; live tracking needs a provider.",
                                    trace_steps, 1)
            flight_state = str(status.get("status") or "").lower()
            delay = int(status.get("delayMin") or 0)
            if flight_state not in ("delayed", "cancelled") or delay <= 0:
                return _no_proposal(trip_id, run_id,
                                    "The recorded flight status shows no delay that needs a reflow.",
                                    trace_steps, 1)
            reason_norm = "delay"
            delay_value = delay
            evidence_ids = [e["id"] for e in (flight.get("evidence") or [])]
            title = f"Flight delayed {delay} min — re-plan Day {day_index + 1}"
            summary = f"Recorded flight status: {status.get('status')} +{delay} min. Shift arrival-day plans with a buffer."
        else:
            reason_norm = _REFLOW_REASON_ALIASES.get(str(goal.get("reason") or "").strip().lower())
            if not reason_norm:
                return _no_proposal(trip_id, run_id,
                                    "No manual trip event reason was provided (rain, delay, skip_walking or cut_cost).",
                                    trace_steps, 1)
            delay_value = goal.get("delayMin")
            description = str(goal.get("description") or goal.get("text") or f"Manual trip event: {reason_norm}")
            ev = evidence_service.mint_evidence(
                trip_id, provider="manual_user", source_type="official",
                label=f"Manual trip event — {reason_norm}",
                value=description[:500], method="manual_entry",
                raw={"eventType": event_type, "reason": reason_norm, "dayIndex": day_index,
                     "delayMin": delay_value},
                run_id=run_id,
            )
            evidence_ids = [ev["id"]]
            title = f"Manual event on Day {day_index + 1} — re-plan day"
            summary = description[:240]
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        patch, why = today_service.build_day_replan_patch(
            state_no_seq, day_index, reason_norm, delay_min=delay_value,
        )
        trace_steps.append({"step": "build_day_reflow", "dayIndex": day_index,
                            "reason": reason_norm, "found": bool(patch)})
        if not patch:
            return _no_proposal(trip_id, run_id,
                                why or "No safe reflow is available for that event.", trace_steps, 2)
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="day_reflow", evidence_ids=evidence_ids,
            base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
            actor=actor, auth_mode=auth_mode, title=title, summary=summary,
        )
        trace_steps.append({"step": "propose_reflow", "proposalId": prop["id"]})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=2,
                    trace_steps=trace_steps, extra_trace={"dayIndex": day_index, "eventType": event_type})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "dayIndex": day_index}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 2, exc, "The trip event watch could not finish. Nothing was modified.")


_MEMORY_TEXT_RULES = (
    (("vegetarian", "vegan", "вегетариан", "צמחונ", "素食"), "vegetarian_friendly_dining",
     "Prefer vegetarian-friendly restaurants", 0.85),
    (("walkable", "walking", "walk ", "пешком", "ходьб", "הליכ", "步行"), "walkable_neighborhoods",
     "Prefer walkable central neighbourhoods", 0.8),
    (("rental car", "avoid car", "no car", "train", "машин", "поезд", "רך רכב", "租车", "火车"), "avoid_rental_car",
     "Prefer trains, taxis and walkable neighbourhoods over rental cars", 0.85),
    (("early", "morning", "09:30", "before 9", "утр", "ранн", "בוקר", "早上", "早"), "no_activities_before_0930",
     "No activities before 09:30", 0.8),
)


def run_memory_proposal(trip_id: str, *, key: str | None = None, value: str | None = None,
                         text: str = "", actor: str | None = None, auth_mode: str | None = None,
                         mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic opt-in memory proposal: explicit key/value or simple preference keywords."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    run_id = _start_run(trip_id, "memory_proposal_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        catalog.call_tool(trip_id, "get_travel_memory", run_id=run_id)
        trace_steps.append({"step": "read_context", "ok": True})
        mem_key = str(key or "").strip().lower()
        mem_value = str(value or "").strip()
        explicit = bool(mem_key and mem_value)
        if not explicit:
            text_clean = str(text or "").strip()
            lowered = text_clean.lower() if text_clean else str((state.get('preferences') or {}).get('dietary') or "").lower()
            for words, rule_key, rule_value, conf in _MEMORY_TEXT_RULES:
                if any(word in lowered for word in words):
                    mem_key, mem_value = rule_key, rule_value
                    break
        if not mem_key or not mem_value:
            return _no_proposal(
                trip_id, run_id,
                "Tell me what preference to remember, for example: remember vegetarian-friendly dining.",
                trace_steps, 1,
            )
        existing = next((m for m in memory_service.list_memories()
                         if m.get("key") == mem_key and m.get("value") == mem_value and m.get("enabled")), None)
        if existing:
            return _no_proposal(trip_id, run_id, "That travel memory is already saved.", trace_steps, 1)
        ev = evidence_service.mint_evidence(
            trip_id, provider="local_profile", source_type="official",
            label="Travel memory request", value=f"{mem_key}: {mem_value}"[:500],
            method="explicit_user_request" if explicit else "trip_preference_derivation",
            raw={"key": mem_key, "value": mem_value, "explicit": explicit,
                 "sourceTripId": trip_id, "text": (text or "")[:200]},
            run_id=run_id,
        )
        patch = {
            "label": f"Remember travel preference: {mem_key}",
            "summary": f"Save \"{mem_value}\" as an opt-in travel memory after your approval.",
            "memory": {"key": mem_key, "value": mem_value,
                       "confidence": 0.95 if explicit else 0.8},
            "ops": [],
        }
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="memory_proposal", evidence_ids=[ev["id"]],
            base_revision_seq=current_seq, mission_id=mission_id, run_id=run_id,
            actor=actor, auth_mode=auth_mode,
            title=f"Remember: {mem_value[:80]}",
            summary=f"Save \"{mem_value}\" as an opt-in travel memory after your approval.",
        )
        trace_steps.append({"step": "propose_memory", "proposalId": prop["id"], "key": mem_key})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=2, trace_steps=trace_steps)
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop, "memoryKey": mem_key}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 2, exc, "The memory proposal could not finish. Nothing was modified.")

def run_post_trip_debrief(trip_id: str, *, key: str | None = None, suggest_memory: bool = False,
                          actor: str | None = None, auth_mode: str | None = None,
                          mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic post-trip debrief; can propose one memory (approval-only)."""
    store.init_db()
    store.get_trip_state(trip_id)
    run_id = _start_run(trip_id, "post_trip_debrief_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        catalog.call_tool(trip_id, "get_spend", run_id=run_id)
        trace_steps.append({"step": "read_context", "ok": True})
        debrief = post_trip_debrief.build_debrief(trip_id)
        suggestions = debrief.get("suggestions") or []
        wanted = str(key or "").strip()
        if not wanted and suggest_memory and suggestions:
            wanted = str(suggestions[0].get("key") or "")
        trace_steps.append({"step": "build_debrief", "highlights": len(debrief.get("highlights") or []),
                            "suggestions": len(suggestions), "requestedKey": wanted or None})
        if not wanted:
            reason = (f"Debrief ready: {len(debrief.get('highlights') or [])} highlight(s), "
                      f"{len(suggestions)} suggestion(s). Choose a suggestion key to create a memory proposal.")
            return _no_proposal(trip_id, run_id, reason, trace_steps, 2)
        suggestion = next((x for x in suggestions if x.get("key") == wanted), None)
        if not suggestion:
            return _no_proposal(trip_id, run_id, "That debrief suggestion is not available or already saved.",
                                trace_steps, 2)
        res = post_trip_debrief.create_memory_proposal(
            trip_id, wanted, actor=actor, auth_mode=auth_mode, run_id=run_id,
        )
        prop = res["proposal"]
        trace_steps.append({"step": "propose_memory", "proposalId": prop["id"], "key": wanted})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=2,
                    trace_steps=trace_steps, extra_trace={"suggestionKey": wanted})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "debrief": debrief, "suggestionKey": wanted}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 2, exc,
                  "The trip debrief could not finish. Nothing was modified.")


def run_group_consensus(trip_id: str, *, option_ref: str | None = None, choice: str | None = None,
                        actor: str | None = None, auth_mode: str | None = None,
                        mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic group consensus summary; optionally creates approval-only group_choice proposal."""
    store.init_db()
    store.get_trip_state(trip_id)
    run_id = _start_run(trip_id, "group_consensus_v1", trigger="manual", mode="sample",
                        actor=actor, auth_mode=auth_mode, mission_id=mission_id)
    trace_steps: list[dict[str, Any]] = []
    try:
        catalog.call_tool(trip_id, "get_group", run_id=run_id)
        trace_steps.append({"step": "read_group", "ok": True})
        if not actor or actor == "local_anonymous":
            return _no_proposal(trip_id, run_id,
                                "Group negotiation needs a signed-in trip group with votes.", trace_steps, 1)
        user = {"id": actor}
        try:
            summary = group_negotiation_service.summarize(trip_id, user)
        except TripWiseError as exc:
            return _no_proposal(trip_id, run_id, exc.message, trace_steps, 1)
        topics = summary.get("topics") or []
        ready = [t for t in topics if t.get("readyForProposal")]
        trace_steps.append({"step": "summarize_group", "topics": len(topics), "ready": len(ready)})
        ref = str(option_ref or "").strip()
        pick = str(choice or "").strip()
        topic = None
        if ref:
            topic = next((t for t in topics if t.get("optionRef") == ref), None)
            if topic and not pick:
                pick = str(topic.get("winner") or "")
        elif pick:
            topic = next((t for t in topics if t.get("winner") == pick), None) or (ready[0] if ready else None)
            if topic and not ref:
                ref = str(topic.get("optionRef") or "")
        elif ready:
            topic = ready[0]
            ref = str(topic.get("optionRef") or "")
            pick = str(topic.get("winner") or "")
        if not topic or not ref or not pick:
            return _no_proposal(trip_id, run_id,
                                "No group vote topic has a unique winner to propose yet.", trace_steps, 1)
        res = group_negotiation_service.create_group_choice_proposal(
            trip_id, user, ref, pick, run_id=run_id,
        )
        prop = res["proposal"]
        trace_steps.append({"step": "propose_group_choice", "proposalId": prop["id"],
                            "optionRef": ref, "choice": pick})
        _finish_run(run_id, status="done", steps=len(trace_steps), tool_calls=1,
                    trace_steps=trace_steps, extra_trace={"optionRef": ref, "choice": pick})
        _emit(trip_id, "run.done", {"runId": run_id, "status": "done", "proposalIds": [prop["id"]]})
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop,
                "summary": summary}
    except Exception as exc:
        _fail_run(trip_id, run_id, trace_steps, 1, exc,
                  "The group negotiation summary could not finish. Nothing was modified.")
