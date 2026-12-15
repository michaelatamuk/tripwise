"""Deterministic agent mission workflows (TW 4.0 M1.5 start).

The first workflow handles plain-language trip edits using the existing deterministic
replan builder, verifies the patch, and creates a pending proposal. It never mutates
the trip before approval and needs no model key.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from services import clock, replan_service, store
from services.errors import TripWiseError
from services.agent import catalog, proposals as proposal_service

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
             json.dumps({"steps": []})),
        )
    return run_id


def _finish_run(run_id: str, *, status: str, steps: int, tool_calls: int,
                result: dict[str, Any] | None = None, error_code: str | None = None,
                error_message: str | None = None, trace_steps: list[dict[str, Any]] | None = None) -> None:
    now = clock.iso()
    trace = {"schemaVersion": SCHEMA_VERSION, "workflowSteps": trace_steps or []}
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


def run_edit_trip(trip_id: str, instruction: str, *, base_revision_seq: int | None = None,
                  actor: str | None = None, auth_mode: str | None = None,
                  mission_id: str | None = None) -> dict[str, Any]:
    """Deterministic edit_trip workflow: instruction -> patch preview -> verified proposal.

    Uses the existing deterministic replan builder only (no model call), so it works
    in lite/sample mode; unsupported instructions return a clear no-proposal result.
    """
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
        # Step 1: read trip via catalog (logs tool call).
        trip_info = catalog.call_tool(trip_id, "get_trip", run_id=run_id)
        trace_steps.append({"step": "read_trip", "ok": True})
        # Step 2: deterministic patch builder.
        state_no_seq = dict(state)
        state_no_seq.pop("revisionSeq", None)
        patch, notes = replan_service.build_deterministic_patch(state_no_seq, instruction)
        trace_steps.append({"step": "build_patch", "found": bool(patch), "notes": notes or []})
        if not patch:
            reason = " ".join(notes).strip() if notes else "This deterministic command is not supported without a model."
            _finish_run(run_id, status="done", steps=2, tool_calls=1,
                        result={"proposalIds": [], "noProposalReason": reason}, trace_steps=trace_steps)
            with store.tx() as conn:
                conn.execute("UPDATE agent_runs SET trace_json=? WHERE id=?",
                             (json.dumps({"schemaVersion": SCHEMA_VERSION, "workflowSteps": trace_steps,
                                          "noProposalReason": reason}, ensure_ascii=False), run_id))
            return {"status": "no_proposal", "reason": reason, "run": get_run(run_id), "proposal": None}
        prop = proposal_service.create_proposal(
            trip_id, patch=patch, kind="plan_edit", base_revision_seq=current_seq,
            mission_id=mission_id, run_id=run_id, actor=actor, auth_mode=auth_mode,
        )
        trace_steps.append({"step": "propose_patch", "proposalId": prop["id"]})
        _finish_run(run_id, status="done", steps=2, tool_calls=1,
                    result={"proposalIds": [prop["id"]], "noProposalReason": None}, trace_steps=trace_steps)
        # Duration recorded via run; deterministic builder counts as one propose step.
        with store.tx() as conn:
            conn.execute("UPDATE agent_runs SET trace_json=? WHERE id=?",
                         (json.dumps({"schemaVersion": SCHEMA_VERSION, "workflowSteps": trace_steps,
                                      "elapsedMs": int((time.perf_counter() - started) * 1000)}, ensure_ascii=False), run_id))
        return {"status": "proposal_created", "run": get_run(run_id), "proposal": prop}
    except TripWiseError as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code=exc.code, error_message=exc.message, trace_steps=trace_steps)
        raise
    except Exception as exc:
        _finish_run(run_id, status="failed", steps=len(trace_steps), tool_calls=1,
                    error_code="internal_error", error_message=str(exc), trace_steps=trace_steps)
        raise TripWiseError("The agent could not finish this change. Nothing was modified.",
                            code="internal_error", status_code=500) from exc
