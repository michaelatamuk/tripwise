"""S3 Booking Inbox tests: redaction, deterministic parsing, reconciliation, apply."""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import booking_service, checker, sample_v2, store
from fastapi.testclient import TestClient

FIX = Path(__file__).resolve().parent.parent / "services" / "fixtures"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


@pytest.fixture()
def sample_trip(env):
    store.create_trip(sample_v2.build_sample_state("t_booking"))
    return "t_booking"


def test_redaction_helper():
    text = "Card 4111 1111 1111 1111 CVV 123 password: secret"
    out, n = booking_service.redact_payment(text)
    assert "4111" not in out and "123" not in out and "secret" not in out
    assert "[REDACTED CARD]" in out and n >= 3


def test_ingest_hotel_parses_and_redacts(env, sample_trip):
    text = (FIX / "booking_hotel_arts.txt").read_text(encoding="utf-8")
    res = booking_service.ingest_document(sample_trip, text, "booking_hotel_arts.txt")
    assert res["redactions"] >= 2
    b = res["booking"]
    assert b["type"] == "hotel" and b["provider"] == "Hotel Arts Barcelona"
    assert b["confirmation"] == "HA-7Q4K2M"
    assert b["checkIn"] == "2027-06-13" and b["checkOut"] == "2027-06-16"
    assert b["price"] == 1745.0 and b["currency"] == "USD"
    assert b["phone"] == "+34 932 21 10 00"
    assert b["email"] == "reservations@hotelarts.example"
    assert b["url"] == "https://www.hotelarts.example"
    assert "Marina 19-21" in b["address"]
    assert b["sourceDocumentId"] == res["document"]["id"]
    assert "4111" not in res["document"]["textExcerpt"] and "123" not in res["document"]["textExcerpt"]
    # DB never stores payment digits
    conn = store.connect()
    row = conn.execute("SELECT text_excerpt FROM trip_documents WHERE id=?", (res["document"]["id"],)).fetchone()
    conn.close()
    assert "4111" not in row["text_excerpt"]
    # stored upload redacted
    stored = store.uploads_dir() / sample_trip
    files = list(stored.glob("*"))
    assert files and all("4111" not in p.read_text(encoding="utf-8") for p in files)


def _make_pdf(lines):
    content = "BT /F1 11 Tf 50 750 Td 14 TL\n" + "\n".join(
        f"({str(line).replace('(', '').replace(')', '')}) Tj T*" for line in lines
    ) + "\nET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref_pos = len(out)
    out += f"xref\n0 {len(objs)+1}\n".encode("latin-1")
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode("latin-1")
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    return out


def test_pdf_confirmation_upload_parses_booking(env, sample_trip):
    import base64
    pdf = _make_pdf([
        "HOTEL ARTS BARCELONA - BOOKING CONFIRMATION",
        "Confirmation: HA-7Q4K2M",
        "Check-in: 13 June, 15:00",
        "Check-out: 16 June, 12:00",
        "Nights: 3",
        "Rate: $495/night",
        "Total: $1,745 incl. city tax & fees",
        "Status: Confirmed",
    ])
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(pdf).decode("ascii"), "filename": "hotel.pdf",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["booking"]["type"] == "hotel" and data["booking"]["confirmation"] == "HA-7Q4K2M"
        assert data["booking"]["checkIn"] == "2027-06-13" and data["booking"]["price"] == 1745.0
        assert data["document"]["mime"] == "application/pdf"
        # corrupt PDF is rejected cleanly without storing a document
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(b"%PDF-1.4 broken").decode("ascii"), "filename": "broken.pdf",
        })
        assert r.status_code in (415, 422)
        assert len(client.get(f"/api/trips/{sample_trip}/documents").json()["documents"]) == 1


def test_eml_confirmation_upload_extracts_text_and_contacts(env, sample_trip):
    import base64
    from email.message import EmailMessage
    body = (FIX / "booking_hotel_arts.txt").read_text(encoding="utf-8")
    msg = EmailMessage()
    msg["Subject"] = "Hotel Arts booking confirmation HA-7Q4K2M"
    msg["From"] = "reservations@hotelarts.example"
    msg["To"] = "guest@example.com"
    msg.set_content(body)
    raw = msg.as_bytes()
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(raw).decode("ascii"), "filename": "confirmation.eml",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["booking"]["confirmation"] == "HA-7Q4K2M"
        assert data["booking"]["email"] == "reservations@hotelarts.example"
        assert data["booking"]["phone"] == "+34 932 21 10 00"
        assert data["document"]["mime"] == "message/rfc822"
        # payment digits were redacted before storing the extracted text
        conn = store.connect()
        row = conn.execute("SELECT text_excerpt FROM trip_documents WHERE id=?", (data["document"]["id"],)).fetchone()
        conn.close()
        assert "4111" not in row["text_excerpt"]


def _make_scan(lines, fmt="PNG"):
    """Render a realistic confirmation image (and image-only PDF) for OCR tests."""
    import io
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1400, 40 + 58 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    font = None
    for path in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            font = ImageFont.truetype(path, 34)
            break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default(size=34)
    for i, line in enumerate(lines):
        draw.text((30, 25 + i * 58), line, fill="black", font=font)
    buf = io.BytesIO()
    kwargs = {"resolution": 150.0} if fmt == "PDF" else {}
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


OCR_CONFIRMATION = [
    "Hotel Arts Barcelona - Booking Confirmation",
    "Confirmation: OCR123456",
    "Check-in: 2027-06-13",
    "Check-out: 2027-06-16",
    "Nights: 3",
    "Rate: 495",
    "Total: USD 1745",
    "Email: guest@example.com",
    "Phone: +34 555 123 456",
]


def test_image_upload_reports_ocr_unavailable_without_storing(env, sample_trip, monkeypatch):
    import base64
    from services.errors import TripWiseError

    def unavailable(_img):
        raise booking_service._ocr_unavailable()

    monkeypatch.setattr(booking_service, "_ocr_pil_image", unavailable)
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(_make_scan(["Hotel Arts"])).decode("ascii"), "filename": "scan.png",
        })
        assert r.status_code == 415
        err = r.json()["error"]
        assert err["code"] == "ocr_not_installed" and "OCR" in err["message"]
        assert client.get(f"/api/trips/{sample_trip}/documents").json()["documents"] == []


def test_image_ocr_upload_parses_booking_and_contacts(env, sample_trip):
    import base64
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(_make_scan(OCR_CONFIRMATION, "PNG")).decode("ascii"),
            "filename": "confirmation-photo.png",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        b = data["booking"]
        assert b["type"] == "hotel" and b["provider"] == "Hotel Arts Barcelona"
        assert b["confirmation"] == "OCR123456"
        assert b["checkIn"] == "2027-06-13" and b["checkOut"] == "2027-06-16"
        assert b["price"] == 1745.0 and b["currency"] == "USD"
        assert b["email"] == "guest@example.com"
        assert data["document"]["mime"] == "image/png"


def test_scanned_pdf_without_text_layer_is_ocred(env, sample_trip):
    import base64
    pdf = _make_scan(OCR_CONFIRMATION, "PDF")
    from main import app
    with TestClient(app) as client:
        r = client.post(f"/api/trips/{sample_trip}/documents", json={
            "contentBase64": base64.b64encode(pdf).decode("ascii"), "filename": "scanned-confirmation.pdf",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["booking"]["type"] == "hotel"
        assert data["booking"]["confirmation"] == "OCR123456"
        assert data["booking"]["price"] == 1745.0
        assert data["document"]["mime"] == "application/pdf"


def test_malformed_document_rejected_without_storing(env, sample_trip):
    text = (FIX / "booking_malformed.txt").read_text(encoding="utf-8")
    from services.errors import TripWiseError
    with pytest.raises(TripWiseError) as ei:
        booking_service.ingest_document(sample_trip, text, "bad.txt")
    assert ei.value.code == "unrecognized_booking" and ei.value.status_code == 422
    assert store.row_count("trip_documents") == 0


def test_reconcile_and_apply_hotel_conflicts(env, sample_trip):
    text = (FIX / "booking_hotel_arts.txt").read_text(encoding="utf-8")
    res = booking_service.ingest_document(sample_trip, text, "hotel.txt")
    b = res["booking"]
    rec = booking_service.reconcile_booking(sample_trip, b)
    types = {c["conflictId"] for c in rec["conflicts"]}
    assert types == {"hotel-checkin", "hotel-nights", "hotel-price"}
    price_conf = next(c for c in rec["conflicts"] if c["conflictId"] == "hotel-price")
    assert price_conf["deltaMoney"] == 65
    patch = rec["proposedPatch"]
    assert patch and patch["ops"][0]["op"] == "swap_hotel"
    # apply reconciliation
    applied = booking_service.apply_booking(sample_trip, b, base_revision_seq=1, legacy_snapshot={"marker": "booking-ui"})
    assert applied["status"] == "applied"
    trip = applied["trip"]
    hotel = trip["selections"]["hotel"]
    assert hotel["checkIn"] == "2027-06-13" and hotel["nights"] == 3
    assert hotel["total"] == 1745.0 and hotel["confirmation"] == "HA-7Q4K2M"
    assert trip["legacySnapshot"]["marker"] == "booking-ui"
    stored_booking = next(x for x in trip["bookings"] if x["id"] == b["id"] and x["status"] == "confirmed")
    assert stored_booking["phone"] == "+34 932 21 10 00" and stored_booking["email"] == "reservations@hotelarts.example"
    # offline pack shows parsed contacts (never invents missing ones)
    from services import offline_pack_service
    pack_html = offline_pack_service.generate_offline_pack(sample_trip)
    assert "+34 932 21 10 00" in pack_html and "reservations@hotelarts.example" in pack_html
    assert "https://www.hotelarts.example" in pack_html
    # warning that hotel covers 3 of 4 trip nights
    assert hotel.get("_warning")
    assert applied["revisionSeq"] >= 2
    # booking row saved
    conn = store.connect()
    row = conn.execute("SELECT * FROM bookings WHERE id=?", (b["id"],)).fetchone()
    conn.close()
    assert row and row["status"] == "confirmed" and row["confirmation"] == "HA-7Q4K2M"


def test_flight_confirmation_matches_and_confirms(env, sample_trip):
    text = (FIX / "booking_flight_af.txt").read_text(encoding="utf-8")
    res = booking_service.ingest_document(sample_trip, text, "flight.txt")
    b = res["booking"]
    assert b["type"] == "flight"
    assert b["provider"] == "Air France" and b["price"] == 640.0
    rec = booking_service.reconcile_booking(sample_trip, b)
    assert rec["conflicts"] == [] and rec["proposedPatch"] is None
    applied = booking_service.apply_booking(sample_trip, b, base_revision_seq=1)
    assert applied["status"] == "applied" and applied["revisionSeq"] == 2
    assert any(x["type"] == "flight" and x["confirmation"] == "AF-X9P2LM" for x in applied["trip"]["bookings"])


def test_booking_api_flow_and_errors(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        hotel_text = (FIX / "booking_hotel_arts.txt").read_text(encoding="utf-8")
        r = client.post(f"/api/trips/{sample_trip}/documents", json={"text": hotel_text, "filename": "booking_hotel_arts.txt"})
        assert r.status_code == 201
        data = r.json()
        assert data["booking"]["confirmation"] == "HA-7Q4K2M"
        doc_id = data["document"]["id"]
        assert client.get(f"/api/trips/{sample_trip}/documents").json()["documents"][0]["id"] == doc_id
        r = client.post(f"/api/trips/{sample_trip}/bookings/reconcile", json={"booking": data["booking"]})
        assert r.status_code == 200 and len(r.json()["conflicts"]) == 3
        r = client.post(f"/api/trips/{sample_trip}/bookings/apply", json={
            "booking": data["booking"], "baseRevisionSeq": 1, "legacySnapshot": {"ok": True},
        })
        assert r.status_code == 200 and r.json()["booking"]["status"] == "confirmed"
        # malformed -> 422 error shape
        bad = (FIX / "booking_malformed.txt").read_text(encoding="utf-8")
        r = client.post(f"/api/trips/{sample_trip}/documents", json={"text": bad, "filename": "bad.txt"})
        assert r.status_code == 422 and r.json()["error"]["code"] == "unrecognized_booking"
        # empty -> 422
        r = client.post(f"/api/trips/{sample_trip}/documents", json={"text": "  "})
        assert r.status_code == 422
        # delete doc
        assert client.delete(f"/api/trips/{sample_trip}/documents/{doc_id}").status_code == 204
        assert client.get(f"/api/trips/{sample_trip}/documents").json()["documents"] == []
