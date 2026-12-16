"""Group trip collaboration foundation: members, roles and email invites (P4)."""
from __future__ import annotations

import hashlib
import os
import re
import secrets
from datetime import timedelta
from typing import Any

from services import clock, notify_service, store
from services.errors import TripWiseError

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
INVITE_TTL_DAYS = 7
ROLES = ("owner", "editor", "viewer")


def _hash(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def _validate_email(email: str) -> str:
    value = str(email or "").strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 254:
        raise TripWiseError("Enter a valid email address", code="invalid_schema", status_code=422)
    return value


def _require_role(conn, trip_id: str, user_id: str, allowed: tuple[str, ...]) -> str | None:
    row = conn.execute("SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, user_id)).fetchone()
    if not row:
        return None
    if row["role"] not in allowed:
        raise TripWiseError("You do not have permission for this action", code="forbidden", status_code=403)
    return row["role"]


def list_members(trip_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        members = conn.execute(
            "SELECT m.user_id, u.email, m.role, m.added_at FROM trip_members m JOIN users u ON u.id=m.user_id "
            "WHERE m.trip_id=? ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'editor' THEN 1 ELSE 2 END, u.email",
            (trip_id,),
        ).fetchall()
        invites = conn.execute(
            "SELECT id, email, role, expires_at, accepted_at, created_at FROM trip_invites "
            "WHERE trip_id=? AND accepted_at IS NULL AND expires_at > ? ORDER BY created_at DESC",
            (trip_id, clock.iso()),
        ).fetchall()
        return {
            "members": [{"userId": r["user_id"], "email": r["email"], "role": r["role"], "addedAt": r["added_at"]} for r in members],
            "pendingInvites": [{"id": r["id"], "email": r["email"], "role": r["role"], "expiresAt": r["expires_at"]} for r in invites],
        }
    finally:
        conn.close()


def invite_member(trip_id: str, user: dict[str, Any], email: str, role: str = "editor",
                  allow_dev_token: bool | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    clean_email = _validate_email(email)
    role = str(role or "editor").strip().lower()
    if role not in ("editor", "viewer"):
        raise TripWiseError("Invite role must be editor or viewer", code="invalid_schema", status_code=422)
    now_iso = clock.iso()
    token = secrets.token_urlsafe(32)
    expires = clock.iso(clock.parse_iso(now_iso) + timedelta(days=INVITE_TTL_DAYS))
    with store.tx() as conn:
        owner_row = conn.execute("SELECT user_id FROM trip_members WHERE trip_id=? AND role='owner'", (trip_id,)).fetchone()
        if owner_row is None:
            # Local-first transition: first signed-in inviter becomes trip owner.
            conn.execute(
                "INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?) "
                "ON CONFLICT(trip_id, user_id) DO UPDATE SET role='owner'",
                (trip_id, user["id"], "owner", now_iso),
            )
        else:
            _require_role(conn, trip_id, user["id"], ("owner",))
        existing = conn.execute("SELECT id FROM users WHERE email=?", (clean_email,)).fetchone()
        already = existing and conn.execute(
            "SELECT 1 FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, existing["id"])
        ).fetchone()
        if already:
            raise TripWiseError("This person is already a member of the trip", code="conflict", status_code=409)
        invite_id = secrets.token_hex(16)
        conn.execute(
            "INSERT INTO trip_invites(id, trip_id, email, role, token_hash, expires_at, accepted_by, accepted_at, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (invite_id, trip_id, clean_email, role, _hash(token), expires, None, None, now_iso),
        )
    delivered = False
    if notify_service.channels_status().get("email", {}).get("configured"):
        try:
            delivered, _ = notify_service._deliver_email_to(
                clean_email,
                "TripWise trip invitation",
                f"You were invited to plan a trip together in TripWise. Accept with this code: {token}",
            )
        except Exception:
            delivered = False
    if not delivered:
        allow = allow_dev_token if allow_dev_token is not None else (
            os.environ.get("TRIPWISE_DEV_AUTH", "").strip().lower() in ("1", "true", "yes", "on")
        )
        if not allow:
            raise TripWiseError(
                "Email delivery is not configured on this server, so the invitation could not be sent.",
                code="delivery_unavailable",
                status_code=503,
            )
    result: dict[str, Any] = {
        "invite": {"id": invite_id, "tripId": trip_id, "email": clean_email, "role": role, "expiresAt": expires,
                   "delivery": "email" if delivered else "dev"},
    }
    if not delivered:
        result["invite"]["devToken"] = token
    return result


def accept_invite(user: dict[str, Any], token: str) -> dict[str, Any]:
    store.init_db()
    raw = str(token or "").strip()
    if not raw:
        raise TripWiseError("Invite code is required", code="unauthorized", status_code=401)
    now_iso = clock.iso()
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM trip_invites WHERE token_hash=?", (_hash(raw),)).fetchone()
        if not row or row["accepted_at"]:
            raise TripWiseError("Invite is invalid or already used", code="not_found", status_code=404)
        if clock.parse_iso(row["expires_at"]) <= clock.parse_iso(now_iso):
            raise TripWiseError("Invite has expired", code="not_found", status_code=404)
        if str(user.get("email") or "").lower() != str(row["email"]).lower():
            raise TripWiseError("This invite was sent to a different email address", code="forbidden", status_code=403)
        conn.execute(
            "INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id, user_id) DO UPDATE SET role=excluded.role",
            (row["trip_id"], user["id"], row["role"], now_iso),
        )
        conn.execute("UPDATE trip_invites SET accepted_by=?, accepted_at=? WHERE id=?",
                     (user["id"], now_iso, row["id"]))
    return {"ok": True, "tripId": row["trip_id"], "role": row["role"], "email": user.get("email")}


def update_member_role(trip_id: str, actor: dict[str, Any], target_user_id: str, role: str) -> dict[str, Any]:
    role = str(role or "").strip().lower()
    if role not in ("editor", "viewer"):
        raise TripWiseError("Role must be editor or viewer", code="invalid_schema", status_code=422)
    store.init_db()
    with store.tx() as conn:
        _require_role(conn, trip_id, actor["id"], ("owner",))
        row = conn.execute("SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, target_user_id)).fetchone()
        if not row:
            raise TripWiseError("Member not found", code="not_found", status_code=404)
        if row["role"] == "owner":
            raise TripWiseError("Cannot change the owner role here", code="invalid_schema", status_code=422)
        conn.execute("UPDATE trip_members SET role=? WHERE trip_id=? AND user_id=?", (role, trip_id, target_user_id))
    return {"ok": True, "userId": target_user_id, "role": role}


def remove_member(trip_id: str, actor: dict[str, Any], target_user_id: str) -> None:
    store.init_db()
    with store.tx() as conn:
        _require_role(conn, trip_id, actor["id"], ("owner",))
        row = conn.execute("SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, target_user_id)).fetchone()
        if not row:
            raise TripWiseError("Member not found", code="not_found", status_code=404)
        if row["role"] == "owner":
            raise TripWiseError("Cannot remove the trip owner", code="invalid_schema", status_code=422)
        conn.execute("DELETE FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, target_user_id))


def _member_role(conn, trip_id: str, user_id: str) -> str:
    row = conn.execute("SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, user_id)).fetchone()
    if not row:
        raise TripWiseError("Only people in this trip group can do that", code="forbidden", status_code=403)
    return row["role"]


def _member_or_bootstrap(conn, trip_id: str, user_id: str) -> str:
    """Local-first: if a trip has no members yet, the first signed-in participant becomes owner."""
    any_member = conn.execute("SELECT 1 FROM trip_members WHERE trip_id=? LIMIT 1", (trip_id,)).fetchone()
    if not any_member:
        conn.execute(
            "INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id, user_id) DO UPDATE SET role='owner'",
            (trip_id, user_id, "owner", clock.iso()),
        )
        return "owner"
    return _member_role(conn, trip_id, user_id)


def list_comments(trip_id: str, user: dict[str, Any]) -> list[dict[str, Any]]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        _member_role(conn, trip_id, user["id"])
        rows = conn.execute(
            "SELECT c.id, c.user_id, u.email, c.body, c.created_at FROM trip_comments c JOIN users u ON u.id=c.user_id "
            "WHERE c.trip_id=? ORDER BY c.created_at DESC LIMIT 100", (trip_id,),
        ).fetchall()
        return [{"id": r["id"], "userId": r["user_id"], "email": r["email"], "body": r["body"],
                 "createdAt": r["created_at"], "mine": r["user_id"] == user["id"]} for r in rows]
    finally:
        conn.close()


def add_comment(trip_id: str, user: dict[str, Any], body: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    text = str(body or "").strip()
    if not text:
        raise TripWiseError("Comment cannot be empty", code="invalid_schema", status_code=422)
    if len(text) > 1000:
        raise TripWiseError("Comment is too long (max 1000 characters)", code="invalid_schema", status_code=422)
    now = clock.iso()
    cid = secrets.token_hex(16)
    with store.tx() as conn:
        _member_or_bootstrap(conn, trip_id, user["id"])
        conn.execute("INSERT INTO trip_comments(id, trip_id, user_id, body, created_at) VALUES(?,?,?,?,?)",
                     (cid, trip_id, user["id"], text, now))
    return {"id": cid, "userId": user["id"], "email": user.get("email"), "body": text, "createdAt": now, "mine": True}


def delete_comment(trip_id: str, user: dict[str, Any], comment_id: str) -> None:
    store.init_db()
    with store.tx() as conn:
        role = _member_role(conn, trip_id, user["id"])
        row = conn.execute("SELECT user_id FROM trip_comments WHERE id=? AND trip_id=?", (comment_id, trip_id)).fetchone()
        if not row:
            raise TripWiseError("Comment not found", code="not_found", status_code=404)
        if row["user_id"] != user["id"] and role != "owner":
            raise TripWiseError("You can only delete your own comment", code="forbidden", status_code=403)
        conn.execute("DELETE FROM trip_comments WHERE id=?", (comment_id,))


def _vote_summary(rows) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        grouped.setdefault(r["option_ref"], []).append(
            {"userId": r["user_id"], "email": r["email"], "choice": r["choice"], "updatedAt": r["created_at"]}
        )
    result = []
    for ref, votes in grouped.items():
        counts: dict[str, int] = {}
        for v in votes:
            counts[v["choice"]] = counts.get(v["choice"], 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        top = ordered[0][1]
        leaders = [name for name, cnt in ordered if cnt == top]
        result.append({
            "optionRef": ref, "votes": votes, "counts": [{"choice": name, "count": cnt} for name, cnt in ordered],
            "winner": leaders[0] if len(leaders) == 1 else None, "tie": len(leaders) > 1, "totalVotes": len(votes),
        })
    return sorted(result, key=lambda x: x["optionRef"])


def list_votes(trip_id: str, user: dict[str, Any]) -> list[dict[str, Any]]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        _member_role(conn, trip_id, user["id"])
        rows = conn.execute(
            "SELECT v.option_ref, v.choice, v.user_id, v.created_at, u.email FROM trip_votes v JOIN users u ON u.id=v.user_id "
            "WHERE v.trip_id=? ORDER BY v.option_ref, u.email", (trip_id,),
        ).fetchall()
        return _vote_summary(rows)
    finally:
        conn.close()


def cast_vote(trip_id: str, user: dict[str, Any], option_ref: str, choice: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    ref = str(option_ref or "").strip()
    val = str(choice or "").strip()
    if not ref or len(ref) > 120:
        raise TripWiseError("Vote topic is required (max 120 chars)", code="invalid_schema", status_code=422)
    if not val or len(val) > 120:
        raise TripWiseError("Vote choice is required (max 120 chars)", code="invalid_schema", status_code=422)
    now = clock.iso()
    with store.tx() as conn:
        _member_or_bootstrap(conn, trip_id, user["id"])
        conn.execute(
            "INSERT INTO trip_votes(trip_id, user_id, option_ref, choice, created_at) VALUES(?,?,?,?,?) "
            "ON CONFLICT(trip_id, user_id, option_ref) DO UPDATE SET choice=excluded.choice, created_at=excluded.created_at",
            (trip_id, user["id"], ref, val, now),
        )
        rows = conn.execute(
            "SELECT v.option_ref, v.choice, v.user_id, v.created_at, u.email FROM trip_votes v JOIN users u ON u.id=v.user_id "
            "WHERE v.trip_id=? ORDER BY v.option_ref, u.email", (trip_id,),
        ).fetchall()
    summary = _vote_summary(rows)
    mine = next((x for x in summary if x["optionRef"] == ref), None)
    return {"ok": True, "topic": mine}
