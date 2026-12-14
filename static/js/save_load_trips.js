/* ── Save / Load trips ────────────────────────────────────────────── */
const _SAVE_KEY='tripwise_saves';
function getSavedTrips(){ try{return JSON.parse(localStorage.getItem(_SAVE_KEY)||'[]');}catch{return [];} }
function saveTrip(){
  const dest=S.selectedDest!=null?S.destinations[S.selectedDest]:null;
  const name=dest?`${dest.name}, ${dest.country}`:'My Trip';
  const snap=typeof _compactSnapshot==="function"?_compactSnapshot():{...S};
  const saves=getSavedTrips();
  saves.unshift({
    name,
    date:`${fmtDate(S.budget.dateFrom)} – ${fmtDate(S.budget.dateTo)}`,
    savedAt:new Date().toLocaleString(),
    state:snap
  });
  if(saves.length>12) saves.pop();
  try{
    localStorage.setItem(_SAVE_KEY,JSON.stringify(saves));
    const btn=document.getElementById('saveTripBtn');
    if(btn){
      btn.innerHTML=`${icon("check")} Saved!`;
      btn.classList.add('success');
      setTimeout(()=>{btn.innerHTML=`${icon("save")} Save Trip`;btn.classList.remove('success');},2200);
    }
    showToast('Trip saved to My Trips');
  }catch(e){
    showToast('Could not save — storage is full.','error');
  }
}
function _refocusSavedModal(){
  const root=document.getElementById('savedTripsModal');
  if(!root) return;
  const target=root.querySelector('.saved-trip-item')||root.querySelector('.settings-close');
  if(target) target.focus({preventScroll:true});
}
function cancelDeleteTrip(ev){
  ev.stopPropagation();
  S._confirmDeleteTrip=null;
  renderSavedTripsModal();
  _refocusSavedModal();
}
function deleteSavedTrip(idx,ev){
  ev.stopPropagation();
  if(S._confirmDeleteTrip!==idx){
    S._confirmDeleteTrip=idx;
    renderSavedTripsModal();
    const btn=document.querySelector('#savedTripsContent .saved-trip-del.confirm');
    if(btn) btn.focus({preventScroll:true});
    return;
  }
  const saves=getSavedTrips();
  saves.splice(idx,1);
  localStorage.setItem(_SAVE_KEY,JSON.stringify(saves));
  S._confirmDeleteTrip=null;
  renderSavedTripsModal();
  _refocusSavedModal();
  showToast('Saved trip deleted');
}
function loadSavedTrip(idx){
  const saves=getSavedTrips(); if(!saves[idx]) return;
  const restored=typeof _restoreSnapshot==="function"?_restoreSnapshot(saves[idx].state):saves[idx].state;
  Object.assign(S,restored);
  if(typeof _afterTripRestore==="function") _afterTripRestore();
  S.packingChecked=S.packingChecked||{};
  closeSavedTripsModal();
  render();
  window.scrollTo({top:0,behavior:"smooth"});
  if(PHASES[S.phase].id==="summary"){ setTimeout(initTripMap,80); startLocalTime(); startCountdown(); }
}
function showSavedTripsModal(){
  openModal('savedTripsModal');
  renderSavedTripsModal();
}
function closeSavedTripsModal(){ closeModal('savedTripsModal'); }
function renderSavedTripsModal(){
  const saves=getSavedTrips();
  const el=document.getElementById('savedTripsContent'); if(!el) return;
  if(!saves.length){
    el.innerHTML=`<div class="empty-state" style="padding:32px 16px">
      <div class="empty-icon">${icon("folder")}</div>
      <div class="empty-title">No saved trips yet</div>
      <div class="muted" style="font-size:13px">Finish planning a trip and choose <strong>Save Trip</strong> on the summary to keep it here.</div>
    </div>`;
    return;
  }
  el.innerHTML=saves.map((t,i)=>{
    const confirming=S._confirmDeleteTrip===i;
    return `<div class="saved-trip-item" role="button" tabindex="0" onclick="loadSavedTrip(${i})" onkeydown="cardKey(event)">
      <div style="flex:1;min-width:0">
        <div class="saved-trip-name">${esc(t.name)}</div>
        <div class="saved-trip-meta">${icon("calendar")} ${esc(t.date)} · saved ${esc(t.savedAt)}</div>
      </div>
      ${confirming
        ? `<button type="button" class="saved-trip-del confirm" onclick="deleteSavedTrip(${i},event)" aria-label="Confirm delete ${esc(t.name)}">Delete?</button>
           <button type="button" class="saved-trip-cancel" onclick="cancelDeleteTrip(event)" aria-label="Cancel delete">Cancel</button>`
        : `<button type="button" class="saved-trip-del" onclick="deleteSavedTrip(${i},event)" aria-label="Delete saved trip ${esc(t.name)}" title="Delete trip">${icon("trash")}</button>`}
    </div>`;
  }).join('');
}
