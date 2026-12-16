/* ── helpers ──────────────────────────────────────────────────────── */
function esc(v) {
  const s = (v === null || v === undefined) ? "" : String(v);
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/* ── formatting helpers ───────────────────────────────────────────── */
const _CCY_SYMBOLS={USD:"$",EUR:"€",GBP:"£",ILS:"₪",JPY:"¥",CNY:"CN¥",INR:"₹",KRW:"₩",SGD:"S$",AED:"AED "};
function _ccyCode(){
  try{
    if(typeof _budgetCCY==="function") return _budgetCCY();
  }catch(_){}
  const ccy=window.TripStore?TripStore.getInput().budget.currency:S.budget.currency;
  const m=String(ccy||"USD").match(/^([A-Z]{3})/);
  return m?m[1]:"USD";
}
function fmtMoney(v, opts={}){
  const n=Number(v||0);
  const code=opts.code||_ccyCode();
  const sym=_CCY_SYMBOLS[code]||(code+" ");
  const dec=opts.decimals??0;
  const abs=Math.abs(n).toLocaleString("en-US",{minimumFractionDigits:dec,maximumFractionDigits:dec});
  const sign=n<0?"\u2212":"";
  const out=opts.codeOnly ? `${sign}${code} ${abs}` : `${sign}${sym}${abs}`;
  // Only Hebrew needs bidi isolation; other locales keep clean plain text
  // (no invisible control characters next to ~ estimates).
  return _bidiIsolate(out);
}
function _bidiIsolate(text){
  try{
    if(typeof getLocale==="function" && getLocale()==="he") return `\u2066${text}\u2069`;
  }catch(_){}
  return text;
}
function _dateObj(iso){
  if(!iso) return null;
  const m=String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if(m) return new Date(Number(m[1]), Number(m[2])-1, Number(m[3]), 12, 0, 0, 0);
  const d=new Date(iso);
  return isNaN(d) ? null : d;
}
function fmtDate(iso, opts={}){
  const d=_dateObj(iso);
  if(!d) return "—";
  const o={day:"numeric", month:opts.month||"short"};
  if(opts.year!==false) o.year="numeric";
  let loc="en-GB";
  try{
    const l=typeof getLocale==="function"?getLocale():"";
    if(l&&typeof I18N_LOCALES!=="undefined"&&I18N_LOCALES[l]) loc=I18N_LOCALES[l].intl;
  }catch(_){}
  let out;
  try{ out = d.toLocaleDateString(loc,o); }catch(_){ out = d.toLocaleDateString("en-GB",o); }
  // Isolate dates only for Hebrew RTL; keep plain text elsewhere.
  return _bidiIsolate(out);
}
function plural(n, singular, pluralWord){
  const num=Number(n||0);
  return `${num} ${num===1?singular:(pluralWord||singular+"s")}`;
}
/* One display title for hero, masthead, draft card and My Trips entry. */
function tripDisplayTitle(dest){
  const saved = (typeof S !== "undefined" && S && S._tripTitle) ? String(S._tripTitle).trim() : "";
  if (saved) return saved;
  const it = (typeof S !== "undefined" && S && S.itinerary && S.itinerary.title) ? String(S.itinerary.title).trim() : "";
  if (it) return it;
  const d = dest || (typeof S !== "undefined" && S && S.selectedDest != null && S.destinations ? S.destinations[S.selectedDest] : null);
  if (d && d.name) {
    const country = d.country ? (typeof uiText === "function" ? uiText(String(d.country)) : String(d.country)) : "";
    return `${d.name}${country ? ", " + country : ""}`;
  }
  return "My Trip";
}

/* ── date model: dateFrom = check-in, dateTo = check-out ─────────── */
function tripNights(from,to){
  if(!from||!to) return 0;
  const a=_dateObj(from), b=_dateObj(to);
  if(!a||!b) return 0;
  return Math.max(0, Math.round((b-a)/86400000));
}
function tripDays(from,to){
  const n=tripNights(from,to);
  return n>0?n+1:1;
}
/* Legacy helper — returns trip length in days (nights + 1) */
function days(from,to){
  return Math.max(1, tripDays(from,to));
}
function numTravelers(){
  const tr=window.TripStore?TripStore.getInput().travelers:{adults:S.profile.adults,children:S.profile.children};
  const n=Number(tr.adults||0)+Number(tr.children||0);
  return Number.isFinite(n)&&n>0?n:1;
}

/* ── single source of truth for trip costs ───────────────────────── */
/* P5-5 offline FX snapshot (matches services/currency_service.py; not live rates) */
const FX_SNAPSHOT = {
  base: "USD", asOf: "2026-12-01", source: "Offline reference snapshot (not live FX rates)", live: false,
  rates: { USD: 1.0, EUR: 1.08, GBP: 1.27, ILS: 0.27, JPY: 0.0067, CNY: 0.14, INR: 0.012, KRW: 0.00074, SGD: 0.74, AED: 0.272 }
};
function _normalizeCcy(value, fallback = "USD") {
  const m = String(value == null ? "" : value).trim().toUpperCase().match(/^([A-Z]{3})/);
  const code = m ? m[1] : "";
  if (FX_SNAPSHOT.rates[code] != null) return code;
  return FX_SNAPSHOT.rates[fallback] != null ? fallback : "USD";
}
function _convertCcy(amount, from, to) {
  const n = Number(amount || 0);
  if (!Number.isFinite(n)) return 0;
  const f = _normalizeCcy(from), t = _normalizeCcy(to);
  if (f === t) return n;
  return Math.round(n * FX_SNAPSHOT.rates[f] / FX_SNAPSHOT.rates[t] * 100) / 100;
}
function applyFxSnapshot(snap){
  if(!snap || typeof snap!=='object' || !snap.rates) return false;
  const rates={};
  for(const code of Object.keys(FX_SNAPSHOT.rates)){
    const v=Number(snap.rates[code]);
    if(!(v>0)) return false;
    rates[code]=v;
  }
  rates.USD=1;
  FX_SNAPSHOT.rates=rates;
  if(snap.source) FX_SNAPSHOT.source=String(snap.source);
  if(snap.asOf) FX_SNAPSHOT.asOf=String(snap.asOf);
  FX_SNAPSHOT.live=!!snap.live;
  return true;
}
function fxSnapshotLabel(){
  const raw=`${FX_SNAPSHOT.source} · ${FX_SNAPSHOT.asOf} · ${FX_SNAPSHOT.live?'live':'not live'}`;
  return typeof uiText==="function"?uiText(raw):raw;
}
function computeBudget(){
  const input=window.TripStore?TripStore.getInput():{budget:{dateFrom:S.budget.dateFrom,dateTo:S.budget.dateTo,total:S.budget.total}};
  const sel=window.TripStore?TripStore.getSelections():{flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  const res=window.TripStore?TripStore.getResults():{flights:S.flights,hotels:S.hotels,carRentals:S.carRentals,attractions:S.attractions,itinerary:S.itinerary};
  const nights=tripNights(input.budget.dateFrom,input.budget.dateTo);
  const tripLen=tripDays(input.budget.dateFrom,input.budget.dateTo);
  const travelers=numTravelers();
  const _tripCcy=_ccyCode();
  if(S._richBudget&&typeof S._richBudget==="object"){
    const rb=S._richBudget;
    const _rbCcy=_normalizeCcy(rb.currency||"USD");
    const _cv=(v)=>_convertCcy(v,_rbCcy,_tripCcy);
    const budget=Number(rb.budget!=null?_cv(rb.budget):(input.budget.total||0));
    const flights=_cv(Number(rb.flights||0)), hotels=_cv(Number(rb.hotels||0)), car=_cv(Number(rb.car||0)), attractions=_cv(Number(rb.attractions||0));
    const booked=_cv(Number(rb.booked!=null?rb.booked:(Number(rb.flights||0)+Number(rb.hotels||0)+Number(rb.car||0)+Number(rb.attractions||0))));
    const onSite=_cv(Number(rb.onSite||0)), cityTax=_cv(Number(rb.cityTax||0));
    const total=_cv(Number(rb.total!=null?rb.total:(Number(rb.flights||0)+Number(rb.hotels||0)+Number(rb.car||0)+Number(rb.attractions||0)+Number(rb.onSite||0)+Number(rb.cityTax||0))));
    return {nights, days:tripLen, travelers, flights, hotels, car, attractions, booked, onSite, cityTax,
      onSiteFood:0, onSiteTransport:0, onSiteActivities:0, total, budget, remaining:budget-total};
  }
  const fl=sel.flight!=null?res.flights[sel.flight]:null;
  const ht=sel.hotel!=null?res.hotels[sel.hotel]:null;
  const cr=(sel.car!=null&&sel.car>=0)?res.carRentals[sel.car]:null;
  const _convToTrip=(v,item)=>_convertCcy(v, _normalizeCcy((item&&(item.currency||item.currencyCode))||_tripCcy), _tripCcy);
  const flights=fl?Math.round(_convToTrip(Number(fl.price||0)*travelers, fl)*100)/100:0;
  const hotels=ht?Math.round(_convToTrip(Number(ht.pricePerNight||0)*nights, ht)*100)/100:0;
  const car=cr?Math.round(_convToTrip(Number(cr.pricePerDay||0)*tripLen, cr)*100)/100:0;
  const attractions=Math.round(sel.attractions.reduce((s,i)=>s+_convToTrip(Number(res.attractions[i]?.estimatedCost||0)*travelers, res.attractions[i]),0)*100)/100;

  // On-site costs from itinerary line items (meals, local transport, extra activities).
  // Items already covered by selected attraction tickets are not counted twice.
  const _stop=new Set(["park","tour","market","experience","walking","quarter","city","beach","tickets","ticket"]);
  const selTokens=[];
  sel.attractions.forEach(i=>{
    const name=(res.attractions[i]?.name||"").toLowerCase();
    name.split(/[^a-z0-9à-ÿ]+/).forEach(w=>{ if(w.length>=4&&!_stop.has(w)) selTokens.push(w); });
  });
  let onSiteFood=0, onSiteTransport=0, onSiteActivities=0;
  (res.itinerary?.days||[]).forEach(day=>{
    (day.items||[]).forEach(it=>{
      const cost=_convToTrip(Number(it.cost||0), it);
      if(!(cost>0)) return;
      const text=((it.activity||"")+" "+(it.location||"")).toLowerCase();
      if(selTokens.some(tok=>text.includes(tok))) return; // already in Attractions estimate
      if(/breakfast|lunch|dinner|snack|brunch|tapas|restaurant|cafe|café|market|food|gelato|coffee/.test(text)) onSiteFood+=cost;
      else if(/transfer|taxi|airport|metro|bus|train|rental|parking|fuel|transport/.test(text)) onSiteTransport+=cost;
      else onSiteActivities+=cost;
    });
  });
  const onSite=onSiteFood+onSiteTransport+onSiteActivities;
  const booked=flights+hotels+car+attractions;
  const total=booked+onSite;
  const budget=Number(input.budget.total||0);
  return {nights, days:tripLen, travelers, flights, hotels, car, attractions, booked, onSite, onSiteFood, onSiteTransport, onSiteActivities, total, budget, remaining:budget-total};
}

/* ── semantic score colors ───────────────────────────────────────── */
function scoreColor(val){
  const n=Number(val||0);
  if(n>=80) return "var(--accent2)";
  if(n>=60) return "var(--gold)";
  return "var(--accent)";
}
function scoreCircle(val,lbl){
  const num=Math.max(0,Math.min(100,Number(val||0)));
  const deg=num*3.6;
  const c=scoreColor(num);
  return `<div class="score">
    <div class="score-circle" style="background:conic-gradient(${c} ${deg}deg,var(--border) 0deg)">
      <div class="score-inner" style="color:${c}">${esc(val)}</div></div>
    <div class="score-label muted">${esc(lbl)}</div></div>`;
}

function _quoteEndsJsonString(text, i) {
  const n = text.length;
  let j = i + 1;
  while (j < n && /\s/.test(text[j])) j++;
  if (j >= n) return true;
  const c = text[j];
  if (c === "}" || c === "]" || c === ":") return true;
  if (c !== ",") return false;
  let k = j + 1;
  while (k < n && /\s/.test(text[k])) k++;
  if (k >= n) return true;
  const c2 = text[k];
  if (c2 === "}" || c2 === "]" || c2 === "{" || c2 === "[") return true;
  if (c2 === '"') {
    // A comma followed by a quoted key ("...":) is a real object boundary.
    let m = k + 1, esc = false;
    while (m < n) {
      const cm = text[m];
      if (esc) { esc = false; m++; continue; }
      if (cm === "\\") { esc = true; m++; continue; }
      if (cm === '"') break;
      if (cm === "\n" || cm === "\r") return false;
      m++;
    }
    if (m >= n) return false;
    let q = m + 1;
    while (q < n && /\s/.test(text[q])) q++;
    return q < n && text[q] === ":";
  }
  return false;
}

// Repair common LLM JSON slips: unescaped inner quotes, raw newlines/tabs in
// strings, trailing commas and a truncated tail. Best-effort only.
function _repairLooseJson(text) {
  let out = "";
  let inStr = false;
  let esc = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inStr) {
      if (esc) { out += ch; esc = false; continue; }
      if (ch === "\\") { out += ch; esc = true; continue; }
      if (ch === '"') {
        if (_quoteEndsJsonString(text, i)) { inStr = false; out += ch; }
        else out += '\\"';
        continue;
      }
      if (ch === "\n") { out += "\\n"; continue; }
      if (ch === "\r") { out += "\\r"; continue; }
      if (ch === "\t") { out += "\\t"; continue; }
      out += ch;
    } else {
      if (ch === '"') { inStr = true; out += ch; continue; }
      out += ch;
    }
  }
  if (inStr) out += '"';
  // Drop trailing commas before closing braces/brackets (outside strings).
  let cleaned = "";
  inStr = false; esc = false;
  for (let i = 0; i < out.length; i++) {
    const ch = out[i];
    if (inStr) {
      cleaned += ch;
      if (esc) esc = false;
      else if (ch === "\\") esc = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"') { inStr = true; cleaned += ch; continue; }
    if (ch === ",") {
      let j = i + 1;
      while (j < out.length && /\s/.test(out[j])) j++;
      if (out[j] === "}" || out[j] === "]") continue;
    }
    cleaned += ch;
  }
  out = cleaned;
  // Close containers left open by a truncated reply.
  const stack = [];
  inStr = false; esc = false;
  for (let i = 0; i < out.length; i++) {
    const ch = out[i];
    if (inStr) {
      if (esc) esc = false;
      else if (ch === "\\") esc = true;
      else if (ch === '"') inStr = false;
      continue;
    }
    if (ch === '"') { inStr = true; continue; }
    if (ch === "{" || ch === "[") stack.push(ch);
    else if (ch === "}" && stack[stack.length - 1] === "{") stack.pop();
    else if (ch === "]" && stack[stack.length - 1] === "[") stack.pop();
  }
  while (stack.length) {
    const open = stack.pop();
    out = out.replace(/,\s*$/, "").replace(/:\s*$/, "");
    out += open === "{" ? "}" : "]";
  }
  return out;
}

function parseJSON(raw) {
  if (Array.isArray(raw) || (raw && typeof raw === "object")) return raw;

  let t = typeof raw === "string" ? raw : JSON.stringify(raw || "");
  const fenced = t.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fenced) t = fenced[1].trim();

  let candidate = t.trim();
  const starts = [candidate.indexOf("{"), candidate.indexOf("[")].filter((i) => i >= 0);
  if (starts.length) {
    const start = Math.min.apply(null, starts);
    const ends = [candidate.lastIndexOf("}"), candidate.lastIndexOf("]")].filter((i) => i > start);
    const end = ends.length ? Math.max.apply(null, ends) : -1;
    candidate = end > start ? candidate.slice(start, end + 1) : candidate.slice(start);
  }

  const attempts = [candidate, _repairLooseJson(candidate), t.replace(/\\n/g, " ")];
  let lastErr = null;
  for (let i = 0; i < attempts.length; i++) {
    try { return JSON.parse(attempts[i]); } catch (e) { if (!lastErr) lastErr = e; }
  }
  try { return JSON.parse(_repairLooseJson(t.replace(/\\n/g, " "))); } catch (e) { if (!lastErr) lastErr = e; }
  console.error("Parse Error Details:", lastErr);
  throw new Error(typeof _errText === "function"
    ? _errText("err.badJson", "The planner's reply could not be read. Press Try Again — this is usually temporary.")
    : "The planner's reply could not be read. Press Try Again — this is usually temporary.");
}
function buildContextText(){
  const d=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  const mem=[];
  if(S.profile.skipCarRental) mem.push("prefers trains/taxis over rental cars (avoid rental car)");
  if(S.prefs.earliestActivityTime) mem.push(`no activities before ${S.prefs.earliestActivityTime}`);
  if(S.prefs.neighborhoodPreference) mem.push(`prefer ${S.prefs.neighborhoodPreference} neighbourhoods`);
  if(Array.isArray(S.prefs.dietary)&&S.prefs.dietary.length) mem.push(`dietary: ${S.prefs.dietary.join(", ")}`);
  const memLine=mem.length?` Travel Memory defaults: ${mem.join("; ")}.`:"";
  return [
    `Traveler Profile: ${S.profile.adults} adults, ${S.profile.children} children (ages: ${S.profile.childAges||"N/A"}). Special needs: ${S.profile.specialNeeds||"none"}. Departing from: ${S.profile.origin}.`,
    `Budget: ${S.budget.total} ${_ccyCode()} total. Check-in: ${S.budget.dateFrom}, check-out: ${S.budget.dateTo} (${plural(tripNights(S.budget.dateFrom,S.budget.dateTo),"night")}, ${plural(tripDays(S.budget.dateFrom,S.budget.dateTo),"day")}). Flexibility: ${S.budget.flexibility}.`,
    `Preferences: Interests: ${S.prefs.interests.join(", ")}. Style: ${S.prefs.style}. Priority: ${S.prefs.priority}.${memLine}`,
    d?`Selected Destination: ${d.name}, ${d.country}.`:"",
    S.selectedFlight!=null?`Selected Flight: ${JSON.stringify(S.flights[S.selectedFlight])}`:(S.flightsSkipped?"Flights: skipped (arranging independently).":""),
    S.selectedHotel!=null?`Selected Hotel: ${JSON.stringify(S.hotels[S.selectedHotel])}`:(S.hotelsSkipped?"Hotels: skipped (arranging independently).":""),
    S.selectedCar!=null&&S.selectedCar>=0?`Selected Car: ${JSON.stringify(S.carRentals[S.selectedCar])}`:(S.carSkipped?"Car rental: skipped.":""),
    S.attractionsSkipped?"Attractions: skipped (general activities only).":"",
  ].filter(Boolean).join("\n");
}

/* P5-5 distance units (metric default, imperial opt-in) */
function unitSystem(){
  try{
    const ls=localStorage.getItem('tw_units');
    if(ls==='metric'||ls==='imperial') return ls;
  }catch(_){}
  const rs=(typeof S!=='undefined' && S && S._remoteSettings && S._remoteSettings.unit_system)||'metric';
  return rs==='imperial'?'imperial':'metric';
}
function formatDistanceKm(km, opts={}){
  const n=Number(km||0);
  if(!Number.isFinite(n)) return String(km==null?'':km);
  const dec=opts.decimals!=null?Number(opts.decimals):(Math.abs(n)<10?2:1);
  if(unitSystem()==='imperial') return (n*0.621371).toFixed(dec)+' mi';
  return n.toFixed(dec)+' km';
}
