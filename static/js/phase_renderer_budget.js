/* ── phase renderer budget ──────────────────────────────────────────────── */
function renderBudget(){
  const T=(k,d)=>typeof i18nT==='function'?i18nT(k,d):d;
  const ro=S.serverMode==="sample";
  const inp=window.TripStore?TripStore.getInput().budget:{total:S.budget.total,currency:S.budget.currency,dateFrom:S.budget.dateFrom,dateTo:S.budget.dateTo,flexibility:S.budget.flexibility};
  const roAttrs=ro?'readonly aria-readonly="true"':'';
  const cls=`input${ro?" input-ro":""}`;
  const nights=tripNights(inp.dateFrom,inp.dateTo);
  const nightsHint=nights>0?`${plural(nights,"night")} · ${plural(nights+1,"day")}`:"";
  const ccyOptions=["USD ($)","EUR (€)","GBP (£)","ILS (₪)","JPY (¥)","CNY (¥)","INR (₹)","KRW (₩)","SGD (S$)",'AED (د.إ)'];
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("calendar")} ${esc(T("budget.eyebrow","Dates & budget"))}</div>
    <h2 class="title">${esc(T("budget.title","When are you going, and what's your budget?"))}</h2>
    <p class="desc">${esc(T("budget.desc","Pick your dates first, then set how much you want to spend."))}</p>
  </div>
  <div class="budget-sections">
  <div class="budget-section" data-testid="budget-dates-section">
    <div class="budget-section-title">${icon("calendar")} ${esc(T("budget.when","When"))}</div>
    <div class="grid-2">
      <label class="label">${esc(T("budget.checkin","Check-in"))}<input class="${cls}" type="date" data-bind="budget.dateFrom" value="${esc(inp.dateFrom)}" ${roAttrs}/></label>
      <label class="label">${esc(T("budget.checkout","Check-out"))}<input class="${cls}" type="date" data-bind="budget.dateTo" value="${esc(inp.dateTo)}" ${roAttrs}/></label>
    </div>
    <div class="budget-meta">${icon("calendar")} <span id="budgetNightsHint">${nightsHint}</span> <span class="muted">· Check-out day is your departure day</span></div>
    <div><div class="label" style="margin-bottom:8px">${esc(T("budget.flex","Date Flexibility"))}</div>
      <div class="pill-row">${["exact","±3 days","±1 week","flexible month"].map(f=>`<button type="button" class="pill ${inp.flexibility===f?"selected":""}" ${ro?"aria-disabled=\"true\"":`onclick="setBudgetFlexibility('${esc(f)}')"`}>${esc(f)}</button>`).join("")}</div>
    </div>
    <div class="date-error" id="dateRangeErr" style="display:${dateRangeError()?"flex":"none"}">${icon("warning")}<span>${esc(dateRangeError())}</span></div>
  </div>
  <div class="budget-section" data-testid="budget-amount-section">
    <div class="budget-section-title">${icon("wallet")} ${esc(T("budget.howMuch","Budget"))}</div>
    <div class="grid-2 budget-grid">
      <label class="label">${esc(T("budget.total","Total Budget"))}<input class="${cls}" type="number" data-bind="budget.total" value="${esc(inp.total)}" placeholder="5000" ${roAttrs}/></label>
      <label class="label">${esc(T("budget.currency","Currency"))}<select class="${cls}" data-bind="budget.currency" ${ro?"disabled":""}>
        ${ccyOptions.map(c=>`<option value="${c}" ${inp.currency===c?"selected":""}>${c}</option>`).join("")}
      </select></label>
      <div class="muted" style="font-size:12px;line-height:1.45" data-testid="currency-fx-note">${esc(T("budget.fxNote","Prices from providers in other currencies are converted to your trip currency using an offline reference snapshot (not live FX)."))}</div>
    </div>
  </div>
  </div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(0)">${esc(T("budget.back","Back"))}</button>
    <button type="button" id="budgetContinueBtn" class="btn primary" onclick="setPhase(2)" ${(!inp.total||!inp.dateFrom||!inp.dateTo||dateRangeError())?"disabled":""}>${esc(T("budget.continue","Continue →"))}</button>
  </div>
</div>`;}
function dateRangeError(){
  const inp=window.TripStore?TripStore.getInput().budget:S.budget;
  const from=inp.dateFrom, to=inp.dateTo;
  if(!from||!to) return "";
  return new Date(to)<=new Date(from) ? "Check-out must be after check-in." : "";
}
