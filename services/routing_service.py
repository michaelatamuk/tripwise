"""P6-3 routing/transit adapter layer with labelled fallback estimates.

Live routing adapters can be registered (fixtures in tests, or a future real
provider). When none is available or an adapter fails, TripWise returns a
clearly-labelled straight-line estimate and never presents it as live data.
"""
from __future__ import annotations

import math
from typing import Any

from services import clock

WALK_SPEED_KMH = 4.5
DRIVE_SPEED_KMH = 18.0
TRANSIT_SPEED_KMH = 18.0
RAIL_SPEED_KMH = 70.0
FERRY_SPEED_KMH = 25.0
PARKING_MIN = 15
BUFFER_MIN = 10
WAIT_MIN = 10

SUPPORTED_MODES = ("walk", "transit", "bus", "rail", "ferry", "drive")
_LIVE_ADAPTERS: list[Any] = []


class RoutingError(Exception):
    pass


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def register_adapter(adapter: Any) -> None:
    """Register a live routing adapter object (must expose .name and .route(prev, next, mode))."""
    _LIVE_ADAPTERS.append(adapter)


def clear_adapters() -> None:
    _LIVE_ADAPTERS.clear()


def list_adapters() -> list[str]:
    return [str(getattr(a, "name", a.__class__.__name__)) for a in _LIVE_ADAPTERS]


def _adapter_name(adapter: Any) -> str:
    return str(getattr(adapter, "name", "") or adapter.__class__.__name__)


def estimate_leg(prev: dict[str, Any], nxt: dict[str, Any], mode: str = "drive") -> dict[str, Any]:
    m = str(mode or "drive").lower()
    if m not in SUPPORTED_MODES:
        m = "drive"
    if prev.get("lat") is None or nxt.get("lat") is None or prev.get("lng") is None or nxt.get("lng") is None:
        return {"fromId": prev.get("id"), "toId": nxt.get("id"), "distanceKm": 0.0, "minutes": 0.0,
                "mode": m, "sourceType": "estimate", "sourceLabel": "Estimate (no coordinates)",
                "isEstimate": True, "provider": "", "note": "No coordinates for one of the stops."}
    dist = haversine_km(float(prev["lat"]), float(prev["lng"]), float(nxt["lat"]), float(nxt["lng"]))
    if dist < 0.05:
        mins = 0.0
    elif m == "walk":
        mins = (dist / WALK_SPEED_KMH) * 60.0 + BUFFER_MIN
    elif m in ("transit", "bus"):
        mins = (dist / TRANSIT_SPEED_KMH) * 60.0 + WAIT_MIN + BUFFER_MIN
    elif m == "rail":
        mins = (dist / RAIL_SPEED_KMH) * 60.0 + WAIT_MIN + 10 + BUFFER_MIN
    elif m == "ferry":
        mins = (dist / FERRY_SPEED_KMH) * 60.0 + WAIT_MIN + 10 + BUFFER_MIN
    else:
        mins = (dist / DRIVE_SPEED_KMH) * 60.0 + PARKING_MIN + BUFFER_MIN
    return {
        "fromId": prev.get("id"), "toId": nxt.get("id"),
        "distanceKm": round(dist, 2), "minutes": round(mins, 1), "mode": m,
        "sourceType": "estimate", "sourceLabel": "Estimate (straight-line distance)",
        "isEstimate": True, "provider": "",
        "note": "Estimated from straight-line distance and average speed — not live traffic or schedules.",
    }


def get_leg(prev: dict[str, Any], nxt: dict[str, Any], mode: str = "drive",
            when: str | None = None) -> dict[str, Any]:
    """Try registered live routing adapters; fall back to a labelled estimate."""
    m = str(mode or "drive").lower()
    fallback_errors: list[str] = []
    for adapter in list(_LIVE_ADAPTERS):
        name = _adapter_name(adapter)
        try:
            route = getattr(adapter, "route")(prev, nxt, m)
            if not isinstance(route, dict) or str(route.get("sourceType") or "").lower() != "live":
                raise RoutingError("adapter did not return live route data")
            dist = float(route.get("distanceKm"))
            mins = float(route.get("durationMin") if route.get("durationMin") is not None else route.get("minutes"))
            if not math.isfinite(dist) or not math.isfinite(mins) or dist < 0 or mins < 0:
                raise RoutingError("invalid route numbers")
            return {
                "fromId": prev.get("id"), "toId": nxt.get("id"),
                "distanceKm": round(dist, 2), "minutes": round(mins, 1), "mode": m,
                "sourceType": "live", "sourceLabel": f"Live route via {name}",
                "isEstimate": False, "provider": name,
                "checkedAt": route.get("checkedAt") or clock.iso(),
                "note": str(route.get("note") or "")[:200],
            }
        except Exception as exc:
            fallback_errors.append(f"{name}: {exc}")
    est = estimate_leg(prev, nxt, m)
    if when:
        est["requestedAt"] = when
    if fallback_errors:
        est["fallbackReason"] = "; ".join(fallback_errors)[:240]
    return est


def day_legs(state: dict[str, Any], day_index: int, mode: str | None = None) -> dict[str, Any]:
    days = (state.get("itinerary") or {}).get("days") or []
    if day_index < 0 or day_index >= len(days):
        return {"dayIndex": day_index, "mode": mode or "transit", "legs": [], "totalKm": 0.0,
                "totalMinutes": 0.0, "liveCount": 0, "estimateCount": 0, "modeNote": "Unsupported day."}
    if not mode:
        mode = "drive" if (state.get("selections") or {}).get("car") else "transit"
    items = days[day_index].get("items") or []
    legs: list[dict[str, Any]] = []
    for a, b in zip(items, items[1:]):
        if a.get("lat") is None or b.get("lat") is None or a.get("lng") is None or b.get("lng") is None:
            continue
        leg = get_leg(a, b, mode)
        leg.update({"fromName": a.get("activity") or a.get("id") or "", "toName": b.get("activity") or b.get("id") or ""})
        legs.append(leg)
    live = sum(1 for l in legs if l.get("sourceType") == "live")
    return {
        "dayIndex": day_index, "mode": mode, "legs": legs,
        "totalKm": round(sum(float(l.get("distanceKm") or 0) for l in legs), 2),
        "totalMinutes": round(sum(float(l.get("minutes") or 0) for l in legs), 1),
        "liveCount": live, "estimateCount": len(legs) - live,
        "modeNote": "Based on selected transport (car = driving; otherwise public transit / walking).",
    }
