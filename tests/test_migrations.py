"""Legacy data migrations (currency normalization + trip-base expense amounts)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, sample_v2, spend_service, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    store.init_db()
    return tmp_path


def _insert_legacy_trip(tid: str, state: dict) -> None:
    clean = dict(state)
    clean["id"] = tid
    store.create_trip(clean, label="Created", source="manual")
    # overwrite the stored canonical JSON with legacy-shaped values, as an older database row would have
    with store.tx() as conn:
        conn.execute("UPDATE trips SET state_json=? WHERE id=?", (json.dumps(state, ensure_ascii=False), tid))


def test_migration_normalizes_currency_codes_and_recomputes_legacy_expense_amounts(env):
    st = sample_v2.build_sample_state("t_mig")
    # simulate old saved data: display-string currency labels and USD-based expense base on a EUR trip
    st["budget"]["currency"] = "EUR (€)"
    st["currency"] = "USD"
    st["selections"]["flight"]["currency"] = "USD ($)"
    st["selections"]["hotel"]["currency"] = "usd"
    st["selections"]["attractions"][0]["currency"] = "USD ($)"
    _insert_legacy_trip("t_mig", st)
    with store.tx() as conn:
        # old bug: EUR 100 expense was stored as amount_base 108 (converted to USD instead of trip EUR)
        conn.execute("INSERT INTO expenses(id, trip_id, amount, currency, amount_base, category, note, paid_by, split_with_json, spent_at, created_at) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     ("e-legacy-1", "t_mig", 100.0, "EUR", 108.0, "food", "Legacy dinner", "", "[]", "2026-12-26T19:00:00Z", "2026-12-26T19:00:00Z"))
        conn.execute("INSERT INTO expenses(id, trip_id, amount, currency, amount_base, category, note, paid_by, split_with_json, spent_at, created_at) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     ("e-legacy-2", "t_mig", 108.0, "USD", 108.0, "food", "USD expense on EUR trip", "", "[]", "2026-12-26T20:00:00Z", "2026-12-26T20:00:00Z"))
    # running init_db migrates idempotently
    store.init_db()
    state = store.get_trip_state("t_mig")
    assert state["budget"]["currency"] == "EUR" and state["currency"] == "EUR"
    # display-string provider currencies normalize to 3-letter codes (provider currency itself stays USD)
    assert state["selections"]["flight"]["currency"] == "USD"
    assert state["selections"]["hotel"]["currency"] == "USD"
    assert state["selections"]["attractions"][0]["currency"] == "USD"
    exps = {e["id"]: e for e in spend_service.list_expenses("t_mig")}
    assert exps["e-legacy-1"]["amountBase"] == 100.0  # EUR expense on EUR trip is 1:1
    assert exps["e-legacy-2"]["amountBase"] == 100.0  # 108 USD -> 100 EUR at 1.08
    # migration left a visible revision trace
    revs = store.list_revisions("t_mig")
    assert revs[0]["label"] == "Migrated legacy data format"
    assert revs[0]["diff"].get("migration") == "legacy_data_normalized" and revs[0]["diff"].get("expensesUpdated") == 2
    # second init_db is a no-op (no duplicate revisions)
    before = len(revs)
    store.init_db()
    assert len(store.list_revisions("t_mig")) == before
    # budget math now uses normalized EUR trip currency and converted provider USD prices
    s = checker.compute_budget_summary(store.get_trip_state("t_mig"))
    assert s["currency"] == "EUR"
    # new expenses use the same EUR base currency
    e = spend_service.add_expense("t_mig", 108, "USD", "food", "New expense")
    assert e["amountBase"] == 100.0
    bs = spend_service.budget_summary("t_mig")
    assert bs["actual"] == 300.0  # 100 + 100 + 100 in EUR


def test_migration_leaves_usd_trips_and_already_clean_rows_untouched(env):
    st = sample_v2.build_sample_state("t_clean")
    _insert_legacy_trip("t_clean", st)
    store.init_db()
    revs = store.list_revisions("t_clean")
    assert [r["label"] for r in revs] == ["Created"]  # no migration revision for clean USD data
    assert store.get_trip_state("t_clean")["budget"]["currency"] == "USD"
    # already-migrated display string still gets fixed and is idempotent
    with store.tx() as conn:
        raw = json.loads(conn.execute("SELECT state_json FROM trips WHERE id='t_clean'").fetchone()["state_json"])
        raw["budget"]["currency"] = "GBP (£)"
        conn.execute("UPDATE trips SET state_json=? WHERE id='t_clean'", (json.dumps(raw, ensure_ascii=False),))
    store.init_db()
    assert store.get_trip_state("t_clean")["budget"]["currency"] == "GBP"
    assert [r["label"] for r in store.list_revisions("t_clean")][0] == "Migrated legacy data format"
    n = len(store.list_revisions("t_clean"))
    store.init_db()
    assert len(store.list_revisions("t_clean")) == n
