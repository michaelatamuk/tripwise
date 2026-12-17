"""Booking Inbox — local document storage, redaction, deterministic parsing, reconciliation (Phase D)."""
from __future__ import annotations

import html as _html
import io
import json
import re
import uuid
from email import policy
from email.parser import BytesParser
from datetime import date
from pathlib import Path
from typing import Any

from models.schemas import Booking
from services import checker, clock, patch_engine, store
from services.errors import NotFoundError, PatchError, TripWiseError

MAX_DOC_BYTES = 5 * 1024 * 1024
ALLOWED_MIME = {"text/plain", "text/markdown", "message/rfc822", "application/pdf", "image/png", "image/jpeg"}


def redact_payment(text: str) -> tuple[str, int]:
    """Replace payment card numbers / CVV / payment credentials before storage or model use."""
    count = 0

    def _card(m):
        nonlocal count
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19:
            count += 1
            return "[REDACTED CARD]"
        return "[REDACTED CARD]"

    out = re.sub(r"\b(?:\d[ -]?){13,19}\b", _card, text or "")
    out, n = re.subn(r"(?i)\b(?:cvv|cvc|security code)\s*[:#]?\s*\d{3,4}\b", "CVV [REDACTED]", out)
    count += n
    out, n = re.subn(r"(?i)\b(?:password|pin)\s*[:#]?\s*\S+", lambda m: m.group(0).split(":")[0] + ": [REDACTED]", out)
    count += n
    return out, count


def _doc_dict(row) -> dict[str, Any]:
    return {
        "id": row["id"], "tripId": row["trip_id"], "filename": row["filename"],
        "mime": row["mime"], "size": row["size"], "textExcerpt": row["text_excerpt"],
        "createdAt": row["created_at"],
    }


def _store_doc_row(trip_id: str, filename: str, mime: str, text: str, size: int) -> dict[str, Any]:
    doc_id = uuid.uuid4().hex
    now = clock.iso()
    up = store.uploads_dir() / trip_id
    up.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename or "document.txt").name) or "document.txt"
    stored = up / f"{doc_id}_{safe_name}"
    stored.write_text(text, encoding="utf-8")
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_documents(id, trip_id, filename, mime, size, text_excerpt, stored_path, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (doc_id, trip_id, safe_name, mime, size, text[:2000], str(stored), now),
        )
        row = conn.execute("SELECT * FROM trip_documents WHERE id=?", (doc_id,)).fetchone()
    return _doc_dict(row)


def list_documents(trip_id: str) -> list[dict[str, Any]]:
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM trip_documents WHERE trip_id=? ORDER BY created_at DESC", (trip_id,)).fetchall()
        return [_doc_dict(r) for r in rows]
    finally:
        conn.close()


def delete_document(trip_id: str, doc_id: str) -> None:
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM trip_documents WHERE id=? AND trip_id=?", (doc_id, trip_id)).fetchone()
        if not row:
            raise NotFoundError("Document not found")
        with store.tx() as wc:
            wc.execute("DELETE FROM trip_documents WHERE id=?", (doc_id,))
        try:
            Path(row["stored_path"]).unlink(missing_ok=True)
        except Exception:
            pass
    finally:
        conn.close()


def _parse_date_text(raw: str, trip_year: int) -> str | None:
    if not raw:
        return None
    raw = raw.strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if m:
        return m.group(0)
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)", raw)
    if not m:
        return None
    day = int(m.group(1))
    month_name = m.group(2)[:3].lower()
    months = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
    month = months.get(month_name)
    if not month:
        return None
    try:
        return date(trip_year, month, day).isoformat()
    except ValueError:
        return None


def _extract_contacts(text: str) -> dict[str, str]:
    """Extract provider contact details from confirmation text (never invents values)."""
    def _field(*names: str) -> str:
        for n in names:
            mm = re.search(rf"(?im)^\s*(?:{n})\s*[:：]\s*(.+)$", text)
            if mm:
                return mm.group(1).strip()[:200]
        return ""

    email = _field("email", "e-mail")
    if not email:
        em = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
        email = em.group(0).strip() if em else ""
    phone = _field("phone", "tel", "telephone", "mobile")
    if not phone:
        pm = re.search(r"(?<![\w.])\+\d[\d\s().\-]{6,}\d", text)
        phone = pm.group(0).strip() if pm else ""
    url = _field("website", "url", "web")
    if not url:
        um = re.search(r"https?://[^\s<>\"']+", text)
        url = um.group(0).rstrip(".,);") if um else ""
    return {
        "contact": _field("contact"),
        "phone": phone[:80],
        "email": email[:120],
        "url": url[:200],
        "address": _field("address", "hotel address", "property address")[:200],
    }


def extract_booking(text: str, trip_id: str, state: dict[str, Any]) -> dict[str, Any]:
    """Deterministic parser for bundled/structured confirmation text (Sample-safe, no LLM)."""
    t = text or ""
    low = t.lower()
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    year = 2027
    try:
        year = date.fromisoformat(state.get("dateFrom")).year
    except Exception:
        pass
    conf = ""
    m = re.search(r"(?im)^\s*confirmation(?:\s*(?:number|no\.?|#|id))?\s*[:：]\s*([A-Z0-9\-]+)", t)
    if m:
        conf = m.group(1).strip().upper()
    price = None
    m = re.search(r"(?i)\btotal\s*[:：]\s*(?:usd|eur|gbp|chf|\$|€|£)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", t)
    if m:
        price = float(m.group(1).replace(",", ""))
    if not conf or price is None:
        raise TripWiseError("Could not recognize a booking in this document", code="unrecognized_booking", status_code=422,
                            details={"hint": "Include confirmation code, dates and total."})

    currency = "USD" if ("usd" in low or "$" in t) else ("EUR" if "eur" in low else "USD")
    contacts = _extract_contacts(t)
    if re.search(r"\bho\s*tel\b", low) and ("check-in" in low or "check in" in low):
        provider = lines[0] if lines else "Hotel"
        provider = re.split(r"[—\-–]", provider)[0].strip().title() or "Hotel"
        if "hotel arts" in low:
            provider = "Hotel Arts Barcelona"
        def _field(name: str) -> str:
            mm = re.search(rf"(?im)^\s*{re.escape(name)}\s*[:：]\s*(.+)$", t)
            return mm.group(1).strip() if mm else ""
        ci = _parse_date_text(_field("Check-in"), year)
        co = _parse_date_text(_field("Check-out"), year)
        nights = None
        mm = re.search(r"(?im)^\s*nights\s*:\s*(\d+)", t)
        if mm:
            nights = int(mm.group(1))
        rate = None
        mm = re.search(r"(?im)^\s*rate\s*:\s*\$?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", t)
        if mm:
            rate = float(mm.group(1).replace(",", ""))
        b = Booking(
            id=uuid.uuid4().hex, tripId=trip_id, type="hotel", provider=provider,
            confirmation=conf, location=state.get("destination", ""),
            checkIn=ci, checkOut=co, price=price, currency=currency,
            status="confirmed", confidence=0.98, **contacts,
            raw={"nights": nights, "rate": rate, "source": "deterministic_parser", "contacts": contacts},
        )
        return {"booking": b.model_dump(mode="json"), "warnings": (["Hotel confirmation covers fewer nights than the trip"] if nights is not None and nights < _trip_nights(state) else [])}
    if "flight" in low or "airlines" in low or "air france" in low:
        provider = "Air France" if "air france" in low else (lines[0].split("—")[0].strip().title() if lines else "Airline")
        b = Booking(
            id=uuid.uuid4().hex, tripId=trip_id, type="flight", provider=provider,
            confirmation=conf, location="", price=price, currency=currency,
            status="confirmed", confidence=0.97, **contacts,
            raw={"source": "deterministic_parser", "contacts": contacts},
        )
        return {"booking": b.model_dump(mode="json"), "warnings": []}
    raise TripWiseError("Unsupported booking type in document", code="unrecognized_booking", status_code=422)


def _trip_nights(state: dict[str, Any]) -> int:
    try:
        return (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days
    except Exception:
        return 0


def _pdf_text(content: bytes) -> str:
    try:
        from pdfminer.high_level import extract_text
        return extract_text(io.BytesIO(content)) or ""
    except Exception as exc:
        raise TripWiseError("Could not read PDF confirmation text", code="unsupported_type", status_code=415) from exc


def _html_to_text(html_text: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html_text or "")
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h[1-6]>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return _html.unescape(text)


def _eml_text(content: bytes) -> str:
    try:
        msg = BytesParser(policy=policy.default).parsebytes(content)
    except Exception as exc:
        raise TripWiseError("Could not read email confirmation", code="unsupported_type", status_code=415) from exc
    parts: list[str] = []
    subj = msg.get("Subject")
    if subj:
        parts.append(f"Subject: {subj}")
    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = part.get_content_type()
            cdisp = str(part.get_content_disposition() or "")
            if ctype == "text/plain" and "attachment" not in cdisp:
                try:
                    parts.append(part.get_content())
                except Exception:
                    payload = part.get_payload(decode=True) or b""
                    parts.append(payload.decode(part.get_content_charset() or "utf-8", errors="replace"))
            elif ctype == "text/html" and "attachment" not in cdisp:
                try:
                    parts.append(_html_to_text(part.get_content()))
                except Exception:
                    payload = part.get_payload(decode=True) or b""
                    parts.append(_html_to_text(payload.decode(part.get_content_charset() or "utf-8", errors="replace")))
            elif ctype == "application/pdf" or str(part.get_filename() or "").lower().endswith(".pdf"):
                payload = part.get_payload(decode=True) or b""
                if payload:
                    try:
                        parts.append(_pdf_text(payload))
                    except Exception:
                        pass
    else:
        try:
            body = msg.get_content()
        except Exception:
            payload = msg.get_payload(decode=True) or b""
            body = payload.decode("utf-8", errors="replace")
        parts.append(_html_to_text(body) if msg.get_content_type() == "text/html" else body)
    return "\n".join(str(x) for x in parts if x and str(x).strip())


_OCR_ENGINE = None
_OCR_ENGINE_TRIED = False


def _get_rapidocr():
    """Lazy singleton for the bundled ONNX OCR engine (no external service needed)."""
    global _OCR_ENGINE, _OCR_ENGINE_TRIED
    if not _OCR_ENGINE_TRIED:
        _OCR_ENGINE_TRIED = True
        try:
            from rapidocr_onnxruntime import RapidOCR
            _OCR_ENGINE = RapidOCR()
        except Exception:
            _OCR_ENGINE = None
    return _OCR_ENGINE


def _ocr_unavailable() -> TripWiseError:
    return TripWiseError(
        "OCR engine is not installed on this machine. Install rapidocr-onnxruntime (or pytesseract + Tesseract OCR), "
        "or upload a text-based PDF/email/paste the text.",
        code="ocr_not_installed", status_code=415,
    )


def _normalize_ocr_text(text: str) -> str:
    """Repair common OCR spacing issues so the deterministic parser can read fields."""
    t = (text or "").replace("：", ":").replace("\r", "\n")
    keywords = (
        r"check[\s-]*in|check[\s-]*out|confirmation(?:\s*(?:number|no\.?|#|id))?|"
        r"total|email|e-mail|phone|tel|mobile|address|website|url|nights|rate|hotel"
    )
    # Put known field labels on their own line when OCR merges them into one row.
    t = re.sub(rf"(?i)[ \t]*(?=(?:{keywords})\s*:)", "\n", t)
    # Missing space after a colon: "Total:USD 3580" -> "Total: USD 3580".
    t = re.sub(r":(?=\S)", ": ", t)
    # Split glued words before field labels: "05Check-out" -> "05 Check-out".
    t = re.sub(rf"(?i)(?<=[a-z0-9])(?=(?:{keywords})\b)", " ", t)
    t = re.sub(r"(?i)\bconfirmation\s*number\b", "Confirmation", t)
    t = re.sub(r"(?i)\bconfirmation\s*no\.?\b", "Confirmation", t)
    # OCR lookalikes / split words.
    t = re.sub(r"(?i)\bcheck[\s\-]*[o0]ut\b", "Check-out", t)
    t = re.sub(r"(?i)\bcheck[\s\-]*[i1]n\b", "Check-in", t)
    t = re.sub(r"(?i)\bho\s+tel\b", "Hotel", t)
    # OCR sometimes glues CamelCase words from a single text line. Avoid splitting
    # codes like "OcR123456" (uppercase followed by digits) into separate tokens.
    t = re.sub(r"(?<=[a-z]{2})(?=[A-Z][a-z])", " ", t)
    lines = [ln.strip() for ln in t.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _ocr_pil_image(img) -> str:
    from PIL import ImageOps
    try:
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception:
        img = img.convert("RGB") if hasattr(img, "convert") else img
    engine = _get_rapidocr()
    if engine is not None:
        try:
            import numpy as np
            res, _ = engine(np.array(img))
            lines = [str(item[1]).strip() for item in (res or []) if len(item) > 1 and str(item[1]).strip()]
            return _normalize_ocr_text("\n".join(lines))
        except Exception as exc:
            raise TripWiseError("Could not read text from image", code="unrecognized_booking", status_code=422) from exc
    try:
        import pytesseract
    except ImportError as exc:
        raise _ocr_unavailable() from exc
    try:
        return _normalize_ocr_text(pytesseract.image_to_string(img) or "")
    except Exception as exc:
        raise _ocr_unavailable() from exc


def _ocr_image_text(content: bytes) -> str:
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(content))
    except Exception as exc:
        raise TripWiseError("Could not read image file", code="unsupported_type", status_code=415) from exc
    return _ocr_pil_image(img)


def _pdf_ocr_text(content: bytes, max_pages: int = 3) -> str:
    """OCR the first pages of a scanned (text-layer-free) PDF via pypdfium2 rendering."""
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise _ocr_unavailable() from exc
    try:
        pdf = pdfium.PdfDocument(content)
    except Exception as exc:
        raise TripWiseError("Could not read PDF confirmation text", code="unsupported_type", status_code=415) from exc
    parts: list[str] = []
    try:
        for i in range(min(len(pdf), max_pages)):
            page = pdf[i]
            bitmap = page.render(scale=2.0)
            img = bitmap.to_pil()
            parts.append(_ocr_pil_image(img))
    except TripWiseError:
        raise
    except Exception as exc:
        raise TripWiseError("Could not read text from scanned PDF", code="unrecognized_booking", status_code=422) from exc
    return "\n".join(p for p in parts if p and p.strip())


def extract_document_text(filename: str, content: bytes) -> str:
    name = str(filename or "").lower()
    if content[:4] == b"%PDF" or name.endswith(".pdf"):
        text = _pdf_text(content)
        if text.strip():
            return text
        # Scanned PDF without a text layer: render pages and OCR them.
        ocr_text = _pdf_ocr_text(content)
        if ocr_text.strip():
            return ocr_text
        raise TripWiseError("Could not read any text in this scanned PDF. Upload a clearer photo/PNG/JPG or paste the confirmation text.",
                            code="unrecognized_booking", status_code=422)
    if name.endswith(".eml"):
        return _eml_text(content)
    if content[:8] == b"\x89PNG\r\n\x1a\n" or content[:3] == b"\xff\xd8\xff" or name.endswith((".png", ".jpg", ".jpeg")):
        return _ocr_image_text(content)
    return content.decode("utf-8", errors="replace")


def ingest_document_bytes(trip_id: str, content: bytes, filename: str = "confirmation.txt", mime: str | None = None) -> dict[str, Any]:
    """Ingest raw file bytes: .txt/.md, .eml (incl. PDF attachments) or .pdf."""
    store.init_db()
    store.get_trip_state(trip_id)
    if not content:
        raise TripWiseError("Document is empty", code="invalid_schema", status_code=422)
    if len(content) > MAX_DOC_BYTES:
        raise TripWiseError("Document exceeds 5 MB limit", code="too_large", status_code=413)
    text = extract_document_text(filename, content)
    if not (text or "").strip():
        raise TripWiseError("Could not extract text from document", code="unrecognized_booking", status_code=422,
                            details={"hint": "Upload a text-based PDF or email confirmation with code, dates and total."})
    return ingest_document(trip_id, text, filename=filename or "confirmation.txt", mime=mime)


def ingest_document(trip_id: str, text: str, filename: str = "confirmation.txt", mime: str | None = None) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    content = (text or "").strip()
    if not content:
        raise TripWiseError("Document text is empty", code="invalid_schema", status_code=422)
    raw_size = len(content.encode("utf-8"))
    if raw_size > MAX_DOC_BYTES:
        raise TripWiseError("Document exceeds 5 MB limit", code="too_large", status_code=413)
    low_name = str(filename).lower()
    if not mime:
        if low_name.endswith(".pdf"):
            mime = "application/pdf"
        elif low_name.endswith(".eml"):
            mime = "message/rfc822"
        elif low_name.endswith(".png"):
            mime = "image/png"
        elif low_name.endswith((".jpg", ".jpeg")):
            mime = "image/jpeg"
        elif low_name.endswith((".txt", ".md")):
            mime = "text/plain"
        else:
            mime = "application/octet-stream"
    if mime not in ALLOWED_MIME and not low_name.endswith((".txt", ".md", ".eml", ".pdf", ".png", ".jpg", ".jpeg")):
        raise TripWiseError("Unsupported document type", code="unsupported_type", status_code=415)
    redacted, redactions = redact_payment(content)
    extraction = extract_booking(redacted, trip_id, state)  # raises 422 before storing junk
    doc = _store_doc_row(trip_id, filename or "confirmation.txt", mime, redacted, raw_size)
    booking = extraction["booking"]
    booking["sourceDocumentId"] = doc["id"]
    return {"document": doc, "redactions": redactions, "booking": booking, "warnings": extraction.get("warnings", [])}


def reconcile_booking(trip_id: str, booking: dict[str, Any]) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    b = Booking.model_validate({**booking, "tripId": trip_id})
    sel = state.get("selections") or {}
    conflicts: list[dict[str, Any]] = []
    ops: list[dict[str, Any]] = []
    if b.type == "hotel":
        hotel = sel.get("hotel") or {}
        plan_ci = hotel.get("checkIn") or state.get("dateFrom")
        plan_co = hotel.get("checkOut") or state.get("dateTo")
        plan_nights = int(hotel.get("nights") or _trip_nights(state))
        plan_total = float(hotel.get("total") if hotel.get("total") is not None else float(hotel.get("pricePerNight") or 0) * plan_nights)
        if b.checkIn and plan_ci and b.checkIn != plan_ci:
            conflicts.append({"conflictId": "hotel-checkin", "type": "date_mismatch", "severity": "blocker",
                              "planned": plan_ci, "actual": b.checkIn,
                              "message": f"Check-in differs: plan {plan_ci} vs confirmation {b.checkIn}"})
        if b.checkOut and plan_co and b.checkOut != plan_co:
            conflicts.append({"conflictId": "hotel-checkout", "type": "date_mismatch", "severity": "warning",
                              "planned": plan_co, "actual": b.checkOut,
                              "message": f"Check-out differs: plan {plan_co} vs confirmation {b.checkOut}"})
        if b.checkIn and b.checkOut:
            try:
                actual_nights = (date.fromisoformat(b.checkOut) - date.fromisoformat(b.checkIn)).days
            except Exception:
                actual_nights = plan_nights
            if actual_nights != plan_nights:
                conflicts.append({"conflictId": "hotel-nights", "type": "night_count_mismatch", "severity": "blocker",
                                  "planned": plan_nights, "actual": actual_nights,
                                  "message": f"Confirmation covers {actual_nights} night(s) vs {plan_nights} planned"})
        if abs(float(b.price) - plan_total) > 0.01:
            delta = round(float(b.price) - plan_total, 2)
            conflicts.append({"conflictId": "hotel-price", "type": "price_mismatch", "severity": "warning",
                              "planned": plan_total, "actual": float(b.price), "deltaMoney": delta,
                              "message": f"Confirmed total differs by {'+' if delta > 0 else '−'}${abs(delta):.0f} (plan ${plan_total:.0f} vs confirmed ${float(b.price):.0f})"})
        fields: dict[str, Any] = {}
        if b.checkIn:
            fields["checkIn"] = b.checkIn
        if b.checkOut:
            fields["checkOut"] = b.checkOut
        if b.checkIn and b.checkOut:
            try:
                nights = (date.fromisoformat(b.checkOut) - date.fromisoformat(b.checkIn)).days
                fields["nights"] = nights
            except Exception:
                pass
        fields["total"] = float(b.price)
        if b.checkIn and b.checkOut:
            try:
                n = max(1, (date.fromisoformat(b.checkOut) - date.fromisoformat(b.checkIn)).days)
                fields["pricePerNight"] = round(float(b.price) / n, 2)
            except Exception:
                pass
        if b.confirmation:
            fields["confirmation"] = b.confirmation
        if conflicts:
            ops.insert(0, {"op": "swap_hotel", "fields": fields})
    elif b.type == "flight":
        flight = sel.get("flight") or {}
        plan_total = float(flight.get("price") or 0)
        if abs(float(b.price) - plan_total) > 0.01:
            delta = round(float(b.price) - plan_total, 2)
            conflicts.append({"conflictId": "flight-price", "type": "price_mismatch", "severity": "warning",
                              "planned": plan_total, "actual": float(b.price), "deltaMoney": delta,
                              "message": f"Flight total differs by ${abs(delta):.0f}"})
        if b.confirmation and flight.get("confirmation") and b.confirmation != flight.get("confirmation"):
            conflicts.append({"conflictId": "flight-confirmation", "type": "confirmation_mismatch", "severity": "warning",
                              "planned": flight.get("confirmation"), "actual": b.confirmation,
                              "message": "Flight confirmation code differs from plan"})
    proposed = None
    if ops:
        proposed = {
            "id": uuid.uuid4().hex, "tripId": trip_id,
            "label": f"Reconcile {b.type} booking {b.confirmation}",
            "source": "booking", "ops": ops,
            "changes": [{"kind": "booking", "before": c.get("planned"), "after": c.get("actual"),
                         "message": c.get("message")} for c in conflicts],
            "summary": f"Reconcile {b.type} confirmation with the plan",
            "warnings": [c["message"] for c in conflicts if c["type"] == "night_count_mismatch"],
        }
    return {"booking": b.model_dump(mode="json"), "conflicts": conflicts, "proposedPatch": proposed}


def _save_booking_row(trip_id: str, booking: dict[str, Any]) -> dict[str, Any]:
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO bookings(id, trip_id, type, provider, confirmation, location, check_in, check_out, "
            "depart_at, return_at, price, currency, status, source_document_id, confidence, raw_json, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET provider=excluded.provider, confirmation=excluded.confirmation, "
            "location=excluded.location, check_in=excluded.check_in, check_out=excluded.check_out, "
            "price=excluded.price, currency=excluded.currency, status=excluded.status, "
            "source_document_id=excluded.source_document_id, confidence=excluded.confidence, "
            "raw_json=excluded.raw_json, updated_at=excluded.updated_at",
            (booking["id"], trip_id, booking["type"], booking.get("provider", ""), booking.get("confirmation", ""),
             booking.get("location", ""), booking.get("checkIn"), booking.get("checkOut"),
             booking.get("departAt"), booking.get("returnAt"), float(booking.get("price") or 0),
             booking.get("currency", "USD"), "confirmed", booking.get("sourceDocumentId"),
             float(booking.get("confidence") or 1.0), json.dumps(booking.get("raw") or {}), now, now),
        )
    return booking


def apply_booking(trip_id: str, booking: dict[str, Any], base_revision_seq: int | None = None,
                  legacy_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    rec = reconcile_booking(trip_id, booking)
    b = rec["booking"]
    if not b.get("id"):
        b["id"] = uuid.uuid4().hex
    b["status"] = "confirmed"
    _save_booking_row(trip_id, b)
    trip = None
    revision = None
    diff: dict[str, Any] = {}
    if rec["proposedPatch"]:
        res = patch_engine.apply_patch(trip_id, rec["proposedPatch"], base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
        trip = res["trip"]
        revision = {"id": res.get("revisionId"), "seq": res.get("revisionSeq")}
        diff = res.get("diff", {})
        # append booking to trip state as an additional revision? integrate into same revision ideally;
        # keep single revision by patching state before save is ideal, but store already saved. Append via lightweight save.
        trip["bookings"] = [x for x in (trip.get("bookings") or []) if x.get("id") != b["id"]] + [b]
        saved = store.save_trip(trip_id, trip, label=f"Booking confirmed: {b.get('provider', b['type'])}",
                                source="booking", base_revision_seq=res.get("revisionSeq"), diff=diff)
        trip = saved["trip"]; revision = saved["revision"]
    else:
        state = store.get_trip_state(trip_id)
        state.pop("revisionSeq", None)
        if isinstance(legacy_snapshot, dict) and legacy_snapshot:
            state["legacySnapshot"] = legacy_snapshot
        state["bookings"] = [x for x in (state.get("bookings") or []) if x.get("id") != b["id"]] + [b]
        saved = store.save_trip(trip_id, state, label=f"Booking confirmed: {b.get('provider', b['type'])}",
                                source="booking", base_revision_seq=base_revision_seq, diff={"bookingConfirmed": b["confirmation"]})
        trip = saved["trip"]; revision = saved["revision"]
    return {"status": "applied", "booking": b, "conflicts": rec["conflicts"], "revision": revision,
            "revisionId": revision["id"], "revisionSeq": revision["seq"], "trip": trip, "diff": diff}
