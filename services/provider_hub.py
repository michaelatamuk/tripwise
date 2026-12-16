"""TW 4.1a provider adapter hub: one honest capability view across adapters.

Adapter contracts (fixtures in tests; real providers require credentials and
explicit implementation, never invented data):
- services.providers.register_adapter(area, adapter) -> fetch_quote(state, item_ref)
- services.routing_service.register_adapter(adapter) -> route(prev, next, mode)
- services.flight_status_service.register_live_adapter(adapter) -> fetch_status(flight, state)
- map tiles: services.map_pack_service provider_status() from env metadata
"""
from __future__ import annotations

from typing import Any

from services import clock, flight_status_service, map_pack_service, providers, routing_service


def get_capabilities() -> dict[str, Any]:
    quote_areas = providers.list_providers()
    quotes_configured = any(bool(a.get("configured")) for a in quote_areas)
    routing_adapters = routing_service.list_adapters()
    flight = flight_status_service.provider_status()
    maps = map_pack_service.provider_status()

    areas = {
        "quotes": {
            "configured": quotes_configured,
            "areas": quote_areas,
            "sourceType": "live" if quotes_configured else "none",
            "note": "Live prices appear only after a provider adapter is configured; otherwise no live quote is invented.",
        },
        "routing": {
            "configured": bool(routing_adapters),
            "adapters": routing_adapters,
            "sourceType": "live" if routing_adapters else "estimate",
            "note": "Without a live routing adapter TripWise returns a clearly-labelled straight-line estimate.",
        },
        "flightStatus": {
            **flight,
            "note": "Without a live flight-status adapter, flight status remains your own manual note.",
        },
        "offlineMaps": {**maps},
        "weather": {
            "configured": True,
            "provider": "open-meteo",
            "sourceType": "live",
            "windowDays": 15,
            "note": "Open-Meteo live forecast works only inside the ~15-day provider window; outside it TripWise reports it as unavailable and shows typical/estimate weather instead.",
        },
    }
    return {
        "schemaVersion": "4.1a",
        "generatedAt": clock.iso(),
        "liveData": {
            # anyConfigured tracks optional operator-configured adapters; weather
            # (Open-Meteo) is always live-capable within its 15-day window.
            "anyConfigured": bool(quotes_configured or routing_adapters or flight.get("configured")),
            "quotes": quotes_configured,
            "routing": bool(routing_adapters),
            "flightStatus": bool(flight.get("configured")),
            "offlineMaps": bool(maps.get("configured")),
            "weather": True,
        },
        "providers": areas,
        "honestLimits": [
            "Live prices, flight status, routing and map tiles require an explicit provider adapter and credentials.",
            "Estimated distances, manual flight notes and schematic maps are always labelled as such.",
            "No provider adapter may auto-book, auto-pay or apply changes to a trip.",
        ],
    }
