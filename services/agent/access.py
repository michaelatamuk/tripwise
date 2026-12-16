"""Access helpers for agent endpoints (start of M1.1 hardening).

Local loopback anonymous mode is trusted for one user. Shared-password deployments
are already behind Basic auth and act as the single workspace admin. Account mode
enforces explicit trip membership/roles; legacy unowned trips are claimed by the
first authenticated user.
"""
from __future__ import annotations

import json
from typing import Any

from fastapi import Request

from services import auth_service, clock, store
from services.errors import TripWiseError
from services.agent import config as agent_config

SESSION_COOKIE = "tw_session"
READ_ROLES = ("owner", "editor", "viewer")
WRITE_ROLES = ("owner", "editor")


def _session_token(request: Request | None) -> str:
    if request is None:
        return ""
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie:
        return cookie
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header.split(None, 1)[1].strip()
    return ""


def resolve_actor(request: Request | None) -> dict[str, Any]:
    token = _session_token(request)
    user = auth_service.get_user_by_session(token) if token else None
    mode = agent_config.auth_mode_for_user(user)
    return {
        "user": user,
        "userId": user["id"] if user else None,
        "authMode": mode,
        "role": "owner" if mode in ("local_anonymous", "shared_password") else None,
    }


def _claim_legacy_owner(conn, trip_id: str, user_id: str) -> None:
    conn.execute(
        "INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?) "
        "ON CONFLICT(trip_id, user_id) DO UPDATE SET role='owner'",
        (trip_id, user_id, "owner", clock.iso()),
    )


def require_trip_access(trip_id: str, request: Request | None, *, write: bool = False,
                        owner: bool = False, allow_disabled: bool = True) -> dict[str, Any]:
    """Resolve actor and enforce trip membership/role. Raises TripWiseError on denial."""
    store.init_db()
    store.get_trip_state(trip_id)  # raises NotFoundError if trip does not exist
    actor = resolve_actor(request)
    if not allow_disabled and not agent_config.agent_enabled_for(actor["authMode"]):
        raise TripWiseError("The agent is off here.", code="agent_disabled", status_code=403)
    mode = actor["authMode"]
    if mode == "local_anonymous":
        # Local-first anonymous trust applies only while no accounts exist.
        if accounts_present():
            raise TripWiseError("Sign in required", code="auth_required", status_code=401)
        actor["role"] = "owner"
        return actor
    if mode == "shared_password":
        actor["role"] = "owner"
        return actor
    user = actor["user"]
    assert user is not None and actor["userId"]
    conn = store.connect()
    try:
        member = conn.execute(
            "SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, user["id"])
        ).fetchone()
        any_member = conn.execute("SELECT 1 FROM trip_members WHERE trip_id=? LIMIT 1", (trip_id,)).fetchone()
    finally:
        conn.close()
    if not member and not any_member:
        # Legacy local-first trip: first signed-in user to touch it becomes owner.
        with store.tx() as wc:
            _claim_legacy_owner(wc, trip_id, user["id"])
        role = "owner"
    elif not member:
        raise TripWiseError("You do not have access to this trip", code="forbidden", status_code=403)
    else:
        role = str(member["role"])
    if owner and role != "owner":
        raise TripWiseError("Only the trip owner can do this", code="permission_denied", status_code=403)
    if write and role not in WRITE_ROLES:
        raise TripWiseError("Viewers cannot change this trip", code="forbidden", status_code=403)
    if role not in READ_ROLES:
        raise TripWiseError("You do not have access to this trip", code="forbidden", status_code=403)
    actor["role"] = role
    return actor


def require_agent_enabled(request: Request | None) -> dict[str, Any]:
    actor = resolve_actor(request)
    if not agent_config.agent_enabled_for(actor["authMode"]):
        raise TripWiseError("The agent is off here.", code="agent_disabled", status_code=403)
    return actor


def accounts_present() -> bool:
    """True once a real account sign-in switched the workspace into account mode."""
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT value_json FROM app_settings WHERE key='account_mode'").fetchone()
    finally:
        conn.close()
    if not row:
        return False
    try:
        return bool(json.loads(row["value_json"]))
    except Exception:
        return False


def require_authenticated_actor(request: Request | None) -> dict[str, Any]:
    actor = resolve_actor(request)
    if not actor.get("user") or actor.get("authMode") != "account":
        raise TripWiseError("Sign in required", code="auth_required", status_code=401)
    return actor


def workspace_admin_id() -> str | None:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT id FROM users ORDER BY created_at ASC, rowid ASC LIMIT 1").fetchone()
    finally:
        conn.close()
    return row["id"] if row else None


def require_workspace_admin(request: Request | None) -> dict[str, Any]:
    actor = require_authenticated_actor(request)
    admin_id = workspace_admin_id()
    if not admin_id or actor.get("userId") != admin_id:
        raise TripWiseError("Only the workspace admin can do this", code="permission_denied", status_code=403)
    actor["role"] = "owner"
    return actor
