"""Agent feature flags, capability matrix and mode helpers (4.0 foundation)."""
from __future__ import annotations

import os
from typing import Any

from config import settings

TRUE_VALUES = {"1", "true", "yes", "on"}


def _truthy_env(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in TRUE_VALUES


def _hosted_or_ephemeral() -> bool:
    if os.environ.get("TRIPWISE_ACCESS_PASSWORD", "").strip():
        return True
    if os.environ.get("RENDER", "").strip() or os.environ.get("RENDER_SERVICE_ID", "").strip():
        return True
    if _truthy_env("TRIPWISE_QUICK_LITE"):
        return True
    return False


def auth_mode_for_user(user: dict[str, Any] | None) -> str:
    if user:
        return "account"
    if os.environ.get("TRIPWISE_ACCESS_PASSWORD", "").strip():
        return "shared_password"
    return "local_anonymous"


def agent_enabled_for(auth_mode: str) -> bool:
    """Explicit env wins; otherwise local loopback works and hosted/free defaults off."""
    raw = os.environ.get("TRIPWISE_AGENT_ENABLED")
    if raw is not None and str(raw).strip() != "":
        return str(raw).strip().lower() in TRUE_VALUES
    if auth_mode == "local_anonymous" and not _hosted_or_ephemeral():
        return True
    return False


def scheduler_enabled_for(enabled: bool) -> bool:
    if not enabled:
        return False
    return _truthy_env("TRIPWISE_AGENT_SCHEDULER", False)


def shadow_watches_for(enabled: bool) -> bool:
    if not enabled:
        return False
    return _truthy_env("TRIPWISE_AGENT_SHADOW_WATCHES", True)


def _has_model_key() -> bool:
    return bool(
        os.environ.get("OPENJIUWEN_API_KEY", "").strip()
        or os.environ.get("ANTHROPIC_API_KEY", "").strip()
        or os.environ.get("DEEPSEEK_API_KEY", "").strip()
        or getattr(settings, "openjiuwen_api_key", "")
    )


def _has_price_provider() -> bool:
    # Live quote capability turns on only when an explicit adapter is registered.
    try:
        from services import providers
        return any(bool(p.get("configured")) for p in providers.list_providers())
    except Exception:
        return False


def _cap(state: str, reason: str | None = None, reason_key: str | None = None,
         modes: list[str] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"state": state, "reason": reason, "reasonKey": reason_key}
    if modes is not None:
        out["modes"] = modes
    return out


def build_capabilities(enabled: bool, auth_mode: str) -> dict[str, Any]:
    """Return the canonical capability response (Appendix C.7 / E)."""
    scheduler = scheduler_enabled_for(enabled)
    shadow = shadow_watches_for(enabled)
    if not enabled:
        disabled = _cap("disabled", "The agent is off here.", "agent.reason.demoAgentOff")
        caps = {
            key: dict(disabled)
            for key in (
                "plan_trip", "edit_trip", "watch_weather", "watch_trip_event",
                "today_briefing", "reflow_day", "calendar_update", "memory_proposal",
                "watch_prices", "group_consensus", "post_trip_debrief",
            )
        }
        # Deterministic pre-trip guardrails are separate from model/agent missions.
        caps["planning_advisories"] = _cap("enabled", None, None, ["local"])
    else:
        has_model = _has_model_key()
        caps = {
            "plan_trip": _cap("enabled", None, None, ["quick", "deep"]) if has_model else _cap(
                "sample_only", "Instant Preview demo only — add a model key for real planning.", "agent.reason.modelNeeded", ["sample"]),
            "edit_trip": _cap("enabled", None, None, ["quick", "deep"]) if has_model else _cap(
                "sample_only", "Preset sample edits only — add a model key for real edits.", "agent.reason.modelNeeded", ["sample"]),
            "watch_weather": _cap(
                "enabled" if scheduler else "enabled", "Watches run only while TripWise is open." if not scheduler else None,
                "agent.reason.watchesNeedOpenApp" if not scheduler else None, ["while_open"]),
            "watch_trip_event": _cap("enabled", None, None, ["manual"]),
            "today_briefing": _cap("enabled", None, None, ["local"]),
            "reflow_day": _cap("enabled", None, None, ["quick", "deep"]) if has_model else _cap(
                "sample_only", "Sample reflow presets only — add a model key for live choices.", "agent.reason.modelNeeded", ["sample"]),
            "calendar_update": _cap("enabled", None, None, ["local"]),
            "memory_proposal": _cap("enabled", None, None, ["quick", "deep"]) if has_model else _cap(
                "disabled", "Needs Quick Planning with a model key.", "agent.reason.modelNeeded"),
            "watch_prices": _cap(
                "disabled" if not _has_price_provider() else "enabled",
                "Live prices need a provider key." if not _has_price_provider() else None,
                "agent.reason.providerNeeded" if not _has_price_provider() else None),
            "group_consensus": _cap("enabled", None, None, ["local"]),
            "post_trip_debrief": _cap("enabled", None, None, ["local"]),
            "planning_advisories": _cap("enabled", None, None, ["local", "offline"]),
        }
    return {
        "schemaVersion": "1.0",
        "authMode": auth_mode,
        "agentEnabled": bool(enabled),
        "schedulerEnabled": bool(scheduler),
        "shadowWatches": bool(shadow),
        "capabilities": caps,
    }
