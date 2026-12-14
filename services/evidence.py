"""Claims & evidence helpers — provenance enforcement."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from services import clock


def validate_claim(claim: dict[str, Any]) -> dict[str, Any]:
    """A claim can be live/official only with http(s) sourceUrl + checkedAt + method."""
    out = dict(claim)
    src = out.get("sourceType", "unknown")
    url = out.get("sourceUrl") or ""
    checked = out.get("checkedAt") or ""
    method = out.get("method") or ""
    url_ok = False
    if url:
        try:
            parsed = urlparse(str(url))
            url_ok = parsed.scheme in ("http", "https") and bool(parsed.netloc)
        except Exception:
            url_ok = False
    if src in ("live", "official") and not (url_ok and checked and method):
        out["sourceType"] = "estimate"
        out["warning"] = "Demoted: live/official requires http(s) URL, checkedAt and method"
    return out


def is_verified(claim: dict[str, Any]) -> bool:
    c = validate_claim(claim)
    return c.get("sourceType") in ("live", "official") and bool(c.get("sourceUrl")) and bool(c.get("checkedAt"))


def build_claims(state: dict[str, Any]) -> list[dict[str, Any]]:
    trip_id = state.get("id", "")
    checked = clock.iso()
    sel = state.get("selections") or {}
    flight = sel.get("flight") or {}
    hotel = sel.get("hotel") or {}
    attractions = {a.get("id"): a for a in (sel.get("attractions") or []) if isinstance(a, dict)}
    raw = [
        {"field": "flights.price", "value": f"{flight.get('price', 0)} {flight.get('currency', 'USD')}",
         "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
         "method": "sample snapshot · model/estimate price, not a live fare"},
        {"field": "hotel.price", "value": f"{hotel.get('total', 0)} {hotel.get('currency', 'USD')}",
         "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
         "method": "sample snapshot · model/estimate rate, availability unknown"},
        {"field": "hotel.availability", "value": f"{hotel.get('roomType', 'Room')} · availability unknown",
         "sourceType": "unknown", "sourceUrl": None, "checkedAt": None,
         "method": "no live booking provider"},
        {"field": "attractions.park.price",
         "value": f"{(attractions.get('att-park') or {}).get('price', 0)} USD",
         "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
         "method": "sample snapshot · not a live ticket quote"},
        {"field": "opening.mercat_del_born",
         "value": "Closed Mondays (curated official snapshot)",
         "sourceType": "official",
         "sourceUrl": "https://www.barcelonaturisme.com/wv3/en/page/72/mercat-del-born.html",
         "checkedAt": "2026-11-01T00:00:00Z",
         "method": "curated official-sources fixture"},
        {"field": "weather.day2",
         "value": str((state.get("weatherSnapshot") or {}).get("summary", "unknown")),
         "sourceType": "estimate", "sourceUrl": None, "checkedAt": checked,
         "method": "simulated weather fixture (demo) — not a live forecast"},
    ]
    claims = []
    for item in raw:
        c = validate_claim({**item, "tripId": trip_id, "id": f"claim_{item['field'].replace('.', '_')}"})
        claims.append(c)
    return claims


def coverage(claims: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(claims)
    verified = sum(1 for c in claims if is_verified(c))
    return {
        "verified": verified, "total": total,
        "percent": round((verified / total) * 100) if total else 0,
    }
