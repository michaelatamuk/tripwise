/* ── phase renderer overview / manage trip — Trip Command Center ───────────────────── */
function _expandCard(key,summaryHtml,detailHtml){
  const open=_expanded.has(key);
  return `${summaryHtml}
    <div class="expand-body${open?" open":""}" ${open?"":"hidden"}>${open?detailHtml:""}</div>
    <button type="button" class="expand-toggle" aria-expanded="${open?"true":"false"}" onclick="toggleExpand('${key}')">${open?"Hide details":"Show details"} ${icon("chevron",open?"chev-open":"")}</button>`;
}

function _skipCard(ico,label,msg,step,cta){
  return `<div class="booking-skip">
    <div class="booking-eyebrow">${icon(ico)} ${esc(label)}</div>
    <div class="skip-title">Not included</div>
    <div class="muted" style="font-size:13px;line-height:1.5">${esc(msg)}</div>
    <button type="button" class="btn small booking-edit" onclick="setPhase(${step})">${icon("plus")} ${esc(cta)}</button>
  </div>`;
}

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
        <div><span class="muted">Stops</span><br>${fl.stops===0?"Direct":`${esc(fl.stops)} stop(s)`}</div>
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
        const thumb=aImg?`<img src="${esc(aImg)}" alt="${esc(a.name || 'Activity')}" style="width:48px;height:48px;object-fit:cover;border-radius:8px;flex-shrink:0" onerror="this.style.display='none'">`
          :`<span class="attr-thumb-fallback" style="width:48px;height:48px">${icon("ticket")}</span>`;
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
            ?`<img src="${esc(aImg)}" alt="${esc(a.name)}" title="${esc(a.name)}" onerror="this.style.display='none'">`
            :`<span class="attr-thumb-fallback" title="${esc(a.name)}">${icon("ticket")}</span>`;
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
        <div class="view-toggle" role="group" aria-label="${esc(_u("Itinerary view"))}">
          <button type="button" class="trip-btn${!isTL?' active':''}" aria-pressed="${!isTL}" onclick="setItineraryView('list')">${icon("list")} ${esc(_u("List"))}</button>
          <button type="button" class="trip-btn${isTL?' active':''}" aria-pressed="${isTL}" onclick="setItineraryView('timeline')">${icon("timeline")} ${esc(_u("Timeline"))}</button>
        </div>
      </div>
      ${!isTL?dayLegend:''}
      ${isTL?renderItineraryTimeline(true):renderItineraryDaysList({clickable:true})}
    </section>`;})():"";

  const view = S._summaryView === "manage" ? "manage" : "overview";
  const viewTabs = `<div class="summary-view-tabs" role="tablist" aria-label="Trip views">
    <button type="button" role="tab" id="summaryTabOverview" class="summary-view-tab${view === "overview" ? " active" : ""}" aria-selected="${view === "overview"}" aria-controls="summaryOverview" onclick="setSummaryView('overview')">${icon("map")} ${esc(typeof i18nT==="function"?i18nT("summary.overview","Overview"):"Overview")}</button>
    <button type="button" role="tab" id="summaryTabManage" class="summary-view-tab${view === "manage" ? " active" : ""}" aria-selected="${view === "manage"}" aria-controls="summaryManage" onclick="setSummaryView('manage')">${icon("settings")} ${esc(typeof i18nT==="function"?i18nT("summary.manage","Manage trip"):"Manage trip")}</button>
  </div>`;
  const toolStrip = `<div class="summary-tools-strip" id="summaryToolsStrip" data-testid="summary-tools-strip">
    <span class="summary-tools-label">${esc(t("summary.tools","Trip tools"))}</span>
    <div class="summary-tools-btns">
      <button type="button" class="pill summary-tool-btn" onclick="openSummaryTools('replan')">${esc(t("summary.changeTrip","Change trip"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openSummaryTools('review')">${esc(t("summary.checkTrip","Check trip"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openSummaryTools('arena')">${esc(t("summary.planArena","Plan Arena"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openBookingInbox()">${esc(t("summary.bookingInbox","Booking Inbox"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openTodayModal()">${esc(t("summary.todayWatch","Today & Watch"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openTradeoffDemo()">${esc(t("summary.tradeoffs","Tradeoffs"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openInsightsModal()">${esc(t("summary.insights","Insights"))}</button>
      <button type="button" class="pill summary-tool-btn" onclick="openSummaryTools('tools')">${esc(t("summary.offlineSpend","Offline & Spend"))}</button>
    </div>
  </div>`;
  const overviewHtml = `<div class="summary-overview" id="summaryOverview" role="tabpanel" aria-labelledby="summaryTabOverview">
    <nav class="summary-nav" aria-label="Trip overview sections">
      <a class="summary-nav-link" href="#sm-map">${icon("map")} ${esc(t("summary.map","Map"))}</a>
      <a class="summary-nav-link" href="#sm-itinerary">${icon("calendar")} ${esc(t("summary.itinerary","Itinerary"))}</a>
      <a class="summary-nav-link" href="#sm-budget">${icon("wallet")} ${esc(t("summary.budget","Budget"))}</a>
      <a class="summary-nav-link" href="#sm-extras">${icon("info")} ${esc(t("summary.goodToKnow","Good to know"))}</a>
      <a class="summary-nav-link summary-nav-bookings" href="#sm-bookings">${icon("book")} ${esc(t("summary.bookings","Bookings"))}</a>
    </nav>
    <div class="summary-grid">
      <div class="summary-main">
        ${renderMapCard()}
        ${itinSection}
        <section class="summary-extras" id="sm-extras">
          <h3 class="section-title">${icon("info")} ${esc(t("summary.goodToKnow","Good to know"))}</h3>
          ${infoGrid}
          ${renderLocalPhrasesCard()}
          ${plannedCard}
        </section>
      </div>
      <aside class="summary-rail" aria-label="Budget and bookings">
        ${renderDonutChart()}
        ${renderTripHealthScore()}
        <section class="rail-bookings" id="sm-bookings" aria-label="Bookings">
          <h3 class="section-title">${icon("book")} ${esc(t("summary.yourBookings","Your bookings"))}</h3>
          <div class="card booking-card">${flightCard}</div>
          <div class="card booking-card">${hotelCard}</div>
          <div class="card booking-card">${carCard}</div>
          <div class="card booking-card">${actCard}</div>
        </section>
      </aside>
    </div>
  </div>`;
  const manageHtml = `<section class="summary-manage" id="summaryManage" data-testid="summary-manage" role="tabpanel" aria-labelledby="summaryTabManage">
    <div class="summary-manage-head">
      <div>
        <div class="summary-manage-title">${esc(typeof i18nT==="function"?i18nT("summary.manageTitle","Manage your trip"):"Manage your trip")}</div>
        <div class="muted summary-manage-sub">${esc(typeof i18nT==="function"?i18nT("summary.manageSub","Change plans, check the trip for problems, reconcile bookings and run the trip day to day. The Overview stays a clean view."):"Change plans, check the trip for problems, reconcile bookings and run the trip day to day. The Overview stays a clean view.")}</div>
      </div>
      <button type="button" class="btn small" id="summaryBackOverview" onclick="setSummaryView('overview')">${icon("eye")} ${esc(typeof i18nT==="function"?i18nT("summary.backOverview","Back to overview"):"Back to overview")}</button>
    </div>
    ${toolStrip}
    <div class="summary-tools-panel" id="summaryTools">
      <div class="summary-tools-panel-head">
        <span class="muted">Trip tools — change, review, compare, booking inbox, today &amp; offline</span>
      </div>
      ${typeof renderReplanBar === "function" ? renderReplanBar() : ""}
      ${typeof renderReviewBoard === "function" ? renderReviewBoard() : ""}
      ${typeof renderQuotePanel === "function" ? renderQuotePanel() : ""}
      ${typeof renderBookingHandoffsPanel === "function" ? renderBookingHandoffsPanel() : ""}
      ${typeof renderArenaPanel === "function" ? renderArenaPanel() : ""}
      ${typeof renderBookingInboxCard === "function" ? renderBookingInboxCard() : ""}
      ${typeof renderLiveTripCard === "function" ? renderLiveTripCard() : ""}
      ${typeof renderTripToolsCard === "function" ? renderTripToolsCard() : ""}
    </div>
  </section>`;
  return `<div class="summary-dash">
  ${renderSummaryHero()}
  ${viewTabs}
  ${view === "manage" ? manageHtml : overviewHtml}
  ${renderSummaryFooter()}
</div>`;
}

function renderPlannedCard(){
  const log=S.agentEventLog||[];
  const modeLine=S.serverMode==="sample"
    ? "Instant Preview loaded a pre-built sample plan — no AI model was called."
    : `${modeDisplay(S.serverMode)} planned this trip step by step.`;
  const rows=log.length?log.slice(-24).map(e=>{
    const ic=ICONS[e.icon]?icon(e.icon):`<span class="event-emoji">${esc(e.icon)}</span>`;
    return `<div class="planned-row"><span class="planned-ico">${ic}</span><span class="planned-text">${esc(e.text)}</span><span class="planned-time">${esc(e.time)}</span></div>`;
  }).join(""):`<div class="muted" style="font-size:13px">No activity log is stored for this saved trip.</div>`;
  return `<details class="card planned-card">
    <summary class="planned-summary">
      <span class="section-title">${icon("bot")} How this trip was planned</span>
      <span class="accordion-meta">${log.length?plural(log.length,"step"):"Details"} ${icon("chevron")}</span>
    </summary>
    <div class="planned-body">
      <div class="muted" style="font-size:13px;line-height:1.5;margin-bottom:10px">${esc(modeLine)}</div>
      <div class="planned-log">${rows}</div>
    </div>
  </details>`;
}

function renderSummaryFooter(){
  const isSample=S.serverMode==="sample";
  return `<footer class="summary-footer">
    <div class="footer-credit">
      ${isSample
        ? `<span>${icon("sparkles")} <strong>Instant Preview</strong> — this is a pre-built sample trip; no AI model was used.</span>`
        : `<span>${icon("bot")} Planned with AI agents — powered by <strong>openJiuwen</strong> · ${esc(modeDisplay(S.serverMode))}</span>`}
    </div>
  </footer>`;
}
