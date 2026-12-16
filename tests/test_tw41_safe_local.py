"""TW 4.1a safe local-first tests: provider hub, live flight adapter hook, group
negotiation (approval-only), post-trip debrief memory proposals, offline map manifest."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import (
    flight_status_service, live_providers, map_pack_service, memory_service, offline_pack_service,
    post_trip_debrief, provider_hub, providers, routing_service, sample_v2, spend_service, store,
)
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    for key in ("TRIPWISE_MAP_TILE_PROVIDER", "TRIPWISE_MAP_TILE_LICENSE",
                "TRIPWISE_MAP_TILE_URL_TEMPLATE", "TRIPWISE_MAP_TILE_API_KEY",
                "TRIPWISE_MAP_TILE_MAX_TILES", "TRIPWISE_MAP_TILE_ATTRIBUTION",
                "TRIPWISE_ORS_API_KEY", "TRIPWISE_AVIATIONSTACK_API_KEY",
                "TRIPWISE_AMADEUS_CLIENT_ID", "TRIPWISE_AMADEUS_CLIENT_SECRET",
                "TRIPWISE_AMADEUS_ENV", "TRIPWISE_LIVE_PROVIDER_TIMEOUT_SEC",
                "OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    providers.clear_adapters()
    routing_service.clear_adapters()
    flight_status_service.clear_live_adapters()
    store.init_db()
    yield tmp_path
    providers.clear_adapters()
    routing_service.clear_adapters()
    flight_status_service.clear_live_adapters()


def _trip(trip_id: str, state: dict | None = None):
    data = state if state is not None else sample_v2.build_sample_state(trip_id)
    data["id"] = trip_id
    store.create_trip(data, label="Created", source="manual")
    return trip_id


def _sign_in(client, email):
    token = client.post("/api/auth/magic-link", json={"email": email}).json()["devToken"]
    r = client.post("/api/auth/verify", json={"token": token})
    assert r.status_code == 200
    csrf = r.json().get("csrfToken") or client.cookies.get("tw_csrf") or ""
    if csrf:
        client.headers["X-CSRF-Token"] = csrf
    return r.json()["user"]


class FakeQuoteAdapter:
    provider = "fake-prices"

    def fetch_quote(self, state, item_ref):
        return {"provider": self.provider, "sourceType": "live", "price": 500.0,
                "currency": "USD", "deepLink": "https://book.example/x"}


class FakeRoutingAdapter:
    name = "fake-route"

    def route(self, prev, nxt, mode):
        return {"sourceType": "live", "distanceKm": 3.0, "minutes": 12}


class FakeFlightStatusAdapter:
    provider = "fake-flight-live"

    def __init__(self, data=None, fail=False):
        self.data = data or {"sourceType": "live", "provider": "fake-flight-live",
                             "status": "delayed", "delayMin": 45, "gate": "B12", "terminal": "1"}
        self.fail = fail
        self.calls = 0

    def fetch_status(self, flight, state):
        self.calls += 1
        if self.fail:
            raise RuntimeError("provider timeout")
        return self.data


def test_provider_hub_reports_honest_unconfigured_state_and_capabilities(env):
    tid = _trip("t41_prov")
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{tid}/providers")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["schemaVersion"] == "4.1a" and data["tripId"] == tid
        assert data["liveData"] == {"anyConfigured": False, "quotes": False, "routing": False,
                                    "flightStatus": False, "offlineMaps": False, "weather": True}
        assert data["providers"]["weather"]["provider"] == "open-meteo"
        assert data["providers"]["weather"]["windowDays"] == 15
        assert data["providers"]["quotes"]["sourceType"] == "none"
        assert data["providers"]["routing"]["sourceType"] == "estimate"
        assert data["providers"]["flightStatus"]["sourceType"] == "manual"
        assert data["providers"]["offlineMaps"]["sourceType"] == "schematic"
        assert data["honestLimits"]
        caps = client.get("/api/agent/capabilities").json()["capabilities"]
        assert caps["group_consensus"]["state"] == "enabled"
        assert caps["post_trip_debrief"]["state"] == "enabled"
        assert caps["watch_prices"]["state"] == "disabled"

        providers.register_adapter("flights", FakeQuoteAdapter())
        routing_service.register_adapter(FakeRoutingAdapter())
        flight_status_service.register_live_adapter(FakeFlightStatusAdapter())
        data2 = client.get(f"/api/trips/{tid}/providers").json()
        assert data2["liveData"]["quotes"] and data2["liveData"]["routing"] and data2["liveData"]["flightStatus"]
        assert data2["providers"]["quotes"]["sourceType"] == "live"
        assert data2["providers"]["flightStatus"]["adapters"] == ["fake-flight-live"]
        caps2 = client.get("/api/agent/capabilities").json()["capabilities"]
        assert caps2["watch_prices"]["state"] == "enabled"


def test_flight_status_live_adapter_is_honest_and_never_overwrites_manual_without_live_data(env):
    tid = _trip("t41_fs")
    from main import app
    with TestClient(app) as client:
        manual = client.put(f"/api/trips/{tid}/flight-status", json={
            "status": "delayed", "delayMin": 20, "gate": "A1", "note": "airline desk",
        })
        assert manual.status_code == 200 and manual.json()["sourceType"] == "manual"
        # No adapter configured -> honest unavailable, manual row preserved.
        r = client.post(f"/api/trips/{tid}/flight-status/refresh", json={})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["ok"] is False and data["refreshed"] is False
        assert data["reason"] == "provider_not_configured"
        assert data["status"]["status"] == "delayed" and data["status"]["sourceType"] == "manual"

        bad = FakeFlightStatusAdapter(data={"sourceType": "live", "status": "teleporting"})
        flight_status_service.register_live_adapter(bad)
        r2 = client.post(f"/api/trips/{tid}/flight-status/refresh", json={})
        assert r2.status_code == 200 and r2.json()["ok"] is False and r2.json()["reason"] == "provider_error"
        assert client.get(f"/api/trips/{tid}/flight-status").json()["sourceType"] == "manual"

        flight_status_service.clear_live_adapters()
        good = FakeFlightStatusAdapter()
        flight_status_service.register_live_adapter(good)
        r3 = client.post(f"/api/trips/{tid}/flight-status/refresh", json={})
        assert r3.status_code == 200 and r3.json()["ok"] is True and r3.json()["refreshed"] is True
        assert good.calls == 1
        st = client.get(f"/api/trips/{tid}/flight-status").json()
        assert st["sourceType"] == "live" and st["provider"] == "fake-flight-live"
        assert st["source"] == "live:fake-flight-live" and st["status"] == "delayed"
        assert st["delayMin"] == 45 and st["gate"] == "B12"
        # Manual save works again and flips source back to manual.
        again = client.put(f"/api/trips/{tid}/flight-status", json={"status": "on_time"})
        assert again.json()["sourceType"] == "manual" and again.json()["status"] == "on_time"


def test_offline_map_pack_manifest_is_honest_and_embedded_in_offline_pack(env, monkeypatch):
    tid = _trip("t41_map")
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{tid}/offline-map-pack?language=ru")
        assert r.status_code == 200, r.text
        manifest = r.json()["manifest"]
        assert manifest["schemaVersion"] == "tripwise-region-manifest-v1"
        assert manifest["tripId"] == tid and manifest["language"] == "ru"
        assert manifest["region"]["label"] == "Barcelona"
        assert manifest["region"]["stopCount"] >= 5
        assert manifest["region"]["bounds"]["north"] > manifest["region"]["bounds"]["south"]
        assert manifest["region"]["center"]
        assert manifest["map"]["configured"] is False and manifest["map"]["sourceType"] == "schematic"
        assert manifest["map"]["tilesIncluded"] is False
        assert manifest["offline"]["externalTilesRequiredForTiles"] is True
        assert "http://" not in json.dumps(manifest) and "https://" not in json.dumps(manifest)

        monkeypatch.setenv("TRIPWISE_MAP_TILE_PROVIDER", "maptiler-test")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_LICENSE", "commercial-test")
        m2 = client.get(f"/api/trips/{tid}/offline-map-pack").json()["manifest"]
        assert m2["map"]["configured"] is True and m2["map"]["sourceType"] == "tile_provider"
        assert m2["map"]["tileProvider"] == "maptiler-test" and m2["map"]["tilesIncluded"] is False

        html = offline_pack_service.generate_offline_pack(tid, language="en")
        assert 'id="tripwise-region-manifest"' in html
        assert "tripwise-region-manifest-v1" in html
        assert "tile.openstreetmap.org" not in html


def test_group_negotiation_summary_and_approval_only_group_choice_proposal(env):
    tid = _trip("t41_group")
    from main import app
    with TestClient(app) as owner, TestClient(app) as friend, TestClient(app) as guest:
        owner_user = _sign_in(owner, "owner41@example.com")
        friend_user = _sign_in(friend, "friend41@example.com")
        guest_user = _sign_in(guest, "guest41@example.com")
        invite = owner.post(f"/api/trips/{tid}/invites", json={"email": "friend41@example.com", "role": "editor"}).json()["invite"]
        assert friend.post("/api/invites/accept", json={"token": invite["devToken"]}).status_code == 200
        # votes: hotel consensus, plan tie
        assert owner.post(f"/api/trips/{tid}/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"}).status_code == 200
        assert friend.post(f"/api/trips/{tid}/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"}).status_code == 200
        assert owner.post(f"/api/trips/{tid}/votes", json={"optionRef": "plan", "choice": "Balanced"}).status_code == 200
        assert friend.post(f"/api/trips/{tid}/votes", json={"optionRef": "plan", "choice": "Experience"}).status_code == 200
        assert friend.post(f"/api/trips/{tid}/comments", json={"body": "When should we book the hotel?"}).status_code == 201
        assert guest.get(f"/api/trips/{tid}/group/negotiation").status_code == 403

        neg = owner.get(f"/api/trips/{tid}/group/negotiation")
        assert neg.status_code == 200, neg.text
        data = neg.json()
        assert data["memberCount"] == 2 and data["role"] == "owner"
        by_ref = {t["optionRef"]: t for t in data["topics"]}
        assert by_ref["hotel"]["winner"] == "Hotel Arts" and by_ref["hotel"]["readyForProposal"] is True
        assert by_ref["plan"]["tie"] is True and by_ref["plan"]["readyForProposal"] is False
        assert data["openQuestions"] and "book the hotel" in data["openQuestions"][0]["body"]

        # invalid choice rejected; proposal is pending and does not mutate before approval
        assert friend.post(f"/api/trips/{tid}/group/negotiation/propose", json={
            "optionRef": "hotel", "choice": "Not voted"}).status_code == 422
        prop_res = friend.post(f"/api/trips/{tid}/group/negotiation/propose", json={
            "optionRef": "hotel", "choice": "Hotel Arts"})
        assert prop_res.status_code == 200, prop_res.text
        prop = prop_res.json()["proposal"]
        assert prop["kind"] == "group_choice" and prop["status"] == "pending"
        assert store.get_trip_state(tid).get("groupChoices") == {}
        assert owner.post(f"/api/trips/{tid}/group/negotiation/propose", json={
            "optionRef": "hotel", "choice": "Hotel Arts"}).status_code == 200  # dedupe-safe
        approved = owner.post(f"/api/agent/proposals/{prop['id']}/approve", json={
            "previewHash": prop["previewHash"], "baseRevisionSeq": prop["baseRevisionSeq"]})
        assert approved.status_code == 200, approved.text
        state = store.get_trip_state(tid)
        assert state["groupChoices"]["hotel"]["choice"] == "Hotel Arts"
        assert state["groupChoices"]["hotel"]["votes"] == 2
        undone = owner.post(f"/api/agent/proposals/{prop['id']}/undo", json={})
        assert undone.status_code == 200, undone.text
        assert store.get_trip_state(tid).get("groupChoices", {}) == {}


def test_post_trip_debrief_builds_suggestions_and_memory_proposal_requires_approval(env):
    state = sample_v2.build_sample_state("t41_debrief")
    state["dateFrom"] = "2026-01-10"
    state["dateTo"] = "2026-01-14"
    state["preferences"] = {"pace": "relaxed", "dietary": ["vegetarian"], "priority": "Best experience"}
    tid = _trip("t41_debrief", state)
    spend_service.add_expense(tid, 500, "USD", "food", "Dinner")
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{tid}/debrief")
        assert r.status_code == 200, r.text
        d = r.json()["debrief"]
        assert d["isPast"] is True and d["daysCount"] == 5 and d["itemsCount"] > 0
        assert d["spend"]["actual"] == 500.0
        keys = {s["key"] for s in d["suggestions"]}
        assert "preferred_pace" in keys and "dietary_preference" in keys
        dic = next(s for s in d["suggestions"] if s["key"] == "dietary_preference")
        assert "vegetarian" in dic["value"] and "[" not in dic["value"]
        assert client.post(f"/api/trips/{tid}/debrief/memory", json={"key": "not_a_suggestion"}).status_code == 404

        before_seq = store.get_trip_state(tid)["revisionSeq"]
        pr = client.post(f"/api/trips/{tid}/debrief/memory", json={"key": "preferred_pace"})
        assert pr.status_code == 200, pr.text
        prop = pr.json()["proposal"]
        assert prop["kind"] == "memory_proposal" and prop["status"] == "pending"
        assert not any(m.get("key") == "preferred_pace" for m in memory_service.list_memories())
        assert store.get_trip_state(tid)["revisionSeq"] == before_seq

        ap = client.post(f"/api/agent/proposals/{prop['id']}/approve", json={
            "previewHash": prop["previewHash"], "baseRevisionSeq": prop["baseRevisionSeq"]})
        assert ap.status_code == 200, ap.text
        saved = [m for m in memory_service.list_memories() if m.get("key") == "preferred_pace"]
        assert len(saved) == 1 and "relaxed" in saved[0]["value"]
        # suggestion disappears once saved
        assert "preferred_pace" not in {s["key"] for s in post_trip_debrief.build_debrief(tid)["suggestions"]}
        un = client.post(f"/api/agent/proposals/{prop['id']}/undo", json={})
        assert un.status_code == 200, un.text
        assert not any(m.get("key") == "preferred_pace" for m in memory_service.list_memories())


def test_group_consensus_and_debrief_missions_are_approval_only(env):
    from main import app
    gid = _trip("t41_gm")
    past_state = sample_v2.build_sample_state("t41_dm")
    past_state["dateFrom"] = "2026-01-10"
    past_state["dateTo"] = "2026-01-14"
    past_state["preferences"] = {"pace": "relaxed", "dietary": ["vegetarian"]}
    did = _trip("t41_dm", past_state)
    with TestClient(app) as owner, TestClient(app) as friend:
        owner_user = _sign_in(owner, "owner41m@example.com")
        friend_user = _sign_in(friend, "friend41m@example.com")
        invite = owner.post(f"/api/trips/{gid}/invites", json={"email": "friend41m@example.com", "role": "editor"}).json()["invite"]
        assert friend.post("/api/invites/accept", json={"token": invite["devToken"]}).status_code == 200
        assert owner.post(f"/api/trips/{gid}/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"}).status_code == 200
        assert friend.post(f"/api/trips/{gid}/votes", json={"optionRef": "hotel", "choice": "Hotel Arts"}).status_code == 200
        m = owner.post(f"/api/trips/{gid}/agent/missions", json={"kind": "group_consensus", "goal": {}})
        assert m.status_code == 200, m.text
        rr = owner.post(f"/api/agent/missions/{m.json()['mission']['id']}/run", json={})
        assert rr.status_code == 200, rr.text
        data = rr.json()
        assert data["status"] == "proposal_created" and data["proposal"]["kind"] == "group_choice"
        assert data["proposal"]["status"] == "pending"
        assert store.get_trip_state(gid).get("groupChoices", {}) == {}

        # post-trip debrief mission works locally without a model key
        dm = owner.post(f"/api/trips/{did}/agent/missions", json={
            "kind": "post_trip_debrief", "goal": {"suggestMemory": True}})
        assert dm.status_code == 200, dm.text
        dr = owner.post(f"/api/agent/missions/{dm.json()['mission']['id']}/run", json={})
        assert dr.status_code == 200, dr.text
        ddata = dr.json()
        assert ddata["status"] == "proposal_created" and ddata["proposal"]["kind"] == "memory_proposal"
        assert ddata["proposal"]["status"] == "pending"
        assert not any(m.get("key") == ddata["suggestionKey"] for m in memory_service.list_memories())


def test_licensed_tile_pack_download_is_gated_capped_and_contains_no_keys(env, monkeypatch):
    import io
    import zipfile
    tid = _trip("t41_tiles")
    from main import app
    with TestClient(app) as client:
        r = client.get(f"/api/trips/{tid}/offline-map-pack/tiles")
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "tile_provider_not_configured"
        monkeypatch.setenv("TRIPWISE_MAP_TILE_PROVIDER", "maptiler-test")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_LICENSE", "commercial-test")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_URL_TEMPLATE", "https://tiles.example/{z}/{x}/{y}.png")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_API_KEY", "secret-tile-key")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_ATTRIBUTION", "© Test Tiles")
        monkeypatch.setenv("TRIPWISE_MAP_TILE_MAX_TILES", "3")
        urls = []

        def fake_tile(url, timeout):
            urls.append(url)
            return b"PNG-" + url.rsplit("/", 1)[-1].encode()

        monkeypatch.setattr(map_pack_service, "_fetch_tile_bytes", fake_tile)
        manifest = client.get(f"/api/trips/{tid}/offline-map-pack").json()["manifest"]
        assert manifest["map"]["downloadAvailable"] is True
        r = client.get(f"/api/trips/{tid}/offline-map-pack/tiles?language=ru")
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith("application/zip")
        assert "tripwise-t41_tiles-tiles.zip" in r.headers.get("content-disposition", "")
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            names = zf.namelist()
            assert "manifest.json" in names
            tm = json.loads(zf.read("manifest.json"))
            assert tm["schemaVersion"] == "tripwise-tile-pack-v1" and tm["language"] == "ru"
            assert tm["map"]["tileProvider"] == "maptiler-test"
            assert tm["map"]["license"] == "commercial-test"
            assert tm["map"]["attribution"] == "© Test Tiles"
            assert tm["map"]["tileCount"] == len(tm["tiles"]) <= 3
            assert tm["map"]["zoom"] <= 14
            assert tm["tiles"] and all(t["path"] in names for t in tm["tiles"])
            blob = json.dumps(tm)
            assert "secret-tile-key" not in blob and "tiles.example" not in blob
        assert urls and all(u.startswith("https://tiles.example/") and "key=secret-tile-key" in u for u in urls)
        # Non-HTTPS template is still honestly unavailable.
        monkeypatch.setenv("TRIPWISE_MAP_TILE_URL_TEMPLATE", "http://insecure.example/{z}/{x}/{y}.png")
        r2 = client.get(f"/api/trips/{tid}/offline-map-pack/tiles")
        assert r2.status_code == 409 and r2.json()["error"]["code"] == "tile_provider_not_configured"
        # No coordinates -> honest 422 even when configured.
        monkeypatch.setenv("TRIPWISE_MAP_TILE_URL_TEMPLATE", "https://tiles.example/{z}/{x}/{y}.png")
        empty_state = sample_v2.build_sample_state("t41_tiles_empty")
        empty_state["itinerary"] = {"days": []}
        store.create_trip(empty_state, label="Created", source="manual")
        r3 = client.get("/api/trips/t41_tiles_empty/offline-map-pack/tiles")
        assert r3.status_code == 422 and r3.json()["error"]["code"] == "no_map_coordinates"


def test_concrete_live_adapters_are_opt_in_fixed_host_and_key_safe(env, monkeypatch):
    import json as _json
    routing_service.clear_adapters()
    flight_status_service.clear_live_adapters()
    assert live_providers.register_configured_live_adapters() == {"quotes": [], "routing": [], "flightStatus": []}
    assert routing_service.list_adapters() == [] and flight_status_service.list_live_adapters() == []

    calls = []

    def fake_ors(method, url, **kw):
        calls.append((method, url, kw))
        return {"routes": [{"summary": {"distance": 3200, "duration": 600}}]}

    routing_service.register_adapter(live_providers.OpenRouteServiceRoutingAdapter("secret-ors", http_json=fake_ors))
    leg = routing_service.get_leg(
        {"id": "a", "lat": 41.38, "lng": 2.17}, {"id": "b", "lat": 41.40, "lng": 2.18}, "drive")
    assert leg["sourceType"] == "live" and leg["distanceKm"] == 3.2 and leg["minutes"] == 10.0
    assert "openrouteservice" in leg["sourceLabel"].lower()
    assert calls and calls[0][0] == "POST"
    assert calls[0][1] == "https://api.openrouteservice.org/v2/directions/driving-car"
    assert calls[0][2]["headers"]["Authorization"] == "secret-ors"
    assert calls[0][2]["json_body"]["coordinates"] == [[2.17, 41.38], [2.18, 41.40]]
    # Unsupported mode falls back to a clearly labelled estimate.
    est = routing_service.get_leg(
        {"id": "a", "lat": 41.38, "lng": 2.17}, {"id": "b", "lat": 41.40, "lng": 2.18}, "transit")
    assert est["sourceType"] == "estimate" and est["isEstimate"] is True

    acalls = []

    def fake_av(method, url, **kw):
        acalls.append((method, url, kw))
        return {"data": [{"flight_status": "delayed",
                          "departure": {"delay": 25, "gate": "B2", "terminal": "1"},
                          "flight": {"iata": "AF1244"}}]}

    adapter = live_providers.AviationStackFlightStatusAdapter("secret-av", http_json=fake_av)
    st = adapter.fetch_status({"flightNo": "AF1244"}, {"dateFrom": "2027-06-12"})
    assert st["sourceType"] == "live" and st["provider"] == "aviationstack" and st["status"] == "delayed"
    assert st["delayMin"] == 25 and st["gate"] == "B2" and st["terminal"] == "1"
    assert acalls[0][0] == "GET" and acalls[0][1] == "https://api.aviationstack.com/v1/flights"
    assert acalls[0][2]["params"]["access_key"] == "secret-av"
    assert acalls[0][2]["params"]["flight_iata"] == "AF1244"
    assert acalls[0][2]["params"]["flight_date"] == "2027-06-12"

    with pytest.raises(ValueError):
        live_providers.AviationStackFlightStatusAdapter("k", http_json=lambda *a, **k: {"data": []}).fetch_status(
            {"flightNo": "AF1244"}, {})

    routing_service.clear_adapters()
    flight_status_service.clear_live_adapters()
    monkeypatch.setenv("TRIPWISE_ORS_API_KEY", "env-ors")
    monkeypatch.setenv("TRIPWISE_AVIATIONSTACK_API_KEY", "env-av")
    reg = live_providers.register_configured_live_adapters()
    assert reg == {"quotes": [], "routing": ["openrouteservice"], "flightStatus": ["aviationstack"]}
    live_providers.register_configured_live_adapters()  # idempotent
    assert routing_service.list_adapters() == ["openrouteservice"]
    assert flight_status_service.list_live_adapters() == ["aviationstack"]
    caps = provider_hub.get_capabilities()
    assert caps["liveData"]["routing"] is True and caps["liveData"]["flightStatus"] is True
    blob = _json.dumps(caps)
    assert "env-ors" not in blob and "env-av" not in blob


def test_amadeus_flight_quote_adapter_is_opt_in_cached_and_honest(env, monkeypatch):
    calls = []

    def fake_http(method, url, **kw):
        calls.append((method, url, kw))
        if url.endswith("/v1/security/oauth2/token"):
            assert kw["form_body"]["grant_type"] == "client_credentials"
            assert kw["form_body"]["client_id"] == "cid"
            assert kw["form_body"]["client_secret"] == "csecret"
            return {"access_token": "tok-123", "expires_in": 1799}
        if url.endswith("/v2/shopping/flight-offers"):
            assert kw["headers"]["Authorization"] == "Bearer tok-123"
            assert kw["params"]["originLocationCode"] == "CDG"
            assert kw["params"]["destinationLocationCode"] == "BCN"
            assert kw["params"]["departureDate"] == "2027-06-12"
            assert kw["params"]["adults"] == 2 and kw["params"]["max"] == 1
            return {"data": [{"price": {"grandTotal": "512.40", "currency": "EUR"}}]}
        raise AssertionError(f"unexpected provider URL {url}")

    tid = _trip("t41_amadeus")
    state = store.get_trip_state(tid)
    adapter = live_providers.AmadeusFlightQuoteAdapter("cid", "csecret", http_json=fake_http)
    q1 = adapter.fetch_quote(state, "flight")
    assert q1["provider"] == "amadeus" and q1["sourceType"] == "live"
    assert q1["price"] == 512.4 and q1["currency"] == "EUR"
    q2 = adapter.fetch_quote(state, "flight")
    assert q2["price"] == 512.4 and len(calls) == 3  # token cached across quote calls
    with pytest.raises(providers.ProviderError) as exc:
        adapter.fetch_quote(state, "hotel")
    assert exc.value.code == "unsupported_quote_area"

    providers.clear_adapters()
    monkeypatch.setenv("TRIPWISE_AMADEUS_CLIENT_ID", "cid")
    monkeypatch.setenv("TRIPWISE_AMADEUS_CLIENT_SECRET", "csecret")
    monkeypatch.setattr(live_providers, "_http_json", fake_http)
    reg = live_providers.register_configured_live_adapters()
    assert reg["quotes"] == ["amadeus"]
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{tid}/quotes/refresh", json={"itemRefs": ["flight"]})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["refreshed"] == 1 and data["errors"] == []
        live_quotes = [q for q in data["quotes"] if q["itemRef"] == "flight"]
        assert live_quotes and live_quotes[-1]["provider"] == "amadeus"
        assert live_quotes[-1]["price"] == 512.4 and live_quotes[-1]["sourceType"] == "live"
    caps = provider_hub.get_capabilities()
    assert caps["liveData"]["quotes"] is True
    blob = json.dumps(caps)
    assert "csecret" not in blob and "tok-123" not in blob


def test_tw41_ui_hooks_and_i18n_present():
    root = Path(__file__).resolve().parent.parent
    live = (root / "static" / "js" / "live_trip.js").read_text(encoding="utf-8")
    assert "refreshLiveFlightStatus" in live and "/flight-status/refresh" in live
    settings = (root / "static" / "js" / "settings_modal.js").read_text(encoding="utf-8")
    assert "settingsProposeGroupChoice" in settings and "/group/negotiation" in settings
    tools = (root / "static" / "js" / "trip_tools.js").read_text(encoding="utf-8")
    assert "loadDebriefSummary" in tools and "/debrief" in tools and "/debrief/memory" in tools
    assert "downloadRegionManifest" in tools and "/offline-map-pack" in tools
    weather = (root / "static" / "js" / "weather_fetch.js").read_text(encoding="utf-8")
    assert "regionManifestBtn" in weather and "downloadRegionManifest()" in weather
    agent_panel = (root / "static" / "js" / "agent_panel.js").read_text(encoding="utf-8")
    assert "agentGroupBtn" in agent_panel and "group_consensus" in agent_panel
    assert "agentDebriefBtn" in agent_panel and "post_trip_debrief" in agent_panel
    index = (root / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="debriefSummary"' in index and 'data-testid="debrief-summary"' in index
    i18n = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    for key in ("today.refreshLiveStatus", "today.liveStatusUnavailable",
                "group.negotiationTitle", "group.negotiationHelp", "group.negotiationProposed",
                "debrief.propose", "debrief.proposedNote", "tools.regionManifest",
                "agent.summarizeGroup", "agent.postTripDebrief", "agent.kind.group_choice"):
        assert i18n.count(f'"{key}":') == 3, key
