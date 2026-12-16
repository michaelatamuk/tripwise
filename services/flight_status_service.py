"""Flight status with manual fallback plus an explicit live provider adapter hook (4.1a)."""
from __future__ import annotations

from typing import Any

from services import clock, notify_service, store
from services.errors import TripWiseError

STATUSES = ("on_time", "delayed", "cancelled", "gate_changed")
_LIVE_ADAPTERS: list[Any] = []


def _adapter_name(adapter: Any) -> str:
    return str(getattr(adapter, "provider", "") or getattr(adapter, "name", "") or adapter.__class__.__name__)


def register_live_adapter(adapter: Any) -> None:
    """Register a live flight-status adapter (must expose fetch_status(flight, state))."""
    _LIVE_ADAPTERS.append(adapter)


def clear_live_adapters() -> None:
    _LIVE_ADAPTERS.clear()


def list_live_adapters() -> list[str]:
    return [_adapter_name(a) for a in _LIVE_ADAPTERS]


def provider_status() -> dict[str, Any]:
    adapters = list_live_adapters()
    return {
        "configured": bool(adapters),
        "adapters": adapters,
        "sourceType": "live" if adapters else "manual",
    }


def get_status(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM flight_status WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()
    flight = (state.get("selections") or {}).get("flight") or {}
    if not row:
        return {"set": False, "flightNo": flight.get("flightNo") or "", "airline": flight.get("airline") or "",
                "status": "unknown", "delayMin": 0, "gate": "", "terminal": "", "note": "",
                "source": "manual", "sourceType": "none", "provider": "", "updatedAt": ""}
    source = str(row["source"] or "manual")
    is_live = source.startswith("live:")
    return {
        "set": True, "flightNo": flight.get("flightNo") or "", "airline": flight.get("airline") or "",
        "status": row["status"], "delayMin": row["delay_min"], "gate": row["gate"], "terminal": row["terminal"],
        "note": row["note"], "source": source, "sourceType": "live" if is_live else "manual",
        "provider": source.split(":", 1)[1] if is_live else "", "updatedAt": row["updated_at"],
    }


def set_status(trip_id: str, status: str, delay_min: int = 0, gate: str = "", terminal: str = "", note: str = "") -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    st = str(status or "").strip().lower()
    if st not in STATUSES:
        raise TripWiseError("Status must be on_time, delayed, cancelled or gate_changed", code="invalid_schema", status_code=422)
    try:
        delay = int(delay_min or 0)
    except (TypeError, ValueError) as exc:
        raise TripWiseError("delayMin must be a number", code="invalid_schema", status_code=422) from exc
    if delay < 0 or delay > 1440:
        raise TripWiseError("delayMin must be between 0 and 1440", code="invalid_schema", status_code=422)
    if st in ("delayed", "gate_changed") and st == "delayed" and delay <= 0:
        delay = 30
    gate = str(gate or "").strip()[:40]
    terminal = str(terminal or "").strip()[:40]
    note = str(note or "").strip()[:300]
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO flight_status(trip_id, status, delay_min, gate, terminal, note, source, updated_at) VALUES(?,?,?,?,?,?,?,?) "
            "ON CONFLICT(trip_id) DO UPDATE SET status=excluded.status, delay_min=excluded.delay_min, gate=excluded.gate, "
            "terminal=excluded.terminal, note=excluded.note, source='manual', updated_at=excluded.updated_at",
            (trip_id, st, delay, gate, terminal, note, "manual", now),
        )
    flight = (state.get("selections") or {}).get("flight") or {}
    label = (flight.get("airline") or "Flight") + (f" {flight.get('flightNo')}" if flight.get("flightNo") else "")
    if st == "on_time":
        title, body = f"{label}: on time", "Flight status marked on time (entered by you)."
    elif st == "delayed":
        title, body = f"{label}: delayed {delay} min", f"Flight delayed by {delay} minutes (entered by you)." + (f" Gate {gate}." if gate else "")
    elif st == "cancelled":
        title, body = f"{label}: cancelled", "Flight marked cancelled (entered by you). Check the airline and re-plan the day."
    else:
        title, body = f"{label}: gate changed", "Gate/terminal changed (entered by you)." + (f" Gate {gate}." if gate else "")
    try:
        notify_service.notify_event(trip_id, None, title, body, {"source": "flight_status", "status": st, "delayMin": delay, "gate": gate, "terminal": terminal})
    except Exception:
        pass
    return get_status(trip_id)


def refresh_live_status(trip_id: str) -> dict[str, Any]:
    """Ask configured live flight-status adapters; never invent live data.

    Without an adapter (or with invalid/unavailable provider output) the existing
    manual status row is left untouched and the response explains why honestly.
    """
    store.init_db()
    state = store.get_trip_state(trip_id)
    flight = (state.get("selections") or {}).get("flight") or {}
    if not flight or not (flight.get("flightNo") or flight.get("airline")):
        return {"ok": False, "refreshed": False, "reason": "no_flight", "sourceType": "unavailable",
                "message": "Select a flight first.", "status": get_status(trip_id)}
    if not _LIVE_ADAPTERS:
        return {"ok": False, "refreshed": False, "reason": "provider_not_configured", "sourceType": "unavailable",
                "message": "No live flight status provider is configured. Manual status stays as your own note.",
                "status": get_status(trip_id)}
    errors: list[dict[str, Any]] = []
    for adapter in list(_LIVE_ADAPTERS):
        name = _adapter_name(adapter)
        try:
            data = getattr(adapter, "fetch_status")(flight, state)
            if not isinstance(data, dict) or str(data.get("sourceType") or "").lower() != "live":
                raise ValueError("adapter did not return live data")
            st = str(data.get("status") or "").strip().lower()
            if st not in STATUSES:
                raise ValueError("invalid status")
            delay = int(data.get("delayMin") or 0)
            if delay < 0 or delay > 1440:
                raise ValueError("delayMin out of range")
            provider = str(data.get("provider") or name).strip()[:80] or name[:80]
            now = clock.iso()
            gate = str(data.get("gate") or "").strip()[:40]
            terminal = str(data.get("terminal") or "").strip()[:40]
            note = str(data.get("note") or "").strip()[:300]
            with store.tx() as conn:
                conn.execute(
                    "INSERT INTO flight_status(trip_id, status, delay_min, gate, terminal, note, source, updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(trip_id) DO UPDATE SET status=excluded.status, delay_min=excluded.delay_min, "
                    "gate=excluded.gate, terminal=excluded.terminal, note=excluded.note, "
                    "source=excluded.source, updated_at=excluded.updated_at",
                    (trip_id, st, delay, gate, terminal, note, f"live:{provider}", now),
                )
            return {"ok": True, "refreshed": True, "sourceType": "live", "provider": provider,
                    "status": get_status(trip_id)}
        except Exception as exc:  # noqa: BLE001
            errors.append({"provider": name, "message": str(exc)[:160]})
    return {"ok": False, "refreshed": False, "reason": "provider_error", "sourceType": "unavailable",
            "message": "Live flight status provider is unavailable; manual status was kept.",
            "errors": errors[:3], "status": get_status(trip_id)}
