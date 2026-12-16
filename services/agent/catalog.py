"""Read-only agent tool catalog for TW 4.0 (M1.4 start).

Rules: only read tools; no arbitrary URL fetch; no apply tool. Each tool returns
plain data, a short summary and evidence IDs minted server-side where appropriate.
"""
from __future__ import annotations

import time
import uuid
from typing import Any

from services import (
    booking_service, clock, collab_service, flight_status_service, memory_service, post_trip_debrief,
    provider_hub, providers, replan_service, routing_service, spend_service, store,
    travel_info_service, watch_service,
)
from services.errors import TripWiseError
from services.agent import evidence as evidence_service

TOOL_SPECS: dict[str, dict[str, Any]] = {
    "get_trip": {"kind": "read", "permission": "read", "args": []},
    "get_weather": {"kind": "read", "permission": "read", "args": ["force"]},
    "get_quotes": {"kind": "read", "permission": "read", "args": []},
    "get_flight_status": {"kind": "read", "permission": "read", "args": []},
    "get_routing": {"kind": "read", "permission": "read", "args": ["dayIndex", "mode"]},
    "get_official_sources": {"kind": "read", "permission": "read", "args": []},
    "get_bookings": {"kind": "read", "permission": "read", "args": []},
    "get_spend": {"kind": "read", "permission": "read", "args": []},
    "get_travel_memory": {"kind": "read", "permission": "read", "args": []},
    "get_group": {"kind": "read", "permission": "read", "args": []},
    "get_debrief": {"kind": "read", "permission": "read", "args": []},
    "get_providers": {"kind": "read", "permission": "read", "args": []},
}


def list_tools() -> list[dict[str, Any]]:
    return [
        {"name": name, **{k: v for k, v in spec.items()}}
        for name, spec in TOOL_SPECS.items()
    ]


def _invalid(message: str, code: str = "invalid_tool", status: int = 422) -> TripWiseError:
    return TripWiseError(message, code=code, status_code=status)


def _record_call(run_id: str | None, trip_id: str, name: str, status: str,
                 args: dict[str, Any] | None, summary: str, duration_ms: int,
                 evidence_id: str | None = None) -> None:
    if not run_id:
        return
    conn = store.connect()
    try:
        run = conn.execute("SELECT 1 FROM agent_runs WHERE id=? AND trip_id=?", (run_id, trip_id)).fetchone()
    finally:
        conn.close()
    if not run:
        return
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_tool_calls(id, run_id, trip_id, tool_name, permission, status, args_redacted_json, "
            "evidence_id, result_summary, duration_ms, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ("tcl_" + uuid.uuid4().hex[:18], run_id, trip_id, name, "read", status,
             str(args or {})[:500], evidence_id, summary[:500], int(duration_ms), clock.iso()),
        )
        conn.execute("UPDATE agent_runs SET tool_calls=tool_calls+1 WHERE id=?", (run_id,))


def _trip_summary(state: dict[str, Any]) -> dict[str, Any]:
    days = (state.get("itinerary") or {}).get("days") or []
    sel = state.get("selections") or {}
    budget = state.get("budget") or {}
    return {
        "id": state.get("id"),
        "title": state.get("title"),
        "origin": state.get("origin"),
        "destination": state.get("destination"),
        "dateFrom": state.get("dateFrom"),
        "dateTo": state.get("dateTo"),
        "travelers": state.get("travelers") or {},
        "budget": {"total": budget.get("total"), "currency": budget.get("currency") or state.get("currency")},
        "revisionSeq": state.get("revisionSeq"),
        "locks": state.get("locks") or {},
        "days": [{"date": d.get("date"), "title": d.get("title"), "items": len(d.get("items") or [])} for d in days],
        "selections": {
            "destination": sel.get("destination"),
            "hotel": (sel.get("hotel") or {}).get("name"),
            "flight": (sel.get("flight") or {}).get("airline"),
            "car": (sel.get("car") or {}).get("company"),
            "attractions": len(sel.get("attractions") or []),
        },
    }


def _tool_get_trip(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    data = _trip_summary(state)
    return {"available": True, "data": data, "summary": f"{data.get('title')} · {len(data.get('days') or [])} days",
            "evidence": []}


def _tool_get_weather(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    forecast = watch_service.get_live_forecast(trip_id, force=bool(args.get("force")))
    if not isinstance(forecast, dict) or forecast.get("status") != "ok":
        return {
            "available": False,
            "reason": (forecast or {}).get("reason") or "unavailable",
            "data": {"status": "unavailable", "forecastEligible": (forecast or {}).get("forecastEligible", False),
                     "forecastStatus": (forecast or {}).get("forecastStatus")},
            "summary": (forecast or {}).get("summary") or "Live forecast unavailable",
            "evidence": [],
        }
    dest = state.get("destination") or state.get("title") or "Destination"
    ev = evidence_service.mint_evidence(
        trip_id, provider=str(forecast.get("provider") or "open-meteo"),
        source_type="live", source_url="https://api.open-meteo.com/v1/forecast",
        label=f"Forecast — {dest}", value=str(forecast.get("summary") or ""),
        raw={"days": forecast.get("days") or [], "peakDate": forecast.get("peakDate"),
             "peakProbability": forecast.get("peakProbability"), "fetchedAt": forecast.get("fetchedAt")},
        method="provider_fetch", fetched_at=forecast.get("fetchedAt"), freshness_seconds=3600,
        run_id=run_id,
    ) if run_id else evidence_service.mint_evidence(
        trip_id, provider=str(forecast.get("provider") or "open-meteo"),
        source_type="live", source_url="https://api.open-meteo.com/v1/forecast",
        label=f"Forecast — {dest}", value=str(forecast.get("summary") or ""),
        raw={"days": forecast.get("days") or [], "peakDate": forecast.get("peakDate"),
             "peakProbability": forecast.get("peakProbability")},
        method="provider_fetch", fetched_at=forecast.get("fetchedAt"), freshness_seconds=3600,
    )
    return {"available": True, "data": forecast, "summary": str(forecast.get("summary") or ""), "evidence": [ev]}


def _tool_get_quotes(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    store.init_db()
    quotes = store.list_provider_quotes(trip_id)
    provider_state = providers.list_providers()
    fresh = [q for q in quotes if q.get("sourceType") == "live"]
    if not fresh:
        configured = [p for p in provider_state if p.get("configured")]
        return {"available": False, "reason": "provider_not_configured" if not configured else "no_quotes",
                "data": {"quotes": [], "providers": provider_state},
                "summary": "Live prices are not available without a configured provider.", "evidence": []}
    evidence_out = []
    for q in fresh[:5]:
        url = q.get("deepLink")
        if not url:
            continue
        try:
            ev = evidence_service.mint_evidence(
                trip_id, provider=str(q.get("provider") or "provider"), source_type="live",
                source_url=str(url), label=f"Live quote — {q.get('itemRef')}",
                value=f"{q.get('price')} {q.get('currency')}", raw={
                    "itemRef": q.get("itemRef"), "price": q.get("price"), "currency": q.get("currency"),
                }, method="provider_fetch", fetched_at=q.get("fetchedAt"), expires_at=q.get("expiresAt"),
                run_id=run_id,
            )
            evidence_out.append(ev)
        except TripWiseError:
            continue
    return {"available": True, "data": {"quotes": fresh, "providers": provider_state},
            "summary": f"{len(fresh)} live quote(s), {len(evidence_out)} with proof link",
            "evidence": evidence_out}


def _tool_get_flight_status(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    status = flight_status_service.get_status(trip_id)
    if not status.get("set"):
        return {"available": False, "reason": "not_set", "data": status,
                "summary": "No flight status entered yet (live tracking needs a provider).", "evidence": []}
    label = " ".join(x for x in (status.get("airline"), status.get("flightNo")) if x) or "Flight"
    val = status.get("status") + (f" +{status.get('delayMin')} min" if status.get("delayMin") else "")
    ev = evidence_service.mint_evidence(
        trip_id, provider="manual_user", source_type="official", source_url=None,
        label=f"Flight status — {label}", value=val,
        raw={"status": status.get("status"), "delayMin": status.get("delayMin"), "gate": status.get("gate"),
             "terminal": status.get("terminal"), "updatedAt": status.get("updatedAt")},
        method="manual_entry", fetched_at=status.get("updatedAt") or clock.iso(), run_id=run_id,
    )
    return {"available": True, "data": status, "summary": f"{label}: {val} (entered by you)", "evidence": [ev]}


def _tool_get_routing(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    day_index = args.get("dayIndex")
    days = (state.get("itinerary") or {}).get("days") or []
    if isinstance(day_index, bool) or not isinstance(day_index, int) or not (0 <= day_index < len(days)):
        raise _invalid("dayIndex must be a valid itinerary day", "dayIndex")
    mode = args.get("mode") if args.get("mode") in routing_service.SUPPORTED_MODES else None
    legs = routing_service.day_legs(state, day_index, mode)
    summary = f"Day {day_index + 1}: {legs.get('totalKm')} km, ~{legs.get('totalMinutes')} min ({legs.get('liveCount')} live / {legs.get('estimateCount')} estimate)"
    evidence_out = []
    if legs.get("estimateCount", 0) > 0 or legs.get("liveCount", 0) == 0:
        evidence_out.append(evidence_service.mint_evidence(
            trip_id, provider="routing_estimate", source_type="estimate", source_url=None,
            label=f"Travel estimates — Day {day_index + 1}", value=summary,
            raw={"totalKm": legs.get("totalKm"), "totalMinutes": legs.get("totalMinutes"),
                 "mode": legs.get("mode"), "liveCount": legs.get("liveCount"),
                 "estimateCount": legs.get("estimateCount")},
            method="local_computation", run_id=run_id,
        ))
    return {"available": True, "data": legs, "summary": summary, "evidence": evidence_out}


def _tool_get_official_sources(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    dest = state.get("destination") or state.get("title") or ""
    info = travel_info_service.destination_info(str(dest), state.get("origin") or "")
    profile = info.get("profile") or {}
    links = profile.get("links") or info.get("general") or []
    ev = evidence_service.mint_evidence(
        trip_id, provider="travel_info_service", source_type="official",
        source_url=(links[0].get("url") if links and links[0].get("url") else None),
        label=f"Official source links — {profile.get('country') or dest or 'general'}",
        value=f"{len(links)} curated official link(s); checked {profile.get('checkedAt') or travel_info_service.CHECKED_AT}",
        raw={"country": profile.get("country"), "links": links, "emergency": profile.get("emergency")},
        method="curated_link", fetched_at=clock.iso(), freshness_seconds=30 * 86400, run_id=run_id,
    )
    return {"available": True, "data": info, "summary": "Curated official links (verify before travel).", "evidence": [ev]}


_SENSITIVE_BOOKING_KEY_PARTS = ("card", "cvv", "cvc", "pan", "payment", "password", "pin", "secret")


def _safe_booking_value(value: Any, key: str = "") -> Any:
    if key and any(part in key.lower() for part in _SENSITIVE_BOOKING_KEY_PARTS):
        return None
    if isinstance(value, str):
        return booking_service.redact_payment(value)[0]
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if any(part in str(k).lower() for part in _SENSITIVE_BOOKING_KEY_PARTS):
                continue
            out[k] = _safe_booking_value(v, str(k))
        return out
    if isinstance(value, list):
        return [_safe_booking_value(v) for v in value[:50]]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(booking_service.redact_payment(str(value))[0])[:500]


def _tool_get_bookings(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    bookings = [_safe_booking_value(b) for b in (state.get("bookings") or []) if isinstance(b, dict)]
    docs = state.get("documents") or []
    summary = f"{len(bookings)} booking(s), {len(docs)} document(s)"
    return {"available": True, "data": {"bookings": bookings, "documentCount": len(docs)}, "summary": summary, "evidence": []}


def _tool_get_spend(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    data = spend_service.budget_summary(trip_id)
    return {"available": True, "data": data,
            "summary": f"actual {data.get('actual')} / budget {data.get('budgetTotal')}; remaining {data.get('remaining')}",
            "evidence": []}


def _tool_get_travel_memory(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    items = [m for m in memory_service.list_memories() if m.get("enabled")]
    safe = [{"key": m.get("key"), "value": m.get("value"), "confidence": m.get("confidence")} for m in items]
    return {"available": True, "data": {"memories": safe},
            "summary": f"{len(safe)} enabled travel memory item(s)", "evidence": []}


def _tool_get_group(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    raw = collab_service.list_members(trip_id)
    members = raw.get("members") or []
    # Do not expose member emails to model context; counts and roles are enough for planning.
    safe = {"memberCount": len(members),
            "roles": {m.get("role") for m in members} if members else set(),
            "pendingInvites": len(raw.get("pendingInvites") or [])}
    safe["roles"] = sorted(r for r in safe["roles"] if r)
    return {"available": True, "data": {**safe, "title": state.get("title")},
            "summary": f"{safe['memberCount']} trip member(s)", "evidence": []}


def _tool_get_debrief(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    data = post_trip_debrief.build_debrief(trip_id)
    spend = data.get("spend") or {}
    return {"available": True, "data": data,
            "summary": f"{data.get('daysCount')} day(s); actual {spend.get('actual')} / planned {spend.get('plannedAllIn')}; "
                       f"{len(data.get('suggestions') or [])} suggestion(s)",
            "evidence": []}


def _tool_get_providers(trip_id: str, args: dict[str, Any], run_id: str | None) -> dict[str, Any]:
    data = provider_hub.get_capabilities()
    live = data.get("liveData") or {}
    configured = [k for k in ("quotes", "routing", "flightStatus", "offlineMaps") if live.get(k)]
    return {"available": True, "data": data,
            "summary": "Live providers: " + (", ".join(configured) if configured else "none configured"),
            "evidence": []}


_DISPATCH = {
    "get_trip": _tool_get_trip,
    "get_weather": _tool_get_weather,
    "get_quotes": _tool_get_quotes,
    "get_flight_status": _tool_get_flight_status,
    "get_routing": _tool_get_routing,
    "get_official_sources": _tool_get_official_sources,
    "get_bookings": _tool_get_bookings,
    "get_spend": _tool_get_spend,
    "get_travel_memory": _tool_get_travel_memory,
    "get_group": _tool_get_group,
    "get_debrief": _tool_get_debrief,
    "get_providers": _tool_get_providers,
}


def call_tool(trip_id: str, tool_name: str, args: dict[str, Any] | None = None, *,
              run_id: str | None = None) -> dict[str, Any]:
    """Call one read-only tool; logs a redacted agent_tool_calls row when run_id is given."""
    store.init_db()
    if tool_name not in TOOL_SPECS:
        raise _invalid(f"Unknown tool: {tool_name}")
    spec = TOOL_SPECS[tool_name]
    args = args or {}
    if not isinstance(args, dict):
        raise _invalid("Tool args must be an object")
    unknown = set(args.keys()) - set(spec["args"])
    if unknown:
        raise _invalid(f"Unknown argument for {tool_name}: {sorted(unknown)[0]}")
    # Validate trip exists before any handler work.
    store.get_trip_state(trip_id)
    started = time.perf_counter()
    try:
        out = _DISPATCH[tool_name](trip_id, args, run_id)
        status = "ok" if out.get("available") else "unavailable"
    except TripWiseError as exc:
        _record_call(run_id, trip_id, tool_name, "error", args, exc.message, (time.perf_counter() - started) * 1000)
        raise
    except Exception as exc:
        _record_call(run_id, trip_id, tool_name, "error", args, str(exc), (time.perf_counter() - started) * 1000)
        raise _invalid(f"{tool_name} failed: {exc}", code="tool_unavailable", status=503) from exc
    ev = out.get("evidence") or []
    _record_call(run_id, trip_id, tool_name, status, args, out.get("summary") or "",
                 (time.perf_counter() - started) * 1000, ev[0]["id"] if ev else None)
    return {**out, "tool": tool_name}
