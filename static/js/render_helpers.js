/* ── render helpers ───────────────────────────────────────────────── */
function updateModeBadge(){
  const txt=document.getElementById("modeBadgeText");
  if(txt){
    // Toolbar shows engine context only — the planning mode is already in the chip subtitle
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    txt.textContent=S.serverMode==="sample"
      ? _u("pre-built example · no model")
      : (SERVER_ENGINES[S.serverMode]||S.serverMode);
  }
  const backend=document.getElementById("eventsBackend");
  if(backend) backend.title=modeDisplay(S.serverMode);
  const chip=document.getElementById("eventsModeChip");
  if(chip) chip.textContent=modeDisplay(S.serverMode,{withEngine:false});
  const note=document.getElementById("sampleNote");
  if(note) note.style.display=S.serverMode==="sample"?"block":"none";
  const side=document.getElementById("sideCol");
  if(side) side.classList.toggle("has-sample", S.serverMode==="sample");
  applyEventsOpenState();
}
function applyEventsOpenState(){
  const pane=document.getElementById("eventsPane");
  if(!pane) return;
  const open=!!S.loading || !!S.agentLogOpen;
  pane.classList.toggle("open", open);
  const btn=document.getElementById("eventsToggle");
  if(btn) btn.setAttribute("aria-expanded", open?"true":"false");
  const chev=document.getElementById("eventsChevron");
  if(chev) chev.style.transform=open?"rotate(180deg)":"";
  const chip=document.getElementById("eventsLiveChip");
  const count=S.agentEventLog.length;
  if(chip){
    const _u=s=>typeof uiText==="function"?uiText(s):s;
    const last=(S.agentStatus&&S.agentStatus.text)?S.agentStatus.text:"";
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
  const reachable=Math.max(S.maxPhase||0,S.phase);
  const onManage=!!(S.phase===9 && S._summaryView==="manage");
  const canManage=reachable>=9 || !!S.itinerary;
  const steps=PHASES.map((p,i)=>{
    const isSummary=i===PHASES.length-1;
    const active=i===S.phase && !(isSummary && onManage);
    const canGo=i<=reachable && !active;
    const groupCls=i<3?" step-user":(i<9?" step-agent":" step-final");
    const cls="step"+groupCls+(active?" active":"")+(canGo?" done":"");
    const attrs=active?'aria-current="step"':"";
    const click=canGo?`onclick="setPhase(${i})"`:"";
    const action=canGo?"button":"div";
    const type=canGo?'type="button"':"";
    const stepId=isSummary?'id="stepSummary"':"";
    const check=canGo&&i<reachable?`<span class="step-check">${icon("check")}</span>`:"";
    return `<${action} ${type} ${stepId} class="${cls}" ${attrs} ${click}><span class="step-icon">${icon(p.icon)}</span><span class="step-label">${esc(typeof i18nT==="function"?i18nT("phase."+p.id,p.label):p.label)}</span>${check}</${action}>`;
  });
  const sep='<span class="stepper-sep" aria-hidden="true"></span>';
  const fullEditLabel=esc(typeof i18nT==="function"?i18nT("summary.editTrip","Edit trip"):"Edit trip");
  const editLabel=esc(typeof i18nT==="function"?i18nT("summary.edit","Edit"):"Edit");
  const manageCls="step step-extra"+(onManage?" active":(canManage?"":" disabled"));
  const manageAttrs=onManage?'aria-current="step"':(canManage?"":'aria-disabled="true"');
  const manageInner=`<span class="step-icon">${icon("edit")}</span><span class="step-label">${editLabel}</span><span class="step-extra-mark" aria-hidden="true">✦</span>`;
  const manageTag=canManage
    ? `<button type="button" id="stepManage" class="${manageCls}" ${manageAttrs} aria-label="${fullEditLabel}" title="${fullEditLabel}" onclick="openManageTrip()">${manageInner}</button>`
    : `<div id="stepManage" class="${manageCls}" ${manageAttrs} title="${fullEditLabel}">${manageInner}</div>`;
  document.getElementById("stepper").innerHTML=steps.slice(0,3).join("")+sep+steps.slice(3,9).join("")+sep+steps[9]+sep+manageTag;
}
function _centerActiveStep(){
  const sc=document.getElementById("stepper");
  if(!sc) return;
  const el=sc.querySelector(".step.active");
  if(!el) return;
  const target=el.offsetLeft-(sc.clientWidth-el.offsetWidth)/2;
  if(Math.abs(sc.scrollLeft-target)>4) sc.scrollTo({left:Math.max(0,target),behavior:"smooth"});
}

function _syncLiveInputs(){
  const originBtn=document.getElementById("profileContinueBtn");
  if(originBtn) originBtn.disabled=!String(S.profile.origin||"").trim();
  const budgetBtn=document.getElementById("budgetContinueBtn");
  if(budgetBtn) budgetBtn.disabled=!S.budget.total||!S.budget.dateFrom||!S.budget.dateTo||!!dateRangeError();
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
function msgs(){
  let errorHtml="";
  if(S.error){
    const _t=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
    const retryBtn=S.lastFailedTask?`<button type="button" class="btn small" onclick="${S.lastFailedTask}()" style="margin-top:12px">${icon("refresh")} ${esc(_t("common.tryAgain","Try Again"))}</button>`:"";
    errorHtml=`<div class="notice" role="alert">
      <div class="notice-title">${icon("warning")} ${esc(_t("error.title","Something went wrong"))}</div>
      <div>${esc(S.error)}</div>
      ${retryBtn}
    </div>`;
  }
  const infoHtml=S.info?`<div class="okbox" role="status">${icon("check")} ${esc(S.info)}</div>`:"";
  return errorHtml+infoHtml;
}
function editingBanner(){
  if(!S.editingFromSummary || !S.itinerary) return "";
  const _u=s=>typeof uiText==="function"?uiText(s):s;
  return `<div class="edit-banner" role="status">
    <span class="edit-banner-text">${icon("info")} ${esc(_u("Editing your trip - changes update the overview."))}</span>
    <button type="button" class="btn small" onclick="setPhase(9)">${esc(_u("← Back to overview"))}</button>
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
    : `${esc(SERVER_LABELS[S.serverMode]||S.serverMode)} · ${esc(SERVER_ENGINES[S.serverMode]||"")}`;
  const hint=S.serverMode==="sample"
    ? _t("sample.loadingHint","Loading a finished example trip — no AI model needed.")
    : _u("Watch planning progress — milestones appear as the agent works.");
  return `<div class="loader" role="status" aria-live="polite">
    <div class="loader-top">
      <div class="spinner" aria-hidden="true"></div>
      <span class="loader-title">${esc(title)}</span>
    </div>
    <div class="loader-sub">${sub}</div>
    <div class="loader-hint">${icon("sparkles")} ${esc(hint)}</div>
  </div>`;
}
