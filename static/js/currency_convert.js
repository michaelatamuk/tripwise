/* ── 4. Currency converter ───────────────────────────────────────── */
const _CCYMAP={'France':'EUR','Germany':'EUR','Italy':'EUR','Spain':'EUR','Portugal':'EUR',
  'Netherlands':'EUR','Greece':'EUR','Austria':'EUR','Belgium':'EUR','Ireland':'EUR','Croatia':'EUR',
  'Japan':'JPY','China':'CNY','South Korea':'KRW','Taiwan':'TWD',
  'United Kingdom':'GBP','UK':'GBP',
  'Australia':'AUD','New Zealand':'NZD','Canada':'CAD','Mexico':'MXN',
  'Brazil':'BRL','Argentina':'ARS','Chile':'CLP','India':'INR',
  'Thailand':'THB','Indonesia':'IDR','Vietnam':'VND','Philippines':'PHP',
  'Malaysia':'MYR','Singapore':'SGD',
  'UAE':'AED','United Arab Emirates':'AED',
  'Morocco':'MAD','Egypt':'EGP','Turkey':'TRY','South Africa':'ZAR',
  'Israel':'ILS','Switzerland':'CHF','Norway':'NOK','Sweden':'SEK',
  'Denmark':'DKK','Poland':'PLN','Czech Republic':'CZK','Hungary':'HUF',
  'United States':'USD','USA':'USD'};
function _budgetCCY(){const ccy=window.TripStore?TripStore.getInput().budget.currency:S.budget.currency;const m=String(ccy||"USD").match(/^([A-Z]{3})/);return m?m[1]:'USD';}
function _destCurrency(){
  const cs=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const cr=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=cr.destinations[cs.destination];
  if(!dest) return null;
  return _CCYMAP[dest.country]||_CCYMAP[dest.name]||null;
}
async function fetchCurrencyRate(){
  const cs=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const cr=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=cr.destinations[cs.destination]; if(!dest) return;
  const from=_budgetCCY();
  const to=_destCurrency();
  const isSummary=()=>PHASES[S.phase]?.id==="summary";
  if(!to||to===from){S.currencyRate=null;S.currencyStatus="same";S.currencyError="";return;}
  S.currencyStatus="loading"; S.currencyError="";
  if(isSummary()){
    if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
    else render();
  }
  try{
    const fromL=from.toLowerCase(), toL=to.toLowerCase();
    const res=await _fetchTimeout(`https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/${fromL}.json`,{},9000);
    if(!res.ok) throw new Error("Rate service error");
    const data=await res.json();
    const rate=data[fromL]?.[toL];
    if(!rate) throw new Error("Rate not found");
    const totalBudget=Number((window.TripStore?TripStore.getInput().budget.total:S.budget.total)||0);
    S.currencyRate={from,to,rate,budget:totalBudget,asOf:new Date().toISOString()};
    S.currencyStatus="ok";
    if(isSummary()){
      if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
      else render();
    }
  }catch(e){
    console.warn('Currency fetch failed:',e);
    S.currencyRate=null; S.currencyStatus="error"; S.currencyError="Exchange rate unavailable";
    if(isSummary()){
      if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
      else render();
    }
  }
}
function _ccyUi(s){return typeof uiText==="function"?uiText(s):s;}
function renderCurrencyCard(){
  const cs=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const cr=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=cr.destinations[cs.destination]; if(!dest) return '';
  const from=_budgetCCY();
  const to=_destCurrency();
  if(!to||to===from) return ''; // budget already in local currency
  if((S.currencyStatus==="loading"||S.currencyStatus==="idle")&&!S.currencyRate){
    return `<div class="card info-card ccy-card">
      <div class="info-card-head"><span class="info-card-title">${icon("exchange")} ${esc(_ccyUi("Exchange rate"))}</span></div>
      <div class="info-loading"><span class="spinner small" aria-hidden="true"></span> ${esc(_ccyUi("Loading rate…"))}</div>
    </div>`;
  }
  if(S.currencyStatus==="error"||!S.currencyRate){
    const errMsg=_ccyUi(S.currencyError||"Exchange rate unavailable");
    return `<div class="card info-card ccy-card">
      <div class="info-card-head"><span class="info-card-title">${icon("exchange")} ${esc(_ccyUi("Exchange rate"))}</span></div>
      <div class="info-error">${icon("warning")} ${esc(errMsg)}.</div>
      <button type="button" class="btn small" onclick="S.currencyStatus='loading';render();fetchCurrencyRate()">${icon("refresh")} ${esc(_ccyUi("Retry rate"))}</button>
    </div>`;
  }
  const {rate,budget,asOf}=S.currencyRate;
  const local=fmtMoney(Math.round(budget*rate),{code:to});
  const rd=rate>=1?rate.toFixed(2):rate.toFixed(4);
  return `<div class="card info-card ccy-card">
    <div class="info-card-head"><span class="info-card-title">${icon("exchange")} ${esc(_ccyUi("Exchange rate"))}</span></div>
    <div class="ccy-rate">1 ${esc(from)} = <span style="color:var(--gold)">${rd} ${esc(to)}</span></div>
    <div class="meta-label" style="margin-top:12px">${esc(_ccyUi("Your budget locally"))}</div>
    <div class="ccy-local">${local}</div>
    <div class="muted" style="font-size:12px">${fmtMoney(budget,{code:from})}</div>
    <div class="card-foot-note">${esc(_ccyUi("via currency-api · updated"))} ${esc(fmtDate(asOf))}</div>
  </div>`;
}
