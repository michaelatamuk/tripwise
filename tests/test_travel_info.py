"""Destination-specific curated official source links (Before you go + offline pack)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import offline_pack_service, sample_v2, store, travel_info_service
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_info"), label="Created")
    return tmp_path


def test_destination_specific_official_links_for_barcelona_budapest_and_unknown():
    sp = travel_info_service.destination_info("Barcelona & Costa Brava")
    p = sp["profile"]
    assert p["country"] == "Spain" and p["checkedAt"] and p["sourceType"] == "curated_official"
    urls = {l["url"] for l in p["links"]}
    assert "https://www.gov.uk/foreign-travel-advice/spain" in urls
    assert "https://wwwnc.cdc.gov/travel/destinations/traveler/none/spain" in urls
    assert "https://www.spain.info/" in urls
    assert "https://www.iatatravelcentre.com/" in urls
    assert p["emergency"] == "112" and "embassy" in p["embassyHint"].lower()
    assert "verify" in p["note"].lower() or "verify" in p["note"].lower()
    hu = travel_info_service.destination_info("Budapest long weekend")["profile"]
    assert hu["country"] == "Hungary"
    hu_urls = {l["url"] for l in hu["links"]}
    assert "https://www.gov.uk/foreign-travel-advice/hungary" in hu_urls
    assert "spain" not in " ".join(hu_urls).lower()
    # unknown destination gets no invented country profile, only general official links + note
    unk = travel_info_service.destination_info("Atlantis")
    assert unk["profile"] is None and len(unk["general"]) == 3 and "no curated" in unk["note"].lower()
    # other curated profiles
    for dest, country in (("Paris", "France"), ("Rome", "Italy"), ("Tokyo", "Japan"), ("Tel Aviv", "Israel"), ("New York", "United States")):
        di = travel_info_service.destination_info(dest)
        assert di["profile"] and di["profile"]["country"] == country
        assert any(l["kind"] == "tourism" and l["url"].startswith("https://") for l in di["profile"]["links"])


def test_travel_info_api_and_offline_pack_official_section(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/travel-info?destination=Barcelona%20%26%20Costa%20Brava")
        assert r.status_code == 200
        body = r.json()
        assert body["profile"]["country"] == "Spain"
        assert any("foreign-travel-advice/spain" in l["url"] for l in body["profile"]["links"])
        r2 = client.get("/api/travel-info?destination=Atlantis")
        assert r2.status_code == 200 and r2.json()["profile"] is None
    html = offline_pack_service.generate_offline_pack("t_info")
    low = html.lower()
    assert 'data-testid="offline-official-links"' in html
    assert "Official sources for Spain" in html
    assert "https://www.gov.uk/foreign-travel-advice/spain" in html
    assert "links checked 2026-12-15" in html
    assert "Emergency: <strong>112</strong>" in html
    # offline pack remains self-contained: only anchor links, no external subresources
    assert "<script src=" not in low and "<link" not in low and "@import" not in low
    # Budapest trip pack shows Hungary sources, not Spain
    st = store.get_trip_state("t_info")
    st.pop("revisionSeq", None)
    st["destination"] = "Budapest"; st["title"] = "Budapest long weekend"
    store.save_trip("t_info", st, label="Budapest", source="manual")
    hu_html = offline_pack_service.generate_offline_pack("t_info")
    assert "Official sources for Hungary" in hu_html and "foreign-travel-advice/hungary" in hu_html
    assert "foreign-travel-advice/spain" not in hu_html
    # unknown destination pack falls back honestly
    st2 = store.get_trip_state("t_info")
    st2.pop("revisionSeq", None)
    st2["destination"] = "Atlantis"; st2["title"] = "Mystery trip"
    store.save_trip("t_info", st2, label="Iceland", source="manual")
    unk_html = offline_pack_service.generate_offline_pack("t_info")
    assert "No curated destination-specific source pack" in unk_html


def test_before_you_go_card_loads_destination_info_hook():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    s = (root / "static/js/before_you_go.js").read_text(encoding="utf-8")
    assert 'data-testid="byg-country-info"' in s and "/api/travel-info" in s
    assert "Official sources for" in s and "links checked" in s
    assert "unavailable offline" in s


def test_extra_countries_curated_and_stale_link_review_reminder(env, monkeypatch):
    from pathlib import Path
    for dest, country in (("Copenhagen", "Denmark"), ("Seoul", "South Korea"), ("Cape Town", "South Africa"),
                          ("Sydney", "Australia"), ("Bangkok", "Thailand"), ("Doha", "Qatar")):
        info = travel_info_service.destination_info(dest)
        p = info["profile"]
        assert p and p["country"] == country and len(p["links"]) == 4 and p["emergency"]
        kinds = {l["kind"] for l in p["links"]}
        assert kinds == {"advisory", "health", "tourism", "entry"}
        assert all(l["url"].startswith("https://") for l in p["links"])
    # fresh checked date -> no review warning
    p0 = travel_info_service.destination_info("Barcelona")["profile"]
    assert p0["reviewDue"] is False and p0["reviewNote"] == ""
    # far future -> stale links get an honest review reminder in API/UI data and offline pack
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2028-06-20T10:00:00Z")
    p1 = travel_info_service.destination_info("Barcelona")["profile"]
    assert p1["reviewDue"] is True and "re-check" in p1["reviewNote"].lower()
    html = offline_pack_service.generate_offline_pack("t_info")
    assert 'data-testid="offline-review-due"' in html and "re-check official pages" in html
    byg = (Path(__file__).resolve().parent.parent / "static/js/before_you_go.js").read_text(encoding="utf-8")
    assert "byg-review-due" in byg and "p.reviewDue" in byg
