"""Manual flight status fallback (P3 foundation until a live flight-status provider is connected)."""
from __future__ import annotations

from typing import Any

from services import clock, notify_service, store
from services.errors import TripWiseError

STATUSES = ("on_time", "delayed", "cancelled", "gate_changed")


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
                "status": "unknown", "delayMin": 0, "gate": "", "terminal": "", "note": "", "source": "manual", "updatedAt": ""}
    return {
        "set": True, "flightNo": flight.get("flightNo") or "", "airline": flight.get("airline") or "",
        "status": row["status"], "delayMin": row["delay_min"], "gate": row["gate"], "terminal": row["terminal"],
        "note": row["note"], "source": row["source"], "updatedAt": row["updated_at"],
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
