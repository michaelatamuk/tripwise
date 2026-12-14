"""Provider adapter layer for live prices/quotes (TripWise 3.0 P2 foundation).

Adapters are pluggable by area (flights, hotels, cars, attractions). With no
adapter/key configured, refresh reports `provider_not_configured` and never
invents a live quote. Tests register fixture adapters via `register_adapter`.
"""
from __future__ import annotations

import math
import os
from datetime import timedelta
from typing import Any
from urllib.parse import urlparse

from services import clock, store

AREAS = ("flights", "hotels", "cars", "attractions")
_ADAPTERS: dict[str, Any] = {}


class ProviderError(Exception):
    def __init__(self, message: str, code: str = "provider_error"):
        super().__init__(message)
        self.code = code


def register_adapter(area: str, adapter: Any) -> None:
    if area not in AREAS:
        raise ValueError(f"Unknown provider area: {area}")
    _ADAPTERS[area] = adapter


def clear_adapters() -> None:
    _ADAPTERS.clear()


def adapter_provider_name(adapter: Any) -> str:
    return str(getattr(adapter, "provider", "") or getattr(adapter, "name", "") or "provider")


def list_providers() -> list[dict[str, Any]]:
    out = []
    for area in AREAS:
        adapter = _ADAPTERS.get(area)
        out.append({
            "area": area,
            "provider": adapter_provider_name(adapter) if adapter else None,
            "configured": adapter is not None,
        })
    return out


def area_for_ref(item_ref: str) -> str:
    ref = str(item_ref or "").strip().lower()
    if ref.startswith("flight"):
        return "flights"
    if ref.startswith("hotel"):
        return "hotels"
    if ref.startswith("car"):
        return "cars"
    return "attractions"


def default_item_refs(state: dict[str, Any]) -> list[str]:
    sel = state.get("selections") or {}
    refs: list[str] = []
    flight = sel.get("flight") or {}
    if flight.get("airline") or flight.get("flightNo") or flight.get("price"):
        refs.append("flight")
    hotel = sel.get("hotel") or {}
    if hotel.get("name") or hotel.get("total"):
        refs.append("hotel")
    car = sel.get("car") or {}
    if car.get("company") or car.get("model") or car.get("pricePerDay") or car.get("total"):
        refs.append("car")
    for idx, attraction in enumerate(sel.get("attractions") or []):
        if isinstance(attraction, dict):
            refs.append("attraction:" + str(attraction.get("id") or idx))
    return refs


def _ttl_seconds() -> int:
    try:
        return max(0, int(os.environ.get("TRIPWISE_QUOTE_TTL_SEC", "1800") or 1800))
    except ValueError:
        return 1800


def _is_fresh(quote: dict[str, Any], now_iso: str) -> bool:
    expires = quote.get("expiresAt")
    if not expires:
        return False
    try:
        return clock.parse_iso(str(expires)) > clock.parse_iso(now_iso)
    except Exception:
        return False


def _valid_url(url: Any) -> str | None:
    if not url:
        return None
    text = str(url).strip()
    try:
        parsed = urlparse(text)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return text
    except Exception:
        pass
    return None


def normalize_quote(trip_id: str, item_ref: str, data: Any, now_iso: str, ttl: int) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ProviderError("Provider returned an invalid quote", "invalid_quote")
    provider = str(data.get("provider") or "").strip()
    source = str(data.get("sourceType") or "").strip().lower()
    price_raw = data.get("price")
    try:
        price = float(price_raw)
    except (TypeError, ValueError):
        price = float("nan")
    if not provider or source != "live" or not math.isfinite(price) or price < 0:
        raise ProviderError("Provider returned an invalid quote", "invalid_quote")
    currency = str(data.get("currency") or "USD").strip().upper()[:8] or "USD"
    expires = clock.iso(clock.parse_iso(now_iso) + timedelta(seconds=ttl)) if ttl else now_iso
    return {
        "tripId": trip_id,
        "itemRef": item_ref,
        "provider": provider[:80],
        "sourceType": "live",
        "price": round(price, 2),
        "currency": currency,
        "deepLink": _valid_url(data.get("deepLink")),
        "note": str(data.get("note") or "")[:300],
        "fetchedAt": now_iso,
        "expiresAt": expires,
    }


def refresh_quotes(trip_id: str, item_refs: list[str] | None = None, force: bool = False) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    refs = list(item_refs) if item_refs is not None else default_item_refs(state)
    seen: set[str] = set()
    refs = [str(r).strip() for r in refs if str(r).strip() and not (str(r).strip() in seen or seen.add(str(r).strip()))][:20]
    now_iso = clock.iso()
    ttl = _ttl_seconds()
    existing = store.list_provider_quotes(trip_id)
    errors: list[dict[str, Any]] = []
    refreshed = 0
    for ref in refs:
        area = area_for_ref(ref)
        adapter = _ADAPTERS.get(area)
        if adapter is None:
            errors.append({
                "itemRef": ref, "code": "provider_not_configured",
                "message": f"Live prices for {area} are not configured.",
            })
            continue
        current = next((q for q in existing if q.get("itemRef") == ref and q.get("sourceType") == "live"), None)
        if current and not force and _is_fresh(current, now_iso):
            continue
        try:
            data = adapter.fetch_quote(state, ref)
            quote = normalize_quote(trip_id, ref, data, now_iso, ttl)
            store.upsert_provider_quote(trip_id, quote)
            refreshed += 1
        except ProviderError as exc:
            errors.append({"itemRef": ref, "code": exc.code, "message": str(exc)})
        except Exception:
            errors.append({"itemRef": ref, "code": "provider_error", "message": "Provider is unavailable right now."})
    return {
        "quotes": store.list_provider_quotes(trip_id),
        "errors": errors,
        "providers": list_providers(),
        "refreshed": refreshed,
    }
