/* ── render helpers ───────────────────────────────────────────────── */
function updateModeBadge(){
  const txt=document.getElementById("modeBadgeText");
  if(txt){
    // Toolbar shows engine context only — the planning mode is already in the chip subtitle
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    txt.textContent=S.serverMode==="sample"
      ? _u("pre-built example · no model")
      : modeDisplay(S.serverMode);
  }
  const backend=document.getElementById("eventsBackend");
  if(backend) backend.title=modeDisplay(S.serverMode);
  const chip=document.getElementById("eventsModeChip");
  if(chip) chip.textContent=modeDisplay(S.serverMode);
  const note=document.getElementById("sampleNote");
  if(note) note.style.display=S.serverMode==="sample"?"block":"none";
  const side=document.getElementById("sideCol");
  if(side) side.classList.toggle("has-sample", S.serverMode==="sample");
  applyEventsOpenState();
}
function _eventsMobile(){ return typeof window!=="undefined" && typeof window.matchMedia==="function" && window.matchMedia("(max-width:820px)").matches; }
function _eventsShouldOpen(){ return _eventsMobile() ? !!S.agentLogOpen : (S._eventsCollapsed !== true || !!S.loading); }
function renderNavRailHead(ico,titleKey,titleFallback,railKey,railFallback){
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  return `<div class="nav-rail-head">
    <span class="nav-rail-ico" aria-hidden="true">${icon(ico)}</span>
    <div class="nav-rail-heading">
      <span class="nav-rail-kicker">${esc(T(railKey||"wizard.rail",railFallback||"Trip planner"))}</span>
      <span class="nav-rail-title">${esc(T(titleKey,titleFallback))}</span>
    </div>
  </div>`;
}
function applyEventsOpenState(){
  const pane=document.getElementById("eventsPane");
  if(!pane) return;
  const open=_eventsShouldOpen();
  pane.classList.toggle("open", open);
  const btn=document.getElementById("eventsToggle");
  if(btn) btn.setAttribute("aria-expanded", open?"true":"false");
  const chev=document.getElementById("eventsChevron");
  if(chev) chev.style.transform=open?"rotate(180deg)":"";
  const chip=document.getElementById("eventsLiveChip");
  const count=S.agentEventLog.length;
  if(chip){
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    const rawLast=(S.agentStatus&&S.agentStatus.text)?S.agentStatus.text:"";
    const last=rawLast&&typeof humanizeEventText==="function"?humanizeEventText(rawLast):rawLast;
    if(S.loading) chip.textContent=last||_u("Working…");
    else if(count) chip.textContent=S.error?`${_u("Stopped with an issue")} · ${count}`:`${_u("Completed")} · ${count}`;
    else chip.textContent=_u("No activity yet");
    chip.classList.toggle("running",!!S.loading);
  }
  const dot=document.getElementById("statusIndicator");
  if(dot){
    dot.classList.toggle("active",!!S.loading);
    dot.classList.toggle("done",!S.loading&&count>0&&!S.error);
    dot.classList.toggle("error",!S.loading&&!!S.error);
  }
  const sampleNote=document.getElementById("sampleNote");
  if(sampleNote) sampleNote.style.display=S.serverMode==="sample"?"block":"none";
}

function renderStepper(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const reachable=Math.max(S.maxPhase||0,S.phase);
  const activeStage=S.phase<=2?"brief":(S.phase<=8?"plan":"trip");
  const stageDefs=[
    {id:"brief", code:"stageBrief", icon:"edit", label:t("stage.brief","Trip setup"), short:t("stage.short.brief","Details"), target:0, can:true},
    {id:"plan", code:"stagePlan", icon:"sparkles", label:t("stage.plan","Trip options"), short:t("stage.short.plan","Options"), target:3, can:reachable>=3||!!S.itinerary},
    {id:"trip", code:"stageTrip", icon:"map", label:t("stage.trip","Your trip"), short:t("stage.short.trip","Your trip"), target:9, can:reachable>=9||!!S.itinerary},
  ];
  const sep='<span class="stepper-sep" aria-hidden="true"></span>';
  const stages=stageDefs.map((st,idx)=>{
    const active=activeStage===st.id;
    const canGo=st.can && !active;
    const done=!active && ((st.id==="brief"&&reachable>=3)||(st.id==="plan"&&reachable>=9));
    const cls="step step-stage stage-"+st.id+(active?" active":"")+(done?" done":"")+(!active&&!st.can?" disabled":"");
    const attrs=active?'aria-current="step"':"";
    const click=canGo?`onclick="setPhase(${st.target})"`:"";
    const action=canGo?"button":"div";
    const type=canGo?'type="button"':"";
    const doneNote=done?`<span class="stage-done-note">${esc(t("stage.edit","Edit"))}</span>`:"";
    const num=idx+1;
    const stageTitle=done?`${t("stage.edit","Edit")}: ${st.label}`:st.label;
    const item=`<${action} ${type} id="${st.code}" class="${cls}" data-stage="${st.id}" title="${esc(stageTitle)}" ${attrs} ${click}><span class="stage-num" aria-hidden="true">${num}</span><span class="stage-text"><span class="stage-title"><span class="stage-title-full">${esc(st.label)}</span><span class="stage-title-short">${esc(st.short)}</span></span></span>${doneNote}</${action}>`;
    return item+(idx<stageDefs.length-1?sep:"");
  }).join("");
  document.getElementById("stepper").innerHTML=stages;
}
function renderUnifiedNav(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const reachable=Math.max(S.maxPhase||0,S.phase);
  const sel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  const res=window.TripStore?TripStore.getResults():{itinerary:S.itinerary};
  const briefDefs=[
    {id:"profile", icon:"users", label:t("profile.eyebrow","Who & from where")},
    {id:"budget", icon:"calendar", label:t("budget.eyebrow","Dates & budget")},
    {id:"preferences", icon:"target", label:t("prefs.eyebrow","Preferences")},
  ];
  const briefItems=briefDefs.map((d,i)=>{
    const active=S.phase===i;
    const done=reachable>=i+1&&!active;
    const canGo=reachable>=i&&!active;
    const cls="plan-subtab nav-subitem"+(active?" active":"")+(done?" done":"")+(canGo?" clickable":"");
    const attrs=active?'aria-current="step"':"";
    const inner=`<span class="plan-subtab-icon">${icon(done?"check":d.icon)}</span><span class="plan-subtab-label">${esc(d.label)}</span>`;
    return canGo?`<button type="button" id="briefStep-${d.id}" class="${cls}" data-brief-step="${i}" ${attrs} onclick="setPhase(${i})">${inner}</button>`:`<div id="briefStep-${d.id}" class="${cls}" data-brief-step="${i}" ${attrs}>${inner}</div>`;
  }).join("");
  const doneMap={
    destinations: sel.destination!=null,
    flights: sel.flight!=null,
    accommodation: sel.hotel!=null,
    carrental: sel.car!=null,
    attractions: Array.isArray(sel.attractions)&&sel.attractions.length>0,
    itinerary: !!(res&&res.itinerary) || !!S.itinerary,
  };
  const skipMap={
    destinations: false,
    flights: !!S.flightsSkipped,
    accommodation: !!S.hotelsSkipped,
    carrental: !!S.carSkipped,
    attractions: !!S.attractionsSkipped,
    itinerary: false,
  };
  const skippedLabel = t("rail.skipped", "Skipped");
  const planItems=PHASES.slice(3,9).map((p,k)=>{
    const idx=3+k;
    const active=idx===S.phase;
    const skipped=!!skipMap[p.id]&&!doneMap[p.id]&&!active;
    const done=!!doneMap[p.id]&&!skipped&&!active;
    const canGo=idx<=reachable&&!active;
    const cls="plan-subtab nav-subitem"+(active?" active":"")+(done?" done":"")+(skipped?" skipped":"")+(canGo?" clickable":"");
    const attrs=active?'aria-current="step"':"";
    const ico=icon(skipped?"minus":(done?"check":p.icon));
    const inner=`<span class="plan-subtab-icon">${ico}</span><span class="plan-subtab-label">${esc(t("phase."+p.id,p.label))}</span>${skipped?`<span class="nav-skipped-tag">${esc(skippedLabel)}</span>`:""}`;
    const title=skipped?` title="${esc(skippedLabel)}"`:"" ;
    return canGo?`<button type="button" id="planStep-${p.id}" class="${cls}" data-plan-step="${idx}" ${attrs}${title} onclick="setPhase(${idx})">${inner}</button>`:`<div id="planStep-${p.id}" class="${cls}" data-plan-step="${idx}" ${attrs}${title}>${inner}</div>`;
  }).join("");
  const tripActive=S.phase===9;
  const tripCan=reachable>=9||!!S.itinerary;
  const tripGoable=!!(tripCan&&!tripActive);
  const tripCls="plan-subtab nav-subitem nav-trip-item"+(tripActive?" active":"")+(tripGoable?" clickable":"");
  const tripLabel=t("stage.trip","Your trip");
  const tripGo=`<span class="nav-trip-go" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg></span>`;
  const tripInner=`<span class="plan-subtab-icon">${icon("map")}</span><span class="plan-subtab-label">${esc(tripLabel)}</span>${tripGoable?tripGo:""}`;
  const tripTitle=tripGoable
    ? t("nav.tripOpenHint","Open your trip")
    : t("nav.tripLockedHint","Finish Itinerary to open your trip");
  const tripItem=tripGoable
    ? `<button type="button" id="navYourTrip" class="${tripCls}" data-trip-step="9" title="${esc(tripTitle)}" onclick="setPhase(9)">${tripInner}</button>`
    : `<div id="navYourTrip" class="${tripCls}" data-trip-step="9"${tripActive?' aria-current="step"':''}${tripActive?'':` title="${esc(tripTitle)}"`}>${tripInner}</div>`;
  return `<div class="plan-subtabs unified-nav" id="unifiedNav" data-testid="unified-nav" role="navigation" aria-label="${esc(t("wizard.nav","Trip planner steps"))}">
    <div class="nav-topic" id="navTopicBrief"><span>${esc(t("stage.brief","Trip setup"))}</span></div>
    <div class="nav-subitems" role="group" aria-label="${esc(t("stage.brief","Trip setup"))}">${briefItems}</div>
    <div class="nav-topic" id="navTopicPlan"><span>${esc(t("stage.plan","Trip options"))}</span></div>
    <div class="nav-subitems" role="group" aria-label="${esc(t("stage.plan","Trip options"))}">${planItems}</div>
    <div class="nav-trip-wrap">${tripItem}</div>
  </div>`;
}
function renderBriefSubtabs(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const reachable=Math.max(S.maxPhase||0,S.phase);
  const idx=Math.max(0,Math.min(2,S.phase));
  const defs=[
    {id:"profile", icon:"users", label:t("profile.eyebrow","Who & from where")},
    {id:"budget", icon:"calendar", label:t("budget.eyebrow","Dates & budget")},
    {id:"preferences", icon:"target", label:t("prefs.eyebrow","Preferences")}
  ];
  const items=defs.map((d,i)=>{
    const active=i===idx;
    const done=i<idx&&!active;
    const canGo=i<=reachable&&!active;
    const cls="plan-subtab"+(active?" active":"")+(done?" done":"")+(canGo?" clickable":"");
    const attrs=active?'aria-current="step"':"";
    const inner=`<span class="plan-subtab-icon">${icon(done?"check":d.icon)}</span><span class="plan-subtab-label">${esc(d.label)}</span>`;
    return canGo?`<button type="button" id="briefStep-${d.id}" class="${cls}" data-brief-step="${i}" ${attrs} onclick="setPhase(${i})">${inner}</button>`:`<div id="briefStep-${d.id}" class="${cls}" data-brief-step="${i}" ${attrs}>${inner}</div>`;
  }).join("");
  return `<div class="plan-subtabs brief-subtabs" id="briefSubtabs" data-testid="brief-subtabs" role="group" aria-label="${esc(t("stage.brief","Trip setup"))}" tabindex="0">${items}</div>`;
}
function renderPlanSubtabs(){
  const t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const reachable=Math.max(S.maxPhase||0,S.phase);
  const sel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  const res=window.TripStore?TripStore.getResults():{itinerary:S.itinerary};
  const doneMap={
    destinations: sel.destination!=null,
    flights: sel.flight!=null || !!S.flightsSkipped,
    accommodation: sel.hotel!=null || !!S.hotelsSkipped,
    carrental: sel.car!=null || !!S.carSkipped,
    attractions: (Array.isArray(sel.attractions)&&sel.attractions.length>0) || !!S.attractionsSkipped,
    itinerary: !!(res&&res.itinerary) || !!S.itinerary
  };
  const items=PHASES.slice(3,9).map((p,k)=>{
    const idx=3+k;
    const active=idx===S.phase;
    const done=!!doneMap[p.id]&&!active;
    const canGo=idx<=reachable&&!active;
    const cls="plan-subtab"+(active?" active":"")+(done?" done":"")+(canGo?" clickable":"");
    const attrs=active?'aria-current="step"':"";
    const inner=`<span class="plan-subtab-icon">${icon(done?"check":p.icon)}</span><span class="plan-subtab-label">${esc(t("phase."+p.id,p.label))}</span>`;
    return canGo?`<button type="button" id="planStep-${p.id}" class="${cls}" data-plan-step="${idx}" ${attrs} onclick="setPhase(${idx})">${inner}</button>`:`<div id="planStep-${p.id}" class="${cls}" data-plan-step="${idx}" ${attrs}>${inner}</div>`;
  }).join("");
  return `<div class="plan-subtabs" id="planSubtabs" data-testid="plan-subtabs" role="group" aria-label="${esc(t("stage.plan","Trip options"))}" tabindex="0">${items}</div>`;
}
function _centerPlanSubtab(){
  document.querySelectorAll(".plan-subtabs").forEach(sc=>{
    const el=sc.querySelector(".plan-subtab.active");
    if(!el) return;
    const target=el.offsetLeft-(sc.clientWidth-el.offsetWidth)/2;
    if(Math.abs(sc.scrollLeft-target)>4) sc.scrollTo({left:Math.max(0,target),behavior:"smooth"});
  });
}
function _centerActiveStep(){
  const sc=document.getElementById("stepper");
  if(!sc) return;
  const el=sc.querySelector(".step.active");
  if(!el) return;
  const target=el.offsetLeft-(sc.clientWidth-el.offsetWidth)/2;
  if(Math.abs(sc.scrollLeft-target)>4) sc.scrollTo({left:Math.max(0,target),behavior:"smooth"});
}

function wizardDockModel(){
  const phase=S.phase;
  const inp=window.TripStore?TripStore.getInput():null;
  const sel=window.TripStore?TripStore.getSelections():{destination:S.selectedDest,flight:S.selectedFlight,hotel:S.selectedHotel,car:S.selectedCar,attractions:S.selectedAttractions};
  if(phase===0){
    const origin=inp?inp.origin:S.profile.origin;
    return {next:{onclick:"setPhase(1)",disabled:!!S.loading||!String(origin||"").trim()},skip:null};
  }
  if(phase===1){
    const b=inp?inp.budget:S.budget;
    return {next:{onclick:"setPhase(2)",disabled:!!S.loading||!b.total||!b.dateFrom||!b.dateTo||!!dateRangeError()},skip:null};
  }
  if(phase===2){
    const p=inp?inp.preferences:S.prefs;
    return {next:{onclick:"findDestinations()",disabled:!!S.loading||!p.interests||!p.interests.length||!p.style},skip:null};
  }
  if(phase===3){
    const selDest=window.TripStore?TripStore.getSelections().destination:S.selectedDest;
    const hasFlights=S.flights.length>0&&!S.flightsSkipped;
    return {next:{onclick:hasFlights?"setPhase(4)":"findFlights()",disabled:!!S.loading||selDest==null},skip:null};
  }
  if(phase===4){
    const hasHotels=S.hotels.length>0&&!S.hotelsSkipped;
    const act=hasHotels?"setPhase(5)":"findHotels()";
    if(S.flightsSkipped) return {next:{onclick:act,disabled:!!S.loading},skip:null};
    const loaded=S.flights.length>0;
    return {next:{onclick:loaded?act:"findFlights()",disabled:!!S.loading||(loaded&&sel.flight==null)},skip:{onclick:"skipFlights()",labelKey:"wizard.skipFlights",label:"Skip flights"}};
  }
  if(phase===5){
    const hasCars=S.carRentals.length>0&&!S.carSkipped;
    const act=hasCars?"setPhase(6)":"findCarRentals()";
    if(S.hotelsSkipped) return {next:{onclick:act,disabled:!!S.loading},skip:null};
    const loaded=S.hotels.length>0;
    return {next:{onclick:loaded?act:"findHotels()",disabled:!!S.loading||(loaded&&sel.hotel==null)},skip:{onclick:"skipHotels()",labelKey:"wizard.skipHotels",label:"Skip hotels"}};
  }
  if(phase===6){
    const hasAttractions=S.attractions.length>0&&!S.attractionsSkipped;
    const act=hasAttractions?"setPhase(7)":"findAttractions()";
    if(S.carSkipped) return {next:{onclick:act,disabled:!!S.loading},skip:null};
    const loaded=S.carRentals.length>0;
    return {next:{onclick:loaded?act:"findCarRentals()",disabled:!!S.loading||(loaded&&sel.car==null)},skip:{onclick:"skipCarRental()",labelKey:"wizard.skipCarRental",label:"Skip car rental"}};
  }
  if(phase===7){
    const canContinue=!!S.itinerary;
    const act=canContinue?"setPhase(8)":"generateItinerary()";
    if(S.attractionsSkipped) return {next:{onclick:act,disabled:!!S.loading},skip:null};
    const loaded=S.attractions.length>0;
    const selAtt=Array.isArray(sel.attractions)?sel.attractions:[];
    return {next:{onclick:loaded?act:"findAttractions()",disabled:!!S.loading||(loaded&&selAtt.length===0)},skip:{onclick:"skipAttractions()",labelKey:"wizard.skipAttractions",label:"Skip attractions"}};
  }
  if(phase===8){
    return {next:{onclick:"setPhase(9)",disabled:!!S.loading,labelKey:"wizard.viewTrip",label:"View your trip"},skip:null};
  }
  return {next:{onclick:"",disabled:true},skip:null};
}
function _wizardNextHint(){
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const map={
    0:["wizard.hintOrigin","Enter a departure city to continue"],
    1:["wizard.hintBudget","Check dates and total budget to continue"],
    2:["wizard.hintPrefs","Pick interests and a travel style to continue"],
    3:["wizard.hintDest","Select a destination to continue"],
    4:["wizard.hintFlight","Select a flight or skip flights"],
    5:["wizard.hintHotel","Select a hotel or skip hotels"],
    6:["wizard.hintCar","Select a car or skip car rental"],
    7:["wizard.hintAttraction","Select at least one attraction or skip this step"],
    8:["wizard.hintLoading","Just a moment…"],
  };
  const entry=map[S.phase];
  return entry?T(entry[0],entry[1]):"";
}
function renderWizardActions(){
  if(S.phase>8) return "";
  const T=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const m=wizardDockModel();
  const skip=m.skip?`<button type="button" class="btn secondary wizard-action-skip" id="wizardSkipBtn" onclick="${m.skip.onclick}" title="${esc(T(m.skip.labelKey,m.skip.label))}">${esc(T(m.skip.labelKey,m.skip.label))}</button>`:"";
  const back=S.phase>0?`<button type="button" class="btn wizard-action-back" id="wizardBackBtn" onclick="setPhase(${S.phase-1})" aria-label="${esc(T("wizard.back","Back"))}" title="${esc(T("wizard.back","Back"))}"><span class="wizard-arrow wizard-arrow-back" aria-hidden="true">←</span></button>`:"";
  const hint=m.next.disabled?_wizardNextHint():"";
  const label=T(m.next.labelKey||"wizard.next",m.next.label||"Next");
  return `<div class="wizard-actions" role="group" aria-label="${esc(T("wizard.nav","Trip planner steps"))}" data-wizard-phase="${S.phase}">
    ${skip}${back}<button type="button" class="btn primary wizard-action-next" id="wizardNextBtn" onclick="${m.next.onclick}" ${m.next.disabled?"disabled":""} title="${esc(hint||label)}"><span>${esc(label)}</span><span class="wizard-arrow" aria-hidden="true">→</span></button>
  </div>`;
}
function injectWizardActions(root){
  document.querySelectorAll('body > .wizard-actions.mobile-wizard-actions').forEach(n=>n.remove());
  if(!root || S.phase>8) return;
  const html=renderWizardActions();
  const head=root.querySelector('.step-head');
  if(head){
    const main=document.createElement('div');
    main.className='step-head-main';
    while(head.firstChild) main.appendChild(head.firstChild);
    head.appendChild(main);
    head.classList.add('has-wizard-actions');
    head.insertAdjacentHTML('beforeend', html);
  }else{
    const col=root.querySelector('.plan-stage-content .column') || root.querySelector('.column');
    if(!col) return;
    col.insertAdjacentHTML('afterbegin', `<div class="wizard-actions-standalone">${html}</div>`);
  }
  const bar=root.querySelector('.wizard-actions');
  if(bar && typeof window!=='undefined' && window.matchMedia && window.matchMedia('(max-width:820px)').matches){
    bar.classList.add('mobile-wizard-actions');
    document.body.appendChild(bar);
  }
}
function syncWizardDock(){
  const btn=document.getElementById("wizardNextBtn");
  if(!btn) return;
  const m=wizardDockModel();
  btn.disabled=!!m.next.disabled;
  const hint=m.next.disabled?_wizardNextHint():"";
  btn.title=hint||((typeof i18nT==="function"?i18nT(m.next.labelKey||"wizard.next",m.next.label||"Next"):(m.next.label||"Next")));
}
function _syncLiveInputs(){
  syncWizardDock();
  const errEl=document.getElementById("dateRangeErr");
  if(errEl){
    const msg=dateRangeError();
    errEl.style.display=msg?"flex":"none";
    errEl.querySelector("span").textContent=msg||"";
  }
  const nightsEl=document.getElementById("budgetNightsHint");
  if(nightsEl){
    const n=tripNights(S.budget.dateFrom,S.budget.dateTo);
    nightsEl.textContent=n>0?`${plural(n,"night")} · ${plural(n+1,"day")}`:"";
  }
  renderContextBar();
}
function bindInputs(){
  document.querySelectorAll("[data-bind]").forEach(el=>{
    const handler=e=>{
      const t=e.target;
      const [sec,key]=t.dataset.bind.split(".");
      let v=t.value;
      if(t.type==="number") v=v===""?"":Number(v);
      let routed=false;
      if(window.TripStore && typeof window.TripStore.updateFromBind==="function"){
        routed=TripStore.updateFromBind(sec,key,v);
      }
      if(!routed) S[sec][key]=v;
      if(e.type==="change"){ render(); return; }
      _syncLiveInputs();
    };
    el.addEventListener("input",handler);
    el.addEventListener("change",handler);
  });
}
function _errorRecoveryActionsHtml(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const msg=String(S.error||"");
  const retryBtn=S.lastFailedTask
    ? `<button type="button" class="btn small secondary" onclick="${S.lastFailedTask}()">${icon("refresh")} ${esc(_t("common.tryAgain","Try Again"))}</button>`
    : "";
  const previewBtn=`<button type="button" class="btn small" onclick="continueWithInstantPreview()">${esc(_t("error.useInstantPreview","Continue with Instant Preview"))}</button>`;
  const settingsBtn=`<button type="button" class="btn small secondary" onclick="openPlanningModeSettings()">${esc(_t("error.openPlanningSettings","Open Settings → Planning & AI"))}</button>`;
  if(S.serverMode==="jiuwenswarm" && /jiuwenswarm|gateway|шлюз|שער|网关|unavailable|not available|isn't available|недоступ|זמין|不可用/i.test(msg)){
    return `<div class="notice-actions">${previewBtn}${settingsBtn}${retryBtn}</div>`;
  }
  if(S.serverMode==="openjiuwen" && /api key|ключ|מפתח|密钥|unavailable|not available|isn't available|sdk|package|недоступ|пакет|זמין|不可用/i.test(msg)){
    return `<div class="notice-actions">${previewBtn}${settingsBtn}${retryBtn}</div>`;
  }
  return retryBtn ? `<div class="notice-actions">${retryBtn}</div>` : "";
}
function msgs(){
  let errorHtml="";
  if(S.error){
    const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
    errorHtml=`<div class="notice" role="alert">
      <div class="notice-title">${icon("warning")} ${esc(_t("error.title","Something went wrong"))}</div>
      <div>${esc(S.error)}</div>
      ${_errorRecoveryActionsHtml()}
    </div>`;
  }
  const infoHtml=S.info?`<div class="okbox" role="status">${icon("check")} ${esc(S.info)}</div>`:"";
  return errorHtml+infoHtml;
}
function editingBanner(){
  if(!S.editingFromSummary || !S.itinerary) return "";
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  return `<div class="edit-banner" role="status">
    <span class="edit-banner-text">${icon("info")} ${esc(_u("Editing your trip — changes appear in your trip."))}</span>
    <button type="button" class="btn small" onclick="setPhase(9)">${esc(_u("← Back to your trip"))}</button>
  </div>`;
}
const LOADING_TITLES={
  destinations:"Finding your destinations…",
  flights:"Searching flight options…",
  accommodation:"Finding places to stay…",
  carrental:"Checking car rentals…",
  attractions:"Discovering things to do…",
  itinerary:"Planning your day-by-day itinerary…",
};
function loader(){
  const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const phaseId=PHASES[S.phase]?.id||"";
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  const title=S.serverMode==="sample"
    ? _t("sample.loadingTitle","Preparing your sample trip…")
    : (LOADING_TITLES[phaseId]||_u("Planning your trip…"));
  const sub=S.serverMode==="sample"
    ? esc(_t("sample.loadingSub","Instant Preview · pre-built example, no AI model"))
    : esc(SERVER_LABELS[S.serverMode]||S.serverMode);
  const modeLabel=_t("settings.planningMode","Planning mode");
  const modeIcon=(typeof icon==="function")?icon("sparkles"):"";
  return `<div class="loader" role="status" aria-live="polite">
    <div class="loader-top">
      <div class="spinner" aria-hidden="true"></div>
      <span class="loader-title">${esc(title)}</span>
    </div>
    <div class="loader-sub" role="note"><span class="loader-mode-ico" aria-hidden="true">${modeIcon}</span><span class="loader-mode-text"><span class="loader-mode-label">${esc(modeLabel)}</span><span class="loader-mode-sep" aria-hidden="true">·</span><span class="loader-mode-value">${sub}</span></span></div>
  </div>`;
}
