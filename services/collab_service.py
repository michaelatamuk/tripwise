"""Group trip collaboration foundation: members, roles and email invites (P4)."""
from __future__ import annotations

import hashlib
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


def invite_member(trip_id: str, user: dict[str, Any], email: str, role: str = "editor") -> dict[str, Any]:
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
            delivered, _ = notify_service._deliver_email(
                "TripWise trip invitation",
                f"You were invited to plan a trip together in TripWise. Accept with this code: {token}",
            )
        except Exception:
            delivered = False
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
