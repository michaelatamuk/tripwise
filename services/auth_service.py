"""Optional TripWise accounts: email magic-link sign-in and cookie sessions (P4 foundation)."""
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
MAGIC_TTL_MIN = 15
SESSION_TTL_DAYS = 30


def _hash(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def _normalize_email(email: str) -> str:
    value = str(email or "").strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 254:
        raise TripWiseError("Enter a valid email address", code="invalid_schema", status_code=422)
    return value


def _dev_token_allowed(allow_dev_token: bool | None) -> bool:
    if allow_dev_token is not None:
        return bool(allow_dev_token)
    return os.environ.get("TRIPWISE_DEV_AUTH", "").strip().lower() in ("1", "true", "yes", "on")


def request_magic_link(email: str, allow_dev_token: bool | None = None) -> dict[str, Any]:
    store.init_db()
    clean = _normalize_email(email)
    token = secrets.token_urlsafe(32)
    now = clock.now()
    expires = clock.iso(now + timedelta(minutes=MAGIC_TTL_MIN))
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO magic_links(id, email, token_hash, expires_at, used_at, created_at) VALUES(?,?,?,?,?,?)",
            (secrets.token_hex(16), clean, _hash(token), expires, None, clock.iso(now)),
        )
    delivered = False
    channels = notify_service.channels_status()
    if channels.get("email", {}).get("configured"):
        link_hint = "Open TripWise and sign in with this link code: " + token
        try:
            delivered, _ = notify_service._deliver_email_to(clean, "TripWise sign-in link", link_hint)
        except Exception:
            delivered = False
    if delivered:
        return {"ok": True, "delivery": "email"}
    if _dev_token_allowed(allow_dev_token):
        # Local development without SMTP: return the one-time token so the app can finish sign-in.
        return {"ok": True, "delivery": "dev", "devToken": token, "expiresAt": expires}
    raise TripWiseError(
        "Email sign-in is not configured on this server. Ask an administrator to configure SMTP or continue in local mode.",
        code="delivery_unavailable",
        status_code=503,
    )


def verify_magic_link(token: str) -> dict[str, Any]:
    store.init_db()
    raw = str(token or "").strip()
    if not raw:
        raise TripWiseError("Sign-in token is required", code="unauthorized", status_code=401)
    now_iso = clock.iso()
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM magic_links WHERE token_hash=?", (_hash(raw),)).fetchone()
        if not row or row["used_at"]:
            raise TripWiseError("Sign-in link is invalid or already used", code="unauthorized", status_code=401)
        if clock.parse_iso(row["expires_at"]) <= clock.parse_iso(now_iso):
            raise TripWiseError("Sign-in link has expired", code="unauthorized", status_code=401)
        conn.execute("UPDATE magic_links SET used_at=? WHERE id=?", (now_iso, row["id"]))
        email = row["email"]
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user:
            uid = secrets.token_hex(16)
            conn.execute("INSERT INTO users(id, email, created_at) VALUES(?,?,?)", (uid, email, now_iso))
            user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        session_token = secrets.token_urlsafe(32)
        session_expires = clock.iso(clock.parse_iso(now_iso) + timedelta(days=SESSION_TTL_DAYS))
        conn.execute(
            "INSERT INTO sessions(id, user_id, token_hash, expires_at, revoked_at, created_at) VALUES(?,?,?,?,?,?)",
            (secrets.token_hex(16), user["id"], _hash(session_token), session_expires, None, now_iso),
        )
        # First real sign-in switches the workspace from local-first trust to account mode.
        conn.execute(
            "INSERT INTO app_settings(key, value_json, updated_at) VALUES('account_mode','true',?) "
            "ON CONFLICT(key) DO UPDATE SET value_json='true', updated_at=excluded.updated_at",
            (now_iso,),
        )
    return {
        "user": {"id": user["id"], "email": user["email"]},
        "sessionToken": session_token,
        "expiresAt": session_expires,
    }


def get_user_by_session(session_token: str) -> dict[str, Any] | None:
    raw = str(session_token or "").strip()
    if not raw:
        return None
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT u.id, u.email, s.expires_at, s.revoked_at FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=?", (_hash(raw),),
        ).fetchone()
        if not row or row["revoked_at"]:
            return None
        if clock.parse_iso(row["expires_at"]) <= clock.parse_iso(clock.iso()):
            return None
        return {"id": row["id"], "email": row["email"]}
    finally:
        conn.close()


def logout(session_token: str) -> None:
    raw = str(session_token or "").strip()
    if not raw:
        return
    store.init_db()
    with store.tx() as conn:
        conn.execute("UPDATE sessions SET revoked_at=? WHERE token_hash=? AND revoked_at IS NULL",
                     (clock.iso(), _hash(raw)))


def delete_account(user_id: str) -> None:
    store.init_db()
    with store.tx() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        conn.execute("DELETE FROM users WHERE id=?", (user_id,))
        left = conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if not left:
            conn.execute("DELETE FROM app_settings WHERE key='account_mode'")
