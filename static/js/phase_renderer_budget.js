/* ── phase renderer budget ──────────────────────────────────────────────── */
function renderBudget(){
  const ro=S.serverMode==="sample";
  const roAttrs=ro?'readonly aria-readonly="true"':'';
  const cls=`input${ro?" input-ro":""}`;
  const nights=tripNights(S.budget.dateFrom,S.budget.dateTo);
  const nightsHint=nights>0?`${plural(nights,"night")} · ${plural(nights+1,"day")}`:"";
  const ccyOptions=["USD ($)","EUR (€)","GBP (£)","ILS (₪)","JPY (¥)","CNY (¥)","INR (₹)","KRW (₩)","SGD (S$)",'AED (د.إ)'];
  return `<div class="column">
  <div class="step-head">
    <div class="eyebrow">${icon("wallet")} Step 2 · Budget</div>
    <h2 class="title">What's your budget?</h2>
    <p class="desc">We'll optimize the plan around your dates and cost range.</p>
  </div>
  ${sampleInputBanner()}
  <div class="grid-2 budget-grid">
    <label class="label">Total Budget<input class="${cls}" type="number" data-bind="budget.total" value="${esc(S.budget.total)}" placeholder="5000" ${roAttrs}/></label>
    <label class="label">Currency<select class="${cls}" data-bind="budget.currency" ${ro?"disabled":""}>
      ${ccyOptions.map(c=>`<option value="${c}" ${S.budget.currency===c?"selected":""}>${c}</option>`).join("")}
    </select></label>
  </div>
  <div class="grid-2">
    <label class="label">Check-in<input class="${cls}" type="date" data-bind="budget.dateFrom" value="${esc(S.budget.dateFrom)}" ${roAttrs}/></label>
    <label class="label">Check-out<input class="${cls}" type="date" data-bind="budget.dateTo" value="${esc(S.budget.dateTo)}" ${roAttrs}/></label>
  </div>
  <div class="budget-meta">${icon("calendar")} <span id="budgetNightsHint">${nightsHint}</span> <span class="muted">· Check-out day is your departure day</span></div>
  <div><div class="label" style="margin-bottom:8px">Date Flexibility</div>
    <div class="pill-row">${["exact","±3 days","±1 week","flexible month"].map(f=>`<button type="button" class="pill ${S.budget.flexibility===f?"selected":""}" ${ro?"aria-disabled=\"true\"":`onclick="S.budget.flexibility='${esc(f)}';render()"`}>${esc(f)}</button>`).join("")}</div>
  </div>
  <div class="date-error" id="dateRangeErr" style="display:${dateRangeError()?"flex":"none"}">${icon("warning")}<span>${esc(dateRangeError())}</span></div>
  <div class="btn-row">
    <button type="button" class="btn" onclick="setPhase(0)">← Back</button>
    <button type="button" id="budgetContinueBtn" class="btn primary" onclick="setPhase(2)" ${(!S.budget.total||!S.budget.dateFrom||!S.budget.dateTo||dateRangeError())?"disabled":""}>Continue →</button>
  </div>
</div>`;}
function dateRangeError(){
  const from=S.budget.dateFrom, to=S.budget.dateTo;
  if(!from||!to) return "";
  return new Date(to)<=new Date(from) ? "Check-out must be after check-in." : "";
}
