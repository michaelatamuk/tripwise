/* ── context bar ──────────────────────────────────────────────────── */
function _ctxTravelers(n,T){
  const l=typeof getLocale==="function"?getLocale():"en";
  if(l==="ru"){
    const m10=n%10,m100=n%100;
    const w=(m10===1&&m100!==11)?"путешественник":(m10>=2&&m10<=4&&(m100<12||m100>14))?"путешественника":"путешественников";
    return `${n} ${w}`;
  }
  if(l==="he") return n===1?"נוסע אחד":`${n} נוסעים`;
  if(l==="zh") return `${n} 位旅行者`;
  return `${n} ${n===1?"traveler":"travelers"}`;
}
function renderContextBar(){
  const el=document.getElementById("contextBar");
  if(!el) return;
  // Finished-trip screens (View trip and Work on trip) show trip facts in the trip pane itself; no duplicated context strip on top.
  if(S.phase===9){ el.style.display="none"; el.innerHTML=""; return; }
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const d=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  const fl=S.selectedFlight!=null?S.flights[S.selectedFlight]:null;
  const ht=S.selectedHotel!=null?S.hotels[S.selectedHotel]:null;
  const cr=S.selectedCar!=null&&S.selectedCar>=0?S.carRentals[S.selectedCar]:null;
  const tv=numTravelers();
  const items=[];
  const origin=S.profile.origin||"…";
  const fromLabel=T("ctx.from","From");
  const progress=Math.max(S.maxPhase||0,S.phase||0);
  if(progress<1){
    // Nothing is confirmed yet: do not present pre-filled defaults as chosen trip facts.
    items.push(`${icon("info")} <span class="ctx-pending">${esc(T("ctx.emptyHint","Your trip summary will appear here as you fill in the steps."))}</span>`);
  }else{
    if(d) items.push(`${icon("plane")} ${esc(origin)} → <strong>${esc(d.name)}, ${esc(d.country)}</strong>`);
    else  items.push(`${icon("globe")} ${esc(fromLabel)}: <strong>${esc(origin)}</strong>`);
    if(progress<2){
      items.push(`${icon("calendar")} <span class="ctx-pending">${esc(T("ctx.nextStep","Dates & budget — not confirmed yet"))}</span>`);
    }else{
      if(S.budget.dateFrom&&S.budget.dateTo){
        const nights=tripNights(S.budget.dateFrom,S.budget.dateTo);
        const tdays=days(S.budget.dateFrom,S.budget.dateTo);
        items.push(`${icon("calendar")} <strong>${esc(fmtDate(S.budget.dateFrom))}</strong> – <strong>${esc(fmtDate(S.budget.dateTo))}</strong> <span class="ctx-dim">(${plural(nights,"night")} · ${plural(tdays,"day")})</span>`);
      }
    }
    items.push(`${icon("users")} <strong>${tv}</strong> ${esc(_ctxTravelers(tv,T).replace(String(tv)," ").trim())}`);
    if(progress>=2&&S.budget.total){
      items.push(`${icon("wallet")} <strong>${esc(fmtMoney(S.budget.total))}</strong>`);
    }
  }
  if(fl) items.push(`${icon("plane")} <strong>${esc(fl.airline)}</strong> ${esc(fl.route)}`);
  else if(S.flightsSkipped) items.push(`${icon("plane")} ${esc(T("ctx.flightsOwn","Flights: on your own"))}`);
  if(ht) items.push(`${icon("bed")} <strong>${esc(ht.name)}</strong>`);
  else if(S.hotelsSkipped) items.push(`${icon("bed")} ${esc(T("ctx.hotelsOwn","Hotels: on your own"))}`);
  if(cr) items.push(`${icon("car")} <strong>${esc(cr.company)}</strong> ${esc(cr.model)}`);
  else if(S.carSkipped) items.push(`${icon("car")} ${esc(T("ctx.carOwn","Car: on your own"))}`);
  if(S.selectedAttractions.length>0) items.push(`${icon("ticket")} <strong>${S.selectedAttractions.length}</strong> ${esc(T("ctx.attractions","attractions"))}`);

  // Live budget meter — shown only once a real estimate exists; otherwise a quiet hint keeps the bar height stable
  const b=computeBudget();
  let budgetRow;
  if(b.total>0&&b.budget>0){
    const pct=Math.min(100,Math.round(b.total/b.budget*100));
    budgetRow=`<div class="ctx-budget-row">
    <span class="ctx-budget-label">${icon("wallet")} ${fmtMoney(b.total)} ${esc(T("ctx.of","of"))} ${fmtMoney(b.budget)}</span>
    <div class="ctx-budget-track" role="progressbar" aria-label="${esc(T("a11y.budgetUsed","Trip budget used"))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-valuetext="${pct}%"><div class="ctx-budget-fill" style="width:${pct}%;background:${b.total>b.budget?"var(--danger)":b.total/b.budget>0.85?"var(--gold)":"var(--accent2)"}"></div></div>
    <span class="ctx-budget-label">${b.total>b.budget?`${icon("warning")} ${fmtMoney(b.total-b.budget)} ${esc(T("ctx.over","over"))}`:`${fmtMoney(b.remaining)} ${esc(T("ctx.left","left"))}`}</span>
  </div>`;
  }else{
    const phase=Number(S.phase||0);
    const hint=(phase>=3&&phase<=8)
      ? T("ctx.chooseHint","Pick options to see a running total.")
      : T("ctx.costHint","Trip cost estimate appears after you choose options.");
    budgetRow=`<div class="ctx-budget-row ctx-budget-hint"><span class="ctx-budget-label">${icon("wallet")} ${esc(hint)}</span></div>`;
  }

  el.style.display="flex";
  el.innerHTML=`<div class="ctx-main">
    <div class="ctx-items${S.ctxOpen?" open":""}">${items.map(i=>`<span class="ctx-item">${i}</span>`).join('<span class="ctx-sep">·</span>')}</div>
    <button type="button" class="ctx-toggle" aria-expanded="${S.ctxOpen?"true":"false"}" onclick="toggleCtx()">${esc(T("ctx.tripDetails","Trip details"))} ${icon("chevron")}</button>
  </div>${budgetRow}`;
  // Keep the collapsed bar at a constant two rows: if the facts overflow one line, reveal a "Trip details" toggle instead of wrapping.
  const mainEl = el.querySelector('.ctx-main');
  const itemsEl = el.querySelector('.ctx-items');
  if(mainEl && itemsEl && !S.ctxOpen && itemsEl.scrollWidth > itemsEl.clientWidth + 1) mainEl.classList.add('has-overflow');
}
