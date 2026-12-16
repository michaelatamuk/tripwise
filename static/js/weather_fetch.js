/* ── WMO weather codes → icon/label ──────────────────────────────── */
const WMO={
  0:{i:"☀️",l:"Clear"},1:{i:"🌤",l:"Mainly clear"},2:{i:"⛅",l:"Partly cloudy"},3:{i:"☁️",l:"Overcast"},
  45:{i:"🌫",l:"Foggy"},48:{i:"🌫",l:"Foggy"},
  51:{i:"🌦",l:"Drizzle"},53:{i:"🌦",l:"Drizzle"},55:{i:"🌧",l:"Drizzle"},
  61:{i:"🌧",l:"Rain"},63:{i:"🌧",l:"Rain"},65:{i:"🌧",l:"Heavy rain"},
  71:{i:"🌨",l:"Snow"},73:{i:"❄️",l:"Snow"},75:{i:"❄️",l:"Heavy snow"},
  80:{i:"🌦",l:"Showers"},81:{i:"🌦",l:"Showers"},82:{i:"⛈",l:"Showers"},
  85:{i:"🌨",l:"Snow showers"},86:{i:"🌨",l:"Snow showers"},
  95:{i:"⛈",l:"Thunderstorm"},96:{i:"⛈",l:"Thunderstorm"},99:{i:"⛈",l:"Thunderstorm"},
};
const _wmo=code=>{const w=WMO[code]||WMO[0];return {i:w.i,l:(typeof uiText==="function"?uiText(w.l):w.l)};};
function _wu(s){return typeof uiText==="function"?uiText(s):s;}

/* Shared fetch helper with timeout (used by weather + FX) */
async function _fetchTimeout(url, opts={}, ms=9000){
  const ctrl=new AbortController();
  const timer=setTimeout(()=>ctrl.abort(),ms);
  try{
    return await fetch(url,{...opts,signal:ctrl.signal});
  }finally{
    clearTimeout(timer);
  }
}

let _weatherToken=0;
async function fetchDestWeather(){
  const wsel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const wres=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const win=window.TripStore?TripStore.getInput():{origin:S.profile.origin,budget:S.budget};
  const dest=wres.destinations[wsel.destination];
  const wDateFrom=win.budget.dateFrom, wDateTo=win.budget.dateTo, wOrigin=win.origin;
  const token=++_weatherToken;
  if(!dest||!wDateFrom||!wDateTo){ S.weatherStatus="idle"; return; }
  const isSummary=()=>PHASES[S.phase]?.id==="summary";
  S.weatherStatus="loading"; S.weatherError="";
  if(isSummary()){
    if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
    else render();
  }
  try{
    const geo=await _fetchTimeout(`/api/geocode?q=${encodeURIComponent(dest.name+', '+dest.country)}`,{},9000);
    if(!geo.ok) throw new Error("Location lookup failed");
    const geoData=await geo.json();
    const geoHit=geoData&&geoData.results&&geoData.results[0];
    if(!geoHit) throw new Error("Destination not found");
    if(token!==_weatherToken) return;
    const lat=Number(geoHit.lat), lng=Number(geoHit.lon);
    S.destCoords={lat,lng};

    const today=new Date(); today.setHours(0,0,0,0);
    const fromDate=new Date(wDateFrom+'T12:00:00');
    const daysUntil=Math.floor((fromDate-today)/86400000);
    const isForecast=daysUntil<=15;

    const _fmt=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    let url; const isHistorical=!isForecast;
    if(isForecast){
      url=`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lng}&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weathercode&timezone=auto&start_date=${wDateFrom}&end_date=${wDateTo}`;
    } else {
      const ly1=new Date(fromDate); ly1.setFullYear(ly1.getFullYear()-1);
      const ly2=new Date(wDateTo+'T12:00:00'); ly2.setFullYear(ly2.getFullYear()-1);
      url=`https://archive-api.open-meteo.com/v1/archive?latitude=${lat}&longitude=${lng}&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,weathercode&timezone=auto&start_date=${_fmt(ly1)}&end_date=${_fmt(ly2)}`;
    }
    const res=await _fetchTimeout(url,{},10000);
    if(!res.ok) throw new Error("Weather service error");
    const data=await res.json();
    if(!data.daily) throw new Error("No weather data");
    if(token!==_weatherToken) return;

    // Origin city timezone so the home clock shows correct local time
    if(wOrigin&&!S.originTimezone){
      try{
        const origGeo=await _fetchTimeout(`/api/geocode?q=${encodeURIComponent(wOrigin)}`,{},6000);
        const origJson=await origGeo.json();
        const origHit=origJson&&origJson.results&&origJson.results[0];
        if(origHit){
          const origTzRes=await _fetchTimeout(`https://api.open-meteo.com/v1/forecast?latitude=${origHit.lat}&longitude=${origHit.lon}&daily=temperature_2m_max&forecast_days=1&timezone=auto`,{},6000);
          const origTzData=await origTzRes.json();
          S.originTimezone=origTzData.timezone||null;
        }
      }catch(e){ console.warn('Origin timezone fetch failed:',e); }
    }
    if(token!==_weatherToken) return;

    const d=data.daily;
    S.tripTimezone=data.timezone||null;
    S.weather={
      isForecast,
      timezone:data.timezone||null,
      days:(d.time||[]).slice(0,14).map((date,i)=>({
        date, code:d.weathercode?.[i]??0,
        maxTemp:Math.round(d.temperature_2m_max?.[i]??0),
        minTemp:Math.round(d.temperature_2m_min?.[i]??0),
        precip:isHistorical?Math.round(d.precipitation_sum?.[i]??0):Math.round(d.precipitation_probability_max?.[i]??0),
        precipLabel:isHistorical?'mm':'%',
      })),
    };
    S.weatherStatus="ok"; S.weatherError="";
    if(isSummary()){
      if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
      else render();
    }
    startLocalTime();
  }catch(e){
    console.warn('Weather fetch failed:',e);
    if(token!==_weatherToken) return;
    S.weatherStatus="error"; S.weatherError="Weather unavailable";
    if(isSummary()){
      if(typeof _patchSummaryInfoCards==="function") _patchSummaryInfoCards();
      else render();
    }
  }
}

function renderWeatherCard(){
  const ws=window.TripStore?TripStore.getSelections():{destination:S.selectedDest};
  const wr=window.TripStore?TripStore.getResults():{destinations:S.destinations};
  const dest=ws.destination!=null?wr.destinations[ws.destination]:null;
  if(!dest) return '';
  const ltHtml=S.tripTimezone&&S.weather?`<span class="local-time-chip">${icon("globe")} ${esc(dest.name)}</span>`:"";
  const loading=S.weatherStatus==="loading"||(S.weatherStatus==="idle"&&!S.weather&&S.loading);

  if(loading){
    return `<div class="card info-card weather-card">
      <div class="info-card-head"><span class="info-card-title">${icon("sun")} ${esc(_wu("Weather"))}</span>${ltHtml}</div>
      <div class="info-loading"><span class="spinner small" aria-hidden="true"></span> ${esc(_wu("Loading weather…"))}</div>
    </div>`;
  }
  if(S.weatherStatus==="error"||!S.weather){
    return `<div class="card info-card weather-card">
      <div class="info-card-head"><span class="info-card-title">${icon("sun")} ${esc(_wu("Weather"))}</span>${ltHtml}</div>
      <div class="info-error">${icon("warning")} ${esc(S.weatherError||_wu("Weather isn't loaded yet"))} · ${esc(dest.name)}</div>
      <button type="button" class="btn small" onclick="S.weatherStatus='loading';render();fetchDestWeather()">${icon("refresh")} ${esc(_wu("Retry weather"))}</button>
    </div>`;
  }

  if(!S.weather.isForecast){
    const wdays=S.weather.days;
    if(!wdays||wdays.length===0){
      return `<div class="card info-card weather-card">
        <div class="info-card-head"><span class="info-card-title">${icon("sun")} ${esc(_wu("Weather"))}</span>${ltHtml}</div>
        <div class="info-error">${icon("warning")} ${esc(_wu("No weather data for these dates."))}</div>
      </div>`;
    }
    const absMin=Math.min(...wdays.map(d=>d.minTemp));
    const absMax=Math.max(...wdays.map(d=>d.maxTemp));
    const avgMax=Math.round(wdays.reduce((s,d)=>s+d.maxTemp,0)/wdays.length);
    const avgMin=Math.round(wdays.reduce((s,d)=>s+d.minTemp,0)/wdays.length);
    const avgPrecip=Math.round(wdays.reduce((s,d)=>s+d.precip,0)/wdays.length);
    const codeCounts={};
    wdays.forEach(d=>{ codeCounts[d.code]=(codeCounts[d.code]||0)+1; });
    const dominantCode=parseInt(Object.entries(codeCounts).sort((a,b)=>b[1]-a[1])[0]?.[0]??0);
    const wIcon=_wmo(dominantCode).i;
    const wLabel=_wmo(dominantCode).l;
    return `<div class="card info-card weather-card">
      <div class="info-card-head">
        <span class="info-card-title">${icon("sun")} ${esc(_wu("Typical weather"))} · ${esc(dest.name)}</span>
        ${ltHtml}
      </div>
      <div class="weather-main">
        <div class="weather-emoji" aria-hidden="true">${wIcon}</div>
        <div style="min-width:0">
          <div class="weather-range">${avgMin}° – ${avgMax}°</div>
          <div class="muted" style="font-size:12px">${esc(wLabel)} · ${esc(_wu("last year"))} ${absMin}°–${absMax}°</div>
        </div>
      </div>
      <div class="weather-facts">${icon("sun")} <span><strong>${avgPrecip} mm/day</strong> ${esc(_wu("avg. precipitation"))}</span></div>
      <div class="weather-note">${esc(_wu("More than 2 weeks out — based on the same dates last year, not a day-by-day forecast."))}</div>
    </div>`;
  }

  const _loc=(typeof getLocale==='function'?getLocale():'en')||'en';
  const _intl=(typeof I18N_LOCALES!=='undefined'&&I18N_LOCALES[_loc]&&I18N_LOCALES[_loc].intl)||'en-US';
  const daysHtml=S.weather.days.map(d=>{
    const dt=new Date(d.date+'T12:00:00');
    const lbl=dt.toLocaleDateString(_intl,{weekday:'short',day:'numeric'});
    return `<div class="weather-day">
      <div class="w-icon">${_wmo(d.code).i}</div>
      <div class="w-date">${lbl}</div>
      <div class="w-temp">${d.maxTemp}° <span style="font-weight:400;color:var(--fg-dim)">${d.minTemp}°</span></div>
      <div class="w-precip">${d.precip}${d.precipLabel}</div>
    </div>`;
  }).join('');
  return `<div class="card info-card weather-card">
    <div class="info-card-head">
      <span class="info-card-title">${icon("sun")} ${esc(_wu("Forecast"))} · ${esc(dest.name)}</span>
      ${ltHtml}
    </div>
    <div class="weather-widget" tabindex="0" role="group" aria-label="${esc(_wu("Forecast"))} · ${esc(dest.name)}">${daysHtml||`<span class="muted" style="font-size:13px">${esc(_wu("No data available."))}</span>`}</div>
  </div>`;
}

function renderTripActions(){
  const hasIt=!!(window.TripStore?TripStore.getItinerary():S.itinerary);
  const voiceLabel=_wu(S.voicePlaying?'Stop reading':'Read Aloud');
  const _ta=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const _tripAction = (k, d) => typeof i18nT === "function" ? i18nT(k, d) : d;
  return `<div class="trip-actions" id="tripActions">
    <button type="button" id="saveTripBtn" class="trip-btn primary-action" onclick="saveTrip()">${icon("save")} ${esc(_wu("Save Trip"))}</button>
    <span class="action-divider" aria-hidden="true"></span>
    <button type="button" id="shareTripBtn" class="trip-btn action-secondary action-extra-mobile" onclick="shareTrip()">${icon("share")} ${esc(_tripAction("trip.shareLink","Share trip link"))}</button>
    <button type="button" class="trip-btn action-secondary action-extra-mobile" id="tripGroupOpenBtn" onclick="openTripGroupModal()">${icon("users")} ${esc(_tripAction("trip.groupAction","Plan together"))}</button>
    <div class="trip-more-wrap">
      <button type="button" class="trip-btn more-toggle" aria-expanded="false" aria-controls="tripMoreMenu" aria-haspopup="true" onclick="toggleMoreActions(this)">${icon("more")} ${esc(_wu("More"))}</button>
      <div class="trip-more-menu" id="tripMoreMenu" role="menu" hidden>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" id="debriefOpenBtn" onclick="openDebriefModal()">${icon("star")} ${esc(_tripAction("trip.debriefAction","Trip debrief"))}</button>
        <button type="button" role="menuitem" id="copyItinBtn" class="trip-btn action-extra action-more" onclick="copyItinerary()" ${hasIt?'':'disabled'}>${icon("copy")} ${esc(_tripAction("trip.copyItinerary","Copy itinerary"))}</button>
        <button type="button" role="menuitem" id="offlinePackBtn" class="trip-btn action-extra action-more" onclick="downloadOfflinePack()">${icon("save")} ${esc(_ta("tools.offlinePack","Download offline pack"))}</button>
        <button type="button" role="menuitem" id="regionManifestBtn" class="trip-btn action-extra action-more" onclick="downloadRegionManifest()">${icon("map")} ${esc(_ta("tools.regionManifest","Region map manifest (JSON)"))}</button>
        <button type="button" role="menuitem" id="icsBtn" class="trip-btn action-extra action-more" onclick="downloadTripIcs()">${icon("calendar")} ${esc(_ta("tools.addCalendar","Add to calendar (.ics)"))}</button>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" onclick="shareWhatsApp()">${icon("chat")} WhatsApp</button>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" onclick="shareEmail()">${icon("mail")} ${esc(_wu("Email"))}</button>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" onclick="showPackingModal()">${icon("luggage")} ${esc(_wu("Packing List"))}</button>
        <button type="button" role="menuitem" id="voiceBtn" class="trip-btn action-extra action-more" onclick="toggleVoiceReadout()" ${hasIt?'':'disabled'}>${icon("speaker")} ${esc(voiceLabel)}</button>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" onclick="window.print()">${icon("printer")} ${esc(_wu("Print / PDF"))}</button>
        <button type="button" role="menuitem" class="trip-btn action-extra action-more" id="historyBtn" onclick="showHistoryModal()">${_HIST_SVG} ${esc(_wu("History"))}</button>
      </div>
    </div>
  </div>`;
}
function closeMoreActions(){
  const bar=document.getElementById('tripActions');
  if(!bar) return;
  bar.classList.remove('expanded');
  const btn=bar.querySelector('.more-toggle');
  if(btn) btn.setAttribute('aria-expanded','false');
  const menu=document.getElementById('tripMoreMenu');
  if(menu){
    menu.hidden=true;
    ['position','left','top','bottom','insetInlineEnd','zIndex'].forEach(k=>{ menu.style[k]=''; });
  }
}
function _positionMoreMenu(btn, menu){
  if(!btn || !menu) return;
  if(window.matchMedia && window.matchMedia('(max-width:820px)').matches){
    ['position','left','top','bottom','insetInlineEnd','zIndex'].forEach(k=>{ menu.style[k]=''; });
    return;
  }
  menu.style.position='fixed';
  menu.style.zIndex='1900';
  menu.style.bottom='auto';
  menu.style.insetInlineEnd='auto';
  const r=btn.getBoundingClientRect();
  const mr=menu.getBoundingClientRect();
  const vw=window.innerWidth || document.documentElement.clientWidth || 0;
  const vh=window.innerHeight || document.documentElement.clientHeight || 0;
  const rtl=document.documentElement.dir==='rtl';
  let left=rtl ? r.left : (r.right - mr.width);
  left=Math.max(8, Math.min(left, Math.max(8, vw - mr.width - 8)));
  let top=r.top - mr.height - 8;
  if(top < 8) top=r.bottom + 8;
  if(top + mr.height > vh - 8) top=Math.max(8, vh - mr.height - 8);
  menu.style.left=Math.round(left)+'px';
  menu.style.top=Math.round(top)+'px';
}
function toggleMoreActions(btn){
  const bar=document.getElementById('tripActions');
  if(!bar) return;
  const open=!bar.classList.contains('expanded');
  bar.classList.toggle('expanded', open);
  btn.setAttribute('aria-expanded', open?'true':'false');
  const menu=document.getElementById('tripMoreMenu');
  if(menu){
    menu.hidden=!open;
    if(open) _positionMoreMenu(btn, menu);
  }
}
document.addEventListener('click', function(e){
  const bar=document.getElementById('tripActions');
  if(!bar || !bar.classList.contains('expanded')) return;
  // Acting on a menu item must dismiss the menu so it never floats over the
  // modal or panel that the action just opened.
  if(e.target.closest('#tripMoreMenu [role="menuitem"]')) { closeMoreActions(); return; }
  if(e.target.closest('.more-toggle') || e.target.closest('#tripMoreMenu')) return;
  closeMoreActions();
});
document.addEventListener('keydown', function(e){ if(e.key==='Escape') closeMoreActions(); });
window.addEventListener('resize', function(){ closeMoreActions(); });
window.addEventListener('scroll', function(){ closeMoreActions(); }, { passive: true });
