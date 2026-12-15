"""P6-1 booking handoff: "Book with provider" deep links + external click audit log.

Builds provider search links from the current plan (hotel dates/guests/rooms,
flight route/dates/travelers, car pickup/dates), appends optional partner tags
configured in Settings or environment variables, and logs each handoff click
locally. No card data is collected, stored or passed anywhere.
"""
from __future__ import annotations

import json
import secrets
from typing import Any
from urllib.parse import urlencode

from services import clock, store
from services.errors import TripWiseError

KINDS = ("hotel", "flight", "car")
_ENV_KEYS = {
    "hotel": ("TRIPWISE_AFFILIATE_HOTEL_TAG", "affiliate_hotel_tag"),
    "flight": ("TRIPWISE_AFFILIATE_FLIGHT_TAG", "affiliate_flight_tag"),
    "car": ("TRIPWISE_AFFILIATE_CAR_TAG", "affiliate_car_tag"),
}
_LABELS = {"hotel": "Hotel", "flight": "Flight", "car": "Car rental"}
_PROVIDERS = {"hotel": "Booking.com", "flight": "Google Flights", "car": "Booking.com Cars"}


def _tag(kind: str) -> str:
    env_key, setting_key = _ENV_KEYS[kind]
    import os
    val = os.environ.get(env_key)
    if val is not None and str(val).strip():
        return str(val).strip()
    try:
        saved = store.get_settings().get(setting_key)
        if isinstance(saved, str) and saved.strip():
            return saved.strip()
    except Exception:
        pass
    return ""


def _int(v: Any, default: int, lo: int, hi: int) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _link_record(kind: str, provider: str, label: str, url: str, params: dict[str, Any], tag: str,
                 summary: str) -> dict[str, Any]:
    disclosure = (
        "TripWise may earn a commission if you book through this partner link. "
        "Prices, availability and terms are set by the provider — always check before booking."
        if tag else
        "Opens the provider's site in a new tab. TripWise is not adding a partner tracking tag; "
        "prices and terms are set by the provider."
    )
    return {
        "kind": kind, "provider": provider, "label": label, "summary": summary, "url": url,
        "params": params, "tagConfigured": bool(tag), "disclosure": disclosure,
    }


def _hotel_link(state: dict[str, Any]) -> dict[str, Any] | None:
    hotel = (state.get("selections") or {}).get("hotel") or {}
    name = str(hotel.get("name") or "").strip()
    if not name:
        return None
    city = str(state.get("destination") or "").strip()
    checkin = str(hotel.get("checkIn") or state.get("dateFrom") or "")
    checkout = str(hotel.get("checkOut") or state.get("dateTo") or "")
    travelers = state.get("travelers") or {}
    adults = _int(travelers.get("adults"), 1, 1, 20)
    children = _int(travelers.get("children"), 0, 0, 20)
    rooms = _int(hotel.get("rooms"), 1, 1, 10)
    params: dict[str, Any] = {
        "ss": f"{name}, {city}".strip(", "),
        "checkin": checkin, "checkout": checkout,
        "group_adults": adults, "group_children": children, "no_rooms": rooms,
        "selected_currency": str(state.get("currency") or "USD"),
    }
    tag = _tag("hotel")
    if tag:
        params["aid"] = tag
    url = "https://www.booking.com/searchresults.html?" + urlencode(params)
    summary = f"{name} · {checkin} to {checkout} · {adults} adult(s)" + (f", {children} child(ren)" if children else "") + f" · {rooms} room(s)"
    return _link_record("hotel", _PROVIDERS["hotel"], _LABELS["hotel"], url, params, tag, summary)


def _flight_link(state: dict[str, Any]) -> dict[str, Any] | None:
    flight = (state.get("selections") or {}).get("flight") or {}
    if not flight:
        return None
    origin = str(state.get("origin") or flight.get("from") or "").strip()
    destination = str(state.get("destination") or flight.get("to") or "").strip()
    date = str(flight.get("date") or state.get("dateFrom") or "")
    return_date = str(flight.get("returnDate") or "")
    if not (origin or destination or date):
        return None
    travelers = state.get("travelers") or {}
    adults = _int(travelers.get("adults"), 1, 1, 20)
    children = _int(travelers.get("children"), 0, 0, 20)
    flight_no = str(flight.get("flightNo") or "").strip()
    q = f"Flights from {origin} to {destination} on {date}" if date else f"Flights from {origin} to {destination}"
    if return_date:
        q += f" returning {return_date}"
    q += f" for {adults} adult" + ("s" if adults != 1 else "")
    if children:
        q += f" and {children} child" + ("ren" if children != 1 else "")
    if flight_no:
        q += f" {flight_no}"
    params: dict[str, Any] = {"q": q}
    tag = _tag("flight")
    if tag:
        params.update({"utm_source": "tripwise", "utm_medium": "referral", "utm_campaign": tag})
    else:
        params["utm_source"] = "tripwise"
    url = "https://www.google.com/travel/flights?" + urlencode(params)
    summary = f"{origin or 'Origin'} → {destination or 'Destination'} · {date}" + (f" – {return_date}" if return_date else "") + f" · {adults} adult(s)" + (f", {children} child(ren)" if children else "")
    return _link_record("flight", _PROVIDERS["flight"], _LABELS["flight"], url, params, tag, summary)


def _car_link(state: dict[str, Any]) -> dict[str, Any] | None:
    car = (state.get("selections") or {}).get("car") or {}
    if not car:
        return None
    pickup = str(car.get("pickup") or car.get("pickupLocation") or state.get("destination") or "").strip()
    pickup_date = str(car.get("pickupDate") or state.get("dateFrom") or "")
    return_date = str(car.get("returnDate") or state.get("dateTo") or "")
    if not (pickup or pickup_date or return_date):
        return None
    car_name = " ".join(x for x in [str(car.get("company") or ""), str(car.get("model") or "")] if x).strip() or "Car rental"
    params: dict[str, Any] = {
        "pickupLocation": pickup, "pickupDate": pickup_date, "dropoffDate": return_date,
        "pickupTime": str(car.get("pickupTime") or "10:00"), "dropoffTime": str(car.get("returnTime") or "16:00"),
        "selected_currency": str(state.get("currency") or "USD"),
    }
    tag = _tag("car")
    if tag:
        params["aid"] = tag
    url = "https://www.booking.com/cars/search.html?" + urlencode(params)
    summary = f"{car_name} · {pickup} · {pickup_date} to {return_date}"
    return _link_record("car", _PROVIDERS["car"], _LABELS["car"], url, params, tag, summary)


def build_links(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    links: list[dict[str, Any]] = []
    for builder in (_hotel_link, _flight_link, _car_link):
        rec = builder(state)
        if rec:
            links.append(rec)
    disclosures: list[str] = []
    for rec in links:
        if rec["disclosure"] not in disclosures:
            disclosures.append(rec["disclosure"])
    return {"tripId": trip_id, "links": links, "disclosures": disclosures,
            "partnerTagsConfigured": any(r["tagConfigured"] for r in links)}


def record_handoff(trip_id: str, link: dict[str, Any]) -> str:
    hid = secrets.token_hex(12)
    now = clock.iso()
    # Audit log stores only search parameters and provider URL — never payment/card data.
    safe_params = {k: v for k, v in (link.get("params") or {}).items()
                   if str(k).lower() not in ("card", "cardnumber", "cvv", "cvc", "pan", "expiry")}
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO booking_handoffs(id, trip_id, kind, provider, target_url, params_json, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (hid, trip_id, link["kind"], link["provider"], link["url"],
             json.dumps(safe_params, ensure_ascii=False), now),
        )
    return hid


def go(trip_id: str, kind: str) -> dict[str, Any]:
    k = str(kind or "").strip().lower()
    if k not in KINDS:
        raise TripWiseError("Unknown booking link type", code="not_found", status_code=404)
    data = build_links(trip_id)
    link = next((x for x in data["links"] if x["kind"] == k), None)
    if not link:
        raise TripWiseError(f"No {k} selection in this trip yet", code="not_found", status_code=404)
    hid = record_handoff(trip_id, link)
    return {**link, "handoffId": hid}


def list_audit(trip_id: str, limit: int = 100) -> list[dict[str, Any]]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM booking_handoffs WHERE trip_id=? ORDER BY created_at DESC LIMIT ?",
                            (trip_id, int(limit))).fetchall()
        return [{"id": r["id"], "tripId": r["trip_id"], "kind": r["kind"], "provider": r["provider"],
                 "targetUrl": r["target_url"], "params": json.loads(r["params_json"] or "{}"),
                 "createdAt": r["created_at"]} for r in rows]
    finally:
        conn.close()
