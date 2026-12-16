"""TW 4.1a concrete provider adapters (opt-in through operator env keys).

Security/scope boundaries:
- Fixed HTTPS hosts only (OpenRouteService, AviationStack); callers cannot pass URLs.
- Keys come from env and are sent in provider headers/query only; never returned by
  provider_hub capabilities or logged in evidence/proposals.
- No adapter is registered unless its env key is present, so default TripWise
  behaviour stays local-first and reports honest unavailable/estimate fallbacks.
"""
from __future__ import annotations

import os
import time
from typing import Any, Callable

import httpx

from services import clock, flight_status_service, providers, routing_service

ORS_DEFAULT_BASE = "https://api.openrouteservice.org"
AVIATIONSTACK_DEFAULT_BASE = "https://api.aviationstack.com/v1"
AMADEUS_TEST_BASE = "https://test.api.amadeus.com"
AMADEUS_PRODUCTION_BASE = "https://api.amadeus.com"


def _env(name: str) -> str:
    return str(os.environ.get(name, "") or "").strip()


def _timeout_sec() -> float:
    try:
        value = float(_env("TRIPWISE_LIVE_PROVIDER_TIMEOUT_SEC") or 10)
    except ValueError:
        value = 10.0
    return max(1.0, min(30.0, value))


def _http_json(method: str, url: str, *, params: dict[str, Any] | None = None,
               headers: dict[str, str] | None = None, json_body: Any = None,
               form_body: Any = None, timeout: float | None = None) -> Any:
    """Single HTTP boundary for provider adapters (monkeypatched in tests)."""
    kwargs: dict[str, Any] = {
        "params": params, "headers": headers,
        "timeout": timeout if timeout is not None else _timeout_sec(),
    }
    if json_body is not None:
        kwargs["json"] = json_body
    if form_body is not None:
        kwargs["data"] = form_body
    resp = httpx.request(method, url, **kwargs)
    resp.raise_for_status()
    return resp.json()


class OpenRouteServiceRoutingAdapter:
    """Live routing via OpenRouteService directions API (env: TRIPWISE_ORS_API_KEY)."""

    name = "openrouteservice"
    _PROFILES = {"drive": "driving-car", "walk": "foot-walking", "bus": "driving-car"}

    def __init__(self, api_key: str, *, base_url: str = ORS_DEFAULT_BASE,
                 http_json: Callable[..., Any] | None = None):
        self.api_key = str(api_key or "").strip()
        self.base_url = str(base_url or ORS_DEFAULT_BASE).rstrip("/")
        self._http_json = http_json or _http_json

    def route(self, prev: dict[str, Any], nxt: dict[str, Any], mode: str = "drive") -> dict[str, Any]:
        m = str(mode or "drive").lower()
        profile = self._PROFILES.get(m)
        if not profile:
            raise routing_service.RoutingError(f"OpenRouteService adapter does not support mode {m}")
        if not self.api_key:
            raise routing_service.RoutingError("OpenRouteService API key is missing")
        for point in (prev, nxt):
            if point.get("lat") is None or point.get("lng") is None:
                raise routing_service.RoutingError("OpenRouteService requires coordinates")
        payload = {
            "coordinates": [[float(prev["lng"]), float(prev["lat"])],
                            [float(nxt["lng"]), float(nxt["lat"])]],
            "instructions": False,
        }
        data = self._http_json(
            "POST", f"{self.base_url}/v2/directions/{profile}",
            headers={"Authorization": self.api_key, "Content-Type": "application/json",
                     "Accept": "application/json"},
            json_body=payload,
        )
        routes = (data or {}).get("routes") or []
        if not routes:
            raise routing_service.RoutingError("OpenRouteService returned no route")
        summary = routes[0].get("summary") or {}
        distance_m = float(summary.get("distance"))
        duration_s = float(summary.get("duration"))
        if distance_m < 0 or duration_s < 0:
            raise routing_service.RoutingError("OpenRouteService returned invalid route numbers")
        return {
            "sourceType": "live",
            "distanceKm": round(distance_m / 1000.0, 2),
            "durationMin": round(duration_s / 60.0, 1),
            "checkedAt": clock.iso(),
            "note": f"OpenRouteService {profile}",
        }


class AviationStackFlightStatusAdapter:
    """Live flight status via AviationStack (env: TRIPWISE_AVIATIONSTACK_API_KEY)."""

    provider = "aviationstack"
    _STATUS_MAP = {
        "cancelled": "cancelled",
        "delayed": "delayed",
        "scheduled": "on_time",
        "active": "on_time",
        "landed": "on_time",
    }

    def __init__(self, api_key: str, *, base_url: str = AVIATIONSTACK_DEFAULT_BASE,
                 http_json: Callable[..., Any] | None = None):
        self.api_key = str(api_key or "").strip()
        self.base_url = str(base_url or AVIATIONSTACK_DEFAULT_BASE).rstrip("/")
        self._http_json = http_json or _http_json

    def fetch_status(self, flight: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
        iata = str(flight.get("flightNo") or "").strip().upper()
        if not iata:
            raise ValueError("Flight number is required for live status")
        if not self.api_key:
            raise ValueError("AviationStack API key is missing")
        params: dict[str, Any] = {"access_key": self.api_key, "flight_iata": iata, "limit": 1}
        date = str(state.get("dateFrom") or flight.get("date") or "")[:10]
        if date:
            params["flight_date"] = date
        data = self._http_json("GET", f"{self.base_url}/flights", params=params)
        rows = (data or {}).get("data") or []
        if not rows:
            raise ValueError("AviationStack returned no flight data")
        row = rows[0] or {}
        raw_status = str(row.get("flight_status") or "").strip().lower()
        if raw_status not in self._STATUS_MAP:
            raise ValueError(f"AviationStack returned unsupported status: {raw_status or 'empty'}")
        mapped = self._STATUS_MAP[raw_status]
        dep = row.get("departure") or {}
        try:
            delay = int(dep.get("delay") or 0)
        except (TypeError, ValueError):
            delay = 0
        delay = max(0, min(1440, delay))
        if mapped == "delayed" and delay <= 0:
            delay = 30
        return {
            "sourceType": "live",
            "provider": self.provider,
            "status": mapped,
            "delayMin": delay,
            "gate": str(dep.get("gate") or "")[:40],
            "terminal": str(dep.get("terminal") or "")[:40],
            "note": f"AviationStack {str((row.get('flight') or {}).get('iata') or iata)[:20]}",
        }


class AmadeusFlightQuoteAdapter:
    """Live flight-price quote via Amadeus Self-Service API (flight offers search).

    Env: TRIPWISE_AMADEUS_CLIENT_ID + TRIPWISE_AMADEUS_CLIENT_SECRET
    (TRIPWISE_AMADEUS_ENV=production switches from test.api.amadeus.com to api.amadeus.com).
    Only flight item refs are supported; hotels/cars/attractions need their own adapters.
    """

    provider = "amadeus"

    def __init__(self, client_id: str, client_secret: str, *, base_url: str | None = None,
                 http_json: Callable[..., Any] | None = None):
        self.client_id = str(client_id or "").strip()
        self.client_secret = str(client_secret or "").strip()
        default_base = AMADEUS_PRODUCTION_BASE if _env("TRIPWISE_AMADEUS_ENV").lower() == "production" else AMADEUS_TEST_BASE
        self.base_url = str(base_url or default_base).rstrip("/")
        self._http_json = http_json or _http_json
        self._token: str = ""
        self._token_expires_at: float = 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._token_expires_at:
            return self._token
        if not self.client_id or not self.client_secret:
            raise providers.ProviderError("Amadeus credentials are missing", "provider_auth_failed")
        data = self._http_json(
            "POST", f"{self.base_url}/v1/security/oauth2/token",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            form_body={"grant_type": "client_credentials", "client_id": self.client_id,
                       "client_secret": self.client_secret},
        )
        token = str((data or {}).get("access_token") or "").strip()
        if not token:
            raise providers.ProviderError("Amadeus authentication failed", "provider_auth_failed")
        try:
            expires = int((data or {}).get("expires_in") or 1800)
        except (TypeError, ValueError):
            expires = 1800
        self._token = token
        self._token_expires_at = time.time() + max(30, expires - 60)
        return token

    def fetch_quote(self, state: dict[str, Any], item_ref: str) -> dict[str, Any]:
        if str(item_ref or "") != "flight":
            raise providers.ProviderError("Amadeus adapter supports flight quotes only", "unsupported_quote_area")
        sel = state.get("selections") or {}
        flight = sel.get("flight") or {}
        origin = str(flight.get("from") or state.get("originCode") or "").strip().upper()
        destination = str(flight.get("to") or state.get("destinationCode") or "").strip().upper()
        departure = str(state.get("dateFrom") or "").strip()[:10]
        if len(origin) != 3 or len(destination) != 3:
            raise providers.ProviderError("Flight origin/destination airport codes are required for live quotes",
                                          "invalid_quote_request")
        if len(departure) != 10:
            raise providers.ProviderError("Trip start date is required for live flight quotes", "invalid_quote_request")
        try:
            adults = max(1, int((state.get("travelers") or {}).get("adults") or 1))
        except (TypeError, ValueError):
            adults = 1
        token = self._access_token()
        data = self._http_json(
            "GET", f"{self.base_url}/v2/shopping/flight-offers",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            params={"originLocationCode": origin, "destinationLocationCode": destination,
                    "departureDate": departure, "adults": adults,
                    "currencyCode": str(state.get("currency") or "USD")[:3].upper(), "max": 1},
        )
        offers = (data or {}).get("data") or []
        if not offers:
            raise providers.ProviderError("Amadeus returned no flight offers", "no_quote_available")
        price_obj = (offers[0] or {}).get("price") or {}
        raw_price = price_obj.get("grandTotal") if price_obj.get("grandTotal") is not None else price_obj.get("total")
        try:
            price = float(raw_price)
        except (TypeError, ValueError) as exc:
            raise providers.ProviderError("Amadeus returned an invalid price", "invalid_quote") from exc
        if price < 0:
            raise providers.ProviderError("Amadeus returned an invalid price", "invalid_quote")
        currency = str(price_obj.get("currency") or state.get("currency") or "USD").strip().upper()[:8] or "USD"
        return {
            "provider": self.provider,
            "sourceType": "live",
            "price": round(price, 2),
            "currency": currency,
            "deepLink": None,
            "note": f"Amadeus flight offer {origin}->{destination} {departure}",
        }


def register_configured_live_adapters() -> dict[str, Any]:
    """Register real adapters only when their env keys are configured (idempotent)."""
    registered: dict[str, Any] = {"quotes": [], "routing": [], "flightStatus": []}
    flight_quote_configured = any(
        p.get("area") == "flights" and p.get("configured") for p in providers.list_providers()
    )
    amadeus_id = _env("TRIPWISE_AMADEUS_CLIENT_ID")
    amadeus_secret = _env("TRIPWISE_AMADEUS_CLIENT_SECRET")
    if amadeus_id and amadeus_secret and not flight_quote_configured:
        providers.register_adapter("flights", AmadeusFlightQuoteAdapter(amadeus_id, amadeus_secret))
        registered["quotes"].append("amadeus")
    ors_key = _env("TRIPWISE_ORS_API_KEY")
    if ors_key and "openrouteservice" not in routing_service.list_adapters():
        routing_service.register_adapter(OpenRouteServiceRoutingAdapter(ors_key))
        registered["routing"].append("openrouteservice")
    aviation_key = _env("TRIPWISE_AVIATIONSTACK_API_KEY")
    if aviation_key and "aviationstack" not in flight_status_service.list_live_adapters():
        flight_status_service.register_live_adapter(AviationStackFlightStatusAdapter(aviation_key))
        registered["flightStatus"].append("aviationstack")
    return registered
