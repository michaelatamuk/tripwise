"""TW 4.1a deterministic group negotiation assistant (approval-only).

Reads existing trip-group votes/comments and produces a plain-language consensus
summary. Recording a group choice creates a pending `group_choice` proposal that
goes through the normal verifier/patch_engine lifecycle (previewHash +
baseRevisionSeq, explicit approval, undo). No booking, payment or auto-apply.
"""
from __future__ import annotations

from typing import Any

from services import clock, collab_service, store
from services.errors import TripWiseError
from services.agent import evidence as evidence_service
from services.agent import proposals as proposal_service


def _member_role(trip_id: str, user: dict[str, Any]) -> str:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT role FROM trip_members WHERE trip_id=? AND user_id=?",
            (trip_id, str(user.get("id") or "")),
        ).fetchone()
    finally:
        conn.close()
    if not row:
        raise TripWiseError("Only people in this trip group can do that", code="forbidden", status_code=403)
    return str(row["role"])


def summarize(trip_id: str, user: dict[str, Any]) -> dict[str, Any]:
    """Deterministic negotiation summary; read-only, never mutates the trip."""
    role = _member_role(trip_id, user)
    members = collab_service.list_members(trip_id).get("members") or []
    member_count = max(1, len(members))
    votes = collab_service.list_votes(trip_id, user)
    comments = collab_service.list_comments(trip_id, user)
    topics: list[dict[str, Any]] = []
    for topic in votes:
        counts = topic.get("counts") or []
        voters = len({v.get("userId") for v in topic.get("votes") or [] if v.get("userId")})
        total = int(topic.get("totalVotes") or 0)
        winner = topic.get("winner")
        tie = bool(topic.get("tie"))
        if winner and total > 0:
            rec = f"Group leans toward “{winner}” ({next((c['count'] for c in counts if c['choice'] == winner), 0)} of {total} votes)."
            state = "leaning"
        elif tie and counts:
            top = [c["choice"] for c in counts if c["count"] == counts[0]["count"]]
            rec = "Tie between " + " and ".join(f"“{c}”" for c in top) + " — keep discussing or record a compromise."
            state = "tie"
        else:
            rec = "No votes recorded for this topic yet."
            state = "open"
        topics.append({
            "optionRef": topic.get("optionRef"),
            "counts": counts,
            "winner": winner,
            "tie": tie,
            "totalVotes": total,
            "voters": voters,
            "participation": round(voters / member_count, 2),
            "state": state,
            "recommendation": rec,
            "readyForProposal": bool(winner and total > 0),
        })
    open_questions = [
        {"id": c.get("id"), "email": c.get("email"), "body": str(c.get("body") or "")[:300], "createdAt": c.get("createdAt")}
        for c in comments if "?" in str(c.get("body") or "")
    ][:5]
    return {
        "tripId": trip_id,
        "generatedAt": clock.iso(),
        "role": role,
        "memberCount": member_count,
        "topics": topics,
        "openQuestions": open_questions,
        "summary": (
            f"{len(topics)} vote topic(s), {len(open_questions)} open question(s) across {member_count} group member(s)."
            if topics or open_questions else "No group votes or open questions yet."
        ),
        "note": "Deterministic summary of group votes and comments. Recording a decision creates a pending proposal and changes nothing until approved.",
    }


def create_group_choice_proposal(trip_id: str, user: dict[str, Any], option_ref: str, choice: str,
                                 *, run_id: str | None = None) -> dict[str, Any]:
    """Create an approval-only group_choice proposal to record the group's decision."""
    role = _member_role(trip_id, user)
    if role not in ("owner", "editor"):
        raise TripWiseError("Viewers cannot record group choices", code="forbidden", status_code=403)
    ref = str(option_ref or "").strip()
    val = str(choice or "").strip()
    if not ref or len(ref) > 120 or not val or len(val) > 120:
        raise TripWiseError("optionRef and choice are required (max 120 chars)", code="invalid_schema", status_code=422)
    topics = collab_service.list_votes(trip_id, user)
    topic = next((t for t in topics if t.get("optionRef") == ref), None)
    if not topic:
        raise TripWiseError("Vote topic not found", code="not_found", status_code=404)
    counts = topic.get("counts") or []
    picked = next((c for c in counts if c.get("choice") == val), None)
    if not picked or int(picked.get("count") or 0) <= 0:
        raise TripWiseError("Choice must be one of the voted options", code="invalid_schema", status_code=422)
    total = int(topic.get("totalVotes") or 0)
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    summary_value = f"{ref}: {val} ({picked['count']} of {total} votes)"
    ev = evidence_service.mint_evidence(
        trip_id, provider="trip_group_votes", source_type="official",
        label="Group vote summary", value=summary_value[:2000],
        method="group_vote_summary",
        raw={"optionRef": ref, "choice": val, "counts": counts, "totalVotes": total,
             "voters": len({v.get("userId") for v in topic.get("votes") or [] if v.get("userId")})},
        run_id=run_id,
    )
    patch = {
        "label": f"Record group choice: {val}",
        "summary": f"Record group decision for “{ref}”: “{val}” ({picked['count']} of {total} votes). No booking or payment is made.",
        "ops": [{
            "op": "record_group_choice",
            "value": {"optionRef": ref, "choice": val, "votes": int(picked["count"]), "totalVotes": total},
        }],
        "changes": [{"kind": "group_choice", "before": "No recorded group choice", "after": f"{ref}: {val}"}],
    }
    prop = proposal_service.create_proposal(
        trip_id, patch=patch, kind="group_choice", evidence_ids=[ev["id"]],
        base_revision_seq=current_seq, actor=str(user.get("id") or ""), auth_mode="account",
        run_id=run_id,
        title=f"Record group choice: {val[:80]}",
        summary=patch["summary"],
    )
    return {"proposal": prop, "topic": topic}
