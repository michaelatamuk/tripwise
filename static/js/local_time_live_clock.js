/* ── Local time live clock + dual clock ──────────────────────────── */
let _ltInterval=null;
let _originTzFetching=false;
async function _ensureOriginTimezone(){
  const origin=(window.TripStore?TripStore.getInput().origin:S.profile.origin)||"";
  if(S.originTimezone||_originTzFetching||!origin) return;
  _originTzFetching=true;
  try{
    const g=await _fetchTimeout(`/api/geocode?q=${encodeURIComponent(origin)}`,{},8000);
    const gd=await g.json();
    const hit=gd&&gd.results&&gd.results[0];
    if(hit){
      const r=await _fetchTimeout(`https://api.open-meteo.com/v1/forecast?latitude=${hit.lat}&longitude=${hit.lon}&daily=temperature_2m_max&forecast_days=1&timezone=auto`,{},8000);
      const rd=await r.json();
      if(rd.timezone) S.originTimezone=rd.timezone;
    }
  }catch(e){console.warn('Origin TZ fetch:',e);}
  _originTzFetching=false;
}
function startLocalTime(){
  _ensureOriginTimezone();
  if(_ltInterval) clearInterval(_ltInterval);
  const tick=()=>{
    const now=new Date();
    if(S.tripTimezone){
      const el=document.getElementById('localTimeClock');
      if(el) el.textContent=new Intl.DateTimeFormat('en',{timeZone:S.tripTimezone,hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(now);
    }
    const hel=document.getElementById('homeTimeClock');
    if(hel){
      if(S.originTimezone){
        hel.textContent=new Intl.DateTimeFormat('en',{timeZone:S.originTimezone,hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(now);
      } else {
        hel.textContent=now.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
      }
    }
    if(!document.getElementById('localTimeClock')&&!document.getElementById('homeTimeClock')){
      clearInterval(_ltInterval); _ltInterval=null;
    }
  };
  tick();
  _ltInterval=setInterval(tick,1000);
}

function renderDualClock(){
  if(!S.tripTimezone) return '';
  const ds=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const dr=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=dr.destinations[ds.destination];
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  const homeCity=(window.TripStore?TripStore.getInput().origin:S.profile.origin)||_u('Home');
  return `<div class="card info-card clock-card">
    <div class="info-card-head"><span class="info-card-title">${icon("clock")} ${esc(_u("Live clocks"))}</span></div>
    <div class="dual-clock">
      <div class="clock-box">
        <div class="clock-label">${icon("home")} ${esc(_u("Home"))}</div>
        <div class="clock-time" id="homeTimeClock">--:--:--</div>
        <div class="clock-city">${esc(homeCity)}</div>
      </div>
      <div class="clock-box">
        <div class="clock-label">${icon("globe")} ${esc(_u("Destination"))}</div>
        <div class="clock-time" id="localTimeClock">--:--:--</div>
        <div class="clock-city">${esc(dest?.name||S.tripTimezone)}</div>
      </div>
    </div>
  </div>`;
}
