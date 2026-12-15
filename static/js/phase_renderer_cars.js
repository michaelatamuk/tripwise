/* ── Wikipedia image fetch for car models ───────────────────────────────── */
async function fetchCarImages(){
  if(!S.carRentals||S.carRentals.length===0) return;
  S.carImages={};
  const results=await Promise.all(S.carRentals.map(async c=>{
    const key=`${c.company} ${c.model}`;
    const modelClean=(c.model||"").replace(/\s+(or|and)\s+(similar|equivalent|comparable).*/i,'').trim();
    let src=null;
    try{
      src=await _wikiImageTitle(modelClean);
      if(!src) src=await _wikiImageSearch(modelClean+" car");
    }catch(_){}
    return [key, src];
  }));
  for(const [key,src] of results){ if(src) S.carImages[key]=src; }
  if(S.phase===6) render();
}

/* ── phase renderer cars ──────────────────────────────────────────────── */
function renderCars(){
  const hasAttractions=S.attractions.length>0&&!S.attractionsSkipped;
  if(S.carSkipped && !S.loading){
    return `<div class="column">
  <div class="card empty-state">
    <div class="empty-icon">${icon("car")}</div>
    <h2 class="title" style="margin:0">Getting around without a rental car</h2>
    <p class="desc" style="max-width:440px;margin:0">Car rental is marked as not included — you're using public transport, taxis or other means. Change your mind? Search here anytime.</p>
    <button type="button" class="btn primary" onclick="findCarRentals()">${icon("search")} Find Car Rentals Anyway</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(5)">← Back</button>
    <button type="button" class="btn primary" onclick="${hasAttractions?"setPhase(7)":"findAttractions()"}">${hasAttractions?"Continue to Attractions →":"Discover Attractions →"}</button>
  </div>
</div>`;}
  if(!S.carRentals.length && !S.loading){
    return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("car")} ${esc(typeof i18nT==="function"?i18nT("phase.carrental","Car Rental"):"Car Rental")}</div>
    <h2 class="title">Car Rental Options</h2>
    <p class="desc">Get around on your own terms — or skip and use public transport.</p>
  </div>
  <div class="card empty-state">
    <div class="empty-icon">${icon("car")}</div>
    <div class="empty-title">No car rentals loaded yet</div>
    <div class="muted">Check rental options for your destination.</div>
    <button type="button" class="btn primary" onclick="findCarRentals()">${icon("search")} Find Car Rentals</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(5)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipCarRental()">Skip car rental</button>
  </div>
</div>`;}
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("car")} ${esc(typeof i18nT==="function"?i18nT("phase.carrental","Car Rental"):"Car Rental")}</div>
    <h2 class="title">Car Rental Options</h2>
    <p class="desc">Get around on your own terms.</p>
  </div>
  <div class="grid-2">${(()=>{const selCar=window.TripStore?TripStore.getSelections().car:S.selectedCar;return S.carRentals.map((c,i)=>{
    const key=`${c.company} ${c.model}`;
    const img=S.carImages&&S.carImages[key];
    const initial=esc((c.company||"?").trim().slice(0,1).toUpperCase());
    const selBadge=selCar===i?`<div class="badge">${icon("check")} Selected</div>`:'';
    const imgHtml=`<div class="media-box media-box-sm">
      ${img?`<img src="${esc(img)}" alt="${esc(c.model)}" loading="lazy" onerror="this.style.display='none';this.parentElement.classList.add('media-fallback')">`:""}
      ${img?"":`<span class="media-initial">${initial}</span><span class="media-fallback-ico">${icon("car")}</span>`}
      ${selBadge}
    </div>`;
    return `<div class="card selectable ${selCar===i?"selected":""}" role="button" tabindex="0" aria-pressed="${selCar===i?"true":"false"}" onclick="selectCar(${i})" onkeydown="cardKey(event)">
      ${imgHtml}
      <div class="card-title" style="font-size:16px">${esc(c.company)}</div>
      <div class="accent" style="font-size:14px">${esc(c.model)}</div>
      <div class="muted" style="font-size:12px;margin-top:4px">${esc(c.carType)} · ${esc(c.transmission)}</div>
      <div style="margin:10px 0">${(c.features||[]).map(f=>`<span class="chip">${esc(f)}</span>`).join("")}</div>
      <div class="muted" style="font-size:12px">${icon("compass")} ${esc(c.pickupLocation)}</div>
      <div class="price-row">
        <span style="font-size:13px" aria-label="${esc(c.rating)} out of 5 stars">${"★".repeat(Math.round(c.rating))}${"☆".repeat(5-Math.round(c.rating))}</span>
        <span class="price-lg">${fmtMoney(c.pricePerDay)}<span class="price-unit">/day</span></span>
      </div>
    </div>`;}).join("");})()}
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(5)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipCarRental()" title="Skip car rental — use public transport or taxis">Skip car rental</button>
    <button type="button" class="btn primary" onclick="${hasAttractions?"setPhase(7)":"findAttractions()"}" ${(window.TripStore?TripStore.getSelections().car:S.selectedCar)==null?"disabled":""}>${hasAttractions?"Continue to Attractions →":"Discover Attractions →"}</button>
  </div>
</div>`;}
