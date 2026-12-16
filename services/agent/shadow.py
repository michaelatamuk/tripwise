"""TW 4.0 M3.4 shadow-mode would-notify log and notification guard."""
from __future__ import annotations

from typing import Any

from services import clock
from services.agent import config as agent_config, events as events_service

SCHEMA_VERSION = "1.0"


def agent_shadow_watches_enabled() -> bool:
    """True only when the agent is enabled in this runtime and shadow watches are on."""
    try:
        enabled = agent_config.agent_enabled_for("local_anonymous")
        return bool(agent_config.shadow_watches_for(enabled))
    except Exception:
        return False


def record_would_notify(trip_id: str, *, kind: str, title: str, body: str,
                        meta: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Persist a would-notify record as a durable agent event; never sends externally."""
    try:
        payload = {
            "schemaVersion": SCHEMA_VERSION,
            "kind": kind,
            "title": str(title or "")[:300],
            "body": str(body or "")[:1200],
            "meta": meta or {},
            "recordedAt": clock.iso(),
        }
        return events_service.append_event(trip_id, "shadow.would_notify", payload)
    except Exception:
        return None


def quiet_hours_suppressed(trip_id: str, at: Any | None = None) -> bool:
    """Whether the trip's brief quiet hours currently suppress proactive notifications."""
    try:
        from services.agent import brief as brief_service, scheduler
        brief = brief_service.get_brief(trip_id)
        return bool(scheduler.is_quiet_now(brief, at))
    except Exception:
        return False
