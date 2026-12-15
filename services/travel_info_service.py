"""Curated destination-specific official source links (no live keys needed).

These are links to official government / health / tourism sources, not copied
rules. Always labelled with a checked date and "verify before travel" note.
"""
from __future__ import annotations

from typing import Any

CHECKED_AT = "2026-12-15"
GENERAL_LINKS = [
    {"label": "IATA Travel Centre — entry rules", "url": "https://www.iatatravelcentre.com/"},
    {"label": "UK Foreign travel advice", "url": "https://www.gov.uk/foreign-travel-advice"},
    {"label": "CDC Travelers' Health", "url": "https://wwwnc.cdc.gov/travel"},
]

# Official advisory slugs (UK FCDO / US CDC destination pages) and official tourism boards.
_COUNTRIES: dict[str, dict[str, Any]] = {
    "Spain": {
        "keywords": ["spain", "barcelona", "costa brava", "madrid", "girona", "valencia", "seville", "seville", "ibiza", "mallorca"],
        "advisory_slug": "spain", "cdc_slug": "spain", "tourism": "https://www.spain.info/",
        "tourism_label": "Spain.info (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy or consulate in Madrid / consulate in Barcelona before travel.",
    },
    "Hungary": {
        "keywords": ["hungary", "budapest"],
        "advisory_slug": "hungary", "cdc_slug": "hungary", "tourism": "https://visithungary.com/",
        "tourism_label": "Visit Hungary (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Budapest before travel.",
    },
    "France": {
        "keywords": ["france", "paris", "lyon", "nice", "marseille", "bordeaux"],
        "advisory_slug": "france", "cdc_slug": "france", "tourism": "https://www.france.fr/en/",
        "tourism_label": "France.fr (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Paris before travel.",
    },
    "Italy": {
        "keywords": ["italy", "rome", "milan", "venice", "florence", "naples", "tuscany"],
        "advisory_slug": "italy", "cdc_slug": "italy", "tourism": "https://www.italia.it/en",
        "tourism_label": "Italia.it (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Rome before travel.",
    },
    "Portugal": {
        "keywords": ["portugal", "lisbon", "porto", "madeira", "algarve"],
        "advisory_slug": "portugal", "cdc_slug": "portugal", "tourism": "https://www.visitportugal.com/en",
        "tourism_label": "Visit Portugal (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Lisbon before travel.",
    },
    "Austria": {
        "keywords": ["austria", "vienna", "salzburg", "innsbruck"],
        "advisory_slug": "austria", "cdc_slug": "austria", "tourism": "https://www.austria.info/en",
        "tourism_label": "Austria.info (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Vienna before travel.",
    },
    "Czechia": {
        "keywords": ["czechia", "czech republic", "prague", "brno"],
        "advisory_slug": "czech-republic", "cdc_slug": "czechia", "tourism": "https://www.visitczechia.com/en",
        "tourism_label": "Visit Czechia (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Prague before travel.",
    },
    "United Kingdom": {
        "keywords": ["united kingdom", "uk", "england", "london", "edinburgh", "scotland", "wales"],
        "advisory_slug": "united-kingdom", "cdc_slug": "united-kingdom", "tourism": "https://www.visitbritain.com/en",
        "tourism_label": "VisitBritain (official tourism board)", "emergency": "999 / 112",
        "embassy_hint": "Find your embassy or high commission in London before travel.",
    },
    "Greece": {
        "keywords": ["greece", "athens", "santorini", "crete", "thessaloniki"],
        "advisory_slug": "greece", "cdc_slug": "greece", "tourism": "https://www.visitgreece.gr/",
        "tourism_label": "Visit Greece (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Athens before travel.",
    },
    "Netherlands": {
        "keywords": ["netherlands", "amsterdam", "rotterdam", "hague"],
        "advisory_slug": "netherlands", "cdc_slug": "netherlands", "tourism": "https://www.holland.com/global/tourism.htm",
        "tourism_label": "Holland.com (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in The Hague / consulate in Amsterdam before travel.",
    },
    "Germany": {
        "keywords": ["germany", "berlin", "munich", "frankfurt", "hamburg", "cologne"],
        "advisory_slug": "germany", "cdc_slug": "germany", "tourism": "https://www.germany.travel/en/home.html",
        "tourism_label": "Germany.travel (official tourism board)", "emergency": "112",
        "embassy_hint": "Find your embassy in Berlin before travel.",
    },
    "Israel": {
        "keywords": ["israel", "tel aviv", "jerusalem", "haifa", "eilat"],
        "advisory_slug": "israel", "cdc_slug": "israel", "tourism": "https://www.goisrael.com/",
        "tourism_label": "GoIsrael (official tourism board)", "emergency": "100 police / 101 ambulance / 102 fire",
        "embassy_hint": "Find your embassy in Tel Aviv or Jerusalem before travel.",
    },
    "Japan": {
        "keywords": ["japan", "tokyo", "kyoto", "osaka", "hiroshima"],
        "advisory_slug": "japan", "cdc_slug": "japan", "tourism": "https://www.japan.travel/en/",
        "tourism_label": "Japan.travel (official tourism board)", "emergency": "110 police / 119 fire & ambulance",
        "embassy_hint": "Find your embassy in Tokyo before travel.",
    },
    "United States": {
        "keywords": ["united states", "usa", "new york", "california", "san francisco", "los angeles", "chicago"],
        "advisory_slug": "usa", "cdc_slug": "united-states", "tourism": "https://www.visittheusa.com/",
        "tourism_label": "Visit The USA (official tourism board)", "emergency": "911",
        "embassy_hint": "Find your embassy or consulate in Washington / New York before travel.",
    },
    "United Arab Emirates": {
        "keywords": ["united arab emirates", "uae", "dubai", "abu dhabi"],
        "advisory_slug": "united-arab-emirates", "cdc_slug": "united-arab-emirates", "tourism": "https://www.visitdubai.com/",
        "tourism_label": "Visit Dubai (official tourism board)", "emergency": "999 police / 998 ambulance",
        "embassy_hint": "Find your embassy in Abu Dhabi or consulate in Dubai before travel.",
    },
    "China": {
        "keywords": ["china", "beijing", "shanghai", "guangzhou", "shenzhen", "chengdu"],
        "advisory_slug": "china", "cdc_slug": "china", "tourism": "https://english.www.gov.cn/",
        "tourism_label": "The State Council of China (official portal)", "emergency": "110 police / 120 ambulance / 119 fire",
        "embassy_hint": "Find your embassy or consulate in Beijing / Shanghai before travel.",
    },
}


def _haystack(destination: str, extra: str = "") -> str:
    return f" {destination or ''} {extra or ''} ".lower()


def destination_info(destination: str, extra_text: str = "") -> dict[str, Any]:
    hay = _haystack(destination, extra_text)
    for country, meta in _COUNTRIES.items():
        if any(k.lower() in hay for k in meta["keywords"]):
            slug = meta["advisory_slug"]
            cdc = meta["cdc_slug"]
            links = [
                {"kind": "advisory", "label": f"UK Foreign travel advice — {country}",
                 "url": f"https://www.gov.uk/foreign-travel-advice/{slug}"},
                {"kind": "health", "label": f"CDC Travelers' Health — {country}",
                 "url": f"https://wwwnc.cdc.gov/travel/destinations/traveler/none/{cdc}"},
                {"kind": "tourism", "label": meta["tourism_label"], "url": meta["tourism"]},
                {"kind": "entry", "label": "IATA Travel Centre — entry rules by nationality",
                 "url": "https://www.iatatravelcentre.com/"},
            ]
            return {
                "profile": {
                    "country": country,
                    "destination": destination or "",
                    "links": links,
                    "emergency": meta["emergency"],
                    "embassyHint": meta["embassy_hint"],
                    "checkedAt": CHECKED_AT,
                    "sourceType": "curated_official",
                    "note": ("Links point to official government/health/tourism pages. Entry rules, advisories and opening details "
                             "change — always verify before booking or travel."),
                },
                "general": GENERAL_LINKS,
            }
    return {
        "profile": None,
        "general": GENERAL_LINKS,
        "note": ("No curated destination-specific source pack for this destination yet — use the general official links above "
                 "and verify entry rules, health advice and local emergency numbers before travel."),
    }


def official_links_html(destination: str, extra_text: str = "") -> str:
    """Small self-contained HTML block for the offline pack."""
    import html
    info = destination_info(destination, extra_text)
    p = info.get("profile")
    if not p:
        return f'<div class="muted">{html.escape(info.get("note") or "")}</div>'
    items = "".join(
        f'<li><a href="{html.escape(l["url"])}">{html.escape(l["label"])}</a></li>' for l in p["links"]
    )
    return (f'<div data-testid="offline-official-links"><strong>Official sources for {html.escape(p["country"])}</strong>'
            f' <span class="muted">(links checked {html.escape(p["checkedAt"])})</span>'
            f'<ul>{items}</ul>'
            f'<div class="muted">Emergency: <strong>{html.escape(p["emergency"])}</strong>. {html.escape(p["embassyHint"])}</div>'
            f'<div class="muted">{html.escape(p["note"])}</div></div>')
