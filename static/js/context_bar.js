/* ── context bar ──────────────────────────────────────────────────── */
function renderContextBar(){
  const el=document.getElementById("contextBar");
  if(!el) return;
  if(S.phase<1){el.style.display="none";return;}
  const d=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  const fl=S.selectedFlight!=null?S.flights[S.selectedFlight]:null;
  const ht=S.selectedHotel!=null?S.hotels[S.selectedHotel]:null;
  const cr=S.selectedCar!=null&&S.selectedCar>=0?S.carRentals[S.selectedCar]:null;
  const tv=numTravelers();
  const items=[];
  if(d) items.push(`${icon("plane")} ${esc(S.profile.origin)} → <strong>${esc(d.name)}, ${esc(d.country)}</strong>`);
  else  items.push(`${icon("globe")} From: <strong>${esc(S.profile.origin)}</strong>`);
  if(S.budget.dateFrom&&S.budget.dateTo){
    const nights=tripNights(S.budget.dateFrom,S.budget.dateTo);
    const tdays=days(S.budget.dateFrom,S.budget.dateTo);
    items.push(`${icon("calendar")} <strong>${esc(fmtDate(S.budget.dateFrom))}</strong> – <strong>${esc(fmtDate(S.budget.dateTo))}</strong> <span class="ctx-dim">(${plural(nights,"night")} · ${plural(tdays,"day")})</span>`);
  }
  items.push(`${icon("users")} <strong>${tv}</strong> traveler${tv!==1?"s":""}`);
  items.push(`${icon("wallet")} <strong>${esc(fmtMoney(S.budget.total))}</strong>`);
  if(fl) items.push(`${icon("plane")} <strong>${esc(fl.airline)}</strong> ${esc(fl.route)}`);
  else if(S.flightsSkipped) items.push(`${icon("plane")} Flights: on your own`);
  if(ht) items.push(`${icon("bed")} <strong>${esc(ht.name)}</strong>`);
  else if(S.hotelsSkipped) items.push(`${icon("bed")} Hotels: on your own`);
  if(cr) items.push(`${icon("car")} <strong>${esc(cr.company)}</strong> ${esc(cr.model)}`);
  else if(S.carSkipped) items.push(`${icon("car")} Car: on your own`);
  if(S.selectedAttractions.length>0) items.push(`${icon("ticket")} <strong>${S.selectedAttractions.length}</strong> attraction${S.selectedAttractions.length!==1?"s":""}`);

  // Live budget meter — powered by the unified budget model
  const b=computeBudget();
  const budgetBar=b.total>0&&b.budget>0?`<div class="ctx-budget-row">
    <span class="ctx-budget-label">${icon("wallet")} ${fmtMoney(b.total)} of ${fmtMoney(b.budget)}</span>
    <div class="ctx-budget-track" role="progressbar" aria-label="${typeof i18nT==='function'?i18nT('a11y.budgetUsed','Trip budget used'):'Trip budget used'}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(100,Math.round(b.total/b.budget*100))}" aria-valuetext="${Math.min(100,Math.round(b.total/b.budget*100))}%"><div class="ctx-budget-fill" style="width:${Math.min(100,Math.round(b.total/b.budget*100))}%;background:${b.total>b.budget?"var(--danger)":b.total/b.budget>0.85?"var(--gold)":"var(--accent2)"}"></div></div>
    <span class="ctx-budget-label">${b.total>b.budget?`${icon("warning")} ${fmtMoney(b.total-b.budget)} over`:`${fmtMoney(b.remaining)} left`}</span>
  </div>`:"";

  el.style.display="flex";
  el.innerHTML=`<div class="ctx-main">
    <div class="ctx-items${S.ctxOpen?" open":""}">${items.map(i=>`<span class="ctx-item">${i}</span>`).join('<span class="ctx-sep">·</span>')}</div>
    <button type="button" class="ctx-toggle" aria-expanded="${S.ctxOpen?"true":"false"}" onclick="toggleCtx()">Trip details ${icon("chevron")}</button>
  </div>${budgetBar}`;
}
