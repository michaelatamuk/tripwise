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
  if(S.phase===9){
    if(typeof _patchSummaryBookingMedia==="function"){ _patchSummaryBookingMedia(); return; }
    render();
  } else if(S.phase===6) render();
}

/* ── phase renderer cars ──────────────────────────────────────────────── */
function renderCars(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  if(S.carSkipped && !S.loading){
    return `<div class="column">
  <div class="card empty-state">
    <div class="empty-icon">${icon("car")}</div>
    <h2 class="title" style="margin:0">${esc(_t("step.carsSkip.title","Car rental: on your own"))}</h2>
    <p class="desc" style="max-width:440px;margin:0">Car rental is marked as not included — you're using public transport, taxis or other means. Change your mind? Search here anytime.</p>
    <button type="button" class="btn secondary" onclick="findCarRentals()">${icon("search")} Find Car Rentals Anyway</button>
  </div>
</div>`;}
  if(!S.carRentals.length && !S.loading){
    return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(_t("step.cars.title","How would you like to explore?"))}</h2>
  </div>
  <div class="card empty-state">
    <div class="empty-icon">${icon("car")}</div>
    <div class="empty-title">No car rentals loaded yet</div>
    <div class="muted">Check rental options for your destination. Select Next below to search, or skip car rental to use public transport.</div>
  </div>
</div>`;}
  return `<div class="column">
  <div class="step-head">
    <h2 class="title">${esc(_t("step.cars.title","How would you like to explore?"))}</h2>
  </div>
  <div class="grid-2">${(()=>{const selCar=window.TripStore?TripStore.getSelections().car:S.selectedCar;return S.carRentals.map((c,i)=>{
    const key=`${c.company} ${c.model}`;
    const img=S.carImages&&S.carImages[key];
    const initial=esc((c.company||"?").trim().slice(0,1).toUpperCase());
    const selBadge=selCar===i?`<div class="badge">${icon("check")} Selected</div>`:`<div class="select-hint">${icon("check")} ${esc(typeof i18nT==="function"?i18nT("wizard.select","Select"):"Select")}</div>`;
    const imgHtml=`<div class="media-box media-box-sm">
      ${img?`<img src="${esc(img)}" alt="${esc(c.model)}" loading="lazy" onerror="this.style.display='none';this.parentElement.classList.add('media-fallback')">`:""}
      ${img?"":`<span class="media-initial">${initial}</span><span class="media-fallback-ico">${icon("car")}</span>`}
      ${selBadge}
    </div>`;
    return `<div class="card selectable ${selCar===i?"selected":""}" role="button" tabindex="0" aria-pressed="${selCar===i?"true":"false"}" onclick="selectCar(${i})" onkeydown="cardKey(event)">
      ${imgHtml}
      <div class="card-title-row">
        <div style="min-width:0">
          <div class="card-title" style="font-size:16px">${esc(c.company)}</div>
          <div class="accent" style="font-size:14px">${esc(c.model)}</div>
          <div class="muted" style="font-size:12px;margin-top:4px">${esc(c.carType)} · ${esc(c.transmission)}</div>
        </div>
        <div class="card-price-top">
          <span class="price-lg">${fmtMoney(c.pricePerDay)}<span class="price-unit">/day</span></span>
          <span class="card-rating" aria-label="${esc(c.rating)} out of 5 stars">${"★".repeat(Math.round(c.rating))}${"☆".repeat(5-Math.round(c.rating))}</span>
        </div>
      </div>
      <div style="margin:10px 0">${(c.features||[]).map(f=>`<span class="chip">${esc(f)}</span>`).join("")}</div>
      <div class="muted" style="font-size:12px">${icon("compass")} ${esc(c.pickupLocation)}</div>
    </div>`;}).join("");})()}
  </div>
</div>`;}
