"""Rich deterministic demo trip: Barcelona & Costa Brava (5 days / 4 nights, $3,400)."""
from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from services import clock

SAMPLE_TRIP_ID = "sample_bca_5d"


def _item(item_id: str, time: str, end: str, activity: str, *, location: str = "",
          lat: float | None = None, lng: float | None = None, cost: float = 0,
          kind: str = "sight", tags: list[str] | None = None, notes: str = "",
          place_key: str | None = None, locked: bool = False, booked: bool = False) -> dict[str, Any]:
    return {
        "id": item_id, "time": time, "endTime": end,
        "durationMin": _minutes(end) - _minutes(time),
        "activity": activity, "location": location, "lat": lat, "lng": lng,
        "cost": round(float(cost), 2), "kind": kind, "tags": tags or [],
        "notes": notes, "placeKey": place_key, "locked": locked, "booked": booked,
        "doneAt": None, "source": "sample_v2",
    }


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def sample_dates() -> tuple[str, str]:
    start = clock.next_saturday_trip_start()
    end = start + timedelta(days=4)
    return start.isoformat(), end.isoformat()


def build_sample_state(trip_id: str | None = None) -> dict[str, Any]:
    now = clock.iso()
    d0, d4 = sample_dates()
    start = clock.parse_iso(d0 + "T12:00:00Z").date()
    day_dates = [(start + timedelta(days=i)).isoformat() for i in range(5)]

    selections = {
        "flight": {
            "airline": "Air France", "flightNo": "AF-1244", "from": "CDG", "to": "BCN",
            "date": day_dates[0], "depart": "08:30", "arrive": "10:20",
            "returnFlightNo": "AF-1251", "returnDate": day_dates[4], "returnDepart": "18:45",
            "returnArrive": "20:55", "travelers": 2, "price": 640, "currency": "USD",
            "confirmation": "AF-X9P2LM",
        },
        "hotel": {
            "name": "Hotel Arts Barcelona", "neighborhood": "Barceloneta, Port Olímpic",
            "roomType": "Deluxe Sea View", "pricePerNight": 420, "nights": 4, "total": 1680,
            "currency": "USD", "lat": 41.3860, "lng": 2.1975, "rating": 5,
            "amenities": ["Rooftop Infinity Pool", "Spa & Wellness Centre", "Beachfront Access"],
            "checkIn": day_dates[0], "checkOut": day_dates[4],
        },
        "car": {
            "company": "Europcar", "model": "Volkswagen Golf", "type": "Compact · Automatic",
            "pricePerDay": 60, "days": 4, "total": 240, "currency": "USD",
            "pickup": "Barcelona Airport T1", "lat": 41.2974, "lng": 2.0833,
            "pickupDate": day_dates[0], "returnDate": day_dates[4],
        },
        "attractions": [
            {"id": "att-sagrada", "name": "Sagrada Família", "price": 104, "unitPrice": 52,
             "lat": 41.4036, "lng": 2.1744, "tags": ["indoor", "paid"], "time": "09:00",
             "date": day_dates[1]},
            {"id": "att-park", "name": "Park Güell Monumental Zone", "price": 40, "unitPrice": 20,
             "lat": 41.4145, "lng": 2.1527, "tags": ["outdoor", "walking", "paid"], "time": "10:15",
             "date": day_dates[1]},
            {"id": "att-campnou", "name": "Camp Nou Experience", "price": 92, "unitPrice": 46,
             "lat": 41.3809, "lng": 2.1228, "tags": ["indoor", "kid-friendly", "paid"],
             "time": "10:00", "date": day_dates[4]},
            {"id": "att-girona", "name": "Girona Cathedral & Jewish Quarter", "price": 24, "unitPrice": 12,
             "lat": 41.9875, "lng": 2.8260, "tags": ["outdoor", "walking", "paid"],
             "time": "10:00", "date": day_dates[3]},
        ],
    }

    days = [
        {
            "date": day_dates[0], "title": "Arrival & Gothic Quarter", "startTime": "10:20",
            "items": [
                _item("d1-arr", "10:20", "11:00", "Flight AF-1244 arrives BCN T1",
                      location="Barcelona Airport T1", lat=41.2974, lng=2.0833,
                      kind="transport", tags=["paid"], notes="Booked; passport + boarding pass ready.",
                      locked=True, booked=True),
                _item("d1-car", "11:30", "12:00", "Pick up Europcar Volkswagen Golf",
                      location="Barcelona Airport T1", lat=41.2974, lng=2.0833,
                      cost=240, kind="transport", tags=["paid"], notes="4 days · Compact automatic."),
                _item("d1-checkin", "15:00", "15:30", "Check in Hotel Arts Barcelona",
                      location="Hotel Arts Barcelona, Barceloneta", lat=41.3860, lng=2.1975,
                      kind="stay", tags=["indoor"], notes="Request upper-floor sea view."),
                _item("d1-gothic", "16:30", "18:30", "Gothic Quarter walking tour",
                      location="Gothic Quarter, Barri Gòtic", lat=41.3833, lng=2.1764,
                      cost=60, kind="sight", tags=["outdoor", "walking", "paid"],
                      notes="Start at Plaça de Catalunya; Roman ruins and Barcelona Cathedral."),
                _item("d1-dinner", "20:30", "22:00", "Dinner at Barceloneta waterfront",
                      location="Barceloneta Beach promenade", lat=41.3784, lng=2.1925,
                      cost=55, kind="food", tags=["food", "vegetarian"],
                      notes="Seafood paella with vegetarian options."),
            ],
        },
        {
            "date": day_dates[1], "title": "Gaudí Day", "startTime": "09:00",
            "items": [
                _item("d2-sagrada", "09:00", "10:30", "Sagrada Família timed visit",
                      location="Sagrada Família, Eixample", lat=41.4036, lng=2.1744,
                      cost=104, kind="sight", tags=["indoor", "paid"],
                      notes="Timed entry 09:00; tower lift included."),
                _item("d2-park", "10:15", "12:00", "Park Güell Monumental Zone timed entry",
                      location="Park Güell, Gràcia", lat=41.4145, lng=2.1527,
                      cost=40, kind="sight", tags=["outdoor", "walking", "paid"],
                      notes="Timed entry 10:15; mosaic terrace and dragon staircase."),
                _item("d2-lunch", "12:30", "13:30", "Lunch at Gràcia neighbourhood",
                      location="Plaça de la Vila de Gràcia", lat=41.4028, lng=2.1569,
                      cost=28, kind="food", tags=["food", "vegetarian"],
                      notes="Tapas and vegetarian set menu."),
                _item("d2-beach", "15:00", "17:00", "Barceloneta Beach",
                      location="Barceloneta Beach", lat=41.3784, lng=2.1925,
                      cost=0, kind="activity", tags=["outdoor", "free", "walking"],
                      notes="Promenade walk and beach break."),
                _item("d2-dinner", "20:00", "21:30", "Dinner at El Born",
                      location="El Born", lat=41.3855, lng=2.1836,
                      cost=55, kind="food", tags=["food", "vegetarian"],
                      notes="Catalan tapas with vegetarian plates."),
            ],
        },
        {
            "date": day_dates[2], "title": "Montjuïc & Old City", "startTime": "09:30",
            "items": [
                _item("d3-montjuic", "09:30", "11:30", "Museu Nacional d'Art de Catalunya",
                      location="Palau Nacional, Montjuïc", lat=41.3687, lng=2.1520,
                      cost=24, kind="sight", tags=["indoor", "paid"],
                      notes="Romanesque and modern art collections."),
                _item("d3-lunch", "12:30", "13:30", "Lunch at Poble Sec",
                      location="Poble Sec", lat=41.3730, lng=2.1610,
                      cost=30, kind="food", tags=["food", "vegetarian"],
                      notes="Vegetarian tapas street."),
                _item("d3-born", "14:30", "16:00", "Mercat del Born visit",
                      location="Mercat del Born, El Born", lat=41.3855, lng=2.1836,
                      cost=0, kind="sight", tags=["indoor", "free"],
                      notes="Archaeological site and cultural centre.", place_key="mercat_del_born"),
                _item("d3-picasso", "16:30", "18:00", "Picasso Museum",
                      location="Carrer de Montcada, El Born", lat=41.3851, lng=2.1809,
                      cost=26, kind="sight", tags=["indoor", "paid"],
                      notes="Early works and Las Meninas series."),
                _item("d3-dinner", "20:00", "21:30", "Dinner at steakhouse in Eixample",
                      location="Eixample", lat=41.3910, lng=2.1650,
                      cost=75, kind="food", tags=["food"],
                      notes="No vegetarian main course on the menu."),
            ],
        },
        {
            "date": day_dates[3], "title": "Girona & Costa Brava", "startTime": "08:30",
            "items": [
                _item("d4-drive", "08:30", "09:50", "Drive to Girona",
                      location="Girona", lat=41.9875, lng=2.8260,
                      kind="transport", tags=["paid"], notes="~1h20 by car from Barcelona."),
                _item("d4-girona", "10:00", "11:30", "Girona Cathedral & Jewish Quarter",
                      location="Girona Old Town", lat=41.9875, lng=2.8260,
                      cost=24, kind="sight", tags=["outdoor", "walking", "paid"],
                      notes="Cathedral steps and medieval Jewish Quarter."),
                _item("d4-lunch", "12:30", "13:30", "Lunch in Girona old town",
                      location="Girona Old Town", lat=41.9850, lng=2.8250,
                      cost=32, kind="food", tags=["food", "vegetarian"],
                      notes="Vegetarian menu available."),
                _item("d4-tossa", "15:45", "17:30", "Tossa de Mar coastal walk",
                      location="Tossa de Mar", lat=41.7200, lng=2.9310,
                      cost=0, kind="activity", tags=["outdoor", "walking", "free"],
                      notes="Coastal path to the castle viewpoint."),
                _item("d4-dinner", "20:15", "21:45", "Dinner in Girona",
                      location="Girona Old Town", lat=41.9860, lng=2.8240,
                      cost=60, kind="food", tags=["food", "vegetarian"],
                      notes="Catalan dinner with vegetarian options."),
            ],
        },
        {
            "date": day_dates[4], "title": "Camp Nou & Departure", "startTime": "10:00",
            "items": [
                _item("d5-campnou", "10:00", "12:00", "Camp Nou Experience",
                      location="Camp Nou, Les Corts", lat=41.3809, lng=2.1228,
                      cost=92, kind="sight", tags=["indoor", "kid-friendly", "paid"],
                      notes="Stadium tour, players' tunnel and museum."),
                _item("d5-lunch", "12:30", "13:30", "Lunch near Les Corts",
                      location="Les Corts", lat=41.3809, lng=2.1228,
                      cost=28, kind="food", tags=["food", "vegetarian"],
                      notes="Quick lunch before returning the car."),
                _item("d5-carreturn", "14:30", "15:00", "Return car at BCN T1",
                      location="Barcelona Airport T1", lat=41.2974, lng=2.0833,
                      kind="transport", tags=["paid"], notes="Allow fuel top-up and shuttle time."),
                _item("d5-flight", "18:45", "20:55", "Flight AF-1251 BCN→CDG",
                      location="Barcelona Airport T1", lat=41.2974, lng=2.0833,
                      kind="transport", tags=["paid"], notes="Check-in opens 2h before departure.",
                      locked=True, booked=True),
            ],
        },
    ]

    # Curated per-item walking estimates (km); Day 2 sums to 9.4 km (> moderate 7 km)
    walk_map = {
        "d1-gothic": 2.2,
        "d2-sagrada": 1.0, "d2-park": 3.4, "d2-lunch": 0.8, "d2-beach": 3.2, "d2-dinner": 1.0,
        "d3-montjuic": 1.0, "d3-lunch": 0.8, "d3-born": 1.0, "d3-picasso": 1.2,
        "d4-girona": 1.5, "d4-tossa": 1.8,
        "d5-campnou": 1.5,
    }
    for _day in days:
        for _it in _day["items"]:
            _it["walkingKm"] = float(walk_map.get(_it["id"], 0))

    state = {
        "version": 2,
        "id": trip_id or SAMPLE_TRIP_ID,
        "demoVariant": "rich_v2",
        "title": "Barcelona & Costa Brava",
        "status": "upcoming",
        "planningMode": "sample",
        "origin": "Paris",
        "destination": "Barcelona",
        "dateFrom": d0,
        "dateTo": d4,
        "travelers": {"adults": 2, "children": 0},
        "currency": "USD",
        "budget": {
            "total": 3400, "currency": "USD", "city_tax": 60, "onsite": 700,
            "notes": "City tax ($60) is not yet included in the selected bookings estimate.",
        },
        "selections": selections,
        "itinerary": {"days": days},
        "locks": {"flights": True, "hotel": False, "car": False, "items": [], "days": []},
        "bookings": [],
        "documents": [],
        "claims": [],
        "expenses": [],
        "memoriesApplied": [],
        "preferences": {
            "interests": ["Culture", "Food"], "style": "Mid-range comfort",
            "priority": "Best experience", "dietary": ["vegetarian"],
        },
        "weatherSnapshot": {
            "source": "simulated", "label": "Simulated weather fixture (demo)",
            "dayIndex": 1, "window": "09:00-12:00", "precipitationProbability": 0.7,
            "summary": "Rain likely during Park Güell visit",
        },
        "demoClock": None,
        "createdAt": now,
        "updatedAt": now,
    }
    return state


def build_clean_sample_state(trip_id: str | None = None) -> dict[str, Any]:
    """User-facing showcase sample: the rich Barcelona trip with its known showcase
    fixes already applied so the sample opens without blockers or warnings.
    The seeded issue variant stays available via build_sample_state() for review/fix tests."""
    import copy
    state = copy.deepcopy(build_sample_state(trip_id))
    # 1) Stay comfortably within budget: Casa Fuster at $340/night (total $1,360).
    hotel = state["selections"]["hotel"]
    hotel.update({
        "name": "Casa Fuster Hotel", "neighborhood": "Passeig de Gràcia",
        "roomType": "Classic Room", "pricePerNight": 340, "nights": 4, "total": 1360,
        "currency": "USD", "lat": 41.3914, "lng": 2.1647, "rating": 4,
        "amenities": ["Rooftop Pool", "Wi-Fi"],
    })
    days = state["itinerary"]["days"]
    # Day 1 check-in text follows the selected hotel.
    for it in days[0]["items"]:
        if it["id"] == "d1-checkin":
            it.update({"activity": "Check in Casa Fuster Hotel",
                       "location": "Casa Fuster Hotel, Passeig de Gràcia",
                       "lat": 41.3914, "lng": 2.1647,
                       "notes": "Classic Room; request a high floor for city views."})
    # 2) Rain-safe Day 2: Casa Batlló indoor timed visit, relaxed lunch, no long beach walk.
    day2 = days[1]["items"]
    for it in day2:
        if it["id"] == "d2-park":
            it.update({
                "activity": "Casa Batlló visit", "location": "Casa Batlló, Passeig de Gràcia",
                "lat": 41.3917, "lng": 2.1649, "cost": 35,
                "tags": ["indoor", "kid-friendly", "paid"], "walkingKm": 0.6,
                "notes": "Indoor Gaudí house with timed entry 11:15; rain-safe.",
                "time": "11:15", "endTime": "12:30", "durationMin": 75,
            })
        elif it["id"] == "d2-lunch":
            it.update({"time": "13:00", "endTime": "14:00", "durationMin": 60})
    days[1]["items"] = [it for it in day2 if it["id"] != "d2-beach"]
    # 3) Monday-safe Day 3: Santa Maria del Mar instead of closed Mercat del Born; vegetarian dinner.
    for it in days[2]["items"]:
        if it["id"] == "d3-born":
            it.update({
                "activity": "Santa Maria del Mar visit", "location": "Santa Maria del Mar, El Born",
                "lat": 41.3835, "lng": 2.1819, "cost": 0,
                "tags": ["indoor", "free"], "placeKey": None,
                "notes": "Free Gothic basilica in El Born.",
                "time": "14:30", "endTime": "16:00", "durationMin": 90,
            })
        elif it["id"] == "d3-dinner":
            it.update({
                "activity": "Dinner at vegetarian-friendly El Born restaurant",
                "location": "El Born", "lat": 41.3855, "lng": 2.1836, "cost": 55,
                "tags": ["food", "vegetarian"], "notes": "Vegetarian tasting menu available.",
            })
    return state


def ensure_sample_trip(store_module=None, clean: bool = False) -> dict[str, Any]:
    """Create the sample v2 trip in the local store (or return existing sample)."""
    from services import store as store_mod
    store_mod = store_module or store_mod
    store_mod.init_db()
    try:
        existing = store_mod.get_trip_state(SAMPLE_TRIP_ID)
        return existing
    except Exception:
        builder = build_clean_sample_state if clean else build_sample_state
        return store_mod.create_trip(builder(SAMPLE_TRIP_ID), label="Sample trip loaded", source="sample")
