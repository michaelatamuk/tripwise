"""Spend Tracker / Budget Copilot (Phase F2)."""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import datetime
from typing import Any

from services import checker, clock, currency_service, store
from services.errors import NotFoundError, TripWiseError

FX_TO_USD = dict(currency_service.FX_TO_USD)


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
        m = re.search(r"(?:(?P<sym>[$€£])\s*(?P<a1>\d+(?:[.,]\d{1,2})?))|(?:(?P<a2>\d+(?:[.,]\d{1,2})?)\s*(?P<code>USD|EUR|GBP|ILS|JPY|CNY|INR|KRW|SGD|AED|[$€£]))", part)
        if not m:
            continue
        if m.group("a1"):
            raw_amt = m.group("a1"); cur = m.group("sym")
        else:
            raw_amt = m.group("a2"); cur = m.group("code")
        amount = float(raw_amt.replace(",", "."))
        code = {"$": "USD", "€": "EUR", "£": "GBP"}.get(cur, cur or "USD")
        rate = currency_service.get_rates().get(code, 1.0)
        out.append({
            "note": part,
            "amount": round(amount, 2), "currency": code,
            "amountBase": round(amount * rate, 2),
            "category": _category(part),
        })
    return out


def _row_dict(row) -> dict[str, Any]:
    keys = set(row.keys())
    split_raw = row["split_with_json"] if "split_with_json" in keys else "[]"
    try:
        split_with = json.loads(split_raw or "[]")
        if not isinstance(split_with, list):
            split_with = []
    except Exception:
        split_with = []
    return {
        "id": row["id"], "tripId": row["trip_id"], "amount": row["amount"], "currency": row["currency"],
        "amountBase": row["amount_base"], "category": row["category"], "note": row["note"], "spentAt": row["spent_at"],
        "paidBy": (row["paid_by"] if "paid_by" in keys else "") or "",
        "splitWith": [str(x) for x in split_with if str(x).strip()],
    }


def _clean_split(paid_by: Any, split_with: Any) -> tuple[str, list[str]]:
    payer = str(paid_by or "").strip()[:120]
    if split_with is None:
        return payer, []
    if not isinstance(split_with, list):
        raise TripWiseError("splitWith must be a list of people", code="invalid_schema", status_code=422)
    people = []
    for p in split_with:
        s = str(p or "").strip()[:120]
        if s and s not in people:
            people.append(s)
    if len(people) > 30:
        raise TripWiseError("Too many people in splitWith", code="invalid_schema", status_code=422)
    return payer, people


def list_expenses(trip_id: str) -> list[dict[str, Any]]:
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM expenses WHERE trip_id=? ORDER BY spent_at DESC, created_at DESC", (trip_id,)).fetchall()
        return [_row_dict(r) for r in rows]
    finally:
        conn.close()


def _trip_base_currency(trip_id: str) -> str:
    state = store.get_trip_state(trip_id)
    b = state.get("budget") or {}
    return currency_service.normalize_code(b.get("currency") or state.get("currency") or "USD")


def add_expense(trip_id: str, amount: float, currency: str = "USD", category: str = "other",
                note: str = "", spent_at: str | None = None,
                paid_by: str = "", split_with: list[str] | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    if amount < 0:
        raise TripWiseError("Expense amount must be >= 0", code="invalid_schema", status_code=422)
    base_code = _trip_base_currency(trip_id)
    code = currency_service.normalize_code(currency or base_code, base_code)
    payer, people = _clean_split(paid_by, split_with if split_with is not None else [])
    if people and not payer:
        raise TripWiseError("Choose who paid for a shared expense", code="invalid_schema", status_code=422)
    base = currency_service.convert(float(amount), code, base_code)
    eid = uuid.uuid4().hex
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO expenses(id, trip_id, amount, currency, amount_base, category, note, paid_by, split_with_json, spent_at, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (eid, trip_id, float(amount), code, base, category or "other", note or "", payer,
             json.dumps(people, ensure_ascii=False), spent_at or now, now),
        )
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
    base_code = _trip_base_currency(trip_id)
    currency = currency_service.normalize_code(fields.get("currency", row["currency"]), base_code)
    if amount < 0:
        raise TripWiseError("Expense amount must be >= 0", code="invalid_schema", status_code=422)
    base = currency_service.convert(amount, currency, base_code)
    payer, people = _clean_split(fields.get("paidBy", row["paid_by"] if "paid_by" in set(row.keys()) else ""),
                                 fields.get("splitWith", _row_dict(row)["splitWith"]))
    if people and not payer:
        raise TripWiseError("Choose who paid for a shared expense", code="invalid_schema", status_code=422)
    with store.tx() as wc:
        wc.execute(
            "UPDATE expenses SET amount=?, currency=?, amount_base=?, category=?, note=?, paid_by=?, split_with_json=?, spent_at=? WHERE id=?",
            (amount, currency, base, fields.get("category", row["category"]), fields.get("note", row["note"]),
             payer, json.dumps(people, ensure_ascii=False), fields.get("spentAt", row["spent_at"]), expense_id),
        )
        nrow = wc.execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
    return _row_dict(nrow)


def split_summary(trip_id: str) -> dict[str, Any]:
    """Who paid how much and who owes whom, in the trip's base currency."""
    store.init_db()
    base_code = _trip_base_currency(trip_id)
    expenses = list_expenses(trip_id)
    conn = store.connect()
    try:
        member_rows = conn.execute(
            "SELECT u.email FROM trip_members m JOIN users u ON u.id=m.user_id WHERE m.trip_id=? ORDER BY u.email",
            (trip_id,),
        ).fetchall()
    finally:
        conn.close()
    members = [r["email"] for r in member_rows]
    balances: dict[str, float] = {m: 0.0 for m in members}
    shared_count = 0
    shared_total = 0.0
    for e in expenses:
        payer = str(e.get("paidBy") or "").strip()
        people = list(e.get("splitWith") or [])
        if not payer or not people:
            continue
        amount = float(e.get("amountBase") or 0.0)
        if amount <= 0:
            continue
        shared_count += 1
        shared_total = round(shared_total + amount, 2)
        share = amount / len(people)
        balances.setdefault(payer, 0.0)
        balances[payer] = round(balances[payer] + amount, 2)
        for person in people:
            balances.setdefault(person, 0.0)
            balances[person] = round(balances[person] - share, 2)
    creditors = [[p, round(v, 2)] for p, v in balances.items() if v > 0.005]
    debtors = [[p, round(-v, 2)] for p, v in balances.items() if v < -0.005]
    creditors.sort(key=lambda x: (-x[1], x[0]))
    debtors.sort(key=lambda x: (-x[1], x[0]))
    settlements = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amount = round(min(debtors[i][1], creditors[j][1]), 2)
        if amount > 0:
            settlements.append({"from": debtors[i][0], "to": creditors[j][0], "amount": amount})
        debtors[i][1] = round(debtors[i][1] - amount, 2)
        creditors[j][1] = round(creditors[j][1] - amount, 2)
        if debtors[i][1] <= 0.005:
            i += 1
        if creditors[j][1] <= 0.005:
            j += 1
    return {
        "currency": base_code,
        "members": members,
        "balances": [{"person": p, "balance": round(v, 2)} for p, v in sorted(balances.items())],
        "settlements": settlements,
        "sharedExpenses": shared_count,
        "sharedTotal": shared_total,
    }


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
    base_code = _trip_base_currency(trip_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "spent_at", "category", "note", "amount", "currency", f"amount_base_{base_code.lower()}"])
    for e in list_expenses(trip_id):
        w.writerow([e["id"], e["spentAt"], e["category"], e["note"], f"{e['amount']:.2f}", e["currency"], f"{e['amountBase']:.2f}"])
    return buf.getvalue()
