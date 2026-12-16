"""Offline Trip Pack (single self-contained HTML) + .ics calendar export (Phase F1)."""
from __future__ import annotations

import html
import json
from datetime import date, datetime, timedelta
from typing import Any

from services import checker, clock, store
from services.errors import TripWiseError

MAX_PACK_BYTES = 5 * 1024 * 1024


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/").replace("<script", "<\\script")


def _schematic_svg(state: dict[str, Any]) -> str:
    pts = []
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        for it in day.get("items") or []:
            if it.get("lat") is not None and it.get("lng") is not None:
                pts.append((di, it))
    if not pts:
        return '<div class="muted">No coordinates available for schematic map.</div>'
    lats = [p[1]["lat"] for p in pts]
    lngs = [p[1]["lng"] for p in pts]
    min_lat, max_lat = min(lats), max(lats)
    min_lng, max_lng = min(lngs), max(lngs)
    span_lat = max(max_lat - min_lat, 0.01)
    span_lng = max(max_lng - min_lng, 0.01)
    w, h, pad = 640, 260, 24
    colors = ["#E76F51", "#2A9D8F", "#E9C46A", "#9B8AFB", "#F4A261"]
    coords: list[tuple[int, float, float, dict[str, Any]]] = []
    for di, it in pts:
        x = pad + (it["lng"] - min_lng) / span_lng * (w - 2 * pad)
        y = h - pad - (it["lat"] - min_lat) / span_lat * (h - 2 * pad)
        coords.append((di, x, y, it))
    parts: list[str] = []
    # Connect stops of each day in itinerary order so the offline route reads as a path.
    by_day: dict[int, list[tuple[float, float]]] = {}
    for di, x, y, _it in coords:
        by_day.setdefault(di, []).append((x, y))
    for di, line in sorted(by_day.items()):
        if len(line) > 1:
            c = colors[di % len(colors)]
            points = " ".join(f"{x:.1f},{y:.1f}" for x, y in line)
            parts.append(f'<polyline points="{points}" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>')
    for di, x, y, it in coords:
        c = colors[di % len(colors)]
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{c}" stroke="#10141d" stroke-width="2"><title>{_esc(it.get("activity"))} — Day {di + 1} {_esc(it.get("time"))}</title></circle>')
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Offline schematic route map" data-testid="offline-pack-schematic" style="width:100%;height:auto;background:#0f1420;border-radius:12px">{"".join(parts)}</svg>'


PHRASE_SETS: dict[str, list[tuple[str, str]]] = {
    "barcelona": [
        ("Hello", "Hola / Bon dia"), ("Thank you", "Gracias / Gràcies"),
        ("Please", "Por favor / Si us plau"), ("How much?", "¿Cuánto cuesta? / Quant costa?"),
        ("Where is…?", "¿Dónde está…? / On és…?"), ("Cheers!", "¡Salud! / Salut!"),
    ],
    "costa brava": [
        ("Hello", "Hola / Bon dia"), ("Thank you", "Gracias / Gràcies"),
        ("Please", "Por favor / Si us plau"), ("How much?", "¿Cuánto cuesta? / Quant costa?"),
        ("Where is…?", "¿Dónde está…? / On és…?"), ("Cheers!", "¡Salud! / Salut!"),
    ],
    "madrid": [
        ("Hello", "Hola"), ("Thank you", "Gracias"), ("Please", "Por favor"),
        ("How much?", "¿Cuánto cuesta?"), ("Where is…?", "¿Dónde está…?"), ("Cheers!", "¡Salud!"),
    ],
    "budapest": [
        ("Hello", "Szia / Jó napot"), ("Thank you", "Köszönöm"), ("Please", "Kérem"),
        ("How much?", "Mennyibe kerül?"), ("Where is…?", "Hol van…?"), ("Cheers!", "Egészségedre!"),
    ],
    "paris": [
        ("Hello", "Bonjour"), ("Thank you", "Merci"), ("Please", "S'il vous plaît"),
        ("How much?", "Combien ça coûte ?"), ("Where is…?", "Où est… ?"), ("Cheers!", "Santé !"),
    ],
    "lisbon": [
        ("Hello", "Olá"), ("Thank you", "Obrigado / Obrigada"), ("Please", "Por favor"),
        ("How much?", "Quanto custa?"), ("Where is…?", "Onde fica…?"), ("Cheers!", "Saúde!"),
    ],
    "rome": [
        ("Hello", "Buongiorno / Ciao"), ("Thank you", "Grazie"), ("Please", "Per favore"),
        ("How much?", "Quanto costa?"), ("Where is…?", "Dov'è…?"), ("Cheers!", "Salute!"),
    ],
    "athens": [
        ("Hello", "Γεια σας / Kalimera"), ("Thank you", "Ευχαριστώ / Efharistó"), ("Please", "Παρακαλώ / Parakaló"),
        ("How much?", "Πόσο κάνει; / Póso kánei?"), ("Where is…?", "Πού είναι…; / Pou eínai…?"), ("Cheers!", "Γεια μας! / Yia mas!"),
    ],
    "vienna": [
        ("Hello", "Grüß Gott / Servus"), ("Thank you", "Danke"), ("Please", "Bitte"),
        ("How much?", "Wie viel kostet das?"), ("Where is…?", "Wo ist…?"), ("Cheers!", "Prost!"),
    ],
    "prague": [
        ("Hello", "Dobrý den / Ahoj"), ("Thank you", "Děkuji"), ("Please", "Prosím"),
        ("How much?", "Kolik to stojí?"), ("Where is…?", "Kde je…?"), ("Cheers!", "Na zdraví!"),
    ],
    "london": [
        ("Hello", "Hello"), ("Thank you", "Thank you"), ("Please", "Please"),
        ("How much?", "How much is it?"), ("Where is…?", "Where is…?"), ("Cheers!", "Cheers!"),
    ],
}


def _phrases_for(state: dict[str, Any]) -> list[tuple[str, str]]:
    blob = f"{state.get('destination', '')} {state.get('title', '')}".lower()
    for key, phrases in PHRASE_SETS.items():
        if key in blob:
            return phrases
    return []


def _booking_contact_html(b: dict[str, Any]) -> str:
    btype = str(b.get("type") or "booking").strip()
    provider = b.get("provider") or ""
    conf = b.get("confirmation") or ""
    dates = ""
    if b.get("checkIn") or b.get("checkOut"):
        dates = f"{b.get('checkIn') or '?'} → {b.get('checkOut') or '?'}"
    elif b.get("date"):
        dates = str(b.get("date"))
    location = b.get("location") or b.get("address") or ""
    extra = " · ".join(x for x in [dates, location] if x)
    raw_contacts = [str(b.get(k)) for k in ("contact", "phone", "email", "url") if b.get(k)]
    contacts = list(dict.fromkeys(raw_contacts))
    contact_html = " · ".join(_esc(c) for c in contacts) if contacts else "Contact: use provider app / confirmation email"
    return (f'<div class="code booking-code"><span>{_esc(btype)}</span>'
            f'<div style="min-width:0"><strong>{_esc(conf)}</strong> <span class="muted">{_esc(provider)}</span>'
            f'{f"<div class=muted>{_esc(extra)}</div>" if extra else ""}'
            f'<div class="muted">{contact_html}</div></div></div>')


def generate_offline_pack(trip_id: str) -> str:
    """Self-contained HTML: inline CSS/JS/state, no external fonts/CDNs/tiles/requests."""
    store.init_db()
    state = store.get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    days = (state.get("itinerary") or {}).get("days") or []
    budget = checker.compute_budget_summary(state)
    bookings = [b for b in (state.get("bookings") or []) if b.get("status") == "confirmed"]
    phrases = _phrases_for(state)
    day_blocks = []
    for di, day in enumerate(days):
        items = []
        for it in day.get("items") or []:
            items.append(f'''<div class="item" data-item="{_esc(it.get("id"))}">
              <label><input type="checkbox" class="pack-check" data-key="{_esc(it.get("id"))}"> <span class="time">{_esc(it.get("time"))}</span></label>
              <div><strong>{_esc(it.get("activity"))}</strong><div class="muted">{_esc(it.get("location"))}{" · $" + _esc(it.get("cost")) if it.get("cost") else ""}</div>
              {f'<div class="note">{_esc(it.get("notes"))}</div>' if it.get("notes") else ""}</div>
            </div>''')
        day_blocks.append(f'''<section class="card day" data-day="{di}">
          <h2>Day {di + 1}: {_esc(day.get("title"))} <span class="muted">({_esc(day.get("date"))})</span></h2>
          {"".join(items) or '<div class="muted">No activities</div>'}
        </section>''')
    booking_html = "".join(_booking_contact_html(b) for b in bookings) or '<div class="muted">No confirmed booking codes yet.</div>'
    from services import travel_info_service
    official_html = travel_info_service.official_links_html(str(state.get("destination") or ""), str(state.get("title") or ""))
    exp = state.get("expenses") or []
    # Wallet: brief, confirmed references/addresses and privacy note (no secrets).
    try:
        from services.agent import brief as brief_service
        brief = brief_service.get_brief(trip_id)
    except Exception:
        brief = {}
    travelers = state.get("travelers") or brief.get("travelers") or {}
    traveler_bits = []
    if travelers.get("adults"):
        traveler_bits.append(f"{travelers.get('adults')} adult(s)")
    if travelers.get("children"):
        traveler_bits.append(f"{travelers.get('children')} child(ren)")
    facts = [
        f"{state.get('origin') or '?'} → {state.get('destination') or '?'}",
        f"{state.get('dateFrom') or '?'} → {state.get('dateTo') or '?'}",
        " · ".join(traveler_bits) if traveler_bits else "",
    ]
    brief_rows = []
    if brief.get("goal"):
        brief_rows.append(f"<div><span class='muted'>Goal</span> {_esc(brief.get('goal'))}</div>")
    if brief.get("pace"):
        brief_rows.append(f"<div><span class='muted'>Pace</span> {_esc(brief.get('pace'))} · "
                          f"<span class='muted'>Walking/day</span> {_esc(brief.get('walkingLimitKmPerDay'))} km</div>")
    for label, key in (("Interests", "interests"), ("Must see", "mustSee"), ("Avoid", "avoid")):
        vals = brief.get(key)
        if isinstance(vals, list) and vals:
            brief_rows.append(f"<div><span class='muted'>{_esc(label)}</span> {_esc(', '.join(str(v) for v in vals))}</div>")
    wallet_refs = []
    for b in bookings:
        ref = " · ".join(x for x in [
            str(b.get("type") or "booking"), str(b.get("provider") or ""),
            str(b.get("confirmation") or ""),
            str(b.get("address") or b.get("location") or ""),
            str(b.get("phone") or b.get("contact") or ""),
        ] if x)
        if ref:
            wallet_refs.append(f"<div>{_esc(ref)}</div>")
    sel = state.get("selections") or {}
    for kind, label in (("flight", "Flight"), ("hotel", "Hotel"), ("car", "Car")):
        item = sel.get(kind) or {}
        if isinstance(item, dict) and item:
            bits = [str(item.get("airline") or item.get("name") or item.get("company") or label),
                    str(item.get("confirmation") or item.get("flightNo") or ""),
                    str(item.get("address") or item.get("location") or "")]
            line = " · ".join(x for x in bits if x)
            if line and not any(line in r for r in wallet_refs):
                wallet_refs.append(f"<div>{_esc(label)}: {_esc(line)}</div>")
    wallet_html = (
        '<section class="card" data-testid="offline-wallet"><h2>Trip wallet</h2>'
        f'<div class="muted">{_esc(" · ".join(x for x in facts if x))}</div>'
        f'{"".join(brief_rows)}'
        f'<div style="margin-top:8px"><strong>Saved references</strong>{"".join(wallet_refs) or "<div class=muted>No confirmed references yet.</div>"}</div>'
        '<div class="muted" style="margin-top:8px">Emergency: call <strong>112</strong> in the EU/UK (or your local emergency number). '
        'This wallet is a local snapshot — carry your passport/ID and check official sources when online.</div>'
        '<div class="muted" data-testid="offline-wallet-privacy" style="margin-top:8px">Privacy: this file contains booking references and trip notes and is stored only on this device. Share it carefully and delete it when no longer needed.</div>'
        '</section>'
    )
    pack_state = {
        "tripId": state.get("id"), "title": state.get("title"), "currency": state.get("currency", "USD"),
        "remainingBudget": budget["remaining"], "budgetTotal": budget["totalBudget"],
        "bookings": [{"type": b.get("type"), "provider": b.get("provider"), "confirmation": b.get("confirmation"),
                      "contact": b.get("contact") or b.get("phone") or b.get("email") or ""} for b in bookings],
        "expenses": exp,
    }
    generated = clock.iso()
    html_out = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TripWise Offline Pack — {_esc(state.get("title"))}</title>
<style>
  body{{margin:0;background:#070a11;color:#f6f2ea;font-family:'Segoe UI',system-ui,sans-serif;line-height:1.5}}
  main{{max-width:760px;margin:0 auto;padding:18px 16px 40px}}
  h1{{font-family:Georgia,serif;font-size:28px;margin:0 0 4px}} h2{{font-size:17px;margin:0 0 10px}}
  .muted{{color:#a9a39b;font-size:12.5px}} .card{{background:#10141d;border:1px solid #2a2f3d;border-radius:14px;padding:14px;margin-top:12px}}
  .item{{display:flex;gap:10px;padding:8px 0;border-top:1px solid #222838}} .item:first-of-type{{border-top:0}}
  .time{{color:#f4a261;font-weight:700;min-width:48px;display:inline-block}} .note{{color:#a9a39b;font-style:italic;font-size:12.5px}}
  .cat-row{{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}} input[type=text],input[type=number]{{min-height:40px;border-radius:10px;border:1px solid #3a3f4d;background:#171c28;color:#f6f2ea;padding:7px 10px;box-sizing:border-box}}
  button{{min-height:40px;border-radius:10px;border:1px solid #3a3f4d;background:#e76f51;color:#120d0a;font-weight:700;padding:7px 12px;cursor:pointer}}
  .code{{display:flex;gap:8px;align-items:center;padding:5px 0;text-transform:capitalize}} .code span:first-child{{color:#a9a39b;min-width:60px}}
  .grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} @media(max-width:520px){{.grid{{grid-template-columns:1fr}}}}
  a{{color:#57c7b8}} @media print{{body{{background:#fff;color:#000}} .card{{border-color:#ccc;background:#fff}} button,input{{display:none}}}}
</style></head><body><main>
  <header>
    <div class="muted">OFFLINE TRIP PACK · snapshot {_esc(generated)}</div>
    <h1>{_esc(state.get("title"))}</h1>
    <div class="muted">{_esc(state.get("origin"))} → {_esc(state.get("destination"))} · {_esc(state.get("dateFrom"))} – {_esc(state.get("dateTo"))} · budget ${_esc(budget["totalBudget"])} · all-in ${_esc(budget["allIn"])}</div>
    <div class="muted">Works fully offline on file:// — no tiles, fonts, CDNs or network calls are required.</div>
  </header>
  <div class="grid">
    <section class="card"><h2>Today / next stop</h2><div id="todayCard" class="muted">Choose a day below or use the next upcoming stop list.</div></section>
    <section class="card"><h2>Budget &amp; spend (offline)</h2><div>Remaining: <strong id="remaining">${_esc(budget["remaining"])}</strong> of ${_esc(budget["totalBudget"])}</div>
      <div class="cat-row"><input id="expText" type="text" placeholder="e.g. taxi €14, lunch $22" style="flex:1;min-width:140px"><button type="button" id="expAdd">Log spend</button></div>
      <div id="expList" class="muted" style="margin-top:8px"></div>
      <div class="muted" id="expSaved" style="margin-top:6px"></div>
    </section>
  </div>
  <section class="card"><h2>Offline route schematic</h2>{_schematic_svg(state)}<div class="muted">Schematic pin plot from saved coordinates — not live map tiles. <a href="https://www.openstreetmap.org/?mlat={_esc(next((it.get("lat") for d in days for it in d.get("items", []) if it.get("lat") is not None), 0))}&mlon={_esc(next((it.get("lng") for d in days for it in d.get("items", []) if it.get("lng") is not None), 0))}">Open in maps when online</a></div></section>
  <section class="card"><h2>Before you go</h2>
    <div class="muted">General checklist — confirm with official government, airline and hotel sources before you travel.</div>
    <ul>
      <li><strong>Passport &amp; visa:</strong> check expiry, blank pages and entry rules for your nationality — <a href="https://www.iatatravelcentre.com/">IATA Travel Centre</a> when online.</li>
      <li><strong>Travel advisories:</strong> check your government's current advice — <a href="https://www.gov.uk/foreign-travel-advice">UK Foreign travel advice</a> when online.</li>
      <li><strong>Health:</strong> check official health and vaccination guidance — <a href="https://wwwnc.cdc.gov/travel">CDC Travelers' Health</a> when online.</li>
      <li><strong>Insurance &amp; emergency:</strong> save your policy number and local embassy contact; in the EU/UK call <strong>112</strong> in an emergency.</li>
    </ul>
  </section>
  <section class="card" data-testid="offline-official-section"><h2>Destination-specific official sources</h2>{official_html}</section>
  {wallet_html}
  <section class="card"><h2>Confirmations</h2>{booking_html}</section>
  <section class="card"><h2>Useful phrases{(" · " + _esc(state.get("destination") or "")) if phrases else ""}</h2>{"".join(f'<div class="code"><span>{_esc(a)}</span><strong>{_esc(b)}</strong></div>' for a, b in phrases) or '<div class="muted">Phrase pack not available for this destination yet.</div>'}</section>
  <div class="grid">
    <section class="card"><h2>Packing checklist</h2><div id="packList"></div></section>
    <section class="card"><h2>Notes</h2><textarea id="notes" rows="5" style="width:100%;box-sizing:border-box;border-radius:10px;border:1px solid #3a3f4d;background:#171c28;color:#f6f2ea;padding:8px"></textarea></section>
  </div>
  {"".join(day_blocks)}
</main>
<script id="tripwise-offline-state" type="application/json">{_json_for_script(pack_state)}</script>
<script>
(function(){{
  var KEY='tripwise_offline_'+({json.dumps(str(state.get("id")))});
  var state=JSON.parse(document.getElementById('tripwise-offline-state').textContent||'{{}}');
  var saved={{}}; try{{saved=JSON.parse(localStorage.getItem(KEY)||'{{}}');}}catch(e){{saved={{}};}}
  function persist(){{try{{localStorage.setItem(KEY,JSON.stringify(saved));}}catch(e){{}}}}
  saved.checks=saved.checks||{{}}; saved.expenses=saved.expenses||[]; saved.notes=saved.notes||'';
  document.querySelectorAll('.pack-check').forEach(function(cb){{
    cb.checked=!!saved.checks[cb.dataset.key];
    cb.addEventListener('change',function(){{saved.checks[cb.dataset.key]=cb.checked;persist();}});
  }});
  var plist=document.getElementById('packList');
  ['Passport / ID','Phone charger','Adapter','Comfortable shoes','Rain layer','Reusable bottle'].forEach(function(name){{
    var id='pack:'+name; var lab=document.createElement('label'); lab.style.display='flex'; lab.style.gap='8px'; lab.style.padding='4px 0';
    var cb=document.createElement('input'); cb.type='checkbox'; cb.checked=!!saved.checks[id];
    cb.addEventListener('change',function(){{saved.checks[id]=cb.checked;persist();}});
    lab.appendChild(cb); lab.appendChild(document.createTextNode(name)); plist.appendChild(lab);
  }});
  var notes=document.getElementById('notes'); notes.value=saved.notes||'';
  notes.addEventListener('input',function(){{saved.notes=notes.value;persist();}});
  function renderExp(){{
    var remaining=Number(state.remainingBudget||0)-saved.expenses.reduce(function(a,e){{return a+Number(e.amountBase||e.amount||0);}},0);
    document.getElementById('remaining').textContent='$'+remaining.toFixed(2);
    document.getElementById('expList').innerHTML=saved.expenses.length?saved.expenses.map(function(e){{return '<div>'+e.note+' — $'+Number(e.amountBase||e.amount||0).toFixed(2)+'</div>';}}).join(''):'No expenses logged yet.';
    document.getElementById('expSaved').textContent=saved.expenses.length?'Saved locally in this offline file.':'';
  }}
  document.getElementById('expAdd').addEventListener('click',function(){{
    var input=document.getElementById('expText'); var txt=(input.value||'').trim(); if(!txt)return;
    var m=txt.match(/(?:[$€£]\\s*)?([0-9]+(?:\\.[0-9]+)?)/); if(!m)return; var amount=parseFloat(m[1]); var rate=txt.indexOf('€')>=0?1.08:(txt.indexOf('£')>=0?1.27:1);
    saved.expenses.push({{note:txt,amount:amount,amountBase:Math.round(amount*rate*100)/100}}); input.value=''; persist(); renderExp();
  }});
  renderExp();
  var today=document.getElementById('todayCard');
  var now=new Date(); var hh=String(now.getHours()).padStart(2,'0')+':'+String(now.getMinutes()).padStart(2,'0');
  var all=[]; document.querySelectorAll('.day').forEach(function(sec){{sec.querySelectorAll('.item').forEach(function(row){{all.push({{time:(row.querySelector('.time')||{{textContent:''}}).textContent,text:row.innerText.split('\\n')[0]}});}});}});
  var next=all.find(function(x){{return x.time>=hh;}})||all[0];
  today.textContent=next?('Next: '+next.time+' · '+next.text.replace(/^\\s*[^\\s]*\\s*/, '')):'No activities in pack.';
}})();
</script>
</body></html>'''
    if len(html_out.encode("utf-8")) > MAX_PACK_BYTES:
        raise TripWiseError("Offline pack is larger than the 5 MB limit. Remove large attachments and try again.",
                            code="offline_pack_too_large", status_code=413)
    return html_out
def _ics_escape(v: Any) -> str:
    return str(v or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def _ics_dt(day: str, hhmm: str) -> str:
    try:
        d = date.fromisoformat(day)
    except Exception:
        d = date(2027, 1, 1)
    try:
        h, m = str(hhmm).split(":")[:2]
        h, m = int(h), int(m)
    except Exception:
        h, m = 9, 0
    return f"{d.strftime('%Y%m%d')}T{h:02d}{m:02d}00"


def generate_ics(trip_id: str) -> str:
    store.init_db()
    state = store.get_trip_state(trip_id)
    stamp = clock.now().strftime("%Y%m%dT%H%M%SZ")
    cal_title = state.get("title") or "TripWise trip"
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TripWise//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape(cal_title)}",
        f"X-WR-CALDESC:{_ics_escape('TripWise itinerary - read-only trip calendar')}",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
        "X-PUBLISHED-TTL:PT6H",
    ]
    events = []
    days = (state.get("itinerary") or {}).get("days") or []
    for di, day in enumerate(days):
        d = day.get("date") or state.get("dateFrom")
        for it in day.get("items") or []:
            start = it.get("time") or "09:00"
            end = it.get("endTime")
            if not end:
                h, m = (int(x) for x in start.split(":"))
                total = h * 60 + m + int(it.get("durationMin") or 60)
                end = f"{(total // 60) % 24:02d}:{total % 60:02d}"
            summary = it.get("activity") or "Activity"
            desc = " · ".join(x for x in [f"Day {di + 1}: {day.get('title', '')}", it.get("notes") or "", it.get("location") or ""] if x)
            events.append((summary, start, end, d, desc, it.get("location") or ""))
    sel = state.get("selections") or {}

    def _confirmation(kind: str) -> str:
        for b in state.get("bookings") or []:
            if isinstance(b, dict) and b.get("type") == kind and b.get("status") == "confirmed" and b.get("confirmation"):
                return str(b.get("confirmation"))
        return ""

    # flights
    flight = sel.get("flight") or {}
    if flight:
        if flight.get("date") and flight.get("depart"):
            events.append((f"Flight {flight.get('flightNo', '')} {flight.get('from', '')}→{flight.get('to', '')}",
                           flight["depart"], flight.get("arrive") or flight["depart"], flight["date"],
                           f"Flight confirmation: {flight.get('confirmation', '')}", f"{flight.get('from','')} → {flight.get('to','')}"))
        if flight.get("returnDate") and flight.get("returnDepart"):
            events.append((f"Return flight {flight.get('returnFlightNo', '')}",
                           flight["returnDepart"], flight.get("returnArrive") or flight["returnDepart"], flight["returnDate"],
                           f"Flight confirmation: {flight.get('confirmation', '')}", ""))
    # hotel check-in / check-out
    hotel = sel.get("hotel") or {}
    hname = hotel.get("name")
    if hname:
        hconf = hotel.get("confirmation") or _confirmation("hotel")
        hdesc = " · ".join(x for x in [
            f"Stay: {hname}", hotel.get("roomType") or "", hotel.get("neighborhood") or "",
            f"Confirmation: {hconf}" if hconf else "",
        ] if x)
        hloc = " · ".join(x for x in [hname, hotel.get("neighborhood") or "", state.get("destination") or ""] if x)
        ci = hotel.get("checkIn") or state.get("dateFrom")
        co = hotel.get("checkOut") or state.get("dateTo")
        if ci:
            events.append((f"Check in: {hname}", hotel.get("checkInTime") or "15:00",
                           hotel.get("checkInEndTime") or "15:30", ci, hdesc, hloc))
        if co:
            events.append((f"Check out: {hname}", hotel.get("checkOutTime") or "10:00",
                           hotel.get("checkOutEndTime") or "10:30", co, hdesc, hloc))
    # car pickup / return
    car = sel.get("car") or {}
    if car:
        cname = f"{car.get('company') or 'Car rental'} {car.get('model') or ''}".strip()
        cconf = car.get("confirmation") or _confirmation("car")
        cdesc = " · ".join(x for x in [
            f"Rental: {cname}", car.get("type") or "", f"Confirmation: {cconf}" if cconf else "",
        ] if x)
        cloc = car.get("pickup") or car.get("pickupLocation") or state.get("destination") or ""
        pd = car.get("pickupDate") or state.get("dateFrom")
        rd = car.get("returnDate") or state.get("dateTo")
        if pd:
            events.append((f"Pick up {cname}", car.get("pickupTime") or "10:00",
                           car.get("pickupEndTime") or "10:30", pd, cdesc, cloc))
        if rd:
            events.append((f"Return car {cname}", car.get("returnTime") or "16:00",
                           car.get("returnEndTime") or "16:30", rd, cdesc, cloc))
    for idx, (summary, start, end, day, desc, loc) in enumerate(events):
        lines += [
            "BEGIN:VEVENT",
            f"UID:tripwise-{state.get('id', 'trip')}-{idx}@local",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_ics_dt(day, start)}",
            f"DTEND:{_ics_dt(day, end)}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(desc)}",
            f"LOCATION:{_ics_escape(loc)}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
