"""Curated destination-specific official source links (no live keys needed).

These are links to official government / health / tourism sources, not copied
rules. Always labelled with a checked date and "verify before travel" note.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from services import clock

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

# Extra curated countries: (country, advisory/CDC slug, keywords, official tourism site, tourism label, emergency)
_EXTRA_COUNTRIES = [
    ("Croatia", "croatia", ["croatia", "zagreb", "split", "dubrovnik"], "https://croatia.hr/en-GB", "Croatia.hr (official tourism board)", "112", "Zagreb"),
    ("Denmark", "denmark", ["denmark", "copenhagen"], "https://www.visitdenmark.com/", "VisitDenmark (official tourism board)", "112", "Copenhagen"),
    ("Sweden", "sweden", ["sweden", "stockholm", "gothenburg"], "https://visitsweden.com/", "Visit Sweden (official tourism board)", "112", "Stockholm"),
    ("Norway", "norway", ["norway", "oslo", "bergen"], "https://www.visitnorway.com/", "Visit Norway (official tourism board)", "112", "Oslo"),
    ("Finland", "finland", ["finland", "helsinki"], "https://www.visitfinland.com/en/", "Visit Finland (official tourism board)", "112", "Helsinki"),
    ("Ireland", "ireland", ["ireland", "dublin"], "https://www.ireland.com/", "Ireland.com (official tourism board)", "112 / 999", "Dublin"),
    ("Belgium", "belgium", ["belgium", "brussels", "bruges", "antwerp"], "https://www.visitbelgium.com/", "Visit Belgium (official tourism board)", "112", "Brussels"),
    ("Switzerland", "switzerland", ["switzerland", "zurich", "geneva", "lucerne"], "https://www.myswitzerland.com/en/", "Switzerland Tourism (official board)", "112", "Bern"),
    ("Poland", "poland", ["poland", "warsaw", "krakow", "gdansk"], "https://www.poland.travel/en", "Poland.travel (official tourism portal)", "112", "Warsaw"),
    ("Turkey", "turkey", ["turkey", "turkiye", "istanbul", "ankara", "antalya"], "https://www.goturkiye.com/", "GoT\u00fcrkiye (official tourism board)", "112", "Ankara"),
    ("Mexico", "mexico", ["mexico", "mexico city", "cancun", "oaxaca"], "https://www.visitmexico.com/en", "Visit Mexico (official tourism board)", "911", "Mexico City"),
    ("Canada", "canada", ["canada", "toronto", "vancouver", "montreal"], "https://www.canada.travel/en", "Destination Canada (official tourism board)", "911", "Ottawa"),
    ("Australia", "australia", ["australia", "sydney", "melbourne", "brisbane", "perth"], "https://www.australia.com/en", "Australia.com (official tourism site)", "000 / 112", "Canberra"),
    ("New Zealand", "new-zealand", ["new zealand", "auckland", "wellington", "queenstown"], "https://www.newzealand.com/int/", "NewZealand.com (official tourism site)", "111", "Wellington"),
    ("Thailand", "thailand", ["thailand", "bangkok", "chiang mai", "phuket"], "https://www.tourismthailand.org/", "Tourism Authority of Thailand (official)", "191 police / 1669 ambulance", "Bangkok"),
    ("Singapore", "singapore", ["singapore"], "https://www.visitsingapore.com/", "Visit Singapore (official tourism board)", "999 police / 995 ambulance", "Singapore"),
    ("South Korea", "south-korea", ["south korea", "seoul", "busan"], "https://english.visitkorea.or.kr/", "Visit Korea (official tourism organization)", "112 police / 119 fire & ambulance", "Seoul"),
    ("Brazil", "brazil", ["brazil", "rio de janeiro", "sao paulo", "salvador"], "https://www.visitbrasil.com/en/", "Visit Brasil (official tourism board)", "190 police / 192 ambulance", "Bras\u00edlia"),
    ("Morocco", "morocco", ["morocco", "marrakech", "marrakesh", "casablanca", "fez"], "https://www.visitmorocco.com/en", "Visit Morocco (official tourism board)", "190 police / 150 ambulance", "Rabat"),
    ("South Africa", "south-africa", ["south africa", "cape town", "johannesburg"], "https://www.southafrica.net/gl/en/", "South African Tourism (official)", "10111 police / 10177 ambulance", "Pretoria"),
    ("Iceland", "iceland", ["iceland", "reykjavik"], "https://www.visiticeland.com/", "Visit Iceland (official tourism board)", "112", "Reykjavik"),
    ("India", "india", ["india", "delhi", "mumbai", "jaipur", "goa"], "https://www.incredibleindia.org/", "Incredible India (official tourism ministry site)", "112", "New Delhi"),
    ("Vietnam", "vietnam", ["vietnam", "hanoi", "ho chi minh"], "https://vietnam.travel/", "Vietnam.travel (official tourism site)", "113 police / 115 ambulance", "Hanoi"),
    ("Indonesia", "indonesia", ["indonesia", "bali", "jakarta"], "https://www.indonesia.travel/", "Indonesia.travel (official tourism site)", "112", "Jakarta"),
    ("Saudi Arabia", "saudi-arabia", ["saudi arabia", "riyadh", "jeddah"], "https://www.visitsaudi.com/en", "Visit Saudi (official tourism board)", "999", "Riyadh"),
    ("Qatar", "qatar", ["qatar", "doha"], "https://visitqatar.com/", "Visit Qatar (official tourism board)", "999", "Doha"),
]
for _country, _slug, _keys, _tourism, _tlabel, _emerg, _capital in _EXTRA_COUNTRIES:
    _COUNTRIES[_country] = {
        "keywords": _keys, "advisory_slug": _slug, "cdc_slug": _slug, "tourism": _tourism,
        "tourism_label": _tlabel, "emergency": _emerg,
        "embassy_hint": f"Find your embassy or consulate in {_capital} before travel.",
    }

REVIEW_AFTER_DAYS = 180


def _review_status() -> tuple[bool, str]:
    from datetime import date
    try:
        checked = date.fromisoformat(CHECKED_AT)
        days = (clock.now().date() - checked).days
    except Exception:
        return False, ""
    if days > REVIEW_AFTER_DAYS:
        return True, (f"Curated links were last checked {CHECKED_AT} (over {REVIEW_AFTER_DAYS} days ago) — "
                      "re-check official pages before relying on them.")
    return False, ""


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
            review_due, review_note = _review_status()
            return {
                "profile": {
                    "country": country,
                    "destination": destination or "",
                    "links": links,
                    "emergency": meta["emergency"],
                    "embassyHint": meta["embassy_hint"],
                    "checkedAt": CHECKED_AT,
                    "reviewDue": review_due,
                    "reviewNote": review_note,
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


_OFFICIAL_T = {
    "en": {
        "sources": "Official sources for {country}", "checked": "(links checked {date})",
        "emergency": "Emergency:", "advisory": "UK Foreign travel advice — {country}",
        "health": "CDC Travelers' Health — {country}", "entry": "IATA Travel Centre — entry rules by nationality",
        "tourism_suffix": " (official tourism board)",
        "countries": {},
        "note": "Links point to official government/health/tourism pages. Entry rules, advisories and opening details change — always verify before booking or travel.",
        "no_pack": "No curated destination-specific source pack for this destination yet — use the general official links above and verify entry rules, health advice and local emergency numbers before travel.",
        "review": "Curated links were last checked {date} (over {days} days ago) — re-check official pages before relying on them.",
        "embassy": {
            "Spain": "Find your embassy or consulate in Madrid / consulate in Barcelona before travel.",
            "Hungary": "Find your embassy in Budapest before travel.",
            "France": "Find your embassy in Paris before travel.",
            "Italy": "Find your embassy in Rome before travel.",
            "Portugal": "Find your embassy in Lisbon before travel.",
            "Austria": "Find your embassy in Vienna before travel.",
            "Czechia": "Find your embassy in Prague before travel.",
            "United Kingdom": "Find your embassy or high commission in London before travel.",
            "Greece": "Find your embassy in Athens before travel.",
        },
    },
    "ru": {
        "sources": "Официальные источники: {country}", "checked": "(ссылки проверены {date})",
        "emergency": "Экстренно:", "advisory": "UK Foreign travel advice — {country}",
        "health": "CDC Travelers' Health — {country}", "entry": "IATA Travel Centre — правила въезда по гражданству",
        "tourism_suffix": " (официальный туристический портал)",
        "countries": {"Spain": "Испания", "Hungary": "Венгрия", "France": "Франция", "Italy": "Италия",
                      "Portugal": "Португалия", "Austria": "Австрия", "Czechia": "Чехия",
                      "United Kingdom": "Великобритания", "Greece": "Греция", "Netherlands": "Нидерланды"},
        "note": "Ссылки ведут на официальные страницы правительства, здравоохранения и туризма. Правила въезда, рекомендации и часы работы меняются — всегда проверяйте перед бронированием и поездкой.",
        "no_pack": "Для этого направления пока нет подборки официальных источников — используйте общие официальные ссылки выше и проверяйте правила въезда, здоровье и местные экстренные номера перед поездкой.",
        "review": "Ссылки проверялись {date} (более {days} дней назад) — перепроверьте официальные страницы перед тем, как на них полагаться.",
        "embassy": {},
    },
    "he": {
        "sources": "מקורות רשמיים: {country}", "checked": "(הקישורים נבדקו ב־{date})",
        "emergency": "חירום:", "advisory": "UK Foreign travel advice — {country}",
        "health": "CDC Travelers' Health — {country}", "entry": "IATA Travel Centre — כללי כניסה לפי אזרחות",
        "tourism_suffix": " (אתר התיירות הרשמי)",
        "countries": {"Spain": "ספרד", "Hungary": "הונגריה", "France": "צרפת", "Italy": "איטליה",
                      "Portugal": "פורטוגל", "Austria": "אוסטריה", "Czechia": "צ'כיה",
                      "United Kingdom": "בריטניה", "Greece": "יוון", "Netherlands": "הולנד"},
        "note": "הקישורים מובילים לדפים רשמיים של ממשלה, בריאות ותיירות. כללי כניסה, המלצות ושעות פתיחה משתנים — תמיד בדקו לפני הזמנה או נסיעה.",
        "no_pack": "אין עדיין חבילת מקורות רשמית ליעד הזה — השתמשו בקישורים הרשמיים הכלליים למעלה ובדקו כללי כניסה, בריאות ומספרי חירום מקומיים לפני הנסיעה.",
        "review": "הקישורים נבדקו לאחרונה ב־{date} (לפני יותר מ־{days} ימים) — בדקו מחדש את הדפים הרשמיים לפני הסתמכות עליהם.",
        "embassy": {},
    },
    "zh": {
        "sources": "官方来源：{country}", "checked": "（链接检查于 {date}）",
        "emergency": "紧急情况：", "advisory": "UK Foreign travel advice — {country}",
        "health": "CDC Travelers' Health — {country}", "entry": "IATA Travel Centre — 按国籍的入境规则",
        "tourism_suffix": "（官方旅游局）",
        "countries": {"Spain": "西班牙", "Hungary": "匈牙利", "France": "法国", "Italy": "意大利",
                      "Portugal": "葡萄牙", "Austria": "奥地利", "Czechia": "捷克",
                      "United Kingdom": "英国", "Greece": "希腊", "Netherlands": "荷兰"},
        "note": "这些链接指向政府、卫生和旅游官方页面。入境规则、旅行提醒和开放时间会变化——预订或出行前请务必核实。",
        "no_pack": "该目的地暂无精选官方来源包——请使用上方的一般官方链接，并在出行前核实入境规则、健康建议和当地紧急电话。",
        "review": "精选链接上次检查于 {date}（已超过 {days} 天）——依赖它们前请重新核对官方页面。",
        "embassy": {},
    },
}


def official_links_html(destination: str, extra_text: str = "", language: str = "en") -> str:
    """Small self-contained HTML block for the offline pack."""
    import html
    lang = str(language or "en").strip().lower()
    if lang not in _OFFICIAL_T:
        lang = "en"
    tr = _OFFICIAL_T[lang]
    info = destination_info(destination, extra_text)
    p = info.get("profile")
    if not p:
        note = tr["no_pack"] if lang != "en" else (info.get("note") or "")
        return f'<div class="muted">{html.escape(note)}</div>'
    country_name = tr.get("countries", {}).get(p["country"], p["country"])
    label_maps = {
        "advisory": tr["advisory"].format(country=country_name),
        "health": tr["health"].format(country=country_name),
        "entry": tr["entry"],
    }
    def _localized_link_label(link: dict[str, Any]) -> str:
        if link.get("kind") == "tourism" and lang != "en":
            return str(link.get("label") or "").replace(" (official tourism board)", tr["tourism_suffix"])
        return str(label_maps.get(link.get("kind"), link["label"]))
    items = "".join(
        f'<li><a href="{html.escape(l["url"])}">{html.escape(_localized_link_label(l))}</a></li>'
        for l in p["links"]
    )
    embassy = tr["embassy"].get(p["country"], p["embassyHint"])
    note = tr["note"] if lang != "en" else p["note"]
    review_note = p["reviewNote"]
    if p.get("reviewDue") and lang != "en":
        try:
            days = max(0, (clock.now().date() - date.fromisoformat(CHECKED_AT)).days)
        except Exception:
            days = 0
        review_note = tr["review"].format(date=CHECKED_AT, days=days)
    return (f'<div data-testid="offline-official-links"><strong>{html.escape(tr["sources"].format(country=country_name))}</strong>'
            f' <span class="muted">{html.escape(tr["checked"].format(date=p["checkedAt"]))}</span>'
            f'<ul>{items}</ul>'
            f'<div class="muted">{html.escape(tr["emergency"])} <strong>{html.escape(p["emergency"])}</strong>. {html.escape(embassy)}</div>'
            f'<div class="muted">{html.escape(note)}</div>'
            + (f'<div class="muted" data-testid="offline-review-due">{html.escape(review_note)}</div>' if p.get("reviewDue") else "")
            + '</div>')
