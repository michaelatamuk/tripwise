/* ── Wikipedia image fetch for hotels (exact hotel pages only — no misleading city photos) ── */
async function _wikiThumb(title){
  // MediaWiki API returns 200 for missing pages (no console 404 noise).
  // Follow redirects (Hotel Arts Barcelona -> Hotel Arts) and fall back to
  // Spanish/Catalan Wikipedia for local hotels like Casa Fuster.
  for(const lang of ["en","es","ca"]){
    try{
      const api=`https://${lang}.wikipedia.org/w/api.php?action=query&titles=${encodeURIComponent(title)}&prop=pageimages&pithumbsize=800&format=json&redirects=1&origin=*`;
      const res=await fetch(api);
      if(!res.ok) continue;
      const data=await res.json();
      const pages=(data.query&&data.query.pages)||{};
      const page=Object.values(pages)[0];
      const src=page&&page.thumbnail&&page.thumbnail.source;
      if(src) return src;
    }catch(_){}
  }
  return null;
}
function _cleanHotelName(name){
  return (name||"")
    .replace(/\s*\d+\s*[\*★]\s*(superior|deluxe|executive|premium|luxury|standard|budget|classic|comfort|plus)?/gi,'')
    .replace(/\s+(superior|deluxe|executive|premium|luxury|standard|budget|classic|comfort|plus)\s*$/gi,'')
    .trim();
}
async function fetchHotelImages(){
  if(!S.hotels||S.hotels.length===0) return;
  S.hotelImages={};
  const results=await Promise.all(S.hotels.map(async h=>{
    const clean=_cleanHotelName(h.name);
    const short=clean.replace(/\s+(Hotel|Resort|Inn|Suites|Boutique Hotel)$/i,'').trim();
    const candidates=[...new Set([clean, short!==clean?short+" Hotel":"", short].filter(Boolean))];
    for(const cand of candidates){
      const src=await _wikiThumb(cand);
      if(src) return [h.name, src];
    }
    return [h.name, null];
  }));
  for(const [name,src] of results){ if(src) S.hotelImages[name]=src; }
  if(S.phase===5) render();
}

async function fetchFlightImages(){
  if(!S.flights||S.flights.length===0) return;
  let changed=false;
  for(const f of S.flights){
    if(!f.airline||(f.airline in S.flightImages)) continue;
    let src=await _wikiThumb(f.airline);
    if(!src&&typeof _wikiImageSearch==="function") src=await _wikiImageSearch(f.airline+" airline");
    if(src){S.flightImages[f.airline]=src;changed=true;}
    else S.flightImages[f.airline]='';
  }
  if(changed) render();
}

/* ── phase renderer hotels ──────────────────────────────────────────────── */
function renderHotels(){
  const d=S.destinations[S.selectedDest];
  const selHotel=window.TripStore?TripStore.getSelections().hotel:S.selectedHotel;
  const hasCars=S.carRentals.length>0&&!S.carSkipped;
  if(S.hotelsSkipped && !S.loading){
    return `<div class="column">
  <div class="card empty-state">
    <div class="empty-icon">${icon("bed")}</div>
    <h2 class="title" style="margin:0">Staying in ${esc(d?.name||'')} on your own terms</h2>
    <p class="desc" style="max-width:440px;margin:0">Hotels are marked as not included — you're arranging accommodation independently. Change your mind? Search here anytime.</p>
    <button type="button" class="btn primary" onclick="findHotels()">${icon("search")} Find Hotels Anyway</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(4)">← Back</button>
    <button type="button" class="btn primary" onclick="${hasCars?"setPhase(6)":"findCarRentals()"}">${hasCars?"Continue to Car Rental →":"Find Car Rentals →"}</button>
  </div>
</div>`;}
  if(!S.hotels.length && !S.loading){
    return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("bed")} ${esc(typeof i18nT==="function"?i18nT("phase.accommodation","Hotels"):"Hotels")}</div>
    <h2 class="title">Where to Stay in ${esc(d?.name||"")}</h2>
    <p class="desc">Stays matched to your style and budget — or skip and book on your own.</p>
  </div>
  <div class="card empty-state">
    <div class="empty-icon">${icon("bed")}</div>
    <div class="empty-title">No stays loaded yet</div>
    <div class="muted">Find hotel options for ${esc(d?.name||"your destination")}.</div>
    <button type="button" class="btn primary" onclick="findHotels()">${icon("search")} Find Hotels</button>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(4)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipHotels()">Skip hotels</button>
  </div>
</div>`;}
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("bed")} ${esc(typeof i18nT==="function"?i18nT("phase.accommodation","Hotels"):"Hotels")}</div>
    <h2 class="title">Where to Stay in ${esc(d?.name||"")}</h2>
    <p class="desc">Stays matched to your style and budget.</p>
  </div>
  <div class="grid-2">${S.hotels.map((h,i)=>{
    const img=S.hotelImages&&S.hotelImages[h.name];
    const initial=esc((h.name||"?").trim().slice(0,1).toUpperCase());
    const selBadge=selHotel===i?`<div class="badge">${icon("check")} Selected</div>`:'';
    const imgHtmlWithBadge=`<div class="media-box">
      ${img
        ?`<img src="${esc(img)}" alt="${esc(h.name)}" loading="lazy" onerror="this.style.display='none';this.parentElement.classList.add('media-fallback')">`
        :""}
      ${img?"":`<span class="media-initial">${initial}</span><span class="media-fallback-ico">${icon("bed")}</span>`}
      ${selBadge}
    </div>`;
    return `<div class="card selectable ${selHotel===i?"selected":""}" role="button" tabindex="0" aria-pressed="${selHotel===i?"true":"false"}" onclick="selectHotel(${i})" onkeydown="cardKey(event)">
      ${imgHtmlWithBadge}
      <div style="display:flex;justify-content:space-between;align-items:start;gap:10px">
        <div style="min-width:0">
          <div class="card-title" style="font-size:16px">${esc(h.name)}</div>
          <div class="accent" style="font-size:12px">${esc(h.type)} · ${esc(h.neighborhood)}</div>
        </div>
        ${scoreCircle(h.matchScore,"Match")}
      </div>
      <div class="muted card-desc">${esc(h.description)}</div>
      <div>${(h.amenities||[]).map(a=>`<span class="chip">${esc(a)}</span>`).join("")}</div>
      <div class="price-row">
        <span style="font-size:13px" aria-label="${esc(h.rating)} out of 5 stars">${"★".repeat(Math.round(h.rating))}${"☆".repeat(5-Math.round(h.rating))}</span>
        <span class="price-lg">${fmtMoney(h.pricePerNight)}<span class="price-unit">/night</span></span>
      </div>
    </div>`;}).join("")}
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(4)">← Back</button>
    <button type="button" class="btn secondary" onclick="skipHotels()" title="Skip hotel search — arrange accommodation yourself">Skip hotels</button>
    <button type="button" class="btn primary" onclick="${hasCars?"setPhase(6)":"findCarRentals()"}" ${selHotel==null?"disabled":""}>${hasCars?"Continue to Car Rental →":"Find Car Rentals →"}</button>
  </div>
</div>`;}
