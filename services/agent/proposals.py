"""Verified agent proposal lifecycle (TW 4.0 M1.7 start)."""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import timedelta
from typing import Any

from services import booking_service, clock, memory_service, patch_engine, store
from services.errors import NotFoundError, TripWiseError
from services.agent import evidence as evidence_service
from services.agent import events as events_service
from services.agent import verifier

SCHEMA_VERSION = "1.0"
KINDS = ("plan_edit", "day_reflow", "price_swap", "booking_fix", "calendar_update", "memory_proposal", "group_choice")
DEFAULT_TTL_SECONDS = 86400


def _invalid(message: str, code: str = "invalid_proposal", status: int = 422) -> TripWiseError:
    return TripWiseError(message, code=code, status_code=status)


def _row_to_proposal(row: Any) -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": row["id"],
        "tripId": row["trip_id"],
        "missionId": row["mission_id"],
        "runId": row["run_id"],
        "status": row["status"],
        "kind": row["kind"],
        "title": row["title"],
        "summary": row["summary"],
        "why": row["why"],
        "confidence": row["confidence"],
        "evidenceIds": json.loads(row["evidence_ids_json"] or "[]"),
        "patch": json.loads(row["patch_json"] or "{}"),
        "impact": json.loads(row["impacts_json"] or "{}"),
        "diff": json.loads(row["diff_json"] or "{}"),
        "modelNarrative": row["model_narrative"],
        "previewHash": row["preview_hash"],
        "baseRevisionSeq": int(row["base_revision_seq"]),
        "policyVersion": row["policy_version"],
        "expiresAt": row["expires_at"],
        "createdAt": row["created_at"],
        "resolvedAt": row["resolved_at"],
        "resolvedBy": row["resolved_by"],
        "appliedRevisionId": row["applied_revision_id"],
        "rejectReason": row["reject_reason"],
    }


def _get_row(proposal_id: str):
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        raise NotFoundError("Proposal not found")
    return row


def _expire_if_needed(row) -> Any:
    if row["status"] == "pending" and row["expires_at"]:
        try:
            if clock.parse_iso(row["expires_at"]) <= clock.now():
                now = clock.iso()
                with store.tx() as conn:
                    conn.execute(
                        "UPDATE agent_proposals SET status='expired', resolved_at=? WHERE id=? AND status='pending'",
                        (now, row["id"]),
                    )
                    row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (row["id"],)).fetchone()
        except Exception:
            pass
    return row


def _deterministic_copy(*, kind: str, patch: dict[str, Any], evidence: list[dict[str, Any]],
                        impacts: dict[str, Any], confidence: str, title: str | None,
                        summary: str | None) -> tuple[str, str, str]:
    first_op = (patch.get("ops") or [{}])[0]
    default_title = (patch.get("label") or patch.get("summary") or f"Proposed {kind.replace('_', ' ')}").strip()
    if len(default_title) > 160:
        default_title = default_title[:157].rstrip() + "…"
    t = (title or default_title).strip()[:160] or "Proposed change"
    s = (summary or patch.get("summary") or f"Verified change: {len(patch.get('ops') or [])} operation(s), "
         f"money delta {impacts.get('moneyDelta', 0):g}.").strip()[:2000]
    if evidence:
        why_bits = []
        for e in evidence[:4]:
            why_bits.append(f"{e.get('label')}: {e.get('value')} ({e.get('sourceType')}, {e.get('fetchedAt', '')[:16]}Z)")
        why = "; ".join(why_bits)[:2000]
    else:
        why = "Checked deterministically against the current trip and its locks; no external evidence attached."
    return t, s, why


def _daily_proposal_limit() -> int:
    try:
        return max(1, int(os.environ.get("TRIPWISE_AGENT_PROPOSALS_PER_DAY", "200")))
    except (TypeError, ValueError):
        return 200


def _proposals_today(trip_id: str) -> int:
    now = clock.now()
    day_start = clock.iso(now.replace(hour=0, minute=0, second=0, microsecond=0))
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM agent_proposals WHERE trip_id=? AND created_at >= ?",
            (trip_id, day_start),
        ).fetchone()
    finally:
        conn.close()
    return int(row["c"] or 0)


def _normalize_memory_payload(patch: dict[str, Any]) -> dict[str, Any]:
    memory = patch.get("memory") if isinstance(patch, dict) and isinstance(patch.get("memory"), dict) else {}
    key = str(memory.get("key") or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{1,64}", key):
        raise _invalid("Memory proposal requires a key of 1-64 lowercase letters, digits or underscores")
    value = booking_service.redact_payment(str(memory.get("value") or "").strip())[0]
    value = value.strip()[:240]
    if not value:
        raise _invalid("Memory proposal requires a non-empty value")
    try:
        confidence = float(memory.get("confidence", 0.8))
    except (TypeError, ValueError):
        confidence = 0.8
    confidence = max(0.0, min(1.0, confidence))
    return {"key": key, "value": value, "confidence": round(confidence, 2)}


def _create_memory_proposal(trip_id: str, *, patch: dict[str, Any], evidence_ids: list[str],
                            base_revision_seq: int | None, expires_in_seconds: int,
                            title: str | None, summary: str | None, mission_id: str | None,
                            run_id: str | None, actor: str | None, auth_mode: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    if base_revision_seq is not None and int(base_revision_seq) != current_seq:
        raise TripWiseError("The trip changed since this proposal was prepared", code="stale_proposal",
                            status_code=409, details={"currentRevisionSeq": current_seq})
    memory = _normalize_memory_payload(patch)
    evidence = evidence_service.get_evidence_many(trip_id, evidence_ids)
    impacts = {"moneyDelta": 0, "timeDeltaMin": 0, "walkingDeltaKm": 0,
               "lockedItemsTouched": [], "daysChanged": [], "requiresApproval": True,
               "memory": {"key": memory["key"], "value": memory["value"]}}
    patch_for_hash = {"label": str(patch.get("label") or "")[:160],
                      "summary": str(patch.get("summary") or "")[:500],
                      "memory": memory}
    preview_hash = verifier.compute_preview_hash(
        proposal_kind="memory_proposal", base_revision_seq=current_seq,
        patch=patch_for_hash, evidence_ids=evidence_ids, impacts=impacts,
    )
    now = clock.iso()
    expires = clock.iso(clock.now() + timedelta(seconds=expires_in_seconds))
    conn = store.connect()
    try:
        existing = conn.execute(
            "SELECT * FROM agent_proposals WHERE trip_id=? AND status='pending' AND preview_hash=? ORDER BY created_at DESC LIMIT 1",
            (trip_id, preview_hash),
        ).fetchone()
        if not existing:
            for r in conn.execute(
                "SELECT * FROM agent_proposals WHERE trip_id=? AND status='pending' AND kind='memory_proposal'",
                (trip_id,),
            ).fetchall():
                try:
                    pm = (json.loads(r["patch_json"] or "{}").get("memory") or {})
                except Exception:
                    pm = {}
                if pm.get("key") == memory["key"] and pm.get("value") == memory["value"]:
                    existing = r
                    break
    finally:
        conn.close()
    if existing:
        out = _row_to_proposal(existing)
        out["deduped"] = True
        return out
    t = (title or f"Remember: {memory['value'][:80]}").strip()[:160]
    s = (summary or f"Save \"{memory['value']}\" as an opt-in travel memory after your approval.")[:2000]
    if evidence:
        why = "; ".join(f"{e.get('label')}: {e.get('value')} ({e.get('sourceType')}, {str(e.get('fetchedAt') or '')[:16]}Z)"
                        for e in evidence[:4])[:2000]
    else:
        why = "Explicit memory suggestion; saved only after you approve. No external data attached."
    confidence = "high" if evidence else "medium"
    diff = {"before": {"memory": None}, "after": {"memory": memory}, "moneyDelta": 0,
            "changes": [{"kind": "memory", "before": "Not saved in travel memory", "after": memory["value"]}]}
    stored_patch = {"label": patch_for_hash["label"], "summary": patch_for_hash["summary"], "memory": memory}
    proposal_id = "prp_" + uuid.uuid4().hex[:20]
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_proposals(id, trip_id, mission_id, run_id, status, kind, title, summary, why, confidence, "
            "evidence_ids_json, patch_json, impacts_json, diff_json, preview_hash, base_revision_seq, policy_version, "
            "expires_at, created_by, created_auth_mode, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (proposal_id, trip_id, mission_id, run_id, "pending", "memory_proposal", t, s, why, confidence,
             json.dumps(evidence_ids, ensure_ascii=False), json.dumps(stored_patch, ensure_ascii=False),
             json.dumps(impacts, ensure_ascii=False), json.dumps(diff, ensure_ascii=False), preview_hash,
             current_seq, verifier.POLICY_VERSION, expires, actor, auth_mode, now),
        )
        row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
    out = _row_to_proposal(row)
    out["deduped"] = False
    events_service.append_event(trip_id, "proposal.created", {
        "proposalId": out["id"], "status": out["status"], "kind": out["kind"],
        "title": out["title"], "missionId": mission_id,
        "previewHash": out["previewHash"],
    })
    return out


def create_proposal(trip_id: str, *, patch: dict[str, Any], evidence_ids: list[str] | None = None,
                    kind: str = "plan_edit", base_revision_seq: int | None = None,
                    expires_in_seconds: int = DEFAULT_TTL_SECONDS,
                    title: str | None = None, summary: str | None = None,
                    mission_id: str | None = None, run_id: str | None = None,
                    actor: str | None = None, auth_mode: str | None = None) -> dict[str, Any]:
    store.init_db()
    if kind not in KINDS:
        raise _invalid("Unknown proposal kind")
    if not isinstance(expires_in_seconds, int) or not (60 <= expires_in_seconds <= 7 * 86400):
        raise _invalid("expires_in_seconds must be between 60 and 604800")
    limit = _daily_proposal_limit()
    used = _proposals_today(trip_id)
    if used >= limit:
        raise TripWiseError("Daily agent proposal quota reached for this trip. Try again tomorrow.",
                            code="quota_exceeded", status_code=429,
                            details={"limit": limit, "used": used, "scope": "trip_proposals_per_day"})
    if kind == "memory_proposal":
        return _create_memory_proposal(
            trip_id, patch=patch, evidence_ids=evidence_ids or [], base_revision_seq=base_revision_seq,
            expires_in_seconds=expires_in_seconds, title=title, summary=summary,
            mission_id=mission_id, run_id=run_id, actor=actor, auth_mode=auth_mode,
        )
    result = verifier.verify_patch(trip_id, patch, base_revision_seq=base_revision_seq, evidence_ids=evidence_ids or [])
    evidence = result["evidence"]
    t, s, why = _deterministic_copy(kind=kind, patch=result["patch"], evidence=evidence,
                                    impacts=result["impacts"], confidence=result["confidence"],
                                    title=title, summary=summary)
    preview_hash = verifier.compute_preview_hash(
        proposal_kind=kind,
        base_revision_seq=result["baseRevisionSeq"],
        patch=result["patchForHash"],
        evidence_ids=evidence_ids or [],
        impacts=result["impacts"],
    )
    now = clock.iso()
    expires = clock.iso(clock.now() + timedelta(seconds=expires_in_seconds))
    # Idempotent dedupe for an identical pending proposal.
    conn = store.connect()
    try:
        existing = conn.execute(
            "SELECT * FROM agent_proposals WHERE trip_id=? AND status='pending' AND preview_hash=? ORDER BY created_at DESC LIMIT 1",
            (trip_id, preview_hash),
        ).fetchone()
    finally:
        conn.close()
    if existing:
        out = _row_to_proposal(existing)
        out["deduped"] = True
        return out
    proposal_id = "prp_" + uuid.uuid4().hex[:20]
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_proposals(id, trip_id, mission_id, run_id, status, kind, title, summary, why, confidence, "
            "evidence_ids_json, patch_json, impacts_json, diff_json, preview_hash, base_revision_seq, policy_version, "
            "expires_at, created_by, created_auth_mode, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                proposal_id, trip_id, mission_id, run_id, "pending", kind, t, s, why,
                result["confidence"], json.dumps(evidence_ids or [], ensure_ascii=False),
                json.dumps(result["patch"], ensure_ascii=False),
                json.dumps(result["impacts"], ensure_ascii=False),
                json.dumps(result["preview"], ensure_ascii=False),
                preview_hash, result["baseRevisionSeq"], result["policyVersion"], expires,
                actor, auth_mode, now,
            ),
        )
        row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
    out = _row_to_proposal(row)
    out["deduped"] = False
    events_service.append_event(trip_id, "proposal.created", {
        "proposalId": out["id"], "status": out["status"], "kind": out["kind"],
        "title": out["title"], "missionId": mission_id, "previewHash": out["previewHash"],
    })
    return out


def list_proposals(trip_id: str, status: str | None = None) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM agent_proposals WHERE trip_id=? AND status=? ORDER BY created_at DESC",
                (trip_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM agent_proposals WHERE trip_id=? ORDER BY created_at DESC", (trip_id,)
            ).fetchall()
    finally:
        conn.close()
    out = []
    for row in rows:
        row = _expire_if_needed(row)
        out.append(_row_to_proposal(row))
    return out


def get_proposal(proposal_id: str) -> dict[str, Any]:
    row = _expire_if_needed(_get_row(proposal_id))
    return _row_to_proposal(row)


def _calendar_match_for_proposal(conn: Any, trip_id: str, proposal_id: str) -> str | None:
    row = conn.execute(
        "SELECT last_value_json FROM agent_watch_state WHERE trip_id=? AND watch_key=?",
        (trip_id, f"calendar_proposal:{proposal_id}"),
    ).fetchone()
    if not row:
        return None
    try:
        value = json.loads(row["last_value_json"] or "{}")
    except Exception:
        return None
    mid = value.get("matchId")
    return str(mid) if mid else None


def _approved_response(row: Any) -> dict[str, Any]:
    return {"status": "approved", "alreadyApplied": True, "proposal": _row_to_proposal(row),
            "revisionId": row["applied_revision_id"]}


def _wait_if_applying(proposal_id: str, timeout: float = 10.0):
    deadline = time.monotonic() + timeout
    row = _get_row(proposal_id)
    while row["status"] == "applying" and time.monotonic() < deadline:
        time.sleep(0.05)
        row = _get_row(proposal_id)
    if row["status"] == "applying":
        raise TripWiseError("This proposal is being applied by another request",
                            code="invalid_state", status_code=409)
    return row


def approve_proposal(proposal_id: str, *, preview_hash: str | None = None,
                     base_revision_seq: int | None = None,
                     idempotency_key: str | None = None,
                     actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _expire_if_needed(_get_row(proposal_id))
    if row["status"] == "applying":
        row = _wait_if_applying(proposal_id)
    if row["status"] == "approved":
        # Idempotent duplicate approval returns the same applied revision.
        return _approved_response(row)
    if row["status"] != "pending":
        raise TripWiseError("This proposal is no longer pending", code="invalid_state", status_code=409)
    if not preview_hash or str(preview_hash) != row["preview_hash"]:
        raise _invalid("This proposal changed; review the updated version.", code="preview_mismatch", status=409)
    if base_revision_seq is None or int(base_revision_seq) != int(row["base_revision_seq"]):
        raise _invalid("Base revision does not match this proposal", code="stale_proposal", status=409)
    # Atomic claim so concurrent approvals serialize; others wait for the winner's result.
    claim_now = clock.iso()
    with store.tx() as conn:
        cur = conn.execute(
            "UPDATE agent_proposals SET status='applying', resolved_at=? WHERE id=? AND status='pending'",
            (claim_now, proposal_id),
        )
        claimed = int(cur.rowcount or 0) == 1
    if not claimed:
        current = _get_row(proposal_id)
        if current["status"] == "applying":
            current = _wait_if_applying(proposal_id)
        if current["status"] == "approved":
            return _approved_response(current)
        raise TripWiseError("This proposal is no longer pending", code="invalid_state", status_code=409)
    row = _get_row(proposal_id)
    calendar_match_id = None
    applied_done = False
    try:
        if row["kind"] == "memory_proposal":
            current_state = store.get_trip_state(row["trip_id"])
            current_seq = int(current_state.get("revisionSeq") or 0)
            if current_seq != int(row["base_revision_seq"]):
                with store.tx() as wc:
                    wc.execute("UPDATE agent_proposals SET status='stale', resolved_at=? WHERE id=?",
                               (clock.iso(), proposal_id))
                raise TripWiseError("The trip changed since this proposal was prepared",
                                    code="stale_proposal", status_code=409,
                                    details={"currentRevisionSeq": current_seq})
            memory = _normalize_memory_payload(json.loads(row["patch_json"] or "{}"))
            existing_memory = next(
                (m for m in memory_service.list_memories()
                 if m.get("key") == memory["key"] and m.get("value") == memory["value"] and m.get("enabled")),
                None,
            )
            if existing_memory:
                raise TripWiseError("This memory is already saved", code="invalid_state", status_code=409)
            saved_memory = memory_service.create_memory({
                "key": memory["key"], "value": memory["value"], "confidence": memory["confidence"],
                "source_trip_id": row["trip_id"], "enabled": True,
            })
            applied_done = True
            now = clock.iso()
            with store.tx() as conn:
                conn.execute(
                    "UPDATE agent_proposals SET status='approved', resolved_at=?, resolved_by=?, applied_revision_id=NULL WHERE id=?",
                    (now, actor, proposal_id),
                )
                row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
            events_service.append_event(row["trip_id"], "proposal.resolved", {
                "proposalId": proposal_id, "status": "approved", "kind": "memory_proposal",
                "title": row["title"], "memoryKey": memory["key"],
            })
            return {"status": "approved", "alreadyApplied": False, "proposal": _row_to_proposal(row),
                    "memory": saved_memory, "revisionId": None, "revisionSeq": current_seq}
        if row["kind"] == "calendar_update":
            conn = store.connect()
            try:
                calendar_match_id = _calendar_match_for_proposal(conn, row["trip_id"], proposal_id)
                if calendar_match_id:
                    match_row = conn.execute(
                        "SELECT status FROM calendar_matches WHERE id=? AND trip_id=?",
                        (calendar_match_id, row["trip_id"]),
                    ).fetchone()
                    if not match_row or match_row["status"] != "pending":
                        with store.tx() as wc:
                            wc.execute("UPDATE agent_proposals SET status='stale', resolved_at=? WHERE id=?",
                                       (clock.iso(), proposal_id))
                        raise TripWiseError("Calendar match is no longer pending", code="stale_proposal", status_code=409)
            finally:
                conn.close()
        patch = json.loads(row["patch_json"] or "{}")
        evidence_ids = json.loads(row["evidence_ids_json"] or "[]")
        # Re-verify against the current trip right before applying.
        try:
            verified = verifier.verify_patch(row["trip_id"], patch, base_revision_seq=int(row["base_revision_seq"]),
                                             evidence_ids=evidence_ids)
        except TripWiseError as exc:
            if exc.code == "stale_proposal":
                with store.tx() as conn:
                    conn.execute("UPDATE agent_proposals SET status='stale', resolved_at=? WHERE id=?",
                                 (clock.iso(), proposal_id))
            raise
        recomputed = verifier.compute_preview_hash(
            proposal_kind=row["kind"], base_revision_seq=verified["baseRevisionSeq"],
            patch=verified["patchForHash"], evidence_ids=evidence_ids, impacts=verified["impacts"],
        )
        if recomputed != row["preview_hash"]:
            raise _invalid("Proposal content changed during verification", code="preview_mismatch", status=409)
        patch_to_apply = dict(verified["patch"])
        patch_to_apply["source"] = "agent"
        try:
            applied = patch_engine.apply_patch(row["trip_id"], patch_to_apply,
                                               base_revision_seq=int(row["base_revision_seq"]))
        except TripWiseError as exc:
            if exc.code in ("stale_revision", "stale_proposal"):
                with store.tx() as conn:
                    conn.execute("UPDATE agent_proposals SET status='stale', resolved_at=? WHERE id=?",
                                 (clock.iso(), proposal_id))
                raise TripWiseError("The trip changed before this proposal could be applied",
                                    code="stale_proposal", status_code=409) from exc
            raise
        applied_done = True
        now = clock.iso()
        with store.tx() as conn:
            conn.execute(
                "UPDATE agent_proposals SET status='approved', resolved_at=?, resolved_by=?, applied_revision_id=? WHERE id=?",
                (now, actor, applied["revisionId"], proposal_id),
            )
            if calendar_match_id:
                conn.execute(
                    "UPDATE calendar_matches SET status='applied', updated_at=? WHERE id=? AND trip_id=? AND status='pending'",
                    (now, calendar_match_id, row["trip_id"]),
                )
            row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
        events_service.append_event(row["trip_id"], "proposal.resolved", {
            "proposalId": proposal_id, "status": "approved", "kind": row["kind"],
            "title": row["title"], "revisionId": applied["revisionId"],
        })
        return {"status": "approved", "alreadyApplied": False, "proposal": _row_to_proposal(row),
                "revisionId": applied["revisionId"], "revisionSeq": applied["revisionSeq"],
                "trip": applied["trip"], "diff": applied["diff"]}
    except Exception:
        if not applied_done:
            with store.tx() as conn:
                conn.execute(
                    "UPDATE agent_proposals SET status='pending', resolved_at=NULL WHERE id=? AND status='applying'",
                    (proposal_id,),
                )
        raise


def reject_proposal(proposal_id: str, *, reason: str | None = None, actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _get_row(proposal_id)
    if row["status"] != "pending":
        raise TripWiseError("Only pending proposals can be dismissed", code="invalid_state", status_code=409)
    calendar_match_id = None
    if row["kind"] == "calendar_update":
        conn = store.connect()
        try:
            calendar_match_id = _calendar_match_for_proposal(conn, row["trip_id"], proposal_id)
        finally:
            conn.close()
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "UPDATE agent_proposals SET status='rejected', resolved_at=?, resolved_by=?, reject_reason=? WHERE id=?",
            (now, actor, (reason or "")[:500], proposal_id),
        )
        if calendar_match_id:
            conn.execute(
                "UPDATE calendar_matches SET status='dismissed', updated_at=? WHERE id=? AND trip_id=? AND status='pending'",
                (now, calendar_match_id, row["trip_id"]),
            )
        row = conn.execute("SELECT * FROM agent_proposals WHERE id=?", (proposal_id,)).fetchone()
    events_service.append_event(row["trip_id"], "proposal.resolved", {
        "proposalId": proposal_id, "status": "rejected", "kind": row["kind"], "title": row["title"],
    })
    return {"status": "rejected", "proposal": _row_to_proposal(row)}


def undo_proposal(proposal_id: str, *, idempotency_key: str | None = None, actor: str | None = None) -> dict[str, Any]:
    store.init_db()
    row = _get_row(proposal_id)
    if row["kind"] == "memory_proposal" and row["status"] == "approved":
        memory = _normalize_memory_payload(json.loads(row["patch_json"] or "{}"))
        existing = next(
            (m for m in memory_service.list_memories()
             if m.get("key") == memory["key"] and m.get("value") == memory["value"]),
            None,
        )
        if not existing:
            raise TripWiseError("Saved memory was changed or removed", code="undo_conflict", status_code=409)
        memory_service.delete_memory(existing["id"])
        events_service.append_event(row["trip_id"], "proposal.updated", {
            "proposalId": proposal_id, "status": "undone", "kind": "memory_proposal",
            "title": row["title"],
        })
        current_seq = int(store.get_trip_state(row["trip_id"]).get("revisionSeq") or 0)
        return {"status": "undone", "proposal": _row_to_proposal(row), "revisionSeq": current_seq}
    if row["status"] != "approved" or not row["applied_revision_id"]:
        raise TripWiseError("Only applied proposals can be undone", code="invalid_state", status_code=409)
    trip_id = row["trip_id"]
    conn = store.connect()
    try:
        applied_rev = conn.execute(
            "SELECT id, seq FROM trip_revisions WHERE id=? AND trip_id=?",
            (row["applied_revision_id"], trip_id),
        ).fetchone()
        current = store.get_trip_state(trip_id)
        prev = conn.execute(
            "SELECT id FROM trip_revisions WHERE trip_id=? AND seq=?",
            (trip_id, int(row["base_revision_seq"])),
        ).fetchone()
    finally:
        conn.close()
    if not applied_rev or not prev:
        raise TripWiseError("History for this proposal is incomplete", code="undo_conflict", status_code=409)
    current_seq = int(current.get("revisionSeq") or 0)
    if current_seq != int(applied_rev["seq"]):
        raise TripWiseError("Trip changed after this proposal was applied", code="undo_conflict", status_code=409,
                            details={"currentRevisionSeq": current_seq, "appliedRevisionSeq": int(applied_rev["seq"])})
    restored = store.restore_revision(trip_id, prev["id"], base_revision_seq=current_seq)
    if row["kind"] == "calendar_update":
        conn = store.connect()
        try:
            match_id = _calendar_match_for_proposal(conn, trip_id, proposal_id)
        finally:
            conn.close()
        if match_id:
            with store.tx() as conn:
                conn.execute(
                    "UPDATE calendar_matches SET status='pending', updated_at=? WHERE id=? AND trip_id=? AND status IN ('applied','dismissed')",
                    (clock.iso(), match_id, trip_id),
                )
    events_service.append_event(trip_id, "proposal.updated", {
        "proposalId": proposal_id, "status": "undone", "kind": row["kind"],
        "title": row["title"], "revisionSeq": restored["revision"]["seq"],
    })
    return {"status": "undone", "proposal": _row_to_proposal(row), "revisionSeq": restored["revision"]["seq"],
            "trip": restored["trip"]}
