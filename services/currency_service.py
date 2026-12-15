"""P5-5 currency normalization and offline FX reference snapshot.

No live FX feed is configured; conversions use a clearly-labelled offline
reference snapshot so budget totals can reconcile across provider currencies.
"""
from __future__ import annotations

import re
from typing import Any

SNAPSHOT_AS_OF = "2026-12-01"
SNAPSHOT_SOURCE = "Offline reference snapshot (not live FX rates)"

# rates expressed as USD per 1 unit of currency
FX_TO_USD: dict[str, float] = {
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
SYMBOLS = {
    "USD": "$", "EUR": "€", "GBP": "£", "ILS": "₪", "JPY": "¥",
    "CNY": "CN¥", "INR": "₹", "KRW": "₩", "SGD": "S$", "AED": "AED ",
}
SUPPORTED = list(FX_TO_USD.keys())


def normalize_code(value: Any, fallback: str = "USD") -> str:
    s = str(value or "").strip().upper()
    m = re.match(r"^([A-Z]{3})", s)
    code = m.group(1) if m else ""
    if not code and s:
        for c in SUPPORTED:
            if s == c:
                code = c
                break
    if code in FX_TO_USD:
        return code
    return fallback if fallback in FX_TO_USD else "USD"


def rate_to_usd(code: Any) -> float:
    return float(FX_TO_USD[normalize_code(code)])


def convert(amount: Any, from_code: Any, to_code: Any) -> float:
    try:
        value = float(amount or 0)
    except (TypeError, ValueError):
        value = 0.0
    f = normalize_code(from_code)
    t = normalize_code(to_code)
    if f == t:
        return round(value, 2)
    return round(value * FX_TO_USD[f] / FX_TO_USD[t], 2)


def snapshot() -> dict[str, Any]:
    return {
        "base": "USD",
        "asOf": SNAPSHOT_AS_OF,
        "source": SNAPSHOT_SOURCE,
        "live": False,
        "rates": {code: FX_TO_USD[code] for code in SUPPORTED},
        "symbols": {code: SYMBOLS[code] for code in SUPPORTED},
        "currencies": SUPPORTED,
    }


def display_note() -> str:
    return f"FX rates are an {SNAPSHOT_SOURCE.lower()} as of {SNAPSHOT_AS_OF}."
