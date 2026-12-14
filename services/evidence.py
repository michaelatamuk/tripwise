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


def is_sample_state(state: dict[str, Any]) -> bool:
    """True only for the bundled sample/preview dataset (not live Quick/Deep trips)."""
    if not isinstance(state, dict):
        return False
    if str(state.get("id") or "") == "sample_bca_5d":
        return True
    snap = state.get("legacySnapshot") or {}
    if isinstance(snap, dict) and (snap.get("serverMode") == "sample" or snap.get("sm") == "sample"):
        return True
    for day in (state.get("itinerary") or {}).get("days") or []:
        for item in day.get("items") or []:
            if item.get("source") == "sample_v2":
                return True
    return False


def _itinerary_has_mercat(state: dict[str, Any]) -> bool:
    for day in (state.get("itinerary") or {}).get("days") or []:
        for item in day.get("items") or []:
            if item.get("placeKey") == "mercat_del_born":
                return True
            hay = f"{item.get('activity', '')} {item.get('location', '')}".lower()
            if "mercat del born" in hay:
                return True
    return False


def build_claims(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Claims derived from THIS trip's actual selections (never bundled Barcelona data for other trips)."""
    trip_id = state.get("id", "")
    checked = clock.iso()
    sel = state.get("selections") or {}
    flight = sel.get("flight") or {}
    hotel = sel.get("hotel") or {}
    attractions = [a for a in (sel.get("attractions") or []) if isinstance(a, dict)]
    sample = is_sample_state(state)
    snapshot_word = "sample snapshot" if sample else "plan estimate"
    raw: list[dict[str, Any]] = []
    if flight and (flight.get("airline") or flight.get("flightNo") or flight.get("from") or flight.get("price")):
        raw.append({
            "field": "flights.price", "label": "Flight price",
            "value": f"{flight.get('price', 0)} {flight.get('currency', 'USD')}",
            "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
            "method": f"{snapshot_word} · estimate price, not a live fare",
        })
    if hotel and (hotel.get("name") or hotel.get("total") or hotel.get("pricePerNight")):
        raw.append({
            "field": "hotel.price", "label": "Hotel price",
            "value": f"{hotel.get('total', 0)} {hotel.get('currency', 'USD')}",
            "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
            "method": f"{snapshot_word} · estimate rate, availability unknown",
        })
        raw.append({
            "field": "hotel.availability", "label": "Hotel availability",
            "value": f"{hotel.get('name') or hotel.get('roomType', 'Room')} · availability unknown",
            "sourceType": "unknown", "sourceUrl": None, "checkedAt": None,
            "method": "no live booking provider",
        })
    sample_v2 = str(state.get("id") or "") == "sample_bca_5d" or any(
        item.get("source") == "sample_v2"
        for day in (state.get("itinerary") or {}).get("days") or []
        for item in day.get("items") or []
    )
    if sample and sample_v2:
        claim_atts = [a for a in attractions if a.get("id") == "att-park"] or attractions[:1]
    else:
        claim_atts = attractions[:4]
    for idx, a in enumerate(claim_atts):
        aid = a.get("id") or f"a{idx + 1}"
        raw.append({
            "field": f"attractions.{aid}.price",
            "label": f"Ticket price · {a.get('name') or 'Attraction'}",
            "value": f"{a.get('price', 0)} {a.get('currency', 'USD')}",
            "sourceType": "estimate", "sourceUrl": None, "checkedAt": None,
            "method": f"{snapshot_word} · not a live ticket quote",
        })
    if _itinerary_has_mercat(state):
        raw.append({
            "field": "opening.mercat_del_born", "label": "Opening hours · Mercat del Born",
            "value": "Closed Mondays (curated official snapshot)",
            "sourceType": "official",
            "sourceUrl": "https://www.barcelonaturisme.com/wv3/en/page/72/mercat-del-born.html",
            "checkedAt": "2026-11-01T00:00:00Z",
            "method": "curated official-sources fixture",
        })
    wx_summary = (state.get("weatherSnapshot") or {}).get("summary")
    if wx_summary:
        raw.append({
            "field": "weather.day2", "label": "Weather",
            "value": str(wx_summary),
            "sourceType": "estimate", "sourceUrl": None, "checkedAt": checked,
            "method": ("simulated weather fixture (demo) — not a live forecast" if sample
                       else "plan weather snapshot — not a live forecast"),
        })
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
