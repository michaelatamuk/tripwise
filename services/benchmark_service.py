"""P6-5 deterministic offline evaluation benchmark + release gate.

Runs fixed, pure fixture cases (no network, no database writes) and produces a
JSON/CSV report. The release gate fails when the score drops below baseline or a
previously passing case regresses.
"""
from __future__ import annotations

import copy
import csv
import io
from pathlib import Path
from typing import Any, Callable

from services import booking_service, calendar_service, checker, offline_pack_service, patch_engine, providers, sample_v2, today_service
from services.errors import PatchError
from services.providers import ProviderError

BENCHMARK_NAME = "tripwise-core"
BENCHMARK_VERSION = 1
ROOT = Path(__file__).resolve().parent.parent
I18N_PATH = ROOT / "static" / "js" / "i18n.js"


def _base_state() -> dict[str, Any]:
    return sample_v2.build_sample_state("eval_barcelona")


def _case_budget_totals() -> tuple[bool, str]:
    st = _base_state()
    b = checker.compute_budget_summary(st)
    ok = b["totalBudget"] > 0 and b["allIn"] > 0 and abs((b["totalBudget"] - b["allIn"]) - b["remaining"]) < 0.01
    return ok, f"total={b['totalBudget']} allIn={b['allIn']} remaining={b['remaining']}"


def _case_destination_safety() -> tuple[bool, str]:
    st = _base_state()
    bud = copy.deepcopy(st)
    bud["destination"] = "Budapest"
    bud["title"] = "Budapest long weekend"
    rejected = False
    try:
        patch_engine._apply_op(bud, {"op": "update_hotel", "fields": {"name": "Hotel Arts Barcelona", "lat": 41.39, "lng": 2.17}})
    except PatchError:
        rejected = True
    return rejected, "Barcelona sample hotel rejected for Budapest trip" if rejected else "hotel leak not blocked"


def _case_replan_rain() -> tuple[bool, str]:
    st = _base_state()
    p1, why1 = today_service.build_day_replan_patch(st, 1, "rain")
    p2, why2 = today_service.build_day_replan_patch(st, 1, "rain")
    ok = bool(p1 and p1.get("ops")) and p1.get("ops") == p2.get("ops") and why1 == why2 and "indoor" in (why1 or "").lower()
    return ok, f"ops={len((p1 or {}).get('ops') or [])}; deterministic={p1 and p1.get('ops') == (p2 or {}).get('ops')}"


def _case_flight_delay_45() -> tuple[bool, str]:
    st = _base_state()
    patch, why = today_service.build_day_replan_patch(st, 1, "flight_delay", delay_min=45)
    ops = (patch or {}).get("ops") or []
    if not ops:
        return False, "no ops"
    items = {it["id"]: it.get("time") for it in st["itinerary"]["days"][1]["items"]}
    shifted = []
    for op in ops:
        h, m = (int(x) for x in items[op["itemId"]].split(":"))
        total = h * 60 + m + 45
        shifted.append(op["fields"]["time"] == f"{(total // 60) % 24:02d}:{total % 60:02d}")
    ok = all(shifted) and "45" in (why or "")
    return ok, f"shifted={sum(shifted)}/{len(shifted)}; why mentions 45={('45' in (why or ''))}"


def _case_booking_redaction() -> tuple[bool, str]:
    raw = "Paid with card 4111 1111 1111 1111, CVV 123, password: hunter2"
    out, count = booking_service.redact_payment(raw)
    ok = count >= 3 and "4111" not in out and "123" not in out.replace("REDACTED", "") and "hunter2" not in out
    return ok, f"redactions={count}; leak={'4111' in out or 'hunter2' in out}"


def _case_quote_normalize() -> tuple[bool, str]:
    q = providers.normalize_quote("eval", "hotel:demo", {"provider": "Demo", "sourceType": "live", "price": 123.456,
                                  "currency": "eur", "deepLink": "https://example.com/hotel"}, "2026-01-01T00:00:00Z", 60)
    bad_rejected = False
    try:
        providers.normalize_quote("eval", "hotel:demo", {"provider": "Demo", "sourceType": "estimate", "price": 10},
                                  "2026-01-01T00:00:00Z", 60)
    except ProviderError:
        bad_rejected = True
    ok = q["price"] == 123.46 and q["currency"] == "EUR" and q["expiresAt"] > q["fetchedAt"] and bad_rejected
    return ok, f"price={q['price']} currency={q['currency']} nonLiveRejected={bad_rejected}"


def _case_ics_parse() -> tuple[bool, str]:
    ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:e1\nSUMMARY:Check in: Hotel Arts Barcelona\n"
           "DESCRIPTION:Confirmation: HA-7Q4K2M\nDTSTART:20270613T143000\nDTEND:20270613T150000\nEND:VEVENT\nEND:VCALENDAR\n")
    events = calendar_service.parse_ics(ics)
    ok = len(events) == 1 and events[0]["summary"] == "Check in: Hotel Arts Barcelona" and events[0]["startTime"] == "14:30"
    return ok, f"events={len(events)} start={(events[0] if events else {}).get('startTime')}"


def _case_offline_pack_self_contained() -> tuple[bool, str]:
    st = _base_state()
    # Use pure SVG builder as a proxy for offline pack self-containment without DB reads.
    svg = offline_pack_service._schematic_svg(st)
    ok = svg.startswith("<svg") and "<polyline" in svg and "tile.openstreetmap.org" not in svg
    return ok, f"svg_len={len(svg)} polylines={'<polyline' in svg}"


def _case_i18n_locales() -> tuple[bool, str]:
    text = I18N_PATH.read_text(encoding="utf-8") if I18N_PATH.exists() else ""
    needed = ["Расскажите, кто едет", "ספרו לנו מי נוסע", "告诉我们谁去旅行", "profile.title", "profile.preview", "rtl"]
    missing = [x for x in needed if x not in text]
    return not missing, f"missing={missing}" if missing else "ru/he/zh + rtl present"


CASES: list[tuple[str, str, Callable[[], tuple[bool, str]]]] = [
    ("budget_totals", "Budget totals reconcile", _case_budget_totals),
    ("destination_safety", "Cross-city hotel leak is rejected", _case_destination_safety),
    ("replan_rain", "Rain day re-plan is deterministic", _case_replan_rain),
    ("flight_delay_45", "Flight delay replan shifts by saved minutes", _case_flight_delay_45),
    ("booking_redaction", "Payment data is redacted before storage", _case_booking_redaction),
    ("quote_normalize", "Live quote normalization rejects estimates", _case_quote_normalize),
    ("ics_parse", "Calendar .ics parser reads times", _case_ics_parse),
    ("offline_pack_schematic", "Offline schematic route has no external tiles", _case_offline_pack_self_contained),
    ("i18n_locales", "Russian, Hebrew and Chinese catalogs present", _case_i18n_locales),
]


def run_benchmark() -> dict[str, Any]:
    cases_out: list[dict[str, Any]] = []
    passed = 0
    for cid, name, fn in CASES:
        try:
            ok, detail = fn()
        except Exception as exc:  # a crashing case scores 0 but never aborts the report
            ok, detail = False, f"error: {exc}"
        ok = bool(ok)
        if ok:
            passed += 1
        cases_out.append({"id": cid, "name": name, "passed": ok, "score": 1.0 if ok else 0.0, "detail": str(detail)[:240]})
    total = len(cases_out)
    return {"benchmark": BENCHMARK_NAME, "version": BENCHMARK_VERSION,
            "score": round(passed / total * 100, 2) if total else 0.0,
            "passed": passed, "total": total, "cases": cases_out}


def to_csv(report: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "name", "passed", "score", "detail"])
    for c in report.get("cases") or []:
        w.writerow([c.get("id", ""), c.get("name", ""), "true" if c.get("passed") else "false",
                    c.get("score", 0), c.get("detail", "")])
    return buf.getvalue()


def compare_to_baseline(report: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    base_score = float(baseline.get("score") or 0)
    cur_score = float(report.get("score") or 0)
    cur_cases = {c["id"]: bool(c.get("passed")) for c in report.get("cases") or []}
    regressions: list[str] = []
    for bc in baseline.get("cases") or []:
        cid = bc.get("id")
        if bc.get("passed") and not cur_cases.get(cid, False):
            regressions.append(cid)
    passed = cur_score >= base_score and not regressions
    return {"passed": passed, "currentScore": cur_score, "baselineScore": base_score,
            "regressions": regressions,
            "message": "PASS" if passed else
            (f"REGRESSION: score {cur_score} < baseline {base_score}" if cur_score < base_score
             else f"REGRESSION in cases: {', '.join(regressions)}")}
