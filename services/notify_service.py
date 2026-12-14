"""Watch notifications: in-app log + optional SMTP email and phone/webhook push."""
from __future__ import annotations

import os
from typing import Any

from services import store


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
    return {
        "in_app": {"configured": True},
        "email": {"configured": email_ok, "to": _env("TRIPWISE_NOTIFY_EMAIL_TO") if email_ok else ""},
        "webhook": {"configured": webhook_ok},
    }


def _deliver_email(subject: str, body: str) -> tuple[bool, str]:
    host = _env("TRIPWISE_SMTP_HOST")
    to = _env("TRIPWISE_NOTIFY_EMAIL_TO")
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
                try:
                    smtp.starttls()
                except Exception:
                    pass
            user = _env("TRIPWISE_SMTP_USER")
            if user:
                smtp.login(user, _env("TRIPWISE_SMTP_PASSWORD"))
            smtp.send_message(msg)
        return True, "sent"
    except Exception as exc:
        return False, str(exc)[:200]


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


def notify_event(trip_id: str, event_id: str | None, title: str, body: str,
                 meta: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Always record an in-app notification; additionally push email / webhook if configured."""
    store.init_db()
    rows = [store.add_notification(trip_id, "in_app", "delivered", title, body, event_id)]
    status = channels_status()
    if status["email"]["configured"]:
        ok, detail = _deliver_email(title, body)
        rows.append(store.add_notification(trip_id, "email", "sent" if ok else "failed", title, body, event_id, detail))
    if status["webhook"]["configured"]:
        ok, detail = _deliver_webhook(title, body, meta)
        rows.append(store.add_notification(trip_id, "webhook", "sent" if ok else "failed", title, body, event_id, detail))
    return rows


def list_notifications(trip_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    store.init_db()
    return store.list_notifications(trip_id, limit)
