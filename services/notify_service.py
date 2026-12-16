"""Watch notifications: in-app log + optional SMTP email and phone/webhook push."""
from __future__ import annotations

import json
import os
import secrets
from datetime import timedelta
from typing import Any

from services import clock, store


_SETTING_KEYS = {
    "TRIPWISE_SMTP_HOST": "smtp_host",
    "TRIPWISE_SMTP_PORT": "smtp_port",
    "TRIPWISE_SMTP_USER": "smtp_user",
    "TRIPWISE_SMTP_PASSWORD": "smtp_password",
    "TRIPWISE_SMTP_FROM": "smtp_from",
    "TRIPWISE_SMTP_STARTTLS": "smtp_starttls",
    "TRIPWISE_NOTIFY_EMAIL_TO": "notify_email_to",
    "TRIPWISE_NOTIFY_WEBHOOK_URL": "notify_webhook_url",
    "TRIPWISE_NOTIFY_WEBHOOK_TOKEN": "notify_webhook_token",
}


def _env(key: str, default: str = "") -> str:
    val = os.environ.get(key)
    if val is not None and str(val).strip():
        return str(val).strip()
    sk = _SETTING_KEYS.get(key)
    if sk:
        try:
            saved = store.get_settings().get(sk)
            if isinstance(saved, str) and saved.strip():
                return saved.strip()
            if isinstance(saved, (int, float)):
                return str(saved)
        except Exception:
            pass
    return default


def channels_status() -> dict[str, Any]:
    email_ok = bool(_env("TRIPWISE_SMTP_HOST") and _env("TRIPWISE_NOTIFY_EMAIL_TO")
                    and (_env("TRIPWISE_SMTP_FROM") or _env("TRIPWISE_SMTP_USER")))
    webhook_ok = bool(_env("TRIPWISE_NOTIFY_WEBHOOK_URL"))
    push_count = 0
    try:
        from services import push_service
        push_count = push_service.count_subscriptions()
    except Exception:
        push_count = 0
    return {
        "in_app": {"configured": True},
        "email": {"configured": email_ok, "to": _env("TRIPWISE_NOTIFY_EMAIL_TO") if email_ok else ""},
        "webhook": {"configured": webhook_ok},
        "push": {"configured": push_count > 0, "subscriptions": push_count, "vapidReady": True},
    }


def _deliver_email(subject: str, body: str, to: str | None = None) -> tuple[bool, str]:
    host = _env("TRIPWISE_SMTP_HOST")
    to = str(to or _env("TRIPWISE_NOTIFY_EMAIL_TO") or "").strip()
    sender = _env("TRIPWISE_SMTP_FROM") or _env("TRIPWISE_SMTP_USER")
    if not (host and to and sender):
        return False, "not configured"
    try:
        import smtplib
        from email.message import EmailMessage
        port = int(_env("TRIPWISE_SMTP_PORT", "587") or 587)
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = to
        msg.set_content(body)
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if _env("TRIPWISE_SMTP_STARTTLS", "1").lower() not in ("0", "false", "no", "off"):
                # Never authenticate over a plaintext connection when STARTTLS fails.
                smtp.starttls()
            user = _env("TRIPWISE_SMTP_USER")
            if user:
                smtp.login(user, _env("TRIPWISE_SMTP_PASSWORD"))
            smtp.send_message(msg)
        return True, "sent"
    except Exception as exc:
        return False, str(exc)[:200]


def _deliver_email_to(to: str, subject: str, body: str) -> tuple[bool, str]:
    """Deliver account/invite email to a specific recipient.

    Falls back to the two-argument hook for tests that monkeypatch _deliver_email.
    """
    try:
        return _deliver_email(subject, body, to=to)
    except TypeError:
        return _deliver_email(subject, body)


def _deliver_webhook(subject: str, body: str, meta: dict[str, Any] | None = None) -> tuple[bool, str]:
    url = _env("TRIPWISE_NOTIFY_WEBHOOK_URL")
    if not url:
        return False, "not configured"
    try:
        import httpx
        headers = {"Content-Type": "application/json"}
        token = _env("TRIPWISE_NOTIFY_WEBHOOK_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        payload = {"title": subject, "message": body, "text": f"{subject}: {body}", "meta": meta or {}}
        r = httpx.post(url, json=payload, headers=headers, timeout=6.0)
        return (r.status_code < 400), f"http {r.status_code}"
    except Exception as exc:
        return False, str(exc)[:200]


_BACKOFF_SECONDS = [60, 300, 1800, 7200]
_MAX_ATTEMPTS = 4
WORKER_LOCK_NAME = "notification_outbox_worker"
CLAIM_LEASE_SECONDS = 120


def acquire_worker_lock(name: str = WORKER_LOCK_NAME, owner: str | None = None,
                        ttl_seconds: int = 60) -> str | None:
    """Atomic DB lease lock so only one outbox leader processes deliveries at a time."""
    store.init_db()
    owner = owner or secrets.token_hex(12)
    now_dt = clock.now()
    now = clock.iso(now_dt)
    expires = clock.iso(now_dt + timedelta(seconds=max(5, int(ttl_seconds))))
    with store.tx() as conn:
        cur = conn.execute(
            "INSERT INTO worker_locks(name, owner, expires_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET owner=excluded.owner, expires_at=excluded.expires_at, updated_at=excluded.updated_at "
            "WHERE worker_locks.expires_at = '' OR worker_locks.expires_at <= ? OR worker_locks.owner = ''",
            (name, owner, expires, now, now),
        )
        acquired = cur.rowcount > 0
    return owner if acquired else None


def release_worker_lock(owner: str, name: str = WORKER_LOCK_NAME) -> bool:
    store.init_db()
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM worker_locks WHERE name=? AND owner=?", (name, owner))
        return cur.rowcount > 0


def get_worker_lock(name: str = WORKER_LOCK_NAME) -> dict[str, Any] | None:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM worker_locks WHERE name=?", (name,)).fetchone()
        return {"name": row["name"], "owner": row["owner"], "expiresAt": row["expires_at"], "updatedAt": row["updated_at"]} if row else None
    finally:
        conn.close()


def _enqueue_outbox(trip_id: str, event_id: str | None, channel: str, dedupe_key: str,
                    title: str, body: str, meta: dict[str, Any] | None) -> str | None:
    now = clock.iso()
    oid = secrets.token_hex(16)
    with store.tx() as conn:
        existing = conn.execute("SELECT id, status FROM notification_outbox WHERE dedupe_key=?", (dedupe_key,)).fetchone()
        if existing:
            return None
        conn.execute(
            "INSERT INTO notification_outbox(id, trip_id, event_id, channel, dedupe_key, subject, body, meta_json, "
            "status, attempts, next_attempt_at, last_error, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (oid, trip_id, event_id, channel, dedupe_key, title, body, json.dumps(meta or {}, ensure_ascii=False),
             "pending", 0, now, "", now, now),
        )
    return oid


def _attempt_outbox(row) -> dict[str, Any] | None:
    channel = row["channel"]
    if channel == "email":
        ok, detail = _deliver_email(row["subject"], row["body"])
    elif channel == "webhook":
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except Exception:
            meta = {}
        ok, detail = _deliver_webhook(row["subject"], row["body"], meta)
    elif channel == "push":
        from services import push_service
        try:
            meta = json.loads(row["meta_json"] or "{}")
        except Exception:
            meta = {}
        ok, detail = push_service.deliver(row["trip_id"], row["subject"], row["body"], meta)
    else:
        return None
    attempts = int(row["attempts"] or 0) + 1
    now_dt = clock.now()
    if ok:
        new_status, next_at = "sent", clock.iso(now_dt)
    elif attempts >= _MAX_ATTEMPTS:
        new_status, next_at = "failed", clock.iso(now_dt)
    else:
        delay = _BACKOFF_SECONDS[min(attempts - 1, len(_BACKOFF_SECONDS) - 1)]
        new_status, next_at = "pending", clock.iso(now_dt + timedelta(seconds=delay))
    with store.tx() as conn:
        conn.execute(
            "UPDATE notification_outbox SET status=?, attempts=?, next_attempt_at=?, last_error=?, updated_at=?, "
            "claimed_by='', claimed_until='' WHERE id=?",
            (new_status, attempts, next_at, "" if ok else str(detail)[:200], clock.iso(now_dt), row["id"]),
        )
    return store.add_notification(row["trip_id"], channel, "sent" if ok else "failed",
                                  row["subject"], row["body"], row["event_id"], detail)


def _claim_outbox_row(oid: str, owner: str, now_dt) -> bool:
    now = clock.iso(now_dt)
    until = clock.iso(now_dt + timedelta(seconds=CLAIM_LEASE_SECONDS))
    with store.tx() as conn:
        cur = conn.execute(
            "UPDATE notification_outbox SET claimed_by=?, claimed_until=?, updated_at=? "
            "WHERE id=? AND status='pending' AND (claimed_until='' OR claimed_until<=?)",
            (owner, until, now, oid, now),
        )
        return cur.rowcount == 1


def process_outbox(limit: int = 100, worker_id: str | None = None) -> list[dict[str, Any]]:
    """Retry due outbound deliveries with backoff under a single-leader DB lock + per-row claims."""
    store.init_db()
    owner = acquire_worker_lock(owner=worker_id)
    if not owner:
        return []
    try:
        now_dt = clock.now()
        now_iso = clock.iso(now_dt)
        conn = store.connect()
        try:
            rows = conn.execute(
                "SELECT * FROM notification_outbox WHERE status='pending' AND next_attempt_at<=? "
                "AND (claimed_until='' OR claimed_until<=?) ORDER BY next_attempt_at ASC LIMIT ?",
                (now_iso, now_iso, int(limit)),
            ).fetchall()
        finally:
            conn.close()
        made: list[dict[str, Any]] = []
        for row in rows:
            if not _claim_outbox_row(row["id"], owner, now_dt):
                continue  # another worker claimed it first
            try:
                created = _attempt_outbox(row)
            except Exception as exc:
                # Unexpected worker error: release the claim and leave the row for a later retry.
                with store.tx() as conn:
                    conn.execute("UPDATE notification_outbox SET claimed_by='', claimed_until='', last_error=?, updated_at=? WHERE id=?",
                                 (f"worker error: {exc}"[:200], clock.iso(), row["id"]))
                continue
            if created:
                made.append(created)
        return made
    finally:
        release_worker_lock(owner=owner)


def list_outbox(trip_id: str | None = None) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        q = "SELECT * FROM notification_outbox"
        args: tuple[Any, ...] = ()
        if trip_id:
            q += " WHERE trip_id=?"
            args = (trip_id,)
        rows = conn.execute(q + " ORDER BY created_at DESC LIMIT 100", args).fetchall()
        return [{"id": r["id"], "tripId": r["trip_id"], "eventId": r["event_id"], "channel": r["channel"],
                 "status": r["status"], "attempts": r["attempts"], "nextAttemptAt": r["next_attempt_at"],
                 "lastError": r["last_error"], "subject": r["subject"], "createdAt": r["created_at"]} for r in rows]
    finally:
        conn.close()


def notify_event(trip_id: str, event_id: str | None, title: str, body: str,
                 meta: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Always record an in-app notification; additionally queue/push email and webhook if configured."""
    store.init_db()
    store.get_trip_state(trip_id)
    rows = [store.add_notification(trip_id, "in_app", "delivered", title, body, event_id)]
    try:
        from services.agent import shadow as _shadow
        quiet = _shadow.quiet_hours_suppressed(trip_id)
    except Exception:
        quiet = False
    if quiet:
        # Quiet hours suppress external channels; the in-app row remains as the durable record.
        try:
            from services.agent import events as _agent_events
            _agent_events.append_event(trip_id, "notification.deferred_quiet", {
                "eventId": event_id, "title": str(title or "")[:300],
                "channels": ["email", "webhook", "push"],
            })
        except Exception:
            pass
        return rows
    status = channels_status()
    base_key = event_id or secrets.token_hex(12)
    queued_ids: list[str] = []
    if status["email"]["configured"]:
        oid = _enqueue_outbox(trip_id, event_id, "email", f"{trip_id}:{base_key}:email", title, body, meta)
        if oid:
            queued_ids.append(oid)
    if status["webhook"]["configured"]:
        oid = _enqueue_outbox(trip_id, event_id, "webhook", f"{trip_id}:{base_key}:webhook", title, body, meta)
        if oid:
            queued_ids.append(oid)
    push_ok = False
    try:
        from services import push_service
        push_ok = push_service.count_subscriptions(trip_id) > 0
    except Exception:
        push_ok = False
    if push_ok:
        oid = _enqueue_outbox(trip_id, event_id, "push", f"{trip_id}:{base_key}:push", title, body, meta)
        if oid:
            queued_ids.append(oid)
    if queued_ids:
        process_outbox(limit=20)
    if status["email"]["configured"] or status["webhook"]["configured"] or push_ok:
        recent = list_notifications(trip_id, limit=20)
        # return notification rows created for this event (plus the in_app row)
        event_rows = [r for r in recent if (event_id is not None and r.get("eventId") == event_id)
                      or (event_id is None and r.get("title") == title)]
        if event_rows:
            return rows + [r for r in event_rows if r.get("channel") != "in_app"]
    return rows


def list_notifications(trip_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    store.init_db()
    return store.list_notifications(trip_id, limit)
