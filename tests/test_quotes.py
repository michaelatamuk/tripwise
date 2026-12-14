"""P2 provider quote foundation tests (no live network)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import providers, sample_v2, store
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_QUOTE_TTL_SEC", raising=False)
    providers.clear_adapters()
    store.init_db()
    yield tmp_path
    providers.clear_adapters()


@pytest.fixture()
def sample_trip(env):
    store.create_trip(sample_v2.build_sample_state("t_quotes"))
    return "t_quotes"


class FakeFlightAdapter:
    provider = "fake-air"

    def __init__(self):
        self.calls = 0
        self.fail = False

    def fetch_quote(self, state, item_ref):
        self.calls += 1
        if self.fail:
            raise providers.ProviderError("Fake provider timeout", "provider_timeout")
        return {
            "provider": self.provider, "sourceType": "live", "price": 555.0, "currency": "USD",
            "deepLink": "https://book.example/flight/123", "note": "Fake fixture quote",
        }


def test_quote_refresh_without_provider_reports_not_configured(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{sample_trip}/quotes")
        assert r.status_code == 200 and r.json()["quotes"] == []
        assert all(p["configured"] is False for p in r.json()["providers"])
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r.status_code == 200
        data = r.json()
        assert data["quotes"] == [] and data["refreshed"] == 0
        assert data["errors"][0]["code"] == "provider_not_configured"
        # no fake live quote stored
        assert client.get(f"/api/trips/{sample_trip}/quotes").json()["quotes"] == []


def test_quote_refresh_caches_and_preserves_live_quote_on_failure(env, sample_trip):
    from main import app
    adapter = FakeFlightAdapter()
    providers.register_adapter("flights", adapter)
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r.status_code == 200
        data = r.json()
        assert data["refreshed"] == 1 and data["errors"] == []
        quote = data["quotes"][0]
        assert quote["itemRef"] == "flight" and quote["provider"] == "fake-air"
        assert quote["sourceType"] == "live" and quote["price"] == 555.0 and quote["currency"] == "USD"
        assert quote["fetchedAt"] == "2027-06-05T10:00:00Z" and quote["expiresAt"] == "2027-06-05T10:30:00Z"
        assert quote["deepLink"] == "https://book.example/flight/123"
        # cached within TTL -> no second provider call
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r.json()["refreshed"] == 0 and adapter.calls == 1
        # force refresh calls provider again
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"], "force": True})
        assert r.json()["refreshed"] == 1 and adapter.calls == 2
        # failure must return an error and keep the previous live quote intact
        adapter.fail = True
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"], "force": True})
        assert r.status_code == 200
        body = r.json()
        assert body["refreshed"] == 0 and body["errors"][0]["code"] == "provider_timeout"
        quotes = client.get(f"/api/trips/{sample_trip}/quotes").json()["quotes"]
        assert len(quotes) == 1 and quotes[0]["price"] == 555.0 and quotes[0]["provider"] == "fake-air"


def test_quote_adapter_invalid_quote_rejected_and_validation(env, sample_trip, monkeypatch):
    from main import app

    class BadAdapter:
        provider = "bad"

        def fetch_quote(self, state, item_ref):
            return {"provider": "bad", "sourceType": "live", "price": -5}

    providers.register_adapter("flights", BadAdapter())
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r.json()["errors"][0]["code"] == "invalid_quote"
        assert r.json()["quotes"] == []
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["x" * 100]})
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_schema"
        # default refs derive from the trip selections (flight, hotel, car, 4 attractions)
        r = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={})
        assert r.status_code == 200 and len(r.json()["errors"]) == 7
        monkeypatch.setenv("TRIPWISE_QUOTE_TTL_SEC", "0")
        adapter = FakeFlightAdapter()
        providers.register_adapter("flights", adapter)
        r1 = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        r2 = client.post(f"/api/trips/{sample_trip}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r1.json()["refreshed"] == 1 and r2.json()["refreshed"] == 1 and adapter.calls == 2
