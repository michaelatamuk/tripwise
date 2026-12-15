"""Shared expense splitting tests: balances and settle-up suggestions."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_split"), label="Created")
    with store.tx() as conn:
        for uid, email in [("u_a", "alice@example.com"), ("u_b", "bob@example.com"), ("u_c", "carol@example.com")]:
            conn.execute("INSERT INTO users(id, email, created_at) VALUES(?,?,?)", (uid, email, "2027-06-05T10:00:00Z"))
        for uid in ("u_a", "u_b", "u_c"):
            conn.execute("INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?)",
                         ("t_split", uid, "editor", "2027-06-05T10:00:00Z"))
    return tmp_path


def test_shared_expenses_balances_and_settlements(env):
    from main import app
    with TestClient(app) as client:
        # no shared costs yet
        s0 = client.get("/api/trips/t_split/expenses/split").json()
        assert s0["members"] == ["alice@example.com", "bob@example.com", "carol@example.com"]
        assert s0["sharedExpenses"] == 0 and s0["settlements"] == []
        assert all(b["balance"] == 0 for b in s0["balances"])
        # alice pays 90 for all three, bob pays 30 split between bob and carol
        r = client.post("/api/trips/t_split/expenses", json={
            "amount": 90, "currency": "USD", "note": "Dinner", "paidBy": "alice@example.com",
            "splitWith": ["alice@example.com", "bob@example.com", "carol@example.com"],
        })
        assert r.status_code == 201
        e1 = r.json()["expense"]
        assert e1["paidBy"] == "alice@example.com" and len(e1["splitWith"]) == 3
        r = client.post("/api/trips/t_split/expenses", json={
            "amount": 30, "currency": "USD", "note": "Taxi", "paidBy": "bob@example.com",
            "splitWith": ["bob@example.com", "carol@example.com"],
        })
        assert r.status_code == 201
        s = client.get("/api/trips/t_split/expenses/split").json()
        assert s["sharedExpenses"] == 2 and s["sharedTotal"] == 120.0
        bal = {b["person"]: b["balance"] for b in s["balances"]}
        assert bal == {"alice@example.com": 60.0, "bob@example.com": -15.0, "carol@example.com": -45.0}
        settle = {(x["from"], x["to"]): x["amount"] for x in s["settlements"]}
        assert settle == {("carol@example.com", "alice@example.com"): 45.0, ("bob@example.com", "alice@example.com"): 15.0}
        # updating an expense to a personal (non-shared) expense removes it from split
        r = client.patch(f"/api/trips/t_split/expenses/{e1['id']}", json={"paidBy": "", "splitWith": []})
        assert r.status_code == 200
        s2 = client.get("/api/trips/t_split/expenses/split").json()
        assert s2["sharedExpenses"] == 1 and s2["sharedTotal"] == 30.0
        # validation
        assert client.post("/api/trips/t_split/expenses", json={
            "amount": 10, "splitWith": "not-a-list", "paidBy": "bob@example.com"}).status_code == 422
        assert client.post("/api/trips/t_split/expenses", json={
            "amount": 10, "splitWith": ["bob@example.com"]}).status_code == 422
