"""Spend Tracker / Budget Copilot (Phase F2)."""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import datetime
from typing import Any

from services import checker, clock, store
from services.errors import NotFoundError, TripWiseError

FX_TO_USD = {"USD": 1.0, "$": 1.0, "EUR": 1.08, "€": 1.08, "GBP": 1.27, "£": 1.27}


def _category(text: str) -> str:
    t = (text or "").lower()
    if any(k in t for k in ("taxi", "uber", "metro", "bus", "train", "transport", "fuel", "parking")):
        return "transport"
    if any(k in t for k in ("hotel", "stay", "hostel", "lodging", "apartment")):
        return "lodging"
    if any(k in t for k in ("museum", "ticket", "tour", "entry", "attraction", "show")):
        return "activities"
    if any(k in t for k in ("dinner", "lunch", "breakfast", "coffee", "cafe", "restaurant", "food", "snack", "beer", "drink")):
        return "food"
    if any(k in t for k in ("shop", "souvenir", "gift")):
        return "shopping"
    return "other"


def parse_expenses_text(text: str, currency: str = "USD") -> list[dict[str, Any]]:
    """Parse 'Dinner €48 for two, taxi €14' into normalized expense drafts."""
    out = []
    parts = re.split(r"(?:\n|;|,\s*(?=[A-Za-zÀ-ÿ])|\s+and\s+)", text or "")
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # amount may precede or follow currency
        m = re.search(r"(?:(?P<sym>[$€£])\s*(?P<a1>\d+(?:[.,]\d{1,2})?))|(?:(?P<a2>\d+(?:[.,]\d{1,2})?)\s*(?P<code>USD|EUR|GBP|[$€£]))", part)
        if not m:
            continue
        if m.group("a1"):
            raw_amt = m.group("a1"); cur = m.group("sym")
        else:
            raw_amt = m.group("a2"); cur = m.group("code")
        amount = float(raw_amt.replace(",", "."))
        code = {"$": "USD", "€": "EUR", "£": "GBP"}.get(cur, cur or "USD")
        rate = FX_TO_USD.get(code, 1.0)
        out.append({
            "note": part,
            "amount": round(amount, 2), "currency": code,
            "amountBase": round(amount * rate, 2),
            "category": _category(part),
        })
    return out


def _row_dict(row) -> dict[str, Any]:
    return {
        "id": row["id"], "tripId": row["trip_id"], "amount": row["amount"], "currency": row["currency"],
        "amountBase": row["amount_base"], "category": row["category"], "note": row["note"], "spentAt": row["spent_at"],
    }


def list_expenses(trip_id: str) -> list[dict[str, Any]]:
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM expenses WHERE trip_id=? ORDER BY spent_at DESC, created_at DESC", (trip_id,)).fetchall()
        return [_row_dict(r) for r in rows]
    finally:
        conn.close()


def add_expense(trip_id: str, amount: float, currency: str = "USD", category: str = "other",
                note: str = "", spent_at: str | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    if amount < 0:
        raise TripWiseError("Expense amount must be >= 0", code="invalid_schema", status_code=422)
    code = (currency or "USD").upper()
    if code not in FX_TO_USD:
        code = "USD"
    base = round(float(amount) * FX_TO_USD[code], 2)
    eid = uuid.uuid4().hex
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("INSERT INTO expenses(id, trip_id, amount, currency, amount_base, category, note, spent_at, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                     (eid, trip_id, float(amount), code, base, category or "other", note or "", spent_at or now, now))
        row = conn.execute("SELECT * FROM expenses WHERE id=?", (eid,)).fetchone()
    return _row_dict(row)


def quick_add(trip_id: str, text: str, spent_at: str | None = None) -> dict[str, Any]:
    drafts = parse_expenses_text(text or "")
    if not drafts:
        raise TripWiseError("No expense amount found in text", code="empty_expense", status_code=422)
    created = []
    for d in drafts:
        created.append(add_expense(trip_id, d["amount"], d["currency"], d["category"], d["note"], spent_at))
    return {"expenses": created, "budgetSummary": budget_summary(trip_id)}


def update_expense(trip_id: str, expense_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM expenses WHERE id=? AND trip_id=?", (expense_id, trip_id)).fetchone()
        if not row:
            raise NotFoundError("Expense not found")
    finally:
        conn.close()
    amount = float(fields.get("amount", row["amount"]))
    currency = str(fields.get("currency", row["currency"])).upper()
    if amount < 0:
        raise TripWiseError("Expense amount must be >= 0", code="invalid_schema", status_code=422)
    base = round(amount * FX_TO_USD.get(currency, 1.0), 2)
    with store.tx() as wc:
        wc.execute("UPDATE expenses SET amount=?, currency=?, amount_base=?, category=?, note=?, spent_at=? WHERE id=?",
                   (amount, currency, base, fields.get("category", row["category"]), fields.get("note", row["note"]),
                    fields.get("spentAt", row["spent_at"]), expense_id))
        nrow = wc.execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
    return _row_dict(nrow)


def delete_expense(trip_id: str, expense_id: str) -> None:
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM expenses WHERE id=? AND trip_id=?", (expense_id, trip_id))
        if cur.rowcount == 0:
            raise NotFoundError("Expense not found")


def _saving_suggestion(state: dict[str, Any], trip_id: str) -> dict[str, Any]:
    """Destination-aware budget advice built from the trip's own paid stops.

    Returns a human suggestion plus a validated Patch Engine proposal that
    replaces the first paid, unlocked stop with a free alternative and trims
    the on-site budget by the same amount.
    """
    for day in (state.get("itinerary") or {}).get("days") or []:
        for it in day.get("items") or []:
            cost = float(it.get("cost") or 0)
            if cost <= 0 or it.get("locked") or it.get("booked"):
                continue
            if str(it.get("kind") or "sight") in ("transport", "stay"):
                continue
            tags = {str(t).lower() for t in (it.get("tags") or [])}
            if "free" in tags and "paid" not in tags:
                continue
            activity = it.get("activity") or "a paid stop"
            dest = state.get("destination") or "your destination"
            text = f"Swap {activity} (${cost:.0f}) for a free {dest} alternative to protect your budget"
            onsite_old = float((state.get("budget") or {}).get("onsite") or 0)
            patch = {
                "id": "spend-save-" + str(it.get("id") or "item"),
                "tripId": trip_id,
                "label": "Free alternative to protect budget",
                "source": "spend",
                "summary": text,
                "ops": [
                    {"op": "update_item", "itemId": it.get("id"), "fields": {
                        "activity": f"Free {dest} walk (replaces {activity})",
                        "cost": 0,
                        "tags": ["free", "walking"],
                        "notes": "Free alternative suggested by Spend Tracker to protect your budget.",
                    }},
                    {"op": "update_budget", "fields": {"onsite": round(max(0.0, onsite_old - cost), 2)}},
                ],
                "changes": [{
                    "before": f"{activity} (${cost:.0f})",
                    "after": f"Free {dest} walk ($0)",
                    "deltaMoney": -round(cost, 2),
                }],
            }
            try:
                from services import patch_engine
                patch_engine.preview_patch(trip_id, patch)
            except Exception:
                patch = None
            return {"text": text, "patch": patch, "delta": -round(cost, 2) if patch else None}
    return {"text": "Trim optional paid add-ons to protect your budget", "patch": None, "delta": None}


def _days_left(state: dict[str, Any]) -> int:
    from datetime import date
    try:
        today = clock.now().date()
        start = date.fromisoformat(str(state.get("dateFrom")))
        end = date.fromisoformat(str(state.get("dateTo")))
    except Exception:
        return 1
    if today <= start:
        return max(1, (end - start).days + 1)
    return max(1, (end - today).days + 1)


def budget_summary(trip_id: str) -> dict[str, Any]:
    state = store.get_trip_state(trip_id)
    planned = checker.compute_budget_summary(state)
    expenses = list_expenses(trip_id)
    actual = round(sum(float(e["amountBase"]) for e in expenses), 2)
    total = float(planned["totalBudget"])
    remaining = round(total - actual, 2)
    days_left = _days_left(state)
    daily_allowance = round(max(0.0, remaining) / days_left, 2)
    by_cat: dict[str, float] = {}
    for e in expenses:
        by_cat[e["category"]] = round(by_cat.get(e["category"], 0) + e["amountBase"], 2)
    suggestion = suggestion_patch = suggestion_delta = None
    if actual > planned["allIn"] or actual > total:
        sug = _saving_suggestion(state, trip_id)
        suggestion = sug["text"]
        suggestion_patch = sug["patch"]
        suggestion_delta = sug["delta"]
    return {
        "plannedAllIn": planned["allIn"], "bookedPrepaid": planned["booked"],
        "actual": actual, "remaining": remaining, "budgetTotal": total,
        "forecast": round(max(planned["allIn"], actual), 2),
        "daysLeft": days_left, "dailyAllowance": daily_allowance,
        "byCategory": by_cat,
        "note": "planned = selected + on-site + city tax; actual = logged expenses; remaining = budget - actual (prepaid is not subtracted twice).",
        "suggestion": suggestion,
        "suggestionPatch": suggestion_patch,
        "suggestionDelta": suggestion_delta,
    }


def expenses_csv(trip_id: str) -> str:
    store.get_trip_state(trip_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "spent_at", "category", "note", "amount", "currency", "amount_base_usd"])
    for e in list_expenses(trip_id):
        w.writerow([e["id"], e["spentAt"], e["category"], e["note"], f"{e['amount']:.2f}", e["currency"], f"{e['amountBase']:.2f}"])
    return buf.getvalue()
