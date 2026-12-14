/* ── settings modal ───────────────────────────────────────────────── */
const _SETTINGS_LS='tw_settings_v1';

const _CHAT_MODES=[
  {id:'agent',       label:'Agent',       title:'General Agent Mode'},
  {id:'agent.fast',  label:'Performance', title:'Performance Mode'},
  {id:'team',        label:'Cluster',     title:'Multi-Agent Cluster Mode'},
  {id:'code.normal', label:'Code',        title:'Code Agent Mode'},
];

const _COUNT_FIELDS=[
  ['Destinations','numDestinations'],
  ['Flights','numFlights'],
  ['Hotels','numHotels'],
  ['Car Rentals','numCarRentals'],
  ['Attractions','numAttractions'],
];

const _ICON_SWARM='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="5" r="2.3"/><circle cx="5" cy="18" r="2.3"/><circle cx="19" cy="18" r="2.3"/><path d="M10.4 7 6.6 15.9M13.6 7l3.8 8.9M7.4 18h9.2"/></svg>';
const _ICON_NATIVE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2.6"/><rect x="9.6" y="9.6" width="4.8" height="4.8" rx="1"/><path d="M9.5 3v3M14.5 3v3M9.5 18v3M14.5 18v3M3 9.5h3M3 14.5h3M18 9.5h3M18 14.5h3"/></svg>';
const _ICON_PLAY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.6"/><path d="M10.2 8.7 15.6 12l-5.4 3.3z" fill="currentColor" stroke="none"/></svg>';
const _ICON_INFO='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.6"/><path d="M12 11.2v4.8M12 7.9h.01"/></svg>';

function _loadSettings(){
  try{
    const s=localStorage.getItem(_SETTINGS_LS);
    if(!s) return;
    const d=JSON.parse(s);
    if(d.serverMode){
      const known=['jiuwenswarm','openjiuwen','sample'];
      S.serverMode=known.includes(d.serverMode)?d.serverMode:'jiuwenswarm';
    }
    if(d.jiuwenswarm_mode){
      const legacy={'agent.plan':'agent','code.plan':'code.normal','team.plan':'team'};
      S.jiuwenswarm_mode=legacy[d.jiuwenswarm_mode]||d.jiuwenswarm_mode;
    }
    if(d.numDestinations)   S.numDestinations=d.numDestinations;
    if(d.numFlights)        S.numFlights=d.numFlights;
    if(d.numHotels)         S.numHotels=d.numHotels;
    if(d.numCarRentals)     S.numCarRentals=d.numCarRentals;
    if(d.numAttractions)    S.numAttractions=d.numAttractions;
  }catch(_){}
}

function _saveSettings(){
  try{
    localStorage.setItem(_SETTINGS_LS,JSON.stringify({
      serverMode:        S.serverMode,
      jiuwenswarm_mode:  S.jiuwenswarm_mode,
      numDestinations: S.numDestinations,
      numFlights:      S.numFlights,
      numHotels:       S.numHotels,
      numCarRentals:   S.numCarRentals,
      numAttractions:  S.numAttractions,
    }));
  }catch(_){}
}

function _restoreSettingsFocus(selector){
  const root=document.getElementById('settingsContent');
  if(!root||!selector) return;
  const target=root.querySelector(selector);
  if(target) target.focus({preventScroll:true});
}

function showSettingsModal(){
  openModal('settingsModal');
  renderSettingsModal();
}
function closeSettingsModal(){
  closeModal('settingsModal');
}

function setServerMode(mode){
  S.serverMode=mode;
  if(mode==='sample'){
    // Instant Preview always uses canonical sample values (never mixed user inputs)
    applyCanonicalSampleState({resetResults:false});
  }
  _saveSettings();
  if(typeof updateModeBadge==="function") updateModeBadge();
  renderSettingsModal();
  if(!S.loading) render();
  _restoreSettingsFocus(`[data-mode="${mode}"]`);
}

function setJiuwenSwarmMode(mode){
  S.jiuwenswarm_mode=mode;
  _saveSettings();
  renderSettingsModal();
  _restoreSettingsFocus(`[data-chat-mode="${mode}"]`);
}

function renderSettingsModal(){
  const el=document.getElementById('settingsContent');
  if(!el) return;
  const mode=S.serverMode;
  const isSample=mode==='sample';

  const engineCard=(id,name,desc,iconHtml,title)=>{
    const active=mode===id;
    return `<button type="button" class="engine-card${active?' is-active':''}" role="radio" aria-checked="${active}" data-mode="${id}" onclick="setServerMode('${id}')" title="${title}">
        <span class="engine-top">
          <span class="engine-icon" aria-hidden="true">${iconHtml}</span>
          <span class="engine-radio" aria-hidden="true"></span>
        </span>
        <span class="engine-name">${name}</span>
        <span class="engine-desc">${desc}</span>
      </button>`;
  };

  let contextHtml='';
  if(mode==='jiuwenswarm'){
    contextHtml=`<div class="settings-subpanel chat-panel">
        <div class="chat-row">
          <span class="chat-label">Chat mode</span>
          <div class="segmented" role="group" aria-label="Deep Planning chat mode">
            ${_CHAT_MODES.map(m=>`<button type="button" class="seg-btn${S.jiuwenswarm_mode===m.id?' is-active':''}" data-chat-mode="${m.id}" onclick="setJiuwenSwarmMode('${m.id}')" title="${m.title}" aria-pressed="${S.jiuwenswarm_mode===m.id}">${m.label}</button>`).join('')}
          </div>
        </div>
        <div class="chat-hint">Explores longer and uses more tokens — a step can take a few minutes. Needs a local JiuwenSwarm gateway.</div>
      </div>`;
  }else if(mode==='openjiuwen'){
    contextHtml=`<div class="settings-subpanel context-panel">
        ${_ICON_INFO}
        <span><strong>Quick Planning</strong> — fast and in-process with your model API key. No gateway needed.</span>
      </div>`;
  }else if(mode==='sample'){
    contextHtml=`<div class="settings-subpanel context-panel">
        ${_ICON_INFO}
        <span><strong>Instant Preview</strong> — loads a finished Paris → Barcelona plan with fixed sample values. No AI model, API key or gateway.</span>
      </div>`;
  }

  const countCells=_COUNT_FIELDS.map(([label,key])=>`
      <label class="count-cell">
        <span class="count-label">${label}</span>
        <input class="count-input" type="number" inputmode="numeric" min="1" max="10" step="1" value="${S[key]||2}" aria-label="${label} per step"
          onfocus="this.select()"
          oninput="S.${key}=Math.max(1,Math.min(10,parseInt(this.value)||2));_saveSettings()"
          onchange="var v=Math.max(1,Math.min(10,parseInt(this.value)||2));S.${key}=v;this.value=v;_saveSettings()">
      </label>`).join('');

  el.innerHTML=`
    <div class="settings-group">
      <h3 class="settings-group-title">Planning mode</h3>
      <div class="engine-grid" role="radiogroup" aria-label="Planning mode">
        ${engineCard('jiuwenswarm','Deep Planning','JiuwenSwarm · slow, thorough, more tokens',_ICON_SWARM,'Deep Planning — connects to a local JiuwenSwarm gateway; slower, uses more tokens, most thorough')}
        ${engineCard('openjiuwen','Quick Planning','openJiuwen Native · fast, in-process, API key',_ICON_NATIVE,'Quick Planning — runs openJiuwen Native in-process with a model API key')}
        ${engineCard('sample','Instant Preview','Sample Trip · pre-built, no AI model',_ICON_PLAY,'Instant Preview — loads a pre-built example trip instantly, no AI model, API key or gateway')}
      </div>
      ${contextHtml}
    </div>

    <div class="settings-group">
      <div class="results-head">
        <h3 class="settings-group-title">Results per step</h3>
        <span class="results-hint">${isSample
          ? "Not used in Instant Preview · applies to AI planning"
          : 'Default 2 · higher counts give more options but take longer'}</span>
      </div>
      <div class="counts-strip" role="group" aria-label="Results per planning step">${countCells}
      </div>
    </div>

    <div class="settings-group">
      <h3 class="settings-group-title">Data &amp; privacy</h3>
      <div class="settings-subpanel context-panel">
        ${_ICON_INFO}
        <span>All trips, revisions, documents and memories stay local on this machine (<code>data/tripwise.db</code>). Back up or restore everything below.</span>
      </div>
      <div class="settings-data-actions">
        <button type="button" class="btn small" id="settingsBackupBtn" onclick="downloadTripWiseBackup()">Download backup</button>
        <label class="btn small settings-data-file">Restore backup<input type="file" id="settingsRestoreInput" accept=".json,application/json" onchange="restoreTripWiseBackup(this)" hidden></label>
        <button type="button" class="btn small" id="settingsExportCurrentBtn" onclick="exportCurrentTripJson()">Export current trip</button>
      </div>
    </div>`;
}

function _downloadJsonFile(obj, filename){
  try{
    const blob=new Blob([JSON.stringify(obj,null,2)],{type:'application/json'});
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a'); a.href=url; a.download=filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(e){ if(typeof showToast==='function') showToast(e.message||'Download failed','error'); }
}

async function downloadTripWiseBackup(){
  try{
    const data=await window.TripLibrary.api('/backup');
    const stamp=new Date().toISOString().slice(0,10);
    _downloadJsonFile(data, `tripwise-backup-${stamp}.json`);
    showToast('Backup downloaded');
  }catch(e){ showToast(e.message||'Could not download backup','error'); }
}

async function restoreTripWiseBackup(input){
  const file=input && input.files && input.files[0];
  if(!file) return;
  try{
    const text=await file.text();
    const payload=JSON.parse(text);
    const res=await window.TripLibrary.api('/restore',{method:'POST',body:JSON.stringify(payload)});
    input.value='';
    if(window.TripLibrary && window.TripLibrary.listServerTrips){
      const list=await window.TripLibrary.listServerTrips();
      if(list) S._serverTrips=list;
    }
    showToast(`Restored ${res.tripsRestored||0} trip(s) from backup`);
    renderSettingsModal();
  }catch(e){ showToast(e.message||'Invalid backup file','error'); }
}

async function exportCurrentTripJson(){
  if(!S._serverTripId){ showToast('Save or open a trip first.','error'); return; }
  try{
    const data=await window.TripLibrary.api(`/trips/${S._serverTripId}/export`);
    _downloadJsonFile(data, `tripwise-trip-${S._serverTripId}.json`);
    showToast('Trip exported');
  }catch(e){ showToast(e.message||'Could not export trip','error'); }
}

// Restore saved settings on page load
_loadSettings();
