"""TW 4.0 M4.3 offline wallet inside the self-contained Offline Pack."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import offline_pack_service, sample_v2, store
from services.agent import brief as brief_service
from services.errors import TripWiseError


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    st = sample_v2.build_sample_state("sample_wallet")
    st["bookings"] = [{
        "id": "b1", "type": "hotel", "provider": "Hotel Arts Barcelona",
        "confirmation": "HA-7Q4K2M", "status": "confirmed", "price": 1680,
        "contact": "+34 932 21 10 00", "address": "Carrer de la Marina 19-21, Barcelona",
    }]
    store.create_trip(st)
    brief_service.put_brief("sample_wallet", {
        "goal": "Slow food and architecture week",
        "pace": "relaxed",
        "walkingLimitKmPerDay": 7.5,
        "interests": ["architecture", "food"],
        "mustSee": ["Sagrada Familia"],
        "avoid": ["early starts"],
    })
    return "sample_wallet"


def test_offline_wallet_contains_brief_refs_addresses_and_privacy_note(env, monkeypatch):
    monkeypatch.setenv("OPENJIUWEN_API_KEY", "sk-secret-should-not-leak")
    html = offline_pack_service.generate_offline_pack("sample_wallet")
    assert 'data-testid="offline-wallet"' in html
    assert 'data-testid="offline-wallet-privacy"' in html
    assert "Slow food and architecture week" in html
    assert "relaxed" in html and "7.5" in html
    assert "architecture, food" in html and "Sagrada Familia" in html
    assert "HA-7Q4K2M" in html and "Carrer de la Marina 19-21" in html
    assert "+34 932 21 10 00" in html
    assert "112" in html and "local snapshot" in html.lower()
    assert "Privacy:" in html and "stored only on this device" in html
    assert "sk-secret-should-not-leak" not in html
    assert len(html.encode("utf-8")) < 5 * 1024 * 1024
    low = html.lower()
    assert "<script src=" not in low and "<link" not in low and "@import" not in low


def test_offline_pack_rejects_payload_over_size_cap(env, monkeypatch):
    monkeypatch.setattr(offline_pack_service, "MAX_PACK_BYTES", 100)
    with pytest.raises(TripWiseError) as exc:
        offline_pack_service.generate_offline_pack("sample_wallet")
    assert exc.value.code == "offline_pack_too_large" and exc.value.status_code == 413
