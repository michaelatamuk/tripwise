"""P5-5 currency normalization, offline snapshot and optional refresher.

Live FX fetch is opt-in (button / POST /api/currency/refresh); when no live
snapshot is saved (or refresh fails) conversions use a clearly-labelled offline
reference snapshot.
"""
from __future__ import annotations

import re
from typing import Any

from services import clock, store

SNAPSHOT_AS_OF = "2026-12-01"
SNAPSHOT_SOURCE = "Offline reference snapshot (not live FX rates)"
OFFLINE_RATES: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "ILS": 0.27,
    "JPY": 0.0067,
    "CNY": 0.14,
    "INR": 0.012,
    "KRW": 0.00074,
    "SGD": 0.74,
    "AED": 0.272,
}
FX_TO_USD: dict[str, float] = dict(OFFLINE_RATES)
SYMBOLS = {
    "USD": "$", "EUR": "€", "GBP": "£", "ILS": "₪", "JPY": "¥",
    "CNY": "CN¥", "INR": "₹", "KRW": "₩", "SGD": "S$", "AED": "AED ",
}
SUPPORTED = list(OFFLINE_RATES.keys())
_LIVE_URL = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json"


def _valid_rates(rates: Any) -> dict[str, float] | None:
    if not isinstance(rates, dict):
        return None
    out: dict[str, float] = {}
    for code in SUPPORTED:
        try:
            v = float(rates.get(code))
        except (TypeError, ValueError):
            return None
        if v <= 0:
            return None
        out[code] = v
    if abs(out.get("USD", 0) - 1.0) > 1e-6:
        out["USD"] = 1.0
    return out


def _saved_snapshot() -> dict[str, Any] | None:
    try:
        saved = store.get_settings().get("fx_snapshot")
    except Exception:
        return None
    if not isinstance(saved, dict):
        return None
    rates = _valid_rates(saved.get("rates"))
    if not rates:
        return None
    return {"base": "USD", "asOf": str(saved.get("asOf") or SNAPSHOT_AS_OF),
            "source": str(saved.get("source") or "Saved FX snapshot"),
            "live": bool(saved.get("live")),
            "rates": rates}


def get_rates() -> dict[str, float]:
    saved = _saved_snapshot()
    return dict(saved["rates"]) if saved else dict(OFFLINE_RATES)


def normalize_code(value: Any, fallback: str = "USD") -> str:
    s = str(value or "").strip().upper()
    m = re.match(r"^([A-Z]{3})", s)
    code = m.group(1) if m else ""
    if code in OFFLINE_RATES:
        return code
    return fallback if fallback in OFFLINE_RATES else "USD"


def rate_to_usd(code: Any) -> float:
    return float(get_rates()[normalize_code(code)])


def convert(amount: Any, from_code: Any, to_code: Any) -> float:
    try:
        value = float(amount or 0)
    except (TypeError, ValueError):
        value = 0.0
    f = normalize_code(from_code)
    t = normalize_code(to_code)
    if f == t:
        return round(value, 2)
    rates = get_rates()
    return round(value * rates[f] / rates[t], 2)


def snapshot() -> dict[str, Any]:
    saved = _saved_snapshot()
    if saved:
        return {**saved, "symbols": {c: SYMBOLS[c] for c in SUPPORTED}, "currencies": SUPPORTED}
    return {
        "base": "USD",
        "asOf": SNAPSHOT_AS_OF,
        "source": SNAPSHOT_SOURCE,
        "live": False,
        "rates": {code: OFFLINE_RATES[code] for code in SUPPORTED},
        "symbols": {code: SYMBOLS[code] for code in SUPPORTED},
        "currencies": SUPPORTED,
    }


def refresh_rates(timeout: float = 8.0) -> dict[str, Any]:
    """Fetch current USD-based rates (free currency-api feed) and save them with a timestamp."""
    import httpx
    store.init_db()
    try:
        resp = httpx.get(_LIVE_URL, timeout=timeout)
        if resp.status_code != 200:
            return {"ok": False, "error": f"Rate feed returned http {resp.status_code}", "snapshot": snapshot()}
        payload = resp.json()
        raw = payload.get("usd") if isinstance(payload, dict) else None
        if not isinstance(raw, dict):
            return {"ok": False, "error": "Rate feed returned an unexpected format", "snapshot": snapshot()}
        rates: dict[str, float] = {}
        for code in SUPPORTED:
            key = code.lower()
            try:
                val = float(raw.get(key))
            except (TypeError, ValueError):
                val = 0.0
            if val <= 0:
                return {"ok": False, "error": f"Rate feed is missing {code}", "snapshot": snapshot()}
            rates[code] = round(val, 8)
        rates["USD"] = 1.0
        snap = {"base": "USD", "asOf": clock.now().date().isoformat(),
                "source": "Live reference feed (currency-api, saved snapshot)", "live": True, "rates": rates}
        store.set_setting("fx_snapshot", snap)
        return {"ok": True, "snapshot": snapshot()}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200], "snapshot": snapshot()}


def clear_saved_snapshot() -> None:
    """Reset to the offline reference snapshot (used by tests/settings)."""
    store.init_db()
    store.set_setting("fx_snapshot", None)


def display_note() -> str:
    return f"FX rates are an {SNAPSHOT_SOURCE.lower()} as of {SNAPSHOT_AS_OF}."
