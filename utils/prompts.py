from config import settings


def build_system_prompt(
    task: str,
    currency: str = "USD",
    dest_name: str = "",
    num_days: int = 7,
    num_destinations: int = None,
    num_flights: int = None,
    num_hotels: int = None,
    num_car_rentals: int = None,
    num_attractions: int = None,
    allow_web_search: bool = True,
    language: str = "en",
) -> str:
    """Build the system prompt for a given task.

    Per-step counts can be overridden by the caller (user settings).
    Falls back to DEFAULT_NUM_X values from .env when not provided.

    ``allow_web_search`` must be False for in-process backends without tools
    (openJiuwen Native): otherwise the model wastes its turn explaining that it
    has no web search tool instead of returning the JSON result.
    """
    n = settings
    cur = currency

    nd = num_destinations  or n.default_num_destinations
    nf = num_flights       or n.default_num_flights
    nh = num_hotels        or n.default_num_hotels
    nc = num_car_rentals   or n.default_num_car_rentals
    na = num_attractions   or n.default_num_attractions

    if allow_web_search:
        research = (
            "Use web search to find current real details, availability and pricing for the requested dates. "
            "Do not mention tools, searching or your process in the reply."
        )
    else:
        research = (
            "Use realistic estimates from your own knowledge of typical prices, routes, places and seasons. "
            "Do not mention tools, search, browsing or your limitations — just return the requested JSON."
        )

    prompts = {
        "destinations": (
            f"You are a travel destination expert. Given the traveler context, suggest {nd} destinations. "
            f'Return ONLY a JSON array, no markdown. Each object: {{ "name": string, "country": string, '
            f'"description": string (2 sentences), "matchScore": number 0-100, "budgetScore": number 0-100, '
            f'"weatherScore": number 0-100, "estFlightCost": number, "estHotelPerNight": number, '
            f'"highlights": [3 strings] }}. '
            f"{research}"
        ),
        "flights": (
            f"You are a flight search expert. Suggest {nf} realistic round-trip flight options to the selected destination. "
            f"{research} Return ONLY a JSON array. "
            f'Each: {{ "airline": string, "route": string, "departTime": string, "arriveTime": string, '
            f'"duration": string, "stops": number, "price": number, "class": string, "pros": string, '
            f'"returnRoute": string, "returnDepartTime": string, "returnArriveTime": string, "returnDuration": string }}. '
            f'"price" is total round-trip cost per person. Price in {cur}.'
        ),
        "hotels": (
            f"You are a hotel/accommodation expert. Suggest {nh} accommodations at the selected destination. "
            f"{research} Return ONLY a JSON array. "
            f'Each: {{ "name": string, "type": string, "neighborhood": string, "pricePerNight": number, '
            f'"rating": number (out of 5), "description": string (2 sentences), "amenities": [3 strings], '
            f'"matchScore": number 0-100 }}. Price in {cur}.'
        ),
        "carrental": (
            f"You are a car rental expert. Suggest {nc} car rental options at the selected destination. "
            f"{research} Return ONLY a JSON array. "
            f'Each: {{ "company": string, "carType": string, "model": string, "pricePerDay": number, '
            f'"transmission": string, "features": [3 strings], "pickupLocation": string, "rating": number 0-5 }}. '
            f"Price in {cur}."
        ),
        "attractions": (
            f"You are a travel attractions expert. Find {na} top attractions/activities at {dest_name}. "
            f"{research} Return ONLY a JSON array. "
            f'Each: {{ "name": string, "type": string, "description": string (2-3 sentences), '
            f'"estimatedCost": number (in {cur}, 0 if free), "duration": string, "rating": number 0-5, '
            f'"imageSearchQuery": string, "tips": string, '
            f'"url": string (official website or Wikipedia URL for this attraction; use real URL if known, otherwise empty string) }}'
        ),
        "itinerary": (
            f"You are an expert trip planner. Create a detailed {num_days}-day itinerary for {dest_name}. "
            f"Include the attractions listed in the context. "
            f'Return ONLY a JSON object: {{ "title": string, "summary": string, "totalEstimatedCost": number, '
            f'"days": [ {{ "day": number, "title": string, "items": [ {{ "time": string, "activity": string, '
            f'"location": string, "cost": number, "notes": string, "lat": number, "lng": number }} ] }} ], '
            f'"budgetBreakdown": {{ "flights": number, "accommodation": number, "carRental": number, '
            f'"food": number, "activities": number, "misc": number }} }}. '
            f"Use realistic pricing in {cur}. Include lat/lng for each location."
        ),
    }

    if task not in prompts:
        raise ValueError(f"Unknown task: {task}")
    prompt = prompts[task]
    prompt += (
        ' Return strict, valid JSON only. Escape every double quote inside a string value as \\"'
        ' and never put raw newlines or tabs inside strings.'
    )
    lang = str(language or "en").strip().lower()
    lang_names = {"ru": "Russian", "he": "Hebrew", "zh": "Simplified Chinese"}
    if lang in lang_names:
        prompt += (f" Write all user-facing text values (names, descriptions, tips, notes, titles, activities) in {lang_names[lang]}. "
                   "Keep JSON keys and code-like values unchanged.")
    return prompt
