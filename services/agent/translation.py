"""On-demand translation proposal for already-saved trip text.

Old saved trip content keeps the language it was generated in. This service
lets the user create a pending, approval-only translation proposal for the
current trip state; nothing changes until the user explicitly approves it,
and the existing proposal undo restores the original text.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
from typing import Any

from services import clock, store
from services.errors import TripWiseError
from services.agent import evidence as evidence_service, proposals as proposal_service

LANGUAGES = {
    "en": "English", "ru": "Russian", "he": "Hebrew", "zh": "Simplified Chinese",
}
MAX_FIELDS = 160
MAX_CHARS = 12000


def _model_available() -> bool:
    if str(os.environ.get("TRIPWISE_DISABLE_TRANSLATION") or "").strip().lower() in ("1", "true", "yes", "on"):
        return False
    try:
        from services import openjiuwen_service
        key = (openjiuwen_service._saved_setting("openjiuwen_api_key")
               or os.environ.get("OPENJIUWEN_API_KEY", "")
               or os.environ.get("DEEPSEEK_API_KEY", "")
               or openjiuwen_service._saved_setting("anthropic_api_key")
               or os.environ.get("ANTHROPIC_API_KEY", "")
               or "")
        return bool(str(key).strip())
    except Exception:
        return False


def _run_coro(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    box: dict[str, Any] = {}
    def runner():
        try:
            box["value"] = asyncio.run(coro)
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc
    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()
    if "error" in box:
        raise box["error"]
    return box.get("value")


def collect_translatable(state: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    itinerary = state.get("itinerary") if isinstance(state.get("itinerary"), dict) else {}
    if isinstance(itinerary.get("title"), str) and itinerary["title"].strip():
        out["itinerary.title"] = itinerary["title"]
    if isinstance(itinerary.get("summary"), str) and itinerary["summary"].strip():
        out["itinerary.summary"] = itinerary["summary"]
    for di, day in enumerate(itinerary.get("days") or []):
        if not isinstance(day, dict):
            continue
        if isinstance(day.get("title"), str) and day["title"].strip():
            out[f"itinerary.days.{di}.title"] = day["title"]
        for ii, it in enumerate(day.get("items") or []):
            if not isinstance(it, dict):
                continue
            for key in ("activity", "location", "notes"):
                val = it.get(key)
                if isinstance(val, str) and val.strip():
                    out[f"itinerary.days.{di}.items.{ii}.{key}"] = val
    sel = state.get("selections") if isinstance(state.get("selections"), dict) else {}
    flight = sel.get("flight") if isinstance(sel.get("flight"), dict) else {}
    if isinstance(flight.get("pros"), str) and flight["pros"].strip():
        out["selections.flight.pros"] = flight["pros"]
    hotel = sel.get("hotel") if isinstance(sel.get("hotel"), dict) else {}
    if isinstance(hotel.get("description"), str) and hotel["description"].strip():
        out["selections.hotel.description"] = hotel["description"]
    for ai, att in enumerate(sel.get("attractions") or []):
        if not isinstance(att, dict):
            continue
        for key in ("description", "tips"):
            val = att.get(key)
            if isinstance(val, str) and val.strip():
                out[f"selections.attractions.{ai}.{key}"] = val
    limited: dict[str, str] = {}
    total = 0
    for key, val in out.items():
        if len(limited) >= MAX_FIELDS or total >= MAX_CHARS:
            break
        clean = val.strip()[:1200]
        limited[key] = clean
        total += len(clean)
    return limited


async def _translate_via_model(texts: dict[str, str], language: str) -> dict[str, str]:
    from services.openjiuwen_service import call_openjiuwen
    from utils.json_parser import extract_json
    lang_name = LANGUAGES[language]
    system = (
        "You translate TripWise travel-plan text into the requested language. "
        "Return ONLY a strict JSON object with exactly the same keys as the input and translated string values. "
        "Keep proper names, addresses, booking/confirmation codes, numbers, prices, dates, URLs and units unchanged. "
        "Do not add explanations or markdown. Escape all double quotes inside strings."
    )
    user = json.dumps({"targetLanguage": lang_name, "strings": texts}, ensure_ascii=False)
    raw = await call_openjiuwen(system, user, "translate_trip")
    parsed = extract_json(str(raw))
    if not isinstance(parsed, dict):
        raise TripWiseError("The translator could not read the model reply. Nothing was changed.",
                            code="translation_failed", status_code=502)
    # Some models nest under a top-level key; unwrap if needed.
    if not any(k in texts for k in parsed.keys()):
        for val in parsed.values():
            if isinstance(val, dict) and any(k in texts for k in val.keys()):
                parsed = val
                break
    result: dict[str, str] = {}
    for key, source in texts.items():
        val = parsed.get(key)
        if isinstance(val, str) and val.strip():
            result[key] = val.strip()[:2000]
    if not result:
        raise TripWiseError("The translator returned no translated text. Nothing was changed.",
                            code="translation_failed", status_code=502)
    return result


def create_translation_proposal(trip_id: str, language: str, *, actor: str | None = None,
                                auth_mode: str | None = None, mission_id: str | None = None) -> dict[str, Any]:
    lang = str(language or "").strip().lower()
    if lang not in LANGUAGES:
        raise TripWiseError("language must be en, ru, he or zh", code="invalid_request", status_code=422)
    if not _model_available():
        raise TripWiseError("Translation needs a model key. Add one in Settings → Quick Planning.",
                            code="translation_unavailable", status_code=409)
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    state_no_seq = dict(state)
    state_no_seq.pop("revisionSeq", None)
    texts = collect_translatable(state_no_seq)
    if not texts:
        raise TripWiseError("This trip has no saved text to translate yet.", code="no_translation_needed", status_code=409)
    try:
        translated = _run_coro(_translate_via_model(texts, lang))
    except TripWiseError:
        raise
    except Exception as exc:
        raise TripWiseError("The translator could not finish. Nothing was changed.",
                            code="translation_failed", status_code=502, details={"reason": str(exc)[:200]}) from exc
    updates = {k: v for k, v in translated.items() if k in texts and v.strip() and v.strip() != texts[k].strip()}
    if not updates:
        raise TripWiseError("Nothing to translate — the trip text already matches this language.",
                            code="no_translation_needed", status_code=409)
    ev = evidence_service.mint_evidence(
        trip_id, provider="translator", source_type="estimate",
        label="Trip translation",
        value=f"{len(updates)} field(s) → {LANGUAGES[lang]}",
        method="model_translation",
        raw={"language": lang, "fields": sorted(updates.keys())[:80]},
    )
    patch = {
        "label": f"Translate trip text to {LANGUAGES[lang]}",
        "summary": f"Translate {len(updates)} saved text field(s) to {LANGUAGES[lang]}; codes, prices and dates stay unchanged.",
        "ops": [{"op": "translate_content", "fields": {"updates": updates}}],
        "changes": [{"kind": "language", "before": "Saved trip text", "after": LANGUAGES[lang]}],
        "warnings": ["Review the proposal diff before applying. Booking codes, prices and dates are not changed."],
    }
    prop = proposal_service.create_proposal(
        trip_id, patch=patch, kind="plan_edit", evidence_ids=[ev["id"]],
        base_revision_seq=current_seq, mission_id=mission_id, actor=actor, auth_mode=auth_mode,
        title=f"Translate trip text to {LANGUAGES[lang]}",
        summary=f"Translate {len(updates)} saved text field(s) to {LANGUAGES[lang]}; codes, prices and dates stay unchanged.",
    )
    return prop
