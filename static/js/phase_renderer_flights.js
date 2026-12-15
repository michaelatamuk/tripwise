/* ── phase renderers flights ──────────────────────────────────────────────── */
function renderFlights(){
  const d=S.destinations[S.selectedDest];
  const hasHotels=S.hotels.length>0&&!S.hotelsSkipped;
  if(S.flightsSkipped && !S.loading){
    return `<div class="column">
  <div class="card empty-state">
    <div class="empty-icon">${icon("plane")}</div>
    <h2 class="title" style="margin:0">Traveling to ${esc(d?.name||'')} your own way</h2>
    <p class="desc" style="max-width:440px;margin:0">Flights are marked as not included — you're arranging them independently. Change your mind? Search here anytime.</p>
    <button type="button" class="btn primary" onclick="findFlights()">${icon("search")} Find Flights Anyway</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(3)">← Back</button>
    <button type="button" class="btn primary" onclick="${hasHotels?"setPhase(5)":"findHotels()"}">${hasHotels?"Continue to Hotels →":"Find Hotels →"}</button>
  </div>
</div>`;}
  if(!S.flights.length && !S.loading){
    return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("plane")} ${esc(typeof i18nT==="function"?i18nT("phase.flights","Flights"):"Flights")}</div>
    <h2 class="title">Flight Options${d?` to ${esc(d.name)}`:""}</h2>
    <p class="desc">Search flights for your dates, or skip and book on your own.</p>
  </div>
  <div class="card empty-state">
    <div class="empty-icon">${icon("plane")}</div>
    <div class="empty-title">No flight options loaded yet</div>
    <div class="muted">Search flights from ${esc(S.profile.origin||"your home city")} to ${esc(d?.name||"your destination")}.</div>
    <button type="button" class="btn primary" onclick="findFlights()">${icon("search")} Find Flights</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(3)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipFlights()" title="Skip flight search — arrange travel yourself">Skip flights</button>
  </div>
</div>`;}
  if(S.flights.some(f=>f.airline&&!(f.airline in S.flightImages))) setTimeout(()=>{if(typeof fetchFlightImages==='function')fetchFlightImages();},0);
  const selFlight=window.TripStore?TripStore.getSelections().flight:S.selectedFlight;
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("plane")} ${esc(typeof i18nT==="function"?i18nT("phase.flights","Flights"):"Flights")}</div>
    <h2 class="title">Flight Options to ${esc(d?.name||"")}</h2>
    <p class="desc">Select the best flight for your journey.</p>
  </div>
  <div class="column" style="gap:12px">${S.flights.map((f,i)=>`
    <div class="card selectable flight-card ${selFlight===i?"selected":""}" role="button" tabindex="0" aria-pressed="${selFlight===i?"true":"false"}" onclick="selectFlight(${i})" onkeydown="cardKey(event)">
      ${selFlight===i?`<div class="badge">${icon("check")} Selected</div>`:""}
      <div class="grid-4">
        <div style="min-width:0">
          <div class="flight-airline">
            ${S.flightImages[f.airline]
              ?`<img src="${esc(S.flightImages[f.airline])}" alt="" style="width:28px;height:28px;object-fit:contain;border-radius:6px;border:1px solid var(--border);flex-shrink:0" onerror="this.style.display='none'">`
              :`<div class="flight-logo">${icon("plane")}</div>`}
            <div class="card-title" style="font-size:16px">${esc(f.airline)}</div>
          </div>
          <div class="muted" style="font-size:13px">${esc(f.route)}</div>
          ${f.returnRoute?`<div class="muted" style="font-size:12px;margin-top:2px">${esc(f.returnRoute)}</div>`:''}
          <div class="muted" style="font-size:12px;margin-top:4px">${esc(f.pros)}</div>
        </div>
        <div style="text-align:center">
          <div class="meta-label">Outbound</div>
          <div style="font-size:13px;font-weight:600">${esc(f.departTime)} → ${esc(f.arriveTime)}</div>
          <div class="muted" style="font-size:12px">${esc(f.duration)} · ${f.stops===0?"Direct":`${esc(f.stops)} stop${f.stops>1?"s":""}`}</div>
          ${f.returnDepartTime?`<div class="meta-label" style="margin-top:6px">Return</div>
          <div style="font-size:13px;font-weight:600">${esc(f.returnDepartTime)} → ${esc(f.returnArriveTime||'')}</div>`:''}
        </div>
        <div style="text-align:center;font-size:12px" class="muted">${esc(f.class)}</div>
        <div style="text-align:right">
          <div class="price-lg">${fmtMoney(f.price)}</div>
          <div class="muted" style="font-size:12px">round-trip / person</div>
        </div>
      </div>
    </div>`).join("")}
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(3)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipFlights()" title="Skip flight search — arrange travel yourself">Skip flights</button>
    <button type="button" class="btn primary" onclick="${hasHotels?"setPhase(5)":"findHotels()"}" ${selFlight==null?"disabled":""}>${hasHotels?"Continue to Hotels →":"Find Hotels →"}</button>
  </div>
</div>`;}
