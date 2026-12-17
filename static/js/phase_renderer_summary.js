/* ── phase renderer overview / manage trip — Trip Command Center ───────────────────── */
function _expandCard(key,summaryHtml,detailHtml){
  const mobile = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width: 820px)").matches;
  return `${summaryHtml}
    <details class="booking-details"${mobile ? "" : " open"}>
      <summary class="booking-details-toggle"><span>Details</span>${icon("chevron")}</summary>
      <div class="expand-body open">${detailHtml}</div>
    </details>`;
}
/* In-place summary patches: async photo/weather/currency updates must not rebuild the whole page (no flicker). */
function _patchSummaryHero(img, destName){
  const hero=document.querySelector('.summary-hero');
  if(!hero||!img) return false;
  let el=hero.querySelector('.summary-hero-img');
  if(!el){
    const initial=hero.querySelector('.hero-initial'); if(initial) initial.remove();
    el=document.createElement('img');
    el.className='summary-hero-img';
    el.alt=destName||'';
    el.addEventListener('error',()=>{ el.remove(); hero.classList.add('summary-hero-fallback'); });
    hero.insertBefore(el, hero.firstChild);
    hero.classList.remove('summary-hero-fallback');
  }
  if((el.getAttribute('src')||'')!==img) el.src=img;
  const mast=document.querySelector('[data-testid="trip-masthead"] .trip-masthead-thumb');
  if(mast && mast.tagName!=='IMG'){
    const mi=document.createElement('img'); mi.className='trip-masthead-thumb'; mi.src=img; mi.alt='';
    mast.replaceWith(mi);
  }
  return true;
}
function _patchSummaryBookingMedia(){
  let changed=false;
  const rd=window.TripStore?TripStore.getResults():{destinations:S.destinations,flights:S.flights,hotels:S.hotels,carRentals:S.carRentals,attractions:S.attractions};
  const sd=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  const setLogo=(kind,src,alt,fit)=>{
    if(!src) return;
    const card=document.querySelector(`.booking-card[data-booking-card="${kind}"]`);
    if(!card) return;
    const logo=card.querySelector('.booking-logo'); if(!logo) return;
    let im=logo.querySelector('img');
    if(im && (im.getAttribute('src')||'')===src) return;
    if(!im){
      logo.innerHTML='';
      im=document.createElement('img');
      im.alt=alt||'';
      im.style.cssText=`width:100%;height:100%;object-fit:${fit||'cover'}`;
      im.addEventListener('error',()=>{ im.style.display='none'; });
      logo.appendChild(im);
    }
    im.src=src; changed=true;
  };
  const fl=sd.flight!=null?rd.flights[sd.flight]:null;
  if(fl && S.flightImages && S.flightImages[fl.airline]) setLogo('flight', S.flightImages[fl.airline], fl.airline||'Flight', 'contain');
  const ht=sd.hotel!=null?rd.hotels[sd.hotel]:null;
  if(ht && S.hotelImages && S.hotelImages[ht.name]) setLogo('hotel', S.hotelImages[ht.name], ht.name||'Hotel', 'cover');
  const car=sd.car!=null?rd.carRentals[sd.car]:null;
  const ck=car?`${car.company||''} ${car.model||''}`.trim():'';
  if(car && S.carImages && S.carImages[ck]) setLogo('car', S.carImages[ck], ck||'Car rental', 'cover');
  const attrs=(sd.attractions||[]).map(i=>rd.attractions[i]).filter(Boolean);
  if(attrs.length && S.attractionImages){
    const setAttr=(el,name,src)=>{
      if(!el||!src) return;
      if(el.tagName==='IMG'){ if((el.getAttribute('src')||'')!==src){ el.src=src; changed=true; } return; }
      const im=document.createElement('img');
      im.alt=name; im.title=name; im.src=src;
      im.addEventListener('error',()=>{ im.style.display='none'; });
      if(el.style.width==='48px') im.style.cssText='width:48px;height:48px;object-fit:cover;border-radius:8px;flex-shrink:0';
      el.replaceWith(im); changed=true;
    };
    attrs.forEach(a=>{
      const src=S.attractionImages[a.name]; if(!src) return;
      document.querySelectorAll('[data-attr-thumb]').forEach(el=>{ if(el.getAttribute('data-attr-thumb')===a.name) setAttr(el,a.name,src); });
    });
  }
  return changed;
}
function _patchSummaryInfoCards(){
  const host=document.querySelector('.summary-info-grid');
  if(!host) return false;
  const cards=[renderDualClock(),renderWeatherCard(),renderCurrencyCard(),typeof renderBeforeYouGoCard==="function"?renderBeforeYouGoCard():""].filter(Boolean);
  if(!cards.length) return false;
  host.innerHTML=cards.join("");
  if(typeof startLocalTime==="function") startLocalTime();
  return true;
}

function _skipCard(ico,label,msg,step,cta){
  return `<div class="booking-skip">
    <div class="booking-eyebrow">${icon(ico)} ${esc(label)}</div>
    <div class="skip-title">Not included</div>
    <div class="muted" style="font-size:13px;line-height:1.5">${esc(msg)}</div>
    <button type="button" class="btn small booking-edit" onclick="setPhase(${step})">${icon("plus")} ${esc(cta)}</button>
  </div>`;
}

function renderTradeoffPanelHtml(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  return `<div class="card edit-inline-card" id="tradeoffPanel" data-testid="tradeoff-panel">
    <div class="review-head">
      <div class="review-head-text">
        <div class="review-title">${icon("exchange")} ${esc(_u(t("summary.tradeoffs","Tradeoffs")))}</div>
        <div class="muted review-sub">${esc(_u("Compare tradeoffs before choosing."))}</div>
      </div>
    </div>
    <div id="tradeoffInlineContent" class="decision-inline decision-modal" data-testid="decision-inline">${typeof window.renderTradeoffInlineBody==="function"?window.renderTradeoffInlineBody():""}</div>
  </div>`;
}
function renderPlanStylesPanelHtml(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  setTimeout(()=>{ if(typeof window.ensurePlanStylesInline==="function") window.ensurePlanStylesInline(); }, 0);
  return `<div class="card edit-inline-card" id="planStylesPanel" data-testid="plan-styles-panel">
    <div class="review-head">
      <div class="review-head-text">
        <div class="review-title">${icon("sparkles")} ${esc(t("summary.planStyles","Plan styles"))}</div>
        <div class="muted review-sub">${esc(t("work.desc.planStyles","Choose a ready style for this trip — Value, Balanced or Experience."))}</div>
      </div>
    </div>
    <div id="planStylesInlineContent" class="insights-inline" data-testid="plan-styles-inline"></div>
  </div>`;
}
function renderSpendingPanelHtml(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  setTimeout(()=>{ if(document.getElementById('spendInlineContent') && typeof window.loadSpendData==="function") window.loadSpendData(); }, 0);
  return `<div class="card edit-inline-card" id="spendingPanel" data-testid="spending-panel">
    <div class="review-head">
      <div class="review-head-text">
        <div class="review-title">${icon("wallet")} ${esc(t("summary.spending","Spending"))}</div>
        <div class="muted review-sub">${esc(t("tools.spendDesc","Log real costs and see what is left for the trip."))}</div>
      </div>
    </div>
    <div id="spendInlineContent" class="spend-inline" data-testid="spend-inline">${typeof window.renderSpendInlineBody==="function"?window.renderSpendInlineBody():""}</div>
  </div>`;
}
function renderMulticityPanelHtml(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  setTimeout(()=>{ if(typeof window.ensureMulticityInline==="function") window.ensureMulticityInline(); }, 0);
  return `<div class="card edit-inline-card" id="multicityPanel" data-testid="multicity-panel">
    <div class="review-head">
      <div class="review-head-text">
        <div class="review-title">${icon("compass")} ${esc(t("summary.multicity","Multi-city plan"))}</div>
        <div class="muted review-sub">${esc(t("tools.multicityDesc","Sketch an open-jaw or one-way route with estimates."))}</div>
      </div>
    </div>
    <div id="multicityInlineContent" class="multicity-inline" data-testid="multicity-inline"></div>
  </div>`;
}
function renderEditPanelHtml(tool){
  switch(tool){
    case "change": return typeof renderReplanBar === "function" ? renderReplanBar() : "";
    case "check": return typeof renderReviewBoard === "function" ? renderReviewBoard() : "";
    case "arena": return typeof renderArenaPanel === "function" ? renderArenaPanel() : "";
    case "multicity": return renderMulticityPanelHtml();
    case "bookings":
      return [
        typeof renderBookingInboxCard === "function" ? renderBookingInboxCard() : "",
        typeof renderQuotePanel === "function" ? renderQuotePanel() : "",
        typeof renderBookingHandoffsPanel === "function" ? renderBookingHandoffsPanel() : ""
      ].filter(Boolean).join("");
    case "today": return typeof renderLiveTripCard === "function" ? renderLiveTripCard() : "";
    case "spending": return renderSpendingPanelHtml();
    case "offline": return typeof renderCalendarSyncPanel === "function" ? renderCalendarSyncPanel() : (typeof renderOfflineCalendarPanel === "function" ? renderOfflineCalendarPanel() : "");
    case "styles": return renderPlanStylesPanelHtml();
    default: return "";
  }
}
if (typeof window !== "undefined") window.renderEditPanelHtml = renderEditPanelHtml;
function renderSummary(){
  const rd=window.TripStore?TripStore.getResults():{destinations:S.destinations,flights:S.flights,hotels:S.hotels,carRentals:S.carRentals,attractions:S.attractions,skipped:{flights:S.flightsSkipped,hotels:S.hotelsSkipped,car:S.carSkipped,attractions:S.attractionsSkipped}};
  const sd=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  const inputBudget=window.TripStore?TripStore.getInput().budget:S.budget;
  const dest=rd.destinations[sd.destination];
  const fl=sd.flight!=null?rd.flights[sd.flight]:null;
  const ht=sd.hotel!=null?rd.hotels[sd.hotel]:null;
  const cr=(sd.car!=null&&sd.car>=0)?rd.carRentals[sd.car]:null;
  const flightSkipped=!!rd.skipped.flights;
  const hotelSkipped=!!rd.skipped.hotels;
  const carSkipped=!!rd.skipped.car;
  const attractionsSkipped=!!rd.skipped.attractions;
  const b=computeBudget();
  const nn=b.nights, nd=b.days, tv=b.travelers;
  const selAttrObjs=sd.attractions.map(i=>rd.attractions[i]).filter(Boolean);

  if(fl&&rd.flights.some(f=>f.airline&&!(f.airline in S.flightImages))) setTimeout(()=>{if(typeof fetchFlightImages==='function')fetchFlightImages();},0);

  /* ── Flight card ── */
  const flightCard=flightSkipped
    ? _skipCard("plane","Flights","Arranging flights independently.",4,"Add flights")
    : _expandCard("flight",`
      <div class="booking-eyebrow-row"><div class="booking-eyebrow">${icon("plane")} Flights</div>${_lockToggleHtml("flight", "flights")}</div>
      <div class="booking-main">
        <div class="booking-logo">
          ${fl&&S.flightImages[fl.airline]
            ?`<img src="${esc(S.flightImages[fl.airline])}" alt="${esc(fl.airline || 'Flight')}" style="width:100%;height:100%;object-fit:contain" onerror="this.style.display='none'">`
            :icon("plane")}
        </div>
        <div style="min-width:0">
          <div class="booking-title">${esc(fl?.airline||"Flight")}</div>
          <div class="muted" style="font-size:12px">${esc(fl?.route||"No flight selected")}</div>
          ${fl?.confirmedCode?`<div class="booking-confirmed">Confirmed · ${esc(fl.confirmedCode)}</div>`:""}
        </div>
      </div>
      <div class="booking-price">${fmtMoney(b.flights)}</div>
      <div class="muted booking-calc">${fl?`${fmtMoney(fl.price)} × ${plural(tv,"traveler")}`:"Not selected"}</div>
      ${!fl?`<button type="button" class="btn small booking-edit" onclick="setPhase(4)">${icon("search")} Choose a flight</button>`:""}`,
      fl?`<div class="detail-label">${icon("plane")} Outbound</div>
      <div class="detail-grid">
        <div><span class="muted">Departs</span><br><strong>${esc(fl.departTime)}</strong></div>
        <div><span class="muted">Arrives</span><br><strong>${esc(fl.arriveTime)}</strong></div>
        <div><span class="muted">Duration</span><br>${esc(fl.duration)}</div>
        <div><span class="muted">Stops</span><br>${fl.stops===0?"Direct":esc(plural(fl.stops,"stop"))}</div>
        <div><span class="muted">Class</span><br>${esc(fl.class)}</div>
        <div><span class="muted">Per person</span><br>${fmtMoney(fl.price)}</div>
      </div>
      ${fl.returnDepartTime?`
      <div class="detail-label">${icon("refresh")} Return</div>
      <div class="detail-grid">
        <div><span class="muted">Route</span><br>${esc(fl.returnRoute||fl.route||'')}</div>
        <div><span class="muted">Duration</span><br>${esc(fl.returnDuration||fl.duration||'')}</div>
        <div><span class="muted">Departs</span><br><strong>${esc(fl.returnDepartTime)}</strong></div>
        <div><span class="muted">Arrives</span><br><strong>${esc(fl.returnArriveTime||'')}</strong></div>
      </div>`:''}
      ${fl.pros?`<div class="detail-tip">${icon("lightning")} ${esc(fl.pros)}</div>`:""}
      <button type="button" class="btn small booking-edit" onclick="setPhase(4)">${icon("refresh")} Change flight</button>`:"<span class='muted'>No flight selected</span>"
    );

  /* ── Hotel card ── */
  const hotelCard=hotelSkipped
    ? _skipCard("bed","Hotels","Arranging accommodation independently.",5,"Add hotels")
    : _expandCard("hotel",`
      <div class="booking-eyebrow-row"><div class="booking-eyebrow">${icon("bed")} Hotel</div>${_lockToggleHtml("hotel", "hotel")}</div>
      <div class="booking-main">
        <div class="booking-logo booking-logo-photo">
          ${ht&&S.hotelImages&&S.hotelImages[ht.name]
            ?`<img src="${esc(S.hotelImages[ht.name])}" alt="${esc(ht.name || 'Hotel')}" style="width:100%;height:100%;object-fit:cover" onerror="this.style.display='none'">`
            :icon("bed")}
        </div>
        <div style="min-width:0">
          <div class="booking-title">${esc(ht?.name||"Hotel")}</div>
          <div class="muted" style="font-size:12px">${esc(ht?.neighborhood||"No hotel selected")}</div>
          ${ht?.confirmedCode?`<div class="booking-confirmed">Confirmed · ${esc(ht.confirmedCode)}</div>`:""}
        </div>
      </div>
      <div class="booking-price">${fmtMoney(b.hotels)}</div>
      <div class="muted booking-calc">${ht?`${fmtMoney(ht.pricePerNight)}/night × ${plural(nn,"night")}`:"Not selected"}</div>
      ${!ht?`<button type="button" class="btn small booking-edit" onclick="setPhase(5)">${icon("search")} Choose a hotel</button>`:""}`,
      ht?`<div class="detail-list">
        <div><span class="muted">Type</span> ${esc(ht.type)}</div>
        <div><span class="muted">Rating</span> ${"★".repeat(Math.round(ht.rating))}${"☆".repeat(5-Math.round(ht.rating))}</div>
        <div class="muted" style="line-height:1.5">${esc(ht.description)}</div>
        <div>${(ht.amenities||[]).map(a=>`<span class="chip">${esc(a)}</span>`).join("")}</div>
      </div>
      <div class="muted detail-stay">${icon("calendar")} ${esc(fmtDate(inputBudget.dateFrom))} → ${esc(fmtDate(inputBudget.dateTo))} · ${plural(nn,"night")}</div>
      <button type="button" class="btn small booking-edit" onclick="setPhase(5)">${icon("refresh")} ${esc(t("summary.changeHotel","Change hotel"))}</button>`:"<span class='muted'>${esc(t('summary.noHotel','No hotel selected'))}</span>"
    );

  /* ── Car rental card ── */
  const _crKey=cr?`${cr.company} ${cr.model}`:'';
  const carCard=carSkipped
    ? _skipCard("car","Car rental","Using public transport, taxis or other means instead.",6,"Add car rental")
    : (!cr
      ? _skipCard("car","Car rental","No rental car selected.",6,"Browse car rentals")
      : _expandCard("car",`
        <div class="booking-eyebrow-row"><div class="booking-eyebrow">${icon("car")} Car rental</div>${_lockToggleHtml("car", "car rental")}</div>
        <div class="booking-main">
          <div class="booking-logo booking-logo-photo">
            ${S.carImages&&S.carImages[_crKey]
              ?`<img src="${esc(S.carImages[_crKey])}" alt="${esc(((cr.company||'')+' '+(cr.model||'')).trim()||'Car rental')}" style="width:100%;height:100%;object-fit:cover" onerror="this.style.display='none'">`
              :icon("car")}
          </div>
          <div style="min-width:0">
            <div class="booking-title">${esc(cr.company)} – ${esc(cr.model)}</div>
            <div class="muted" style="font-size:12px">${esc(cr.carType)} · ${esc(cr.transmission)}</div>
          </div>
        </div>
        <div class="booking-price">${fmtMoney(b.car)}</div>
        <div class="muted booking-calc">${fmtMoney(cr.pricePerDay)}/day × ${plural(nd,"day")}</div>`,
        `<div class="detail-list">
          <div><span class="muted">Transmission</span> ${esc(cr.transmission)}</div>
          <div><span class="muted">Rating</span> ${"★".repeat(Math.round(cr.rating))}${"☆".repeat(5-Math.round(cr.rating))}</div>
          <div><span class="muted">Pickup</span> ${icon("compass")} ${esc(cr.pickupLocation)}</div>
          <div>${(cr.features||[]).map(f=>`<span class="chip">${esc(f)}</span>`).join("")}</div>
        </div>
        <button type="button" class="btn small booking-edit" onclick="setPhase(6)">${icon("refresh")} Change car</button>`
      ));

  /* ── Attractions card ── */
  const actDetail=selAttrObjs.length
    ? selAttrObjs.map(a=>{
        const aImg=S.attractionImages&&S.attractionImages[a.name];
        const thumb=aImg?`<img src="${esc(aImg)}" alt="${esc(a.name || 'Activity')}" data-attr-thumb="${esc(a.name)}" style="width:48px;height:48px;object-fit:cover;border-radius:8px;flex-shrink:0" onerror="this.style.display='none'">`
          :`<span class="attr-thumb-fallback" data-attr-thumb="${esc(a.name)}" style="width:48px;height:48px">${icon("ticket")}</span>`;
        const linkHtml=a.url?`<a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer" class="learn-more" onclick="event.stopPropagation()">${icon("external")} Learn more</a>`:'';
        return `<div class="attr-detail-row">
          ${thumb}
          <div style="flex:1;min-width:0">
            <div style="font-weight:600">${esc(a.name)}</div>
            <div class="muted" style="font-size:12px">${esc(a.type)} · ${esc(a.duration)}</div>
            <div class="muted" style="font-size:12px;font-style:italic">${icon("lightning")} ${esc(a.tips)}</div>
            ${linkHtml}
          </div>
          <div style="white-space:nowrap;color:var(--accent-soft);font-weight:700">${a.estimatedCost===0?"Free":fmtMoney(a.estimatedCost)}</div>
        </div>`;}).join("")+`<button type="button" class="btn small booking-edit" onclick="setPhase(7)">${icon("refresh")} Change attractions</button>`
    : `<span class="muted">No attractions selected</span>`;
  const actCard=attractionsSkipped
    ? _skipCard("ticket","Attractions","General activities will fill your days instead of specific tickets.",7,"Browse attractions")
    : _expandCard("activities",`
      <div class="booking-eyebrow">${icon("ticket")} Attractions</div>
      <div class="booking-title" style="margin-top:2px">${plural(selAttrObjs.length,"attraction")}</div>
      ${selAttrObjs.length?`<div class="attr-thumbs">
        ${selAttrObjs.slice(0,4).map(a=>{
          const aImg=S.attractionImages&&S.attractionImages[a.name];
          return aImg
            ?`<img src="${esc(aImg)}" alt="${esc(a.name)}" title="${esc(a.name)}" data-attr-thumb="${esc(a.name)}" onerror="this.style.display='none'">`
            :`<span class="attr-thumb-fallback" title="${esc(a.name)}" data-attr-thumb="${esc(a.name)}">${icon("ticket")}</span>`;
        }).join('')}
        ${selAttrObjs.length>4?`<span class="attr-more">+${selAttrObjs.length-4}</span>`:''}
      </div>`:""}
      <div class="booking-price">${fmtMoney(b.attractions)}</div>
      <div class="muted booking-calc">${selAttrObjs.length?`Tickets for ${plural(tv,"traveler")} · on-site costs shown in the itinerary`:"No attractions selected yet"}</div>
      ${!selAttrObjs.length?`<button type="button" class="btn small booking-edit" onclick="setPhase(7)">${icon("search")} Choose attractions</button>`:""}`,
      actDetail
    );

  /* ── Info cards ── */
  const infoCards=[renderDualClock(),renderWeatherCard(),renderCurrencyCard(),typeof renderBeforeYouGoCard==="function"?renderBeforeYouGoCard():""].filter(Boolean);
  const infoGrid=infoCards.length?`<div class="summary-info-grid">${infoCards.join("")}</div>`:"";

  /* ── Sample conversion CTA / planned card ── */
  const plannedCard=renderPlannedCard();

  /* ── Itinerary section ── */
  const summaryItinerary=window.TripStore?TripStore.getItinerary():S.itinerary;
  const summaryItinView=window.TripStore?TripStore.getResults().itineraryView:S.itineraryView;
  const itinSection=summaryItinerary?(()=>{
    const isTL=summaryItinView==='timeline';
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    const dayLegend=`<div class="itin-legend">
      ${(summaryItinerary.days||[]).map((d,di)=>`<span class="itin-legend-item"><span class="itin-legend-dot" style="background:${_DAY_COLORS[di%_DAY_COLORS.length]}"></span>${esc(_u("Day"))} ${esc(d.day)}</span>`).join('')}
      <span class="itin-legend-note">${esc(_u("Tap a row to see it on the map"))}</span>
    </div>`;
    return `<section class="card itinerary-card summary-itin" id="sm-itinerary" aria-labelledby="summaryItinTitle">
      <div class="card-head">
        <h3 class="section-title" id="summaryItinTitle">${icon("calendar")} ${esc(_u("Daily itinerary"))}</h3>
        <div class="view-toggle itinerary-view-toggle" role="group" aria-label="${esc(_u("Itinerary view"))}">
          <button type="button" class="trip-btn${!isTL?' active':''}" aria-pressed="${!isTL}" onclick="setItineraryView('list')">${icon("list")} ${esc(_u("List"))}</button>
          <button type="button" class="trip-btn${isTL?' active':''}" aria-pressed="${isTL}" onclick="setItineraryView('timeline')">${icon("timeline")} ${esc(_u("Timeline"))}</button>
        </div>
      </div>
      ${!isTL?dayLegend:''}
      ${isTL?renderItineraryTimeline(true):renderItineraryDaysList({clickable:true,collapsible:(typeof window!=="undefined" && window.matchMedia && window.matchMedia("(max-width: 820px)").matches)})}
    </section>`;})():"";

  const view = S._summaryView === "manage" ? "manage" : "overview";
  const _eu=s=>typeof uiText==="function"?uiText(s):s;
  const editToolIds=["change","check","styles","arena","multicity","bookings","today","spending","offline"];
  const editTool=editToolIds.includes(S._editTool)?S._editTool:"change";
  const editPanel=(id,html)=>`<section class="edit-panel" data-edit-panel="${id}" ${editTool===id?"":"hidden"}>${html}</section>`;
  const editTripLabel=dest?`${dest.name}${dest.country?`, ${dest.country}`:""}`:t("summary.editTrip","Edit trip");
  const editDates=(inputBudget.dateFrom&&inputBudget.dateTo)?`${fmtDate(inputBudget.dateFrom)} – ${fmtDate(inputBudget.dateTo)}`:"";
  const isWork=view==="manage";
  const mastImg=S.destHeroImage||(dest&&S.destImages&&S.destImages[dest.name])||"";
  const mastCountry=dest&&dest.country?(typeof uiText==="function"?uiText(dest.country):dest.country):"";
  const mastTitle=typeof tripDisplayTitle==="function"?tripDisplayTitle(dest):(dest?`${dest.name}${mastCountry?`, ${mastCountry}`:""}`:((S.itinerary&&S.itinerary.title)||t("stage.trip","Your trip")));
  const mastTravelers=tv?(typeof _ctxTravelers==="function"?_ctxTravelers(tv,t):plural(tv,t("trip.traveler","traveler"),t("trip.travelers","travelers"))):"";
  const mastSub=[editDates,mastTravelers].filter(Boolean).join(" · ");
  const masthead=`<div class="trip-masthead" id="tripMasthead" data-testid="trip-masthead">
    <div class="trip-masthead-id">
      ${mastImg?`<img class="trip-masthead-thumb" src="${esc(mastImg)}" alt="">`:`<span class="trip-masthead-thumb" aria-hidden="true">${esc(String((dest&&dest.name)||"?").trim().slice(0,1).toUpperCase())}</span>`}
      <div class="trip-masthead-text"><div class="trip-masthead-title">${esc(mastTitle)}</div><div class="trip-masthead-sub">${esc(mastSub)}</div></div>
    </div>
    <div class="trip-mode-switch" role="group" aria-label="${esc(t("trip.view","View trip"))} / ${esc(t("trip.work","Work on trip"))}">
      <button type="button" id="tripModeView" class="trip-mode-btn${isWork?"":" active"}" aria-pressed="${isWork?"false":"true"}" onclick="setSummaryView('overview')">${icon("eye")} ${esc(t("trip.view","View trip"))}</button>
      <button type="button" id="tripModeWork" class="trip-mode-btn${isWork?" active":""}" aria-pressed="${isWork?"true":"false"}" onclick="setSummaryView('manage')">${icon("settings")} ${esc(t("trip.work","Work on trip"))}</button>
    </div>
  </div>`;
  const overviewHtml = `<div class="summary-overview" id="summaryOverview" role="region" aria-label="${esc(t("summary.overview","Your trip"))}">
    <nav class="summary-nav" aria-label="Your trip sections">
      <a class="summary-nav-link" href="#sm-map">${icon("map")} ${esc(t("summary.map","Map"))}</a>
      <a class="summary-nav-link" href="#sm-itinerary">${icon("calendar")} ${esc(t("summary.itinerary","Itinerary"))}</a>
      <a class="summary-nav-link" href="#sm-budget">${icon("wallet")} ${esc(t("summary.budget","Budget"))}</a>
      <a class="summary-nav-link" href="#sm-extras">${icon("info")} ${esc(t("summary.goodToKnow","Good to know"))}</a>
      <a class="summary-nav-link summary-nav-bookings" href="#sm-bookings">${icon("book")} ${esc(t("summary.bookings","Bookings"))}</a>
    </nav>
    <div id="summaryHealthAlerts" data-testid="summary-health-alerts-host">${typeof renderSummaryHealthAlerts==="function"?renderSummaryHealthAlerts():""}</div>
    <div id="summaryGlance" data-testid="summary-glance-host">${typeof renderSummaryGlance==="function"?renderSummaryGlance():""}</div>
    <div class="summary-grid">
      <div class="summary-main">
        ${renderMapCard()}
        ${itinSection}
      </div>
      <aside class="summary-rail" aria-label="Budget and bookings">
        ${renderDonutChart()}
        ${renderTripHealthScore()}
        <section class="rail-bookings" id="sm-bookings" aria-label="Bookings">
          <h3 class="section-title">${icon("book")} ${esc(t("summary.yourBookings","Your bookings"))}</h3>
          <div class="card booking-card" data-booking-card="flight">${flightCard}</div>
          <div class="card booking-card" data-booking-card="hotel">${hotelCard}</div>
          <div class="card booking-card" data-booking-card="car">${carCard}</div>
          <div class="card booking-card" data-booking-card="activities">${actCard}</div>
        </section>
      </aside>
      <section class="summary-extras" id="sm-extras">
        <h3 class="section-title">${icon("info")} ${esc(t("summary.goodToKnow","Good to know"))}</h3>
        ${infoGrid}
        ${renderLocalPhrasesCard()}
        ${plannedCard}
      </section>
    </div>
  </div>`;
  const _mobWork = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(max-width: 820px)").matches;
  const _wizardCard = `<div class="wizard-return-card" data-testid="wizard-return-card">
      <button type="button" class="wizard-return-row" id="openTripWizardBtn" onclick="openTripWizard()">
        <span class="wizard-return-ico" aria-hidden="true">${icon("edit")}</span>
        <span class="wizard-return-text">
          <strong>${esc(t("trip.wizardTitle","Trip details"))}</strong>
          <span class="muted">${esc(t("trip.wizardHint","Travelers \u00b7 Dates \u00b7 Budget \u00b7 Preferences"))}</span>
        </span>
        <span class="wizard-return-chev" aria-hidden="true">${icon("chevron")}</span>
      </button>
    </div>`;
  const _workOpen = !!S._workToolOpen;
  let manageHtml;
  if (_mobWork && !_workOpen) {
    manageHtml = `<section class="summary-manage work-hub" id="summaryManage" data-testid="summary-manage" aria-labelledby="summaryManageTitle">
    <h1 class="sr-only" id="summaryManageTitle" tabindex="-1">${esc(t("trip.workTitle","Work on your trip"))}</h1>
    ${_wizardCard}
    ${renderWorkRail()}
  </section>`;
  } else if (_mobWork && _workOpen) {
    const meta = (typeof _workToolMeta === "function" ? _workToolMeta(t) : []).find(x => x.id === editTool) || { label: t("summary.changeTrip","Make changes"), ico: "edit" };
    manageHtml = `<section class="summary-manage work-tool-view" id="summaryManage" data-testid="summary-manage" aria-labelledby="summaryManageTitle">
    <h1 class="sr-only" id="summaryManageTitle" tabindex="-1">${esc(meta.label)}</h1>
    <div class="work-tool-shell" id="summaryTools" data-testid="edit-workspace">
      <div class="work-tool-top">
        <button type="button" class="work-tool-back" onclick="closeEditTool()">&larr; ${esc(t("work.back","Back"))}</button>
        <div class="work-tool-title">${icon(meta.ico)} <span>${esc(meta.label)}</span></div>
      </div>
      <div class="edit-panel-col" id="editPanelHost" aria-live="polite">
        ${editPanel(editTool, renderEditPanelHtml(editTool))}
      </div>
    </div>
  </section>`;
  } else {
    manageHtml = `<section class="summary-manage" id="summaryManage" data-testid="summary-manage" aria-labelledby="summaryManageTitle">
    <h1 class="sr-only" id="summaryManageTitle" tabindex="-1">${esc(t("trip.workTitle","Work on your trip"))}</h1>
    ${_wizardCard}
    <div class="work-layout" id="summaryTools" data-testid="edit-workspace">
      ${renderWorkRail()}
      <div class="edit-panel-col" id="editPanelHost" aria-live="polite">
        ${editPanel(editTool,renderEditPanelHtml(editTool))}
      </div>
    </div>
  </section>`;
  }
  if(view==="manage"){
    return `<div class="summary-dash is-manage">
  <div class="trip-masthead-band">${masthead}</div>
  <div class="summary-body work-body">
    ${manageHtml}
    ${renderSummaryFooter()}
  </div>
</div>`;
  }
  return `<div class="summary-dash">
  <div class="trip-masthead-band">${masthead}</div>
  <div class="summary-body">
    ${renderSummaryHero()+overviewHtml}
    ${renderSummaryFooter()}
  </div>
</div>`;
}

function renderPlannedCard(){
  const log=S.agentEventLog||[];
  const modeLine=S.serverMode==="sample"
    ? "Instant Preview sample - no AI model was used."
    : `${modeDisplay(S.serverMode)} planned this trip step by step.`;
  const rows=log.length?log.slice(-24).map(e=>{
    const ic=ICONS[e.icon]?icon(e.icon):`<span class="event-emoji">${esc(e.icon)}</span>`;
    return `<div class="planned-row"><span class="planned-ico">${ic}</span><span class="planned-text">${esc(e.text)}</span><span class="planned-time">${esc(e.time)}</span></div>`;
  }).join(""):"";
  return `<details class="card planned-card">
    <summary class="planned-summary">
      <span class="section-title">${icon("bot")} How this trip was planned</span>
      <span class="accordion-meta">${log.length?plural(log.length,"step"):"Details"} ${icon("chevron")}</span>
    </summary>
    <div class="planned-body">
      <div class="muted" style="font-size:12.5px;line-height:1.45">${esc(modeLine)}</div>
      ${rows?`<div class="planned-log" style="margin-top:8px">${rows}</div>`:""}
    </div>
  </details>`;
}

function renderSummaryFooter(){
  const isSample=S.serverMode==="sample";
  return `<footer class="summary-footer">
    <div class="footer-credit">
      ${isSample
        ? `<span>${icon("sparkles")} <strong>Instant Preview</strong> — this is a pre-built sample trip; no AI model was used.</span>`
        : `<span>${icon("bot")} Planned with AI agents · ${esc(modeDisplay(S.serverMode))}</span>`}
    </div>
  </footer>`;
}
function _workToolMeta(t){
  return [
    { id:"change", ico:"edit", group:"plan", label:t("summary.changeTrip","Make changes"), desc:t("work.short.change","Ask AI to adjust the trip") },
    { id:"check", ico:"check", group:"plan", label:t("summary.checkTrip","Trip check"), desc:t("work.short.check","Find issues and apply safe fixes") },
    { id:"styles", ico:"sparkles", group:"plan", label:t("summary.planStyles","Trip style"), desc:t("work.short.styles","Value, balanced or experience") },
    { id:"arena", ico:"lightning", group:"plan", label:t("summary.planArena","Compare planners"), desc:t("work.short.arena","Quick vs Deep side by side") },
    { id:"multicity", ico:"compass", group:"plan", label:t("summary.multicity","Multi-city"), desc:t("work.short.multicity","Add another stop to the route") },
    { id:"bookings", ico:"ticket", group:"manage", label:t("summary.bookingInbox","Bookings & prices"), desc:t("work.short.bookings","Reservations and price checks") },
    { id:"today", ico:"clock", group:"manage", label:t("summary.todayWatch","Today & alerts"), desc:t("work.short.today","What's next and Trip Watch") },
    { id:"spending", ico:"wallet", group:"manage", label:t("summary.spending","Spending"), desc:t("work.short.spending","Track real costs") },
    { id:"offline", ico:"refresh", group:"manage", label:t("summary.calendarSync","Calendar sync"), desc:t("work.short.calendar","Sync bookings with your calendar") },
  ];
}
function renderWorkRail(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const isMobile=typeof window!=="undefined"&&window.matchMedia&&window.matchMedia("(max-width:820px)").matches;
  const meta=_workToolMeta(t);
  if(isMobile){
    const row=(it)=>`<button type="button" class="summary-tool-btn edit-tool-btn work-hub-row" data-edit-tool="${it.id}" onclick="openEditTool('${it.id}')">
      <span class="edit-tool-icon" aria-hidden="true">${icon(it.ico)}</span>
      <span class="edit-tool-text"><span class="edit-tool-label">${esc(it.label)}</span><span class="edit-tool-desc">${esc(it.desc)}</span></span>
      <span class="work-hub-chev" aria-hidden="true">${icon("chevron")}</span>
    </button>`;
    const grp=(title,group)=>`<div class="work-hub-section-title">${esc(title)}</div><div class="work-hub-card">${meta.filter(x=>x.group===group).map(row).join("")}</div>`;
    return `<div class="work-rail work-rail-mobile work-hub-rail">
      <div class="edit-tool-list work-hub-list" id="summaryToolsStrip" data-testid="summary-tools-strip" role="group" aria-label="${esc(t("trip.workTitle","Work on your trip"))}">
        ${grp(t("work.groupPlan","Plan"),"plan")}
        ${grp(t("work.groupManage","Manage trip"),"manage")}
      </div>
    </div>`;
  }
  const editTool=["change","check","styles","arena","multicity","bookings","today","spending","offline"].includes(S._editTool)?S._editTool:"change";
  const btn=(it)=>{
    const on=editTool===it.id;
    return `<button type="button" class="summary-tool-btn edit-tool-btn${on?" active":""}" data-edit-tool="${it.id}" aria-pressed="${on?"true":"false"}" onclick="setEditTool('${it.id}',{focus:true})" title="${esc(it.desc)}">
      <span class="edit-tool-icon" aria-hidden="true">${icon(it.ico)}</span>
      <span class="edit-tool-text"><span class="edit-tool-label">${esc(it.label)}</span><span class="edit-tool-desc">${esc(it.desc)}</span></span>
    </button>`;
  };
  const gbtn=(id)=>btn(meta.find(x=>x.id===id));
  const group=(id,title,html)=>`<details class="edit-tool-group" data-tool-group="${id}" open>
      <summary class="edit-tool-group-title">${esc(title)}</summary>
      <div class="edit-tool-group-btns">${html}</div>
    </details>`;
  return `<div class="work-rail">
    <div class="edit-tool-list" id="summaryToolsStrip" data-testid="summary-tools-strip" role="group" aria-label="${esc(t("trip.workTitle","Work on your trip"))}">
      ${group("plan",t("work.groupPlan","Plan"),gbtn("change")+gbtn("check")+gbtn("styles")+gbtn("arena")+gbtn("multicity"))}
      ${group("book",t("work.groupBook","Book"),gbtn("bookings"))}
      ${group("day",t("work.groupDay","On the day"),gbtn("today")+gbtn("spending")+gbtn("offline"))}
    </div>
  </div>`;
}
function _syncWorkRailAccordion(){
  const rail=document.querySelector(".work-rail");
  if(!rail) return;
  const active=rail.querySelector(".edit-tool-btn.active");
  if(active){
    const group=active.closest("details.edit-tool-group");
    if(group && !group.open) group.open=true;
  }
}
window.renderWorkRail=renderWorkRail;
window._syncWorkRailAccordion=_syncWorkRailAccordion;
let _summaryRailObs=null;
function renderSummaryRail(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const links=[
    ["sm-map","map",t("summary.map","Map")],
    ["sm-itinerary","calendar",t("summary.itinerary","Itinerary")],
    ["sm-budget","wallet",t("summary.budget","Budget")],
    ["sm-extras","info",t("summary.goodToKnow","Good to know")],
    ["sm-bookings","book",t("summary.bookings","Bookings")]
  ];
  return `<nav class="trip-section-rail" aria-label="${esc(t("summary.sections","Your trip sections"))}">
    ${links.map(([id,ico,label],i)=>`<a class="trip-section-link${i===0?" active":""}" href="#${id}" data-section="${id}"><span class="trip-section-ico" aria-hidden="true">${icon(ico)}</span><span>${esc(label)}</span></a>`).join("")}
  </nav>`;
}
function initSummaryRailSpy(){
  if(_summaryRailObs){ try{_summaryRailObs.disconnect();}catch(_){} _summaryRailObs=null; }
  const links=Array.from(document.querySelectorAll(".trip-section-link"));
  if(!links.length) return;
  if(typeof IntersectionObserver==="undefined") return;
  const map={};
  links.forEach(a=>{
    const id=a.getAttribute("data-section");
    const el=document.getElementById(id);
    if(el) map[id]=a;
  });
  try{
    _summaryRailObs=new IntersectionObserver(entries=>{
      entries.forEach(en=>{
        if(!en.isIntersecting) return;
        links.forEach(l=>l.classList.remove("active"));
        const a=map[en.target.id];
        if(a) a.classList.add("active");
      });
    },{rootMargin:"-18% 0px -62% 0px",threshold:0.01});
    Object.keys(map).forEach(id=>{ const el=document.getElementById(id); if(el) _summaryRailObs.observe(el); });
  }catch(_){}
}
window.renderSummaryRail=renderSummaryRail;
window.initSummaryRailSpy=initSummaryRailSpy;
