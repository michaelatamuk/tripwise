/* ── settings modal ───────────────────────────────────────────────── */
const _SETTINGS_LS='tw_settings_v1';
function _st(msg){ return (typeof translateToast==='function') ? translateToast(String(msg==null?'':msg)) : String(msg==null?'':msg); }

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
    if(Object.prototype.hasOwnProperty.call(d,'assistantDebugLog')) S.assistantDebugLog=!!d.assistantDebugLog;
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
      assistantDebugLog: !!S.assistantDebugLog,
    }));
  }catch(_){}
}

function _restoreSettingsFocus(selector){
  const root=document.getElementById('settingsContent');
  if(!root||!selector) return;
  const target=root.querySelector(selector);
  if(target) target.focus({preventScroll:true});
}

/* ── Control Room shell: panes, nav, search, disclosures ── */
const _SETTINGS_NAV=[
  {group:'navPlan', id:'planning', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 13.7 9l5.5 1.7-5.5 1.7L12 18l-1.7-5.6L4.8 10.7 10.3 9z"/><path d="M18.5 16.5v4M16.5 18.5h4"/></svg>', titleKey:'settings.pane.planning', titleDef:'Planning & AI', descKey:'settings.pane.planningDesc', descDef:'Choose how TripWise plans your trip.'},
  {group:'navPlan', id:'assistant', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5l1.7 4.6 4.6 1.7-4.6 1.7L12 16l-1.7-4.5L5.7 9.8l4.6-1.7z"/><path d="M18.5 15.5v4M16.5 17.5h4"/></svg>', titleKey:'agent.prefsTitle', titleDef:'Assistant preferences', descKey:'agent.prefsSub', descDef:'How the assistant should shape suggestions for this trip.'},
  {group:'navPlan', id:'memory', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18h6M10 21h4M12 3.5a6 6 0 0 0-3.6 10.8c.6.5 1 1.2 1 2V17h5.2v-.7c0-.8.4-1.5 1-2A6 6 0 0 0 12 3.5z"/></svg>', titleKey:'settings.pane.memory', titleDef:'Travel memory', descKey:'settings.pane.memoryDesc', descDef:'Preferences TripWise remembers for future plans.'},
  {group:'navTrip', id:'account', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.4"/><path d="M5.2 19.2c.9-3 3.4-4.6 6.8-4.6s5.9 1.6 6.8 4.6"/></svg>', titleKey:'settings.pane.account', titleDef:'Account & sync', descKey:'settings.pane.accountDesc', descDef:'Sign in to sync trips across devices and plan together.'},
  {group:'navApp', id:'region', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.2"/><path d="M3.8 12h16.4M12 3.8c2.3 2.4 3.4 5.2 3.4 8.2s-1.1 5.8-3.4 8.2c-2.3-2.4-3.4-5.2-3.4-8.2S9.7 6.2 12 3.8z"/></svg>', titleKey:'settings.pane.region', titleDef:'Language & format', descKey:'settings.pane.regionDesc', descDef:'Language, date & number format, distance units and exchange rates.'},
  {group:'navApp', id:'notifications', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.2 16.4V11a5.8 5.8 0 0 1 11.6 0v5.4l1.5 1.6H4.7z"/><path d="M10 20.2a2.2 2.2 0 0 0 4 0"/></svg>', titleKey:'settings.notifications', titleDef:'Notifications', descKey:'settings.pane.notificationsDesc', descDef:'Choose where Trip Watch alerts reach you.'},
  {group:'navApp', id:'privacy', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.6 19 6v5.4c0 4.3-2.8 7.4-7 9-4.2-1.6-7-4.7-7-9V6z"/><path d="m9.2 12 2 2 3.7-4"/></svg>', titleKey:'settings.data', titleDef:'Privacy & data', descKey:'settings.pane.privacyDesc', descDef:'Your trips stay on this device. Back them up or take them with you.'}
];
const _SETTINGS_SEARCH_INDEX=[
  {section:'planning', title:'Planning mode', keywords:'deep quick instant preview engine planning mode', target:''},
  {section:'planning', title:'Results per step', keywords:'destinations flights hotels car rentals attractions counts results', target:'.counts-strip'},
  {section:'assistant', title:'Assistant preferences', keywords:'assistant preferences goal pace walking quiet hours language translate', target:''},
  {section:'planning', title:'AI connection', keywords:'api key model base url openjiuwen quick planning', target:'#setOpenjiuwenKey'},
  {section:'memory', title:'Travel memory', keywords:'memory preferences travel style interests budget pace hotels', target:'#settingsMemory'},
  {section:'account', title:'Sign in', keywords:'account email magic link sign in code login', target:'#settingsAccountEmail'},
  {section:'account', title:'Sync between devices', keywords:'sync devices version conflict upload', target:'#settingsSyncNowBtn'},
  {section:'region', title:'Language', keywords:'language english русский עברית 中文 locale region', target:'#settingsLanguage'},
  {section:'region', title:'Distance units', keywords:'units metric imperial kilometres miles km mi', target:'#settingsUnits'},
  {section:'region', title:'Exchange rates', keywords:'currency fx rates refresh snapshot exchange', target:'#settingsFxRefreshBtn'},
  {section:'notifications', title:'Browser push', keywords:'push notifications browser permission', target:'#settingsPushEnableBtn'},
  {section:'notifications', title:'Email alerts', keywords:'notifications email smtp mail server', target:'#setNotifyEmail'},
  {section:'notifications', title:'Mail server (SMTP)', keywords:'smtp host port user password mail server email', target:'#setSmtpHost'},
  {section:'notifications', title:'Phone webhook', keywords:'webhook ntfy phone token url notifications', target:'#setWebhookUrl'},
  {section:'notifications', title:'Send test notification', keywords:'test notification email push webhook', target:'#settingsSendTestBtn'},
  {section:'privacy', title:'Backup & restore', keywords:'backup restore export data privacy download upload json', target:'#settingsBackupBtn'},
  {section:'privacy', title:'Booking partner tags', keywords:'affiliate partner tags hotel flight car booking', target:'#setAffiliateHotel'},
  {section:'privacy', title:'Assistant logger', keywords:'debug log assistant logger events troubleshooting diagnostics', target:'#setAssistantDebug'}
];
function settingsSetAssistantDebug(on){
  S.assistantDebugLog=!!on;
  if(!S.assistantDebugLog && S._railMode==='log'){ S._railMode='draft'; S._railFocusMode='draft'; }
  _saveSettings();
  renderSettingsModal();
  if(typeof render==='function') render();
}
function _settingsUI(){
  if(!S._settingsUI) S._settingsUI={section:'planning',query:'',mobileView:'list',open:{},confirm:null};
  if(!_SETTINGS_NAV.some(n=>n.id===S._settingsUI.section)) S._settingsUI.section='planning';
  return S._settingsUI;
}
function _settingsIsMobile(){ return typeof window!=='undefined' && window.matchMedia && window.matchMedia('(max-width:860px)').matches; }
function _settingsT(k,d){ return typeof i18nT==='function'?i18nT(k,d):d; }
function _settingsNavSummary(id){
  const mode=S.serverMode;
  if(id==='planning') return mode==='jiuwenswarm'?'Deep Planning':(mode==='openjiuwen'?'Quick Planning':'Instant Preview');
  if(id==='account'){ const a=_accountState(); return a.user?String(a.user.email||''):_settingsT('settings.optional','Optional'); }
  if(id==='region'){ const loc=typeof getLocale==='function'?getLocale():'en'; const u=typeof unitSystem==='function'?unitSystem():'metric'; return loc.toUpperCase()+' · '+(u==='imperial'?'mi':'km'); }
  if(id==='notifications') return '';
  if(id==='privacy') return _settingsT('settings.onDevice','On device');
  return '';
}
function _settingsNavHtml(u){
  const q=(u.query||'').trim().toLowerCase();
  if(q){
    const hits=_SETTINGS_SEARCH_INDEX.filter(it=>{
      const hay=(it.title+' '+it.keywords+' '+_settingsT(_SETTINGS_NAV.find(n=>n.id===it.section)?.titleKey||'', _SETTINGS_NAV.find(n=>n.id===it.section)?.titleDef||'')).toLowerCase();
      return hay.includes(q);
    });
    if(!hits.length) return `<div class="settings-nav-empty">${esc(_settingsT('settings.noResults','No settings match your search.'))}</div>`;
    return `<div class="settings-nav-results">${hits.map(it=>`<button type="button" class="settings-nav-result" onclick="settingsSelectPane('${it.section}','${esc(it.target||'')}')"><span>${esc(_settingsT('settings.searchResult.'+it.section+'.'+it.title, it.title))}</span><small>${esc(_settingsT((_SETTINGS_NAV.find(n=>n.id===it.section)||{}).titleKey||'', (_SETTINGS_NAV.find(n=>n.id===it.section)||{}).titleDef||''))}</small></button>`).join('')}</div>`;
  }
  let html='', lastGroup='';
  for(const n of _SETTINGS_NAV){
    if(n.group!==lastGroup){
      lastGroup=n.group;
      html+=`<div class="settings-nav-group">${esc(_settingsT('settings.'+n.group, n.group==='navPlan'?'Plan':n.group==='navTrip'?'Trip':'App'))}</div>`;
    }
    const active=u.section===n.id;
    const sub=_settingsNavSummary(n.id);
    html+=`<button type="button" class="settings-nav-item${active?' active':''}" data-settings-nav="${n.id}" ${active?'aria-current="page"':''} onclick="settingsSelectPane('${n.id}')">${n.icon}<span class="sc-nav-text"><span class="sc-nav-label">${esc(_settingsT(n.titleKey,n.titleDef))}</span>${sub?`<span class="sc-nav-sub" title="${esc(sub)}">${esc(sub)}</span>`:''}</span></button>`;
  }
  return html;
}
function _settingsUpdateChrome(){
  const u=_settingsUI();
  const nav=_SETTINGS_NAV.find(n=>n.id===u.section)||_SETTINGS_NAV[0];
  const modal=document.getElementById('settingsShell');
  if(modal){ modal.dataset.section=nav.id; modal.dataset.mobileView=u.mobileView||'list'; }
  document.querySelectorAll('.settings-pane').forEach(p=>{ p.hidden=p.dataset.settingsPane!==nav.id; });
  const title=document.getElementById('settingsPaneTitle');
  if(title) title.textContent=_settingsT(nav.titleKey,nav.titleDef);
  const sub=document.getElementById('settingsSubtitle');
  if(sub) sub.textContent=_settingsT(nav.descKey,nav.descDef);
  const kEl=document.getElementById('settingsPaneKicker');
  if(kEl) kEl.textContent=_settingsT('settings.'+nav.group,nav.group==='navPlan'?'Plan':nav.group==='navTrip'?'Trip':'App');
  const navEl=document.getElementById('settingsNav');
  if(navEl) navEl.innerHTML=_settingsNavHtml(u);
  const search=document.getElementById('settingsSearch');
  if(search && search.value!==(u.query||'')) search.value=u.query||'';
  const clear=document.getElementById('settingsSearchClear');
  if(clear) clear.hidden=!(u.query||'').trim();
}
function settingsSelectPane(key, target){
  const u=_settingsUI();
  if(!_SETTINGS_NAV.some(n=>n.id===key)) key='planning';
  u.section=key; u.mobileView='detail'; u.query='';
  _settingsUpdateChrome();
  const body=document.getElementById('settingsContent');
  if(body) body.scrollTop=0;
  const modal=document.getElementById('settingsShell');
  if(modal) modal.dataset.mobileView='detail';
  if(target){
    const t=document.querySelector(target);
    if(t){
      const disc=t.closest('.sc-disc-body');
      if(disc && disc.hidden){
        const btn=document.querySelector(`.sc-disclosure[aria-controls="${disc.id}"]`);
        if(btn){ u.open[disc.id.replace('scDisc-','')]=true; btn.setAttribute('aria-expanded','true'); disc.hidden=false; }
      }
      setTimeout(()=>{ try{ t.scrollIntoView({block:'center'}); if(t.focus) t.focus({preventScroll:true}); }catch(_){} }, 30);
    }
    return;
  }
  const title=document.getElementById('settingsPaneTitle');
  if(title) setTimeout(()=>{ try{ title.focus({preventScroll:true}); }catch(_){} }, 20);
  if(_settingsIsMobile()){ const back=document.getElementById('settingsBackBtn'); if(back) setTimeout(()=>{ try{ back.focus({preventScroll:true}); }catch(_){} }, 20); }
  if(key==='memory' && typeof window.loadMemories==='function') setTimeout(()=>{ try{ window.loadMemories(); }catch(_){} }, 0);
  if(key==='assistant' && typeof window.mountAssistantSettingsPane==='function') setTimeout(()=>{ try{ window.mountAssistantSettingsPane(); }catch(_){} }, 0);
}
function settingsMobileBack(){
  const u=_settingsUI(); u.mobileView='list'; u.query='';
  const modal=document.getElementById('settingsShell');
  if(modal) modal.dataset.mobileView='list';
  const nav=document.getElementById('settingsNav'); if(nav) nav.innerHTML=_settingsNavHtml(u);
  const search=document.getElementById('settingsSearch'); if(search){ search.value=''; }
  const clear=document.getElementById('settingsSearchClear'); if(clear) clear.hidden=true;
  const rail=document.querySelector('.settings-rail'); if(rail) rail.scrollTop=0;
  const active=document.querySelector(`.settings-nav-item[data-settings-nav="${u.section}"]`);
  if(active) setTimeout(()=>{ try{ active.focus({preventScroll:true}); }catch(_){} }, 20);
}
function settingsSearchInput(val){
  const u=_settingsUI(); u.query=String(val||'').slice(0,80);
  const nav=document.getElementById('settingsNav'); if(nav) nav.innerHTML=_settingsNavHtml(u);
  const clear=document.getElementById('settingsSearchClear'); if(clear) clear.hidden=!(u.query||'').trim();
}
function settingsClearSearch(){
  const u=_settingsUI(); u.query='';
  const search=document.getElementById('settingsSearch'); if(search){ search.value=''; search.focus(); }
  settingsSearchInput('');
}
function settingsOpenLanguagePane(){
  settingsSelectPane('region', '#settingsLanguage');
}
function settingsToggleDisclosure(key, btn){
  const u=_settingsUI();
  const body=document.getElementById(btn.getAttribute('aria-controls'));
  const currently=btn.getAttribute('aria-expanded')==='true';
  const next=!currently;
  u.open[key]=next;
  btn.setAttribute('aria-expanded', next?'true':'false');
  if(body) body.hidden=!next;
}
function settingsStepCount(bindKey, delta){
  const next=Math.max(1,Math.min(10,(parseInt(S[bindKey],10)||2)+delta));
  S[bindKey]=next; _saveSettings();
  const cell=document.querySelector(`.count-cell[data-count-key="${bindKey}"]`);
  const inp=cell?cell.querySelector('.count-input'):null;
  if(inp) inp.value=next;
  const cellBtn=document.querySelector(`#settingsCount_${bindKey}`);
  if(cellBtn) cellBtn.value=next;
}
function settingsSetLocale(code){
  if(typeof setLocale==='function') setLocale(code);
  setTimeout(()=>{ const b=document.querySelector(`.sc-choice[data-locale="${code}"]`); if(b) b.focus({preventScroll:true}); }, 30);
}
function settingsSetUnits(val){
  const v=(val==='imperial')?'imperial':'metric';
  const sel=document.getElementById('settingsUnitSystem'); if(sel) sel.value=v;
  document.querySelectorAll('.sc-seg-btn[data-unit]').forEach(b=>{ const on=b.dataset.unit===v; b.classList.toggle('is-active',on); b.setAttribute('aria-checked',on?'true':'false'); });
  if(typeof setUnitSystem==='function') setUnitSystem(v);
}
function settingsAskConfirm(kind){ const u=_settingsUI(); u.confirm=kind; renderSettingsModal(); }
function settingsCancelConfirm(){ const u=_settingsUI(); u.confirm=null; renderSettingsModal(); }
function _settingsLocLabel(code){
  return code==='ru'?'Русский':code==='he'?'עברית':code==='zh'?'简体中文':'English';
}
function _settingsDisclosure(key,title,summary,body,openDefault){
  const u=_settingsUI();
  const open=(u.open[key]!==undefined)?!!u.open[key]:!!openDefault;
  return `<div class="sc-disclosure-wrap"><button type="button" class="sc-disclosure" aria-expanded="${open?'true':'false'}" aria-controls="scDisc-${key}" onclick="settingsToggleDisclosure('${key}',this)"><span>${title}</span><span class="sc-disclosure-right">${summary||''}<svg class="sc-chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></span></button><div class="sc-disc-body" id="scDisc-${key}" ${open?'':'hidden'}>${body}</div></div>`;
}

function showSettingsModal(){
  const u=_settingsUI();
  u.query=''; u.confirm=null; u.mobileView=_settingsIsMobile()?'list':'detail';
  openModal('settingsModal');
  renderSettingsModal();
  if(typeof refreshPushStatus==='function') refreshPushStatus();
  loadAccountState();
  if(window.TripLibrary && window.TripLibrary.api){
    window.TripLibrary.api('/currency/snapshot').then(s=>{ if(s && s.rates && typeof applyFxSnapshot==='function') applyFxSnapshot(s); }).catch(()=>{});
  window.TripLibrary.api('/settings').then(res=>{
      S._remoteSettings = (res && res.settings) || {};
      const modal = document.getElementById('settingsModal');
      if(modal && modal.style.display !== 'none') renderSettingsModal();
    }).catch(()=>{});
  }
}

function _accountState(){
  if(!S._account) S._account = { user: null, loaded: false, busy: false, message: '', devToken: '' };
  return S._account;
}
function _groupState(){
  if(!S._groupUI) S._groupUI = { members: [], pending: [], comments: [], voteTopics: [], negotiation: null, inboundToken: '', inboundPath: '', inboundMessage: '', loadedFor: '', message: '', error: '', busy: false };
  return S._groupUI;
}
async function loadTripGroupState(){
  const g = _groupState();
  const a = _accountState();
  const tripId = S._serverTripId || '';
  g.message = g.message || '';
  if(!a.user || !tripId){ g.members = []; g.pending = []; g.comments = []; g.voteTopics = []; g.negotiation = null; g.inboundToken = ''; g.inboundPath = ''; g.loadedFor = ''; return; }
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/members`);
    g.members = (res && res.members) || [];
    g.pending = (res && res.pendingInvites) || [];
    const inboundRes = await window.TripLibrary.api(`/trips/${tripId}/inbound-token`).catch(() => null);
    g.inboundToken = (inboundRes && inboundRes.token) || '';
    g.inboundPath = (inboundRes && inboundRes.path) || '';
    const isMember = g.members.some(m => m.userId === a.user.id || (m.email || '').toLowerCase() === (a.user.email || '').toLowerCase());
    if(isMember){
      const [commentsRes, votesRes, negotiationRes] = await Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/comments`).catch(() => ({ comments: [] })),
        window.TripLibrary.api(`/trips/${tripId}/votes`).catch(() => ({ topics: [] })),
        window.TripLibrary.api(`/trips/${tripId}/group/negotiation`).catch(() => null),
      ]);
      g.comments = (commentsRes && commentsRes.comments) || [];
      g.voteTopics = (votesRes && votesRes.topics) || [];
      g.negotiation = negotiationRes || null;
    } else {
      g.comments = []; g.voteTopics = []; g.negotiation = null;
    }
    g.loadedFor = tripId; g.error = '';
  }catch(e){
    g.members = []; g.pending = []; g.comments = []; g.voteTopics = []; g.inboundToken = ''; g.inboundPath = ''; g.loadedFor = tripId; g.error = e.message || '';
  }
}
async function settingsRotateInbound(){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/inbound-token/rotate`, { method:'POST', body: JSON.stringify({}) });
    g.inboundToken = res.token; g.inboundPath = res.path;
    g.inboundMessage = 'New forwarding code created — the old one no longer works.';
    _refreshGroupUI();
  }catch(e){ g.inboundMessage = e.message || 'Could not create a new forwarding code'; _refreshGroupUI(); }
}
async function settingsImportForwardedEmail(){
  const g = _groupState();
  const el = document.getElementById('settingsInboundText');
  const text = el ? String(el.value || '').trim() : '';
  if(!text){ g.inboundMessage = 'Paste the confirmation email text first.'; _refreshGroupUI(); return; }
  if(!g.inboundToken){ g.inboundMessage = 'Forwarding code is not ready yet.'; _refreshGroupUI(); return; }
  g.inboundMessage = 'Reading forwarded email…'; _refreshGroupUI();
  try{
    const res = await window.TripLibrary.api(`/inbound/email/${g.inboundToken}`, { method:'POST', body: JSON.stringify({ text }) });
    const b = (res && res.bookings && res.bookings[0]) || {};
    g.inboundMessage = `Parsed ${b.type || 'booking'} confirmation: ${b.provider || 'provider'} ${b.confirmation || ''} · total ${b.currency || 'USD'} ${b.price || 0}. It is saved in Booking Inbox documents; open Booking Inbox to review and apply it.`;
    _refreshGroupUI();
    if(typeof showToast === 'function') showToast('Forwarded email parsed');
  }catch(e){ g.inboundMessage = e.message || 'Could not read a booking confirmation in this email'; _refreshGroupUI(); }
}
async function settingsAddComment(){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const el = document.getElementById('settingsCommentInput');
  const body = el ? String(el.value || '').trim() : '';
  if(!body){ g.message = 'Write a comment first.'; _refreshGroupUI(); return; }
  try{
    await window.TripLibrary.api(`/trips/${tripId}/comments`, { method:'POST', body: JSON.stringify({ body }) });
    g.message = 'Comment posted.'; await loadTripGroupState(); _refreshGroupUI();
  }catch(e){ g.message = e.message || 'Could not post comment'; _refreshGroupUI(); }
}
async function settingsDeleteComment(id){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/comments/${id}`, { method:'DELETE' });
    await loadTripGroupState(); _refreshGroupUI();
  }catch(e){ g.message = e.message || 'Could not delete comment'; _refreshGroupUI(); }
}
function _syncState(){
  if(!S._syncUI) S._syncUI = { busy: false, message: '', conflict: null };
  return S._syncUI;
}
async function settingsSyncNow(){
  const u = _syncState(); const a = _accountState();
  if(!a.user){ u.message = 'Sign in above first.'; _refreshGroupUI(); return; }
  if(!S._serverTripId){ u.message = 'Open or save a trip first.'; _refreshGroupUI(); return; }
  u.busy = true; u.message = 'Syncing…'; u.conflict = null; _refreshGroupUI();
  try{
    const res = await window.TripStore.pushSync('Synced from this device');
    u.busy = false;
    if(res.status === 'synced'){ u.message = `Synced. This trip is at version ${res.revisionSeq}.`; showToast('Trip synced'); }
    else if(res.status === 'queued'){ u.message = 'No internet right now — your changes are saved on this device and will upload automatically when connection returns.'; }
    else if(res.status === 'conflict'){
      u.conflict = res;
      u.message = 'Another device changed this trip first. Load the latest version, then make your changes again.';
    }
    _refreshGroupUI();
  }catch(e){ u.busy = false; u.message = e.message || 'Could not sync this trip'; _refreshGroupUI(); }
}
async function settingsLoadLatestVersion(){
  const u = _syncState();
  const conflict = u.conflict;
  if(!conflict || !conflict.serverState){ u.message = 'No newer version to load.'; _refreshGroupUI(); return; }
  try{
    const ok = await window.TripLibrary.restoreLegacyFromServer(conflict.serverState);
    S._serverRevisionSeq = conflict.serverRevisionSeq || S._serverRevisionSeq;
    if(ok){ if(window.TripStore) TripStore._clearPending && TripStore._clearPending(S._serverTripId); }
    u.conflict = null;
    u.message = ok ? `Loaded the latest version (version ${S._serverRevisionSeq}).` : 'Could not load the latest version on this screen.';
    if(typeof render === 'function') render();
    _refreshGroupUI(); showToast('Loaded latest version');
  }catch(e){ u.message = e.message || 'Could not load latest version'; _refreshGroupUI(); }
}
async function settingsApplyVoteWinner(topicRef, choice){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const key = String(choice || '').trim().toLowerCase();
  const variantId = (key === 'value' || key === 'balanced' || key === 'experience') ? key : '';
  if(!tripId || !variantId){ g.message = 'Only plan choices Value / Balanced / Experience can be applied automatically.'; _refreshGroupUI(); return; }
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/scenarios/choose`, {
      method:'POST', body: JSON.stringify({ variantId, baseRevisionSeq: S._serverRevisionSeq }),
    });
    S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
    if(window.TripStore && res && res.trip){ try{ TripStore.set(res.trip); }catch(_){} }
    if(window._refreshRichLegacyView) await window._refreshRichLegacyView();
    if(window.TripLibrary && res && res.trip && S._richDemo === false){ try{ await window.TripLibrary.restoreLegacyFromServer(res.trip); }catch(_){} }
    g.message = `Applied winning plan choice: ${variantId}.`;
    await loadTripGroupState(); _refreshGroupUI();
    if(typeof render === 'function') render();
    showToast(`Plan updated: ${variantId}`);
  }catch(e){ g.message = e.message || 'Could not apply plan choice'; _refreshGroupUI(); }
}
async function settingsProposeGroupChoice(optionRef, choice){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/group/negotiation/propose`, {
      method:'POST', body: JSON.stringify({ optionRef, choice }),
    });
    g.message = _tgT('group.negotiationProposed','Group choice proposal created — review it in Assistant → Proposals.');
    await loadTripGroupState(); _refreshGroupUI();
    if(typeof showToast === 'function') showToast(g.message);
  }catch(e){ g.message = e.message || 'Could not create group choice proposal'; _refreshGroupUI(); }
}
async function settingsCastVote(){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const topicEl = document.getElementById('settingsVoteTopic');
  const choiceEl = document.getElementById('settingsVoteChoice');
  const optionRef = topicEl ? String(topicEl.value || '').trim() : '';
  const choice = choiceEl ? String(choiceEl.value || '').trim() : '';
  if(!optionRef || !choice){ g.message = 'Enter a vote topic and your choice.'; _refreshGroupUI(); return; }
  try{
    await window.TripLibrary.api(`/trips/${tripId}/votes`, { method:'POST', body: JSON.stringify({ optionRef, choice }) });
    g.message = 'Vote saved.'; await loadTripGroupState(); _refreshGroupUI();
  }catch(e){ g.message = e.message || 'Could not save vote'; _refreshGroupUI(); }
}
async function loadAccountState(){
  const a = _accountState();
  if(!window.TripLibrary || !window.TripLibrary.api) return;
  try{
    const res = await window.TripLibrary.api('/auth/me');
    a.user = (res && res.user) || null;
    a.loaded = true;
  }catch(_){ a.loaded = true; }
  await loadTripGroupState();
  const modal = document.getElementById('settingsModal');
  if(modal && modal.style.display !== 'none') renderSettingsModal();
  const tg = document.getElementById('tripGroupModal');
  if(tg && tg.style.display !== 'none') renderTripGroupModal();
}
async function settingsInviteMember(){
  const g = _groupState(); const a = _accountState();
  const tripId = S._serverTripId || '';
  if(!a.user || !tripId){ g.message = 'Sign in and open a trip first.'; _refreshGroupUI(); return; }
  const emailEl = document.getElementById('settingsInviteEmail');
  const roleEl = document.getElementById('settingsInviteRole');
  const email = emailEl ? String(emailEl.value||'').trim() : '';
  const role = roleEl ? roleEl.value : 'editor';
  if(!email){ g.message = 'Enter an email to invite.'; _refreshGroupUI(); return; }
  g.busy = true; _refreshGroupUI();
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/invites`, { method:'POST', body: JSON.stringify({ email, role }) });
    const inv = res && res.invite;
    g.busy = false;
    if(inv && inv.devToken){
      g.message = `Local mode: invite code for ${inv.email}: ${inv.devToken}`;
    } else {
      g.message = `Invitation sent to ${email}.`;
    }
    g.pending = []; await loadTripGroupState();
    _refreshGroupUI(); showToast('Invitation created');
  }catch(e){ g.busy = false; g.message = e.message || 'Could not invite this person'; _refreshGroupUI(); }
}
async function settingsAcceptInvite(){
  const g = _groupState(); const a = _accountState();
  if(!a.user){ g.message = 'Sign in first, then enter the invite code.'; _refreshGroupUI(); return; }
  const codeEl = document.getElementById('settingsInviteCode');
  const token = codeEl ? String(codeEl.value||'').trim() : '';
  if(!token){ g.message = 'Enter the invite code.'; _refreshGroupUI(); return; }
  g.busy = true; _refreshGroupUI();
  try{
    const res = await window.TripLibrary.api('/invites/accept', { method:'POST', body: JSON.stringify({ token }) });
    g.busy = false; g.message = `You joined the trip as ${res && res.role ? res.role : 'member'}.`;
    await loadTripGroupState(); _refreshGroupUI(); showToast('Invite accepted');
  }catch(e){ g.busy = false; g.message = e.message || 'Could not accept invite'; _refreshGroupUI(); }
}
async function settingsChangeMemberRole(userId, role){
  const g = _groupState(); const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/members/${userId}`, { method:'PATCH', body: JSON.stringify({ role }) });
    g.message = 'Role updated.'; await loadTripGroupState(); _refreshGroupUI();
  }catch(e){ g.message = e.message || 'Could not change role'; _refreshGroupUI(); }
}
async function settingsRemoveMember(userId){
  const g = _groupState(); const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/members/${userId}`, { method:'DELETE' });
    g.message = 'Member removed.'; await loadTripGroupState(); _refreshGroupUI();
  }catch(e){ g.message = e.message || 'Could not remove member'; _refreshGroupUI(); }
}
async function settingsSendMagicLink(){
  const a = _accountState();
  const el = document.getElementById('settingsAccountEmail');
  const email = el ? String(el.value||'').trim() : '';
  if(!email){ a.message = 'Enter your email first.'; renderSettingsModal(); return; }
  a.pendingEmail = email;
  a.busy = true; a.message = ''; a.devToken = '';
  renderSettingsModal();
  try{
    const res = await window.TripLibrary.api('/auth/magic-link', { method:'POST', body: JSON.stringify({ email }) });
    a.busy = false;
    if(res && res.devToken){
      a.devToken = res.devToken;
      a.message = 'Local mode: no email is configured, so here is your one-time sign-in code: ' + res.devToken;
    } else {
      a.message = 'Check your email for the sign-in link/code, then enter it below.';
    }
    renderSettingsModal();
  }catch(e){
    a.busy = false; a.message = e.message || 'Could not send the sign-in link'; renderSettingsModal();
  }
}
async function settingsVerifyCode(tokenOverride){
  const a = _accountState();
  const input = document.getElementById('settingsAccountCode');
  const token = tokenOverride || (input ? String(input.value||'').trim() : '') || a.devToken || '';
  if(!token){ a.message = 'Enter the sign-in code from your email.'; renderSettingsModal(); return; }
  a.busy = true; renderSettingsModal();
  try{
    const res = await window.TripLibrary.api('/auth/verify', { method:'POST', body: JSON.stringify({ token }) });
    a.user = (res && res.user) || null;
    a.busy = false; a.devToken = '';
    a.message = a.user ? `Signed in as ${a.user.email}.` : '';
    await loadTripGroupState();
    renderSettingsModal();
    showToast(a.user ? 'Signed in' : 'Signed in');
  }catch(e){
    a.busy = false; a.message = e.message || 'Could not sign in'; renderSettingsModal();
  }
}
async function settingsLogout(){
  const a = _accountState();
  try{
    await window.TripLibrary.api('/auth/logout', { method:'POST', body: JSON.stringify({}) });
    a.user = null; a.message = 'Signed out.'; renderSettingsModal(); showToast('Signed out');
  }catch(e){ a.message = e.message || 'Could not sign out'; renderSettingsModal(); }
}
async function settingsDeleteAccount(){
  const a = _accountState();
  if(!a.user) return;
  try{
    await window.TripLibrary.api('/auth/account', { method:'DELETE' });
    a.user = null; a.message = 'Account deleted.'; renderSettingsModal(); showToast('Account deleted');
  }catch(e){ a.message = e.message || 'Could not delete account'; renderSettingsModal(); }
}
function closeSettingsModal(){
  closeModal('settingsModal');
}
function settingsOpenUtility(kind){
  closeSettingsModal();
  setTimeout(() => {
    if (kind === 'debrief' && typeof openDebriefModal === 'function') openDebriefModal();
    else if (kind === 'feedback' && typeof openFeedbackModal === 'function') openFeedbackModal();
  }, 90);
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

function _tripGroupUI(){
  if(!S._tripGroupUI) S._tripGroupUI = { tab:'people', drafts:{}, inviteCode:null, confirmRemove:'', confirmRotate:false, message:'', messageKind:'', messageTab:'', inboundKind:'', focusAfter:'' };
  if(!S._tripGroupUI.drafts) S._tripGroupUI.drafts = {};
  return S._tripGroupUI;
}
function _tgT(k,d){ return typeof i18nT==='function' ? i18nT(k,d) : d; }
function _tgTitle(s){ s=String(s||''); return s ? s.charAt(0).toUpperCase()+s.slice(1) : ''; }
function _tgShortTime(iso){
  if(!iso) return '';
  const d=new Date(iso); if(isNaN(d.getTime())) return '';
  const diff=d.getTime()-Date.now(), abs=Math.abs(diff), loc=typeof getLocale==='function'?getLocale():'en';
  const intl=loc==='ru'?'ru-RU':loc==='he'?'he-IL':loc==='zh'?'zh-CN':'en-US';
  try{
    if(abs<60000) return _tgT('group.justNow','just now');
    if(abs<3600000) return new Intl.RelativeTimeFormat(intl,{numeric:'auto',style:'narrow'}).format(Math.round(diff/60000),'minute');
    if(abs<86400000) return new Intl.RelativeTimeFormat(intl,{numeric:'auto',style:'narrow'}).format(Math.round(diff/3600000),'hour');
    if(abs<7*86400000) return new Intl.RelativeTimeFormat(intl,{numeric:'auto',style:'narrow'}).format(Math.round(diff/86400000),'day');
    return new Intl.DateTimeFormat(intl,{day:'numeric',month:'short'}).format(d);
  }catch(_){ return d.toLocaleDateString(); }
}
function _tgAvatar(email,i){
  const initial=esc(String(email||'?').trim().slice(0,1).toUpperCase()||'?');
  const tone=['accent','teal','gold','slate'][i%4];
  return `<span class="tg-avatar tone-${tone}" aria-hidden="true">${initial}</span>`;
}
function _tgDraft(field,val){ _tripGroupUI().drafts[field]=val; }
function _tgNoticeHtml(kind,text,idAttr){
  if(!text) return '';
  const k=kind||'info';
  const role=k==='error'?'alert':'status';
  return `<div class="tg-notice is-${k}" ${idAttr||''} role="${role}">${esc(text)}</div>`;
}
function _tgCopy(text,msg){
  try{ navigator.clipboard.writeText(text).then(()=>{ if(typeof showToast==='function') showToast(msg); }).catch(()=>{}); }catch(_){}
}
function tripGroupCopyCode(){ const c=_tripGroupUI().inviteCode; if(c&&c.code){ const ui=_tripGroupUI(); ui.message='Invite code copied.'; ui.messageKind='ok'; ui.messageTab='people'; _tgCopy(c.code,_tgT('group.codeCopied','Invite code copied')); renderTripGroupModal(); } }
function tripGroupCopyAddress(){
  const grp=_groupState(); if(!grp.inboundPath) return;
  _tgCopy(location.origin+grp.inboundPath, _tgT('group.addressCopied','Address copied'));
  _tripGroupUI().inboundKind='ok';
  renderTripGroupModal();
}
function tripGroupOpenInbox(){ closeTripGroupModal(); if(typeof openBookingInbox==='function') openBookingInbox(); }
function tripGroupGoToAccount(){ closeTripGroupModal(); if(typeof showSettingsModal==='function'){ showSettingsModal(); if(typeof settingsSelectPane==='function') settingsSelectPane('account'); } }
function tripGroupSave(){ closeTripGroupModal(); if(typeof saveTrip==='function') saveTrip(); }
async function tripGroupRetry(){ const g=_groupState(); g.error=''; g.loading=true; renderTripGroupModal(); await loadTripGroupState(); renderTripGroupModal(); }
function _tgPanelMessageHtml(grp,tab){
  const ui=_tripGroupUI();
  const msg=ui.message || grp.message || grp.error || '';
  if(msg){
    const kind=ui.messageKind || (grp.error?'error':(grp.messageKind||'info'));
    return _tgNoticeHtml(kind, msg, 'id="tripGroupResult" data-testid="trip-group-result"');
  }
  return `<div id="tripGroupResult" class="sr-only" data-testid="trip-group-result" role="status" aria-live="polite"></div>`;
}
function tripGroupSelectTab(key){
  const tabs=['people','discussion','votes','confirmations'];
  const ui=_tripGroupUI(); ui.tab=tabs.includes(key)?key:'people'; ui.message=''; ui.messageKind=''; ui.messageTab='';
  const g=_groupState(); g.message='';
  renderTripGroupModal();
  setTimeout(()=>{ const el=document.getElementById('tripGroupTab-'+ui.tab); if(el) el.focus({preventScroll:true}); },30);
}
function tripGroupTabKeydown(e){
  const keys=['people','discussion','votes','confirmations'];
  let i=keys.indexOf(_tripGroupUI().tab);
  if(e.key==='ArrowRight') i=(i+1)%keys.length;
  else if(e.key==='ArrowLeft') i=(i+keys.length-1)%keys.length;
  else if(e.key==='Home') i=0;
  else if(e.key==='End') i=keys.length-1;
  else return;
  e.preventDefault(); tripGroupSelectTab(keys[i]);
}
function tripGroupAskRemove(id){ const ui=_tripGroupUI(); ui.confirmRemove=id; renderTripGroupModal(); }
function tripGroupCancelRemove(){ const ui=_tripGroupUI(); ui.confirmRemove=''; renderTripGroupModal(); }
function tripGroupAskRotate(){ const ui=_tripGroupUI(); ui.confirmRotate=true; renderTripGroupModal(); }
function tripGroupCancelRotate(){ const ui=_tripGroupUI(); ui.confirmRotate=false; renderTripGroupModal(); }
function _tripGroupTabsHtml(grp,tab){
  const items=[['people',_tgT('group.tabPeople','People'),(grp.members||[]).length],['discussion',_tgT('group.tabDiscussion','Discussion'),(grp.comments||[]).length],['votes',_tgT('group.tabVotes','Votes'),(grp.voteTopics||[]).length],['confirmations',_tgT('group.tabConfirmations','Confirmations'),0]];
  return items.map(([id,label,count])=>{
    const on=tab===id;
    return `<button type="button" class="tg-tab${on?' is-active':''}" id="tripGroupTab-${id}" role="tab" aria-selected="${on?'true':'false'}" aria-controls="tripGroupContent" tabindex="${on?'0':'-1'}" data-tg-tab="${id}" onclick="tripGroupSelectTab('${id}')" onkeydown="tripGroupTabKeydown(event)">${esc(label)}${count>0?` <span class="tg-tab-count">${count}</span>`:''}</button>`;
  }).join('');
}
function _tgPeoplePanelHtml(grp,acct,myMember,isOwner,canInvite){
  const _t=_tgT; const ui=_tripGroupUI(); const drafts=ui.drafts||{};
  const members=grp.members||[], pending=grp.pending||[];
  const rowFor=(m,i)=>{
    const mine=myMember && (m.userId===myMember.userId || (m.email||'').toLowerCase()===(myMember.email||'').toLowerCase());
    const roleChip=m.role==='owner'?`<span class="tg-chip is-owner">${esc(mine?_t('group.youOwner','You · Owner'):_t('group.owner','Owner'))}</span>`:'';
    const roleLabel=m.role==='editor'?_t('group.canEdit','Can edit'):_t('group.canView','Can view');
    let actions='';
    if(ui.confirmRemove && ui.confirmRemove===m.userId){
      actions=`<div class="tg-confirm"><span>${esc(_t('group.removeConfirm','Remove this person from the trip?'))}</span><div class="tg-confirm-btns"><button type="button" class="tg-btn ghost" onclick="tripGroupCancelRemove()">${esc(_t('group.cancel','Cancel'))}</button><button type="button" class="tg-btn danger" onclick="settingsRemoveMember('${esc(m.userId)}')">${esc(_t('group.remove','Remove'))}</button></div></div>`;
    }else if(isOwner && m.role!=='owner' && !mine){
      actions=`<select class="tg-member-select" data-member-role="${esc(m.userId)}" onchange="settingsChangeMemberRole('${esc(m.userId)}', this.value)" aria-label="${esc(_t('group.roleFor','Role for'))} ${esc(m.email)}"><option value="editor" ${m.role==='editor'?'selected':''}>${esc(_t('group.canEdit','Can edit'))}</option><option value="viewer" ${m.role==='viewer'?'selected':''}>${esc(_t('group.canView','Can view'))}</option></select><button type="button" class="tg-icon-danger" onclick="tripGroupAskRemove('${esc(m.userId)}')" aria-label="${esc(_t('group.remove','Remove'))} ${esc(m.email)}" title="${esc(_t('group.remove','Remove'))}">${icon('trash')}</button>`;
    }else{
      actions=`<span class="tg-chip">${esc(roleLabel)}</span>`;
    }
    return `<div class="tg-member" data-member-email="${esc(m.email)}">
      ${_tgAvatar(m.email,i)}
      <div class="tg-member-main"><strong class="tg-member-email" dir="ltr">${esc(m.email)}</strong><div class="tg-member-tags">${roleChip}</div></div>
      <div class="tg-member-actions">${actions}</div>
    </div>`;
  };
  const memberHtml=members.length?members.map(rowFor).join(''):`<div class="tg-empty"><div class="tg-empty-title">${esc(_t('group.noMembersTitle',"No one's in this group yet"))}</div><div class="tg-empty-text">${esc(_t('group.noMembersText',"Send the first invite to start the group — you'll become its owner."))}</div></div>`;
  const pendingHtml=pending.length?`<div class="tg-subhead">${esc(_t('group.invited','Invited'))}</div>${pending.map(p=>`<div class="tg-pending-row"><span dir="ltr">${esc(p.email)}</span><span class="tg-chip is-pending">${esc(_t('group.pending','Pending'))}</span></div>`).join('')}`:'';
  let inviteCard;
  if(canInvite){
    const busy=grp.busyKey==='invite'||grp.busy;
    const codeHtml=ui.inviteCode?`<div class="tg-invite-code"><div class="tg-helper">${esc(_t('group.inviteCodeFor','Invite code for'))} <strong dir="ltr">${esc(ui.inviteCode.email)}</strong></div><div class="tg-code-row"><code class="tg-code" dir="ltr">${esc(ui.inviteCode.code)}</code><button type="button" class="tg-btn secondary" onclick="tripGroupCopyCode()">${esc(_t('group.copyCode','Copy code'))}</button></div><div class="tg-helper">${esc(_t('group.localCodeNote',"Email delivery isn't set up in local mode. Share this code with them yourself. It expires in 7 days."))}</div></div>`:'';
    inviteCard=`<section class="tg-card" id="tgInviteCard">
      <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.inviteTitle','Invite by email'))}</h3></div>
      <p class="tg-helper">${esc(_t('group.inviteHelp','Choose what they can do, then send an invite.'))}</p>
      <label class="tg-field"><span>${esc(_t('group.emailLabel','Email address'))}</span><input id="settingsInviteEmail" type="email" autocomplete="email" dir="ltr" placeholder="friend@example.com" value="${esc(drafts.inviteEmail||'')}" oninput="_tgDraft('inviteEmail',this.value)"></label>
      <label class="tg-field"><span>${esc(_t('group.roleLabel','Role'))}</span><select id="settingsInviteRole" onchange="_tgDraft('inviteRole',this.value)"><option value="editor" ${(drafts.inviteRole||'editor')==='editor'?'selected':''}>${esc(_t('group.canEdit','Can edit'))}</option><option value="viewer" ${drafts.inviteRole==='viewer'?'selected':''}>${esc(_t('group.canView','Can view'))}</option></select></label>
      <button type="button" class="tg-btn primary tg-block" id="settingsInviteBtn" onclick="settingsInviteMember()" ${busy?'disabled':''}>${esc(busy?_t('group.inviting','Inviting…'):_t('group.inviteBtn','Invite to this trip'))}</button>
      ${codeHtml}
    </section>`;
  }else{
    inviteCard=`<section class="tg-card"><div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.inviteTitle','Invite by email'))}</h3></div><p class="tg-helper">${esc(_t('group.ownerOnly',"Only the trip owner can send new invites. Ask them to add someone to this trip."))}</p></section>`;
  }
  const joinBusy=grp.busyKey==='accept'||grp.busy;
  return `<div class="tg-panel" data-tg-panel="people">
    ${_tgPanelMessageHtml(grp,'people')}
    <div class="tg-grid-2">
      <section class="tg-card" id="tgMembersCard">
        <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.inThisGroup','In this group'))}</h3><span class="tg-meta">${members.length} ${esc(members.length===1?_t('group.person','person'):_t('group.people','people'))}</span></div>
        <div class="tg-member-list">${memberHtml}</div>
        ${pendingHtml}
      </section>
      <div class="tg-stack">
        ${inviteCard}
        <section class="tg-card">
          <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.joinTitle','Join with a code'))}</h3></div>
          <p class="tg-helper">${esc(_t('group.joinHelp','Have an invite code from someone else? Paste it here to join.'))}</p>
          <label class="tg-field"><span>${esc(_t('group.codeLabel','Invite code'))}</span><input id="settingsInviteCode" type="text" dir="ltr" placeholder="${esc(_t('group.codePh','Paste invite code'))}" value="${esc(drafts.inviteCode||'')}" oninput="_tgDraft('inviteCode',this.value)"></label>
          <button type="button" class="tg-btn secondary tg-block" id="settingsAcceptInviteBtn" onclick="settingsAcceptInvite()" ${joinBusy?'disabled':''}>${esc(joinBusy?_t('group.joining','Joining…'):_t('group.joinBtn','Join trip'))}</button>
        </section>
      </div>
    </div>
  </div>`;
}
function _tgDiscussionPanelHtml(grp,myMember,isOwner){
  const _t=_tgT; const ui=_tripGroupUI(); const drafts=ui.drafts||{};
  const comments=grp.comments||[];
  const list=comments.length?comments.map((c,i)=>{
    const who=c.mine?_t('group.you','You'):c.email;
    const canDel=c.mine||isOwner;
    return `<div class="tg-comment" data-comment-id="${esc(c.id)}">
      ${_tgAvatar(c.email||'?',i)}
      <div class="tg-comment-main"><div class="tg-comment-meta"><strong>${esc(who)}</strong>${c.createdAt?` · <span>${esc(_tgShortTime(c.createdAt))}</span>`:''}</div><div class="tg-comment-body" dir="auto">${esc(c.body)}</div></div>
      ${canDel?`<button type="button" class="tg-icon-danger" onclick="settingsDeleteComment('${esc(c.id)}')" aria-label="${esc(_t('group.deleteComment','Delete comment'))}" title="${esc(_t('group.deleteComment','Delete comment'))}">${icon('trash')}</button>`:''}
    </div>`;
  }).join(''):`<div class="tg-empty"><div class="tg-empty-title">${esc(_t('group.noCommentsTitle','No comments yet'))}</div><div class="tg-empty-text">${esc(_t('group.noCommentsText','Leave a note or ask a question for the group.'))}</div></div>`;
  const busy=grp.busyKey==='comment';
  return `<div class="tg-panel" data-tg-panel="discussion">
    ${_tgPanelMessageHtml(grp,'discussion')}
    <section class="tg-card">
      <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.commentsTitle','Comments'))}</h3><span class="tg-meta">${comments.length}</span></div>
      <div class="tg-composer">
        <input id="settingsCommentInput" type="text" maxlength="1000" placeholder="${esc(_t('group.commentPh','Write a comment for the group'))}" aria-label="${esc(_t('group.commentPh','Write a comment for the group'))}" value="${esc(drafts.comment||'')}" oninput="_tgDraft('comment',this.value)">
        <button type="button" class="tg-btn primary" id="settingsCommentPostBtn" onclick="settingsAddComment()" ${busy?'disabled':''}>${esc(busy?_t('group.posting','Posting…'):_t('group.postBtn','Post comment'))}</button>
      </div>
      <div class="tg-comment-list" id="settingsCommentList">${list}</div>
    </section>
  </div>`;
}
function _tgVotesPanelHtml(grp,myMember,isOwner){
  const _t=_tgT; const ui=_tripGroupUI(); const drafts=ui.drafts||{};
  const topics=grp.voteTopics||[];
  const neg=grp.negotiation||null;
  const negTopics=(neg&&Array.isArray(neg.topics))?neg.topics:[];
  const canEdit=myMember && (myMember.role==='owner'||myMember.role==='editor');
  const negCard=neg?`<section class="tg-card" data-testid="group-negotiation">
    <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.negotiationTitle','Assistant summary'))}</h3></div>
    <p class="tg-helper">${esc(_t('group.negotiationHelp','Deterministic summary of group votes and comments. Nothing changes until a proposal is approved.'))}</p>
    <div class="muted" style="font-size:12.5px;margin-bottom:8px">${esc(neg.summary||'')}</div>
    ${negTopics.length?negTopics.map(t=>`<div class="tg-choice-row" data-negotiation-topic="${esc(t.optionRef)}">
      <div class="tg-choice-head"><span>${esc(_tgTitle(t.optionRef))}</span>${t.state==='leaning'?`<span class="tg-chip is-owner">${esc(_t('group.leading','Leading'))}: ${esc(_tgTitle(t.winner))}</span>`:(t.state==='tie'?`<span class="tg-chip is-warn">${esc(_t('group.tied','Tied'))}</span>`:'')}</div>
      <div class="tg-helper">${esc(t.recommendation||'')}</div>
      ${(t.readyForProposal&&t.winner&&canEdit)?`<div class="tg-vote-actions"><button type="button" class="tg-btn secondary" data-propose-group-choice="${esc(t.optionRef)}" onclick="settingsProposeGroupChoice('${esc(t.optionRef)}','${esc(t.winner)}')">${esc(_t('group.negotiationPropose','Record as proposal'))}: ${esc(_tgTitle(t.winner))}</button></div>`:''}
    </div>`).join(''):`<div class="tg-helper">${esc(_t('group.noVotesYet','No votes yet.'))}</div>`}
    ${(neg.openQuestions&&neg.openQuestions.length)?`<div class="tg-helper" style="margin-top:8px"><strong>${esc(_t('group.negotiationQuestions','Open questions'))}:</strong> ${esc(neg.openQuestions.map(q=>q.body).join(' · ')).slice(0,400)}</div>`:''}
  </section>`:'';
  const negSection=negCard||'';
  const cards=topics.map(t=>{
    const counts=Array.isArray(t.counts)?t.counts:[];
    const total=counts.reduce((a,c)=>a+(Number(c.count)||0),0)||Number(t.totalVotes||0);
    const rows=counts.map(c=>{
      const count=Number(c.count)||0; const pct=total>0?Math.round(count/total*100):0;
      const lead=t.winner&&String(c.choice).toLowerCase()===String(t.winner).toLowerCase();
      return `<div class="tg-choice-row"><div class="tg-choice-head"><span>${esc(_tgTitle(c.choice))}</span><span>${count} ${esc(count===1?_t('group.vote','vote'):_t('group.votes','votes'))} · ${pct}%</span></div><div class="tg-bar" role="img" aria-label="${esc(_tgTitle(c.choice))}: ${count} / ${total}"><div class="tg-bar-fill${lead?' is-lead':''}${t.tie?' is-tie':''}" style="width:${pct}%"></div></div></div>`;
    }).join('');
    const status=t.tie?`<span class="tg-chip is-warn">${esc(_t('group.tied','Tied'))}</span>`:(t.winner?`<span class="tg-chip is-owner">${esc(_t('group.leading','Leading'))}: ${esc(_tgTitle(t.winner))}</span>`:'');
    const isPlanTopic=['plan','scenario','scenario compare','which plan'].includes(String(t.optionRef||'').trim().toLowerCase());
    const canApply=isPlanTopic && !t.tie && t.winner && myMember && (myMember.role==='owner'||myMember.role==='editor') && ['value','balanced','experience'].includes(String(t.winner||'').trim().toLowerCase());
    const applyBtn=canApply?`<div class="tg-vote-actions"><button type="button" class="tg-btn primary" id="settingsApplyVoteBtn" onclick="settingsApplyVoteWinner('${esc(t.optionRef)}','${esc(t.winner)}')">${esc(_t('group.applyPlan','Apply winning plan'))}: ${esc(_tgTitle(t.winner))}</button></div>`:'';
    return `<section class="tg-card tg-vote" data-vote-topic="${esc(t.optionRef)}"><div class="tg-card-head"><h3 class="tg-card-title">${esc(_tgTitle(t.optionRef))}</h3><div class="tg-vote-tags">${status}<span class="tg-meta">${total} ${esc(total===1?_t('group.vote','vote'):_t('group.votes','votes'))}</span></div></div><div class="tg-choice-list">${rows||`<span class="tg-helper">${esc(_t('group.noVotesYet','No votes yet.'))}</span>`}</div>${applyBtn}</section>`;
  }).join('');
  const empty=!topics.length?`<div class="tg-empty"><div class="tg-empty-title">${esc(_t('group.noVotesTitle','No votes yet'))}</div><div class="tg-empty-text">${esc(_t('group.noVotesText','Start a vote below with a topic like plan or hotel.'))}</div></div>`:'';
  const busy=grp.busyKey==='vote';
  return `<div class="tg-panel" data-tg-panel="votes">
    ${_tgPanelMessageHtml(grp,'votes')}
    <div class="tg-stack">${negSection}${empty}${cards}
      <section class="tg-card">
        <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.addVote','Add a vote'))}</h3></div>
        <p class="tg-helper">${esc(_t('group.addVoteHelp','Use the same topic name as the group — for example plan or hotel — so your votes are counted together.'))}</p>
        <div class="tg-form-row">
          <label class="tg-field"><span>${esc(_t('group.voteTopic','Vote topic'))}</span><input id="settingsVoteTopic" type="text" placeholder="${esc(_t('group.voteTopicPh','e.g. hotel or plan'))}" value="${esc(drafts.voteTopic||'')}" oninput="_tgDraft('voteTopic',this.value)"></label>
          <label class="tg-field"><span>${esc(_t('group.yourChoice','Your choice'))}</span><input id="settingsVoteChoice" type="text" placeholder="${esc(_t('group.yourChoicePh','e.g. Hotel Arts or Balanced'))}" value="${esc(drafts.voteChoice||'')}" oninput="_tgDraft('voteChoice',this.value)"></label>
        </div>
        <div class="tg-form-actions"><button type="button" class="tg-btn accent" id="settingsVoteBtn" onclick="settingsCastVote()" ${busy?'disabled':''}>${esc(busy?_t('group.saving','Saving…'):_t('group.saveVote','Save vote'))}</button></div>
      </section>
    </div>
  </div>`;
}
function _tgConfirmationsPanelHtml(grp){
  const _t=_tgT; const ui=_tripGroupUI(); const drafts=ui.drafts||{};
  const addr=grp.inboundPath?(location.origin+grp.inboundPath):'';
  const rotateHtml=ui.confirmRotate?`<div class="tg-confirm"><span>${esc(_t('group.resetConfirm','Reset the forwarding address? The current one will stop working immediately.'))}</span><div class="tg-confirm-btns"><button type="button" class="tg-btn ghost" onclick="tripGroupCancelRotate()">${esc(_t('group.cancel','Cancel'))}</button><button type="button" class="tg-btn danger" onclick="settingsRotateInbound()">${esc(_t('group.resetShort','Reset address'))}</button></div></div>`:`<button type="button" class="tg-btn ghost tg-danger-text" id="settingsRotateInboundBtn" onclick="tripGroupAskRotate()">${esc(_t('group.resetAddress','Reset forwarding address'))}</button>`;
  const importBusy=grp.busyKey==='import';
  const inboundMsg=grp.inboundMessage||'';
  const inboundHtml=inboundMsg?`<div id="settingsInboundResult" class="tg-notice is-${esc(grp.inboundKind||'info')}" data-testid="settings-inbound-result" role="status">${esc(inboundMsg)}${grp.inboundKind==='ok'?` <button type="button" class="tg-link-btn" onclick="tripGroupOpenInbox()">${esc(_t('group.openInbox','Open Booking Inbox'))}</button>`:''}</div>`:`<div id="settingsInboundResult" class="sr-only" data-testid="settings-inbound-result" role="status" aria-live="polite"></div>`;
  return `<div class="tg-panel" data-tg-panel="confirmations">
    <div class="tg-stack">
      <section class="tg-card">
        <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.forwardTitle','Forwarding address'))}</h3></div>
        <p class="tg-helper">${esc(_t('group.forwardHelp',"Forward booking confirmation emails to this private address. TripWise reads them and saves the booking to this trip's Booking Inbox."))}</p>
        ${addr?`<div class="tg-address-row"><code class="tg-address" dir="ltr">${esc(addr)}</code><button type="button" class="tg-btn secondary" onclick="tripGroupCopyAddress()">${esc(_t('group.copyAddress','Copy address'))}</button></div>`:`<div class="tg-notice is-warn">${esc(_t('group.noAddress',"Forwarding address isn't ready yet. Reopen the group to try again."))}</div>`}
        ${rotateHtml}
      </section>
      <section class="tg-card">
        <div class="tg-card-head"><h3 class="tg-card-title">${esc(_t('group.pasteTitle','Paste a confirmation'))}</h3></div>
        <p class="tg-helper">${esc(_t('group.pasteHelp','Or paste the text of a booking confirmation and TripWise will pull out the confirmation code, dates and total.'))}</p>
        <label class="tg-field"><span>${esc(_t('group.emailTextLabel','Confirmation email text'))}</span><textarea id="settingsInboundText" rows="4" dir="auto" placeholder="${esc(_t('group.pastePh','Paste the confirmation email — include the confirmation code, dates and total.'))}" oninput="_tgDraft('inboundText',this.value)">${esc(drafts.inboundText||'')}</textarea></label>
        <div class="tg-form-actions"><button type="button" class="tg-btn accent" id="settingsInboundImportBtn" onclick="settingsImportForwardedEmail()" ${importBusy?'disabled':''}>${esc(importBusy?_t('group.reading','Reading…'):_t('group.importBtn','Import confirmation'))}</button></div>
        ${inboundHtml}
      </section>
    </div>
  </div>`;
}
function _tripGroupGateHtml(acct,grp){
  const _t=_tgT; const ui=_tripGroupUI(); const drafts=ui.drafts||{};
  const tripId=S._serverTripId||'';
  if(!acct.user){
    const samplePreview = (typeof S !== 'undefined' && S.serverMode === 'sample') ? `<div class="tg-sample-preview" data-testid="tg-sample-preview">
      <div class="tg-sample-title">${icon('users')} ${esc(_t('group.samplePreviewTitle','Sample group negotiation preview'))}</div>
      <p class="tg-helper">${esc(_t('group.samplePreviewText','See how group negotiation works on this sample trip. Sign in to invite real people, vote and turn the winning choice into an approval-only proposal.'))}</p>
      <div class="tg-sample-votes">
        <div><strong>${esc(_t('group.sampleOptionA','Hotel Arts Barcelona'))}</strong><span>${esc(_t('group.sampleVotesA','Alex + You (preview)'))}</span></div>
        <div><strong>${esc(_t('group.sampleOptionB','Casa Fuster Hotel'))}</strong><span>${esc(_t('group.sampleVotesB','Maya'))}</span></div>
      </div>
      <div class="tg-sample-result">${icon('sparkles')} ${esc(_t('group.sampleResult','Preview: tie 1–1 · nothing changes until the group votes and you approve a proposal.'))}</div>
    </div>` : '';
    return `<div class="tg-gate" data-gate="signed-out"><div class="tg-gate-ico">${icon('users')}</div><h3 class="tg-gate-title">${esc(_t('group.gateSignedOutTitle','Plan this trip together'))}</h3><p class="tg-gate-text">${esc(_t('group.gateSignedOutText','Sign in to invite people, discuss changes and vote on this trip. Solo planning stays account-free.'))}</p><button type="button" class="tg-btn primary" onclick="tripGroupGoToAccount()">${esc(_t('group.openAccount','Open Account & sync'))}</button><p class="tg-gate-foot">${esc(_t('group.gateSignedOutFoot','Your trip stays on this device until you choose to share it.'))}</p></div>${samplePreview}`;
  }
  if(!tripId){
    return `<div class="tg-gate" data-gate="unsaved"><div class="tg-gate-ico">${icon('save')}</div><h3 class="tg-gate-title">${esc(_t('group.gateUnsavedTitle','Save this trip first'))}</h3><p class="tg-gate-text">${esc(_t('group.gateUnsavedText','Groups belong to a saved trip. Save this trip, then reopen Plan together to invite people.'))}</p><button type="button" class="tg-btn primary" onclick="tripGroupSave()">${esc(_t('group.saveTrip','Save trip'))}</button></div>`;
  }
  if(grp.error && grp.loadedFor===tripId){
    return `<div class="tg-gate" data-gate="error"><div class="tg-gate-ico">${icon('warning')}</div><h3 class="tg-gate-title">${esc(_t('group.gateErrorTitle',"Couldn't load this trip group"))}</h3><p class="tg-gate-text">${esc(_t('group.gateErrorText','Your trip is safe on this device. Check your connection and try again.'))}</p><p class="tg-helper">${esc(grp.error)}</p><button type="button" class="tg-btn primary" onclick="tripGroupRetry()">${esc(_t('group.tryAgain','Try again'))}</button></div>`;
  }
  const myEmail=(acct.user && acct.user.email||'').toLowerCase();
  const myMember=(grp.members||[]).find(m=>(m.email||'').toLowerCase()===myEmail || (acct.user && m.userId===acct.user.id));
  if(grp.loadedFor===tripId && (grp.members||[]).length && !myMember){
    return `<div class="tg-gate" data-gate="non-member"><div class="tg-gate-ico">${icon('users')}</div><h3 class="tg-gate-title">${esc(_t('group.gateNonMemberTitle','This trip already has a group'))}</h3><p class="tg-gate-text">${esc(_t('group.gateNonMemberText','Ask the owner for an invite code, then enter it here to join.'))}</p><label class="tg-field"><span>${esc(_t('group.codeLabel','Invite code'))}</span><input id="settingsInviteCode" type="text" dir="ltr" value="${esc(drafts.inviteCode||'')}" oninput="_tgDraft('inviteCode',this.value)"></label><button type="button" class="tg-btn primary" id="settingsAcceptInviteBtn" onclick="settingsAcceptInvite()">${esc(_t('group.joinBtn','Join trip'))}</button></div>`;
  }
  return null;
}
function _tripGroupBodyHtml(acct){
  const g=_groupState();
  const gate=_tripGroupGateHtml(acct,g);
  if(gate){ return {html:gate, state:'gate'}; }
  const ui=_tripGroupUI(); const tab=ui.tab||'people';
  const myEmail=(acct.user && acct.user.email||'').toLowerCase();
  const myMember=(g.members||[]).find(m=>(m.email||'').toLowerCase()===myEmail || (acct.user && m.userId===acct.user.id));
  const isOwner=!!(myMember && myMember.role==='owner');
  const canInvite=isOwner || !(g.members||[]).length;
  let panel='';
  if(tab==='discussion') panel=_tgDiscussionPanelHtml(g,myMember,isOwner);
  else if(tab==='votes') panel=_tgVotesPanelHtml(g,myMember,isOwner);
  else if(tab==='confirmations') panel=_tgConfirmationsPanelHtml(g);
  else panel=_tgPeoplePanelHtml(g,acct,myMember,isOwner,canInvite);
  return {html:panel, state:'room'};
}

function renderSettingsModal(){
  const el=document.getElementById('settingsContent');
  if(!el) return;
  const _t=(k,d)=>typeof i18nT==='function'?i18nT(k,d):d;
  const saved=(S._remoteSettings && typeof S._remoteSettings==='object') ? S._remoteSettings : {};
  const mode=S.serverMode;
  const isSample=mode==='sample';
  const acct=_accountState();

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
    contextHtml=`<div class="chat-panel">
        <div class="chat-row">
          <span class="chat-label">Chat mode</span>
          <div class="segmented" role="group" aria-label="Deep Planning chat mode">
            ${_CHAT_MODES.map(m=>`<button type="button" class="seg-btn${S.jiuwenswarm_mode===m.id?' is-active':''}" data-chat-mode="${m.id}" onclick="setJiuwenSwarmMode('${m.id}')" title="${m.title}" aria-pressed="${S.jiuwenswarm_mode===m.id}">${m.label}</button>`).join('')}
          </div>
        </div>
        <div class="chat-hint">Explores more options — a step can take a few minutes.</div>
      </div>`;
  }else if(mode==='openjiuwen'){
    contextHtml=`<div class="sc-helper"><strong>Quick Planning</strong> — fast planning with your own model API key.</div>`;
  }else if(mode==='sample'){
    contextHtml=`<div class="sc-helper"><strong>Instant Preview</strong> — loads a ready-made Paris → Barcelona example with fixed values. No AI, no key needed.</div>`;
  }

  const _countLabel=(l)=>{
    const u=typeof uiText==='function'?uiText:((x)=>x);
    if(l==='Car Rentals') return _t('settings.carsShort','Cars');
    return u(l);
  };
  const countCells=_COUNT_FIELDS.map(([label,key])=>`
      <div class="count-cell" data-count-key="${key}">
        <span class="count-label">${esc(_countLabel(label))}</span>
        <div class="count-control">
          <button type="button" class="count-step" aria-label="${esc(_t('settings.decreaseStep','Decrease {label} per step').replace('{label}',_countLabel(label)))}" ${isSample?'disabled':''} onclick="settingsStepCount('${key}',-1)">-</button>
          <input class="count-input" id="settingsCount_${key}" type="number" inputmode="numeric" min="1" max="10" step="1" value="${S[key]||2}" aria-label="${esc(_countLabel(label)+' '+_t('settings.perStep','per step'))}" ${isSample?'disabled':''}
            onfocus="this.select()"
            oninput="S.${key}=Math.max(1,Math.min(10,parseInt(this.value)||2));_saveSettings()"
            onchange="var v=Math.max(1,Math.min(10,parseInt(this.value)||2));S.${key}=v;this.value=v;_saveSettings()">
          <button type="button" class="count-step" aria-label="${esc(_t('settings.increaseStep','Increase {label} per step').replace('{label}',_countLabel(label)))}" ${isSample?'disabled':''} onclick="settingsStepCount('${key}',1)">+</button>
        </div>
      </div>`).join('');

  const syncUI=_syncState();
  const pendingSync = S._serverTripId && window.TripStore && TripStore.getPendingSync ? TripStore.getPendingSync(S._serverTripId) : null;
  let syncBodyHtml='';
  if(!acct.user){
    syncBodyHtml=`<div class="settings-subpanel context-panel">${_ICON_INFO}<span>Sign in above to sync this trip between devices.</span></div>`;
  }else if(!S._serverTripId){
    syncBodyHtml=`<div class="settings-subpanel context-panel">${_ICON_INFO}<span>Open or save a trip first — then you can sync it here.</span></div>`;
  }else{
    syncBodyHtml=`<div class="settings-subpanel context-panel">${_ICON_INFO}<span>This trip is at version <strong>${esc(S._serverRevisionSeq || 1)}</strong> on this device. Sync now uploads your changes and checks for newer changes from other devices.</span></div>
      ${pendingSync ? '<div class="muted" style="font-size:12.5px;margin:4px 0">You have unsynced changes saved on this device — they will upload automatically when the connection returns.</div>' : ''}
      <div class="settings-data-actions">
        <button type="button" class="btn small" id="settingsSyncNowBtn" onclick="settingsSyncNow()" ${syncUI.busy ? 'disabled' : ''}>Sync now</button>
      </div>`;
    if(syncUI.conflict) syncBodyHtml += `<div class="review-warning" style="margin-top:6px">${esc(_st(syncUI.message))} <button type="button" class="btn small" id="settingsLoadLatestBtn" onclick="settingsLoadLatestVersion()">Load latest version (v${esc(syncUI.conflict.serverRevisionSeq || '?')})</button></div>`;
  }
  const accountHtml = acct.user ? `
      <div class="settings-subpanel context-panel">
        ${_ICON_INFO}
        <span>You are signed in as <strong>${esc(acct.user.email)}</strong>. Signing in is optional for local use; later it lets you sync trips and plan together with other people.</span>
      </div>
      <div class="settings-data-actions">
        <button type="button" class="btn small" id="settingsLogoutBtn" onclick="settingsLogout()">Sign out</button>
        <button type="button" class="btn small" id="settingsDeleteAccountBtn" onclick="settingsDeleteAccount()">Delete account</button>
      </div>` : `
      <div class="settings-subpanel context-panel">
        ${_ICON_INFO}
        <span>Optional: sign in with your email. We send a one-time sign-in link/code. In local mode without email settings, the code is shown here so you can sign in right away.</span>
      </div>
      <div class="settings-form-grid">
        <label>Email<input id="settingsAccountEmail" type="email" placeholder="you@example.com" value="${esc(acct.pendingEmail || '')}" autocomplete="email"></label>
        <label>Sign-in code<input id="settingsAccountCode" type="text" placeholder="Paste the code from the email" value="${esc(acct.devToken || '')}" autocomplete="one-time-code"></label>
      </div>
      <div class="settings-data-actions">
        <button type="button" class="btn small" id="settingsSendLinkBtn" onclick="settingsSendMagicLink()" ${acct.busy ? 'disabled' : ''}>Send sign-in link</button>
        <button type="button" class="btn small" id="settingsSignInBtn" onclick="settingsVerifyCode()" ${acct.busy ? 'disabled' : ''}>Sign in</button>
      </div>`;
  const _loc = typeof getLocale === 'function' ? getLocale() : 'en';
  const _units = typeof unitSystem === 'function' ? unitSystem() : ((saved.unit_system === 'imperial') ? 'imperial' : 'metric');
  const _unitsExample = typeof formatDistanceKm === 'function' ? formatDistanceKm(10) : (_units === 'imperial' ? '6.21 mi' : '10.00 km');
  const _previewHtml = typeof formatLocaleDate === 'function'
    ? `${esc(formatLocaleDate(new Date(2026, 11, 26), { weekday: 'short', year: 'numeric', month: 'short', day: 'numeric' }))} · ${esc(formatLocaleNumber(12345.67))} · ${esc(formatLocaleCurrency(1745, 'USD'))}`
    : '';
  const ui=_settingsUI();
  const active=ui.section;
  const keySaved=!!(saved.openjiuwen_api_key && saved.openjiuwen_api_key.set);
  const aiSummary=keySaved
    ? `<span class="sc-chip ok">${esc(_t('settings.keySaved','Key saved'))}</span><span class="sc-chip">${esc(saved.openjiuwen_model || 'deepseek-chat')}</span>`
    : `<span class="sc-chip warn">${esc(_t('settings.keyNeeded','API key needed'))}</span>`;
  const smtpConfigured=!!(saved.smtp_host || saved.smtp_user || saved.smtp_from);
  const webhookConfigured=!!saved.notify_webhook_url;
  const notifyConfigured=!!(saved.notify_email_to || saved.smtp_host || saved.smtp_user || saved.notify_webhook_url);
  const affiliateConfigured=!!(saved.affiliate_hotel_tag || saved.affiliate_flight_tag || saved.affiliate_car_tag);
  const modeName=mode==='jiuwenswarm'?'Deep Planning':(mode==='openjiuwen'?'Quick Planning':'Instant Preview');
  const aiOpenDefault=(mode==='openjiuwen' && !keySaved);
  const aiBody=`
      <div class="sc-helper">${esc(_t('settings.aiConnectionNote','Used by Quick Planning. Saved locally on this machine; the key is masked when shown again.'))}</div>
      <div class="settings-form-grid">
        <label>${esc(_t('settings.modelApiKey','Model API key'))}<input id="setOpenjiuwenKey" type="password" autocomplete="off" placeholder="${keySaved?'Saved — leave blank to keep':'Paste model API key'}"></label>
        <label>Model<input id="setOpenjiuwenModel" type="text" value="${esc((saved.openjiuwen_model && saved.openjiuwen_model.masked) ? '' : (saved.openjiuwen_model || 'deepseek-chat'))}" placeholder="deepseek-chat" dir="ltr"></label>
        <label>Base URL<input id="setOpenjiuwenBaseUrl" type="text" value="${esc(saved.openjiuwen_base_url || 'https://api.deepseek.com/anthropic')}" dir="ltr"></label>
      </div>
      <div class="settings-data-actions">
        <button type="button" class="btn small primary" id="settingsSaveConnBtn" onclick="saveConnectionSettings()">Save connections</button>
        <button type="button" class="btn small" id="settingsTestConnBtn" onclick="testConnectionStatus()">Test connection</button>
      </div>
      <div id="settingsTestResult" class="muted settings-test-result" data-testid="settings-test-result" role="status" aria-live="polite"></div>`;
  const smtpBody=`
      <div class="settings-form-grid">
        <label>SMTP host<input id="setSmtpHost" type="text" value="${esc(saved.smtp_host || '')}" placeholder="smtp.gmail.com" dir="ltr"></label>
        <label>SMTP port<input id="setSmtpPort" type="number" min="1" max="65535" value="${esc(saved.smtp_port || '587')}"></label>
        <label>SMTP user<input id="setSmtpUser" type="text" value="${esc(saved.smtp_user || '')}" autocomplete="off" dir="ltr"></label>
        <label>SMTP password<input id="setSmtpPassword" type="password" autocomplete="off" placeholder="${(saved.smtp_password && saved.smtp_password.set) ? 'Saved — leave blank to keep' : ''}"></label>
        <label>SMTP from<input id="setSmtpFrom" type="email" value="${esc(saved.smtp_from || '')}" placeholder="bot@example.com" dir="ltr"></label>
      </div>
      <div class="sc-helper">Use a mail server you control. STARTTLS stays on.</div>`;
  const hookBody=`
      <div class="settings-form-grid">
        <label>Phone webhook URL<input id="setWebhookUrl" type="text" value="${esc(saved.notify_webhook_url || '')}" placeholder="https://ntfy.sh/your-topic" dir="ltr"></label>
        <label>Webhook token<input id="setWebhookToken" type="password" autocomplete="off" placeholder="${(saved.notify_webhook_token && saved.notify_webhook_token.set) ? 'Saved — leave blank to keep' : 'optional'}"></label>
      </div>
      <div class="sc-helper">Works with services like ntfy. Paste the topic URL and an optional access token.</div>`;
  const affiliateBody=`
      <div class="settings-form-grid">
        <label>Hotel partner tag<input id="setAffiliateHotel" type="text" value="${esc(saved.affiliate_hotel_tag || '')}" placeholder="e.g. 1234567" autocomplete="off" dir="ltr"></label>
        <label>Flight partner tag<input id="setAffiliateFlight" type="text" value="${esc(saved.affiliate_flight_tag || '')}" placeholder="optional campaign tag" autocomplete="off" dir="ltr"></label>
        <label>Car partner tag<input id="setAffiliateCar" type="text" value="${esc(saved.affiliate_car_tag || '')}" placeholder="e.g. 1234567" autocomplete="off" dir="ltr"></label>
      </div>
      <div class="settings-data-actions">
        <button type="button" class="btn small" id="settingsSaveAffiliateBtn" onclick="saveAffiliateTags()">Save partner tags</button>
      </div>
      <div id="settingsAffiliateResult" class="muted settings-test-result" data-testid="settings-affiliate-result" role="status" aria-live="polite"></div>`;
  const langChoices=[['en','English'],['zh','简体中文'],['ru','Русский'],['he','עברית']].map(([code,label])=>`<button type="button" class="sc-choice${_loc===code?' is-active':''}" role="radio" aria-checked="${_loc===code}" data-locale="${code}" onclick="settingsSetLocale('${code}')"><span>${label}</span><span class="sc-choice-code">${code.toUpperCase()}</span><span class="sc-choice-check" aria-hidden="true"></span></button>`).join('');
  const accountDeleteHtml=ui.confirm==='delete-account' ? `
      <div class="review-warning">${esc(_t('settings.deleteConfirm','Delete this account and its trips? This cannot be undone.'))}
        <div class="settings-data-actions">
          <button type="button" class="btn small" onclick="settingsCancelConfirm()">Cancel</button>
          <button type="button" class="btn small quiet-danger" id="settingsDeleteAccountConfirmBtn" onclick="settingsDeleteAccount()">Delete account</button>
        </div>
      </div>` : '';

  el.innerHTML=`
    <section class="settings-pane" data-settings-pane="planning" ${active==='planning'?'':'hidden'}>
      <div class="sc-card">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("settings.planningMode","Planning mode"))}</h4><span class="sc-chip accent">${esc(modeName)}</span></div>
        <div class="engine-grid" role="radiogroup" aria-label="${esc(_t("settings.planningMode","Planning mode"))}">
          ${engineCard('jiuwenswarm','Deep Planning',_t("engine.jiuwenswarm.desc","Most thorough · slower, needs a local helper"),_ICON_SWARM,'Deep Planning - most thorough; slower and needs a local helper')}
          ${engineCard('openjiuwen','Quick Planning',_t("engine.openjiuwen.desc","Fast · needs your model API key"),_ICON_NATIVE,'Quick Planning — fast planning with your own model API key')}
          ${engineCard('sample','Instant Preview',_t("engine.sample.desc","Ready-made example · no AI or key"),_ICON_PLAY,'Instant Preview — loads a pre-built example trip instantly, no AI or key needed')}
        </div>
        ${contextHtml}
        ${mode==='openjiuwen' ? `<div id="settingsConnections">${_settingsDisclosure('ai', esc(_t("settings.aiConnection","AI connection")), aiSummary, aiBody, aiOpenDefault)}</div>` : ''}
      </div>
      ${isSample ? '' : `<div class="sc-card">
        <div class="results-head">
          <h4 class="sc-card-title">${esc(_t("settings.resultsPerStep","Results per step"))}</h4>
          <span class="results-hint">${esc(_t("settings.resultsHint","Options shown at each step · 1–10 · default 2"))}</span>
        </div>
        <div class="counts-strip" role="group" aria-label="${esc(_t("settings.resultsPerStep","Results per step"))}">${countCells}</div>
      </div>`}
    </section>

    <section class="settings-pane" data-settings-pane="assistant" ${active==='assistant'?'':'hidden'}>
      <div class="sc-card" id="settingsAssistant">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("agent.prefsTitle","Assistant preferences"))}</h4></div>
        <div class="sc-helper">${esc(_t("agent.prefsSub","How the assistant should shape suggestions for this trip."))}</div>
        <div id="settingsAssistantStatus" class="muted settings-test-result" role="status" aria-live="polite" hidden></div>
        <div id="settingsAssistantHost" class="settings-assistant-host"><div class="muted">${esc(_t("agent.loading","Loading…"))}</div></div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="memory" ${active==='memory'?'':'hidden'}>
      <div class="sc-card" id="settingsMemory">
        <div class="sc-helper">${esc(_t('settings.memoryNote','Preferences and notes TripWise uses to personalize future plans. Stored with your data on this device only.'))}</div>
        <div id="memoryContent" class="memory-modal memory-inline" data-testid="memory-inline">
          <div class="muted memory-inline-loading">${esc(_t('settings.memoryLoading','Loading memories…'))}</div>
        </div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="account" ${active==='account'?'':'hidden'}>
      <div class="sc-card" id="settingsAccount">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.account','Account'))}</h4><span class="sc-chip ${acct.user?'ok':''}">${acct.user?esc(_t('settings.signedIn','Signed in')):esc(_t('settings.optional','Optional'))}</span></div>
        ${accountHtml}
        ${accountDeleteHtml}
        <div id="settingsAccountResult" class="muted settings-test-result" data-testid="settings-account-result" role="status" aria-live="polite">${esc(_st(acct.message || ''))}</div>
      </div>
      <div class="sc-card" id="settingsSync">
        <div class="sc-card-head"><h4 class="sc-card-title">Sync between devices</h4><span class="sc-chip ${syncUI.conflict?'warn':(acct.user?'ok':'')}">${syncUI.conflict?'Conflict':(pendingSync?'Waiting to upload':(acct.user?'Up to date':'Sign-in needed'))}</span></div>
        ${syncBodyHtml}
        <div id="settingsSyncResult" class="muted settings-test-result" data-testid="settings-sync-result" role="status" aria-live="polite">${esc(_st(syncUI.message || ''))}</div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="region" ${active==='region'?'':'hidden'}>
      <div class="sc-card" id="settingsLanguage">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.language.title','Language'))}</h4><span class="sc-chip">${_loc.toUpperCase()}</span></div>
        <div class="sc-choice-grid" role="radiogroup" aria-label="${esc(_t('settings.language.title','Language'))}">${langChoices}</div>
        <select id="settingsLanguageSelect" class="sc-native-fallback" data-testid="settings-language-select" tabindex="-1" aria-hidden="true" onchange="setLocale(this.value)">${typeof localeOptionsHtml === 'function' ? localeOptionsHtml(_loc) : ''}</select>
        <div class="sc-helper">${esc(_t('settings.language.note','Changes the interface right away. Some trip details and AI answers may still be in English.'))}</div>
        <div class="sc-helper">${esc(_t('settings.language.formatNote','Date, number and currency formatting follows the selected language.'))}</div>
        <div class="sc-preview" data-testid="locale-preview"><strong>${esc(_t('settings.language.preview','Date, number and currency format preview'))}:</strong> ${_previewHtml}</div>
      </div>
      <div class="sc-card" id="settingsUnits">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("settings.units","Distance units"))}</h4><span class="sc-chip">${_units==='imperial'?'mi':'km'}</span></div>
        <div class="sc-seg" role="radiogroup" aria-label="${esc(_t("settings.units","Distance units"))}">
          <button type="button" class="sc-seg-btn${_units==='metric'?' is-active':''}" role="radio" aria-checked="${_units==='metric'}" data-unit="metric" onclick="settingsSetUnits('metric')">Kilometres</button>
          <button type="button" class="sc-seg-btn${_units==='imperial'?' is-active':''}" role="radio" aria-checked="${_units==='imperial'}" data-unit="imperial" onclick="settingsSetUnits('imperial')">Miles</button>
        </div>
        <select id="settingsUnitSystem" class="sc-native-fallback" data-testid="settings-units-select" tabindex="-1" aria-hidden="true" onchange="setUnitSystem(this.value)">
          <option value="metric" ${_units === 'metric' ? 'selected' : ''}>Metric (kilometres)</option>
          <option value="imperial" ${_units === 'imperial' ? 'selected' : ''}>Imperial (miles)</option>
        </select>
        <div class="sc-helper" id="unitsPreview" data-testid="units-preview">Example: 10 km is shown as ${esc(_unitsExample)}</div>
      </div>
      <div class="sc-card" id="settingsFx">
        <div class="sc-card-head"><h4 class="sc-card-title">Exchange rates</h4><span class="sc-chip ${String(typeof fxSnapshotLabel === 'function' ? fxSnapshotLabel() : '').includes('not live')?'warn':'ok'}">${String(typeof fxSnapshotLabel === 'function' ? fxSnapshotLabel() : '').includes('not live')?'Offline snapshot':'Live rates'}</span></div>
        <div class="sc-helper" id="settingsFxSource" data-testid="settings-fx-source">Current: ${esc(typeof fxSnapshotLabel === 'function' ? fxSnapshotLabel() : 'Offline reference snapshot (not live FX rates)')}</div>
        <div class="settings-data-actions">
          <button type="button" class="btn small" id="settingsFxRefreshBtn" data-testid="settings-fx-refresh" onclick="refreshFxRates()">Refresh exchange rates</button>
        </div>
        <div id="settingsFxResult" class="muted settings-test-result" data-testid="settings-fx-result" role="status" aria-live="polite"></div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="notifications" ${active==='notifications'?'':'hidden'}>
      <div class="sc-card">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.inApp','In the app'))}</h4><span class="sc-chip ok">Always on</span></div>
        <div class="sc-helper">Trip Watch alerts are always logged in the app.</div>
      </div>
      <div class="sc-card" id="settingsPush">
        <div class="sc-card-head"><h4 class="sc-card-title">Browser push</h4><span class="sc-chip">Web Push</span></div>
        <div class="sc-helper">Get Trip Watch alerts on this device even when TripWise is closed. Requires HTTPS or localhost and browser permission.</div>
        <div id="settingsPushStatus" class="muted sc-inline-note" data-testid="settings-push-status">${esc(_st((S._pushUI && S._pushUI.statusText) || 'Checking this browser?'))}</div>
        <div class="settings-data-actions">
          <button type="button" class="btn small" id="settingsPushEnableBtn" onclick="enableBrowserPush()">Enable browser push</button>
          <button type="button" class="btn small" id="settingsPushDisableBtn" onclick="disableBrowserPush()">Disable on this browser</button>
          <button type="button" class="btn small" id="settingsPushTestBtn" onclick="sendPushTest()">Send test push</button>
        </div>
        <div id="settingsPushResult" class="muted settings-test-result" data-testid="settings-push-result" role="status" aria-live="polite">${esc(_st((S._pushUI && S._pushUI.message) || ''))}</div>
      </div>
      <div class="sc-card" id="settingsNotifications">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.emailPhone','Email & phone'))}</h4><span class="sc-chip ${notifyConfigured?'ok':''}">${notifyConfigured?'Configured':'Not set up'}</span></div>
        <div class="sc-helper">Add email or a phone webhook to get Trip Watch alerts outside TripWise.</div>
        <div class="settings-form-grid">
          <label>Email to<input id="setNotifyEmail" type="email" value="${esc(saved.notify_email_to || '')}" placeholder="you@example.com"></label>
        </div>
        ${_settingsDisclosure('smtp','Mail server (SMTP)',`<span class="sc-chip ${smtpConfigured?'ok':''}">${smtpConfigured?'Set up':'Not set up'}</span>`,smtpBody,false)}
        ${_settingsDisclosure('webhook','Phone webhook (optional)',`<span class="sc-chip ${webhookConfigured?'ok':''}">${webhookConfigured?'Set up':'Optional'}</span>`,hookBody,false)}
        <div class="settings-data-actions">
          <button type="button" class="btn small" id="settingsSaveNotifyBtn" onclick="saveNotificationSettings()">Save</button>
          <button type="button" class="btn small primary" id="settingsSendTestBtn" onclick="settingsSaveAndTestNotifications()">Send test notification</button>
        </div>
        <div id="settingsNotifyResult" class="muted settings-test-result" data-testid="settings-notify-result" role="status" aria-live="polite"></div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="privacy" ${active==='privacy'?'':'hidden'}>
      <div class="sc-card" id="settingsData">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.data','Privacy & data'))}</h4><span class="sc-chip ok">On this device</span></div>
        <div class="sc-helper">${esc(_t('settings.dataHelper','All trips, revisions, documents and memories stay local on this device. Back up or restore everything below.'))}</div>
        <div class="settings-data-actions">
          <button type="button" class="btn small primary" id="settingsBackupBtn" onclick="downloadTripWiseBackup()">Download backup</button>
          <label class="btn small settings-data-file">Restore backup<input type="file" id="settingsRestoreInput" accept=".json,application/json" onchange="restoreTripWiseBackup(this)" hidden></label>
          <button type="button" class="btn small" id="settingsExportCurrentBtn" onclick="exportCurrentTripJson()">Export current trip</button>
        </div>
      </div>
      <div class="sc-card" id="settingsDebug">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.assistantLogger','Assistant logger'))}</h4><span class="sc-chip ${S.assistantDebugLog?'accent':''}">${S.assistantDebugLog?'On':'Off'}</span></div>
        <div class="sc-helper">${esc(_t('settings.assistantLoggerHint','Adds an Assistant log tab to the right sidebar with the detailed running event log. Off by default — use it for debugging.'))}</div>
        <label class="sc-switch-row"><input type="checkbox" id="setAssistantDebug" ${S.assistantDebugLog?'checked':''} onchange="settingsSetAssistantDebug(this.checked)"><span>${esc(_t('settings.assistantLoggerToggle','Show detailed Assistant log'))}</span></label>
      </div>
      <div class="sc-card" id="settingsAffiliate">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("settings.affiliate","Booking partner tags"))}</h4><span class="sc-chip ${affiliateConfigured?'accent':''}">${affiliateConfigured?'Tags set':'No partner tags'}</span></div>
        ${_settingsDisclosure('affiliate', esc(_t('settings.partnerTags','Partner tags')), `<span class="sc-chip">${affiliateConfigured?'Configured':'Optional'}</span>`, affiliateBody, affiliateConfigured)}
      </div>
    </section>`;
  _settingsUpdateChrome();
  if(typeof translateDom==='function') translateDom(el);
  if(active==='assistant' && typeof window.mountAssistantSettingsPane==='function') setTimeout(()=>{ try{ window.mountAssistantSettingsPane(); }catch(_){} }, 0);
  if(active==='memory' && typeof window.loadMemories==='function') setTimeout(()=>{ try{ window.loadMemories(); }catch(_){} }, 0);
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
    showToast(`Restored ${plural(res.tripsRestored||0, "trip")} from backup`);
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

function _collectConnectionSettings(){
  const val=id=>{ const el=document.getElementById(id); return el ? String(el.value||'').trim() : ''; };
  const out={};
  const fields={ setOpenjiuwenModel:'openjiuwen_model', setOpenjiuwenBaseUrl:'openjiuwen_base_url',
    setNotifyEmail:'notify_email_to', setSmtpHost:'smtp_host', setSmtpPort:'smtp_port',
    setSmtpUser:'smtp_user', setSmtpFrom:'smtp_from', setWebhookUrl:'notify_webhook_url' };
  Object.entries(fields).forEach(([id,key])=>{ const v=val(id); if(v) out[key]=v; });
  const key=val('setOpenjiuwenKey'); if(key) out.openjiuwen_api_key=key;
  const smtpPass=val('setSmtpPassword'); if(smtpPass) out.smtp_password=smtpPass;
  const hookTok=val('setWebhookToken'); if(hookTok) out.notify_webhook_token=hookTok;
  if(document.getElementById('setSmtpHost') && !out.smtp_starttls) out.smtp_starttls='true';
  return out;
}

async function setUnitSystem(v){
  const val = (v === 'imperial') ? 'imperial' : 'metric';
  try{ localStorage.setItem('tw_units', val); }catch(_){}
  S._remoteSettings = Object.assign({}, S._remoteSettings || {}, { unit_system: val });
  const el = document.getElementById('unitsPreview');
  if(el){
    const ex = typeof formatDistanceKm === 'function' ? formatDistanceKm(10) : (val === 'imperial' ? '6.21 mi' : '10.00 km');
    el.textContent = _st('Example: 10 km is shown as ' + ex);
  }
  try{
    await window.TripLibrary.api('/settings', { method: 'PUT', body: JSON.stringify({ settings: { unit_system: val } }) });
    showToast(val === 'imperial' ? 'Distance units: miles' : 'Distance units: kilometres');
  }catch(e){ showToast(e.message || 'Could not save distance units', 'error'); }
  if(typeof render === 'function'){ try{ render(); }catch(_){} }
}

async function refreshFxRates(){
  const el = document.getElementById('settingsFxResult');
  if(el) el.textContent = _st('Checking exchange rate feed…');
  let msg = '';
  try{
    const res = await window.TripLibrary.api('/currency/refresh', { method: 'POST', body: JSON.stringify({}) });
    if(res && res.snapshot && typeof applyFxSnapshot === 'function') applyFxSnapshot(res.snapshot);
    if(res && res.ok){
      msg = 'Exchange rates updated' + (res.snapshot && res.snapshot.asOf ? ' (' + res.snapshot.asOf + ').' : '.');
      showToast('Exchange rates updated');
    }else{
      const src = res && res.snapshot && res.snapshot.live ? 'saved' : 'offline';
      msg = 'Could not fetch live rates' + (res && res.error ? ' (' + res.error + ')' : '') + ' — keeping the ' + src + ' snapshot.';
      showToast('Keeping saved/offline exchange rates');
    }
  }catch(e){
    msg = 'Could not refresh exchange rates (' + ((e && e.message) || 'network error') + ') — keeping current rates.';
  }
  if(typeof render === 'function'){ try{ render(); }catch(_){} }
  renderSettingsModal();
  const el2 = document.getElementById('settingsFxResult'); if(el2) el2.textContent = _st(msg);
}

async function saveAffiliateTags(){
  const el = document.getElementById('settingsAffiliateResult');
  if(el) el.textContent = _st('Saving partner tags…');
  try{
    const payload = {
      affiliate_hotel_tag: String((document.getElementById('setAffiliateHotel') || {}).value || '').trim(),
      affiliate_flight_tag: String((document.getElementById('setAffiliateFlight') || {}).value || '').trim(),
      affiliate_car_tag: String((document.getElementById('setAffiliateCar') || {}).value || '').trim(),
    };
    const res = await window.TripLibrary.api('/settings', { method:'PUT', body: JSON.stringify({ settings: payload }) });
    S._remoteSettings = (res && res.settings) || {};
    showToast('Partner tags saved');
    renderSettingsModal();
    const msg = document.getElementById('settingsAffiliateResult');
    if(msg) msg.textContent = _st(payload.affiliate_hotel_tag || payload.affiliate_flight_tag || payload.affiliate_car_tag
      ? 'Partner tags saved — new "Book with provider" links will include them.'
      : 'Partner tags cleared — provider links have no partner tracking tag.');
  }catch(e){
    if(el) el.textContent = _st('Could not save partner tags: ' + _st(e.message || 'unknown error'));
    showToast(e.message || 'Could not save partner tags', 'error');
  }
}

async function saveConnectionSettings(){
  try{
    const payload=_collectConnectionSettings();
    const res=await window.TripLibrary.api('/settings',{method:'PUT',body:JSON.stringify({settings:payload})});
    S._remoteSettings=(res && res.settings) || {};
    showToast('Connections saved');
    renderSettingsModal();
  }catch(e){ showToast(e.message||'Could not save connections','error'); }
}

function _collectNotifySettings(){
  const val=id=>{ const el=document.getElementById(id); return el ? String(el.value||'').trim() : ''; };
  const out={};
  const fields={ setNotifyEmail:'notify_email_to', setSmtpHost:'smtp_host', setSmtpPort:'smtp_port',
    setSmtpUser:'smtp_user', setSmtpFrom:'smtp_from', setWebhookUrl:'notify_webhook_url' };
  Object.entries(fields).forEach(([id,key])=>{ const v=val(id); if(v) out[key]=v; });
  const smtpPass=val('setSmtpPassword'); if(smtpPass) out.smtp_password=smtpPass;
  const hookTok=val('setWebhookToken'); if(hookTok) out.notify_webhook_token=hookTok;
  if(document.getElementById('setSmtpHost') && !out.smtp_starttls) out.smtp_starttls='true';
  return out;
}
async function saveNotificationSettings(silent){
  const el=document.getElementById('settingsNotifyResult');
  if(el && !silent){ el.textContent=_st('Saving…'); el.dataset.state=''; }
  try{
    const payload=_collectNotifySettings();
    const res=await window.TripLibrary.api('/settings',{method:'PUT',body:JSON.stringify({settings:payload})});
    S._remoteSettings=(res && res.settings) || {};
    if(el){ el.textContent=_st('Saved.'); el.dataset.state='ok'; }
    if(!silent) showToast('Connections saved');
    return true;
  }catch(e){
    if(el){ el.textContent='✗ '+_st(e.message||'Could not save notification settings'); el.dataset.state='error'; }
    if(!silent) showToast(e.message||'Could not save notification settings','error');
    return false;
  }
}
async function settingsSaveAndTestNotifications(){
  await saveNotificationSettings(true);
  await sendTestNotification();
}

async function testConnectionStatus(){
  const el=document.getElementById('settingsTestResult');
  if(el) el.textContent=_st('Checking connection…');
  try{
    const mode=S.serverMode==='openjiuwen'?'quick':(S.serverMode==='jiuwenswarm'?'deep':'sample');
    const res=await window.TripLibrary.api('/settings/test-connection',{method:'POST',body:JSON.stringify({mode,..._collectConnectionSettings()})});
    const saveHint=(res.ok && mode!=='sample')?_st(' — click Save connections so planning uses it.'):'';
    const msg=res.message?(_st(res.message)||res.message):_st(res.ok?'Connection OK':'Connection check failed');
    if(el) el.textContent=(res.ok?'✓ ':'✗ ')+msg+(res.latencyMs?` (${res.latencyMs} ms)`:'')+saveHint;
    showToast(res.ok?'Connection OK':'Connection check failed');
  }catch(e){ if(el) el.textContent='✗ '+_st(e.message||'Connection check failed'); }
}

function _pushUI(){
  if(!S._pushUI) S._pushUI={statusText:'Checking this browser…',message:'',busy:false};
  return S._pushUI;
}
function _pushBase64ToUint8Array(base64String){
  const pad='='.repeat((4-base64String.length%4)%4);
  const b64=(base64String+pad).replace(/-/g,'+').replace(/_/g,'/');
  const raw=atob(b64); const out=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++) out[i]=raw.charCodeAt(i);
  return out;
}
function _pushRenderMessage(){
  const p=_pushUI();
  const st=document.getElementById('settingsPushStatus'); if(st) st.textContent=_st(p.statusText||'');
  const el=document.getElementById('settingsPushResult'); if(el) el.textContent=_st(p.message||'');
}
async function refreshPushStatus(){
  const p=_pushUI();
  const tripId=S._serverTripId || '';
  const supported=('serviceWorker' in navigator) && ('PushManager' in window) && ('Notification' in window);
  if(!supported){
    p.statusText='This browser does not support Web Push notifications.';
    _pushRenderMessage();
    return;
  }
  let device='not enabled on this browser';
  try{
    const reg=await navigator.serviceWorker.getRegistration();
    const sub=reg ? await reg.pushManager.getSubscription() : null;
    if(sub) device='enabled on this browser';
  }catch(_){}
  let count=0;
  if(tripId){
    try{ const res=await window.TripLibrary.api(`/trips/${tripId}/push/status`); count=(res&&res.count)||0; }catch(_){}
  }
  const perm=(Notification.permission==='granted')?'allowed':(Notification.permission==='denied'?'blocked in browser settings':'not asked yet');
  p.statusText=`This browser: ${device} · Permission: ${perm} · Devices subscribed for this trip: ${count}`;
  _pushRenderMessage();
}
async function enableBrowserPush(){
  const p=_pushUI();
  const tripId=S._serverTripId || await window._tripEnsureBackend();
  p.busy=true; p.message='Asking for notification permission…'; _pushRenderMessage();
  try{
    if(!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)){
      throw new Error('This browser does not support Web Push');
    }
    let perm=Notification.permission;
    if(perm!=='granted') perm=await Notification.requestPermission();
    if(perm!=='granted') throw new Error('Notifications are blocked for this site — allow them in browser settings and try again');
    const keyRes=await window.TripLibrary.api('/push/public-key');
    const reg=await navigator.serviceWorker.ready;
    let sub=await reg.pushManager.getSubscription();
    if(!sub){
      sub=await reg.pushManager.subscribe({userVisibleOnly:true, applicationServerKey:_pushBase64ToUint8Array(keyRes.publicKey)});
    }
    await window.TripLibrary.api(`/trips/${tripId}/push/subscribe`,{method:'POST',body:JSON.stringify({subscription:sub.toJSON()})});
    p.message='Browser push enabled on this device. Send a test push to check it.';
    showToast('Browser push enabled');
  }catch(e){
    p.message='Could not enable browser push: '+(e.message||'browser refused the subscription');
  }
  p.busy=false; await refreshPushStatus(); _pushRenderMessage();
}
async function disableBrowserPush(){
  const p=_pushUI();
  const tripId=S._serverTripId || '';
  try{
    const reg=await navigator.serviceWorker.getRegistration();
    const sub=reg ? await reg.pushManager.getSubscription() : null;
    if(sub){
      if(tripId){ await window.TripLibrary.api(`/trips/${tripId}/push/unsubscribe`,{method:'POST',body:JSON.stringify({endpoint:sub.endpoint})}).catch(()=>{}); }
      await sub.unsubscribe();
    }
    p.message='Browser push disabled on this device.';
  }catch(e){ p.message='Could not disable browser push: '+(e.message||'unknown error'); }
  await refreshPushStatus(); _pushRenderMessage();
}
async function sendPushTest(){
  const p=_pushUI();
  const tripId=S._serverTripId || (Array.isArray(S._serverTrips) && S._serverTrips[0] && S._serverTrips[0].id) || null;
  if(!tripId){ p.message='Open or save a trip first.'; _pushRenderMessage(); return; }
  p.message='Sending test push…'; _pushRenderMessage();
  try{
    const res=await window.TripLibrary.api(`/trips/${tripId}/push/test`,{method:'POST',body:JSON.stringify({})});
    p.message=res.ok ? ('Test push sent: '+(res.detail||'ok')) : ('Test push not delivered: '+(res.detail||'no subscribed device'));
    if(res.ok) showToast('Test push sent');
  }catch(e){ p.message='Could not send test push: '+(e.message||'unknown error'); }
  _pushRenderMessage();
}
async function sendTestNotification(){
  const el=document.getElementById('settingsNotifyResult');
  if(el) el.textContent=_st('Sending test notification…');
  try{
    const tripId=S._serverTripId || (Array.isArray(S._serverTrips) && S._serverTrips[0] && S._serverTrips[0].id) || null;
    const res=await window.TripLibrary.api('/notifications/test',{method:'POST',body:JSON.stringify({tripId})});
    const rows=res.notifications||[];
    const email=rows.find(r=>r.channel==='email'); const hook=rows.find(r=>r.channel==='webhook'); const push=rows.find(r=>r.channel==='push');
    const parts=[_st('In-app: recorded')];
    if(email) parts.push(_st('Email: ')+_st(email.status)+(email.detail?' ('+email.detail+')':''));
    else parts.push(_st('Email: not configured'));
    if(hook) parts.push(_st('Phone webhook: ')+_st(hook.status)+(hook.detail?' ('+hook.detail+')':''));
    else parts.push(_st('Phone webhook: not configured'));
    if(push) parts.push(_st('Browser push: ')+_st(push.status)+(push.detail?' ('+push.detail+')':''));
    else parts.push(_st('Browser push: no subscribed device'));
    if(el) el.textContent=parts.join(' · ');
    showToast('Test notification sent');
  }catch(e){ if(el) el.textContent='✗ '+_st(e.message||'Could not send test notification'); }
}

// Restore saved settings on page load
_loadSettings();

function _refreshGroupUI(){
  const sm = document.getElementById('settingsModal');
  if(sm && sm.style.display !== 'none'){ renderSettingsModal(); return; }
  const tg = document.getElementById('tripGroupModal');
  if(tg && tg.style.display !== 'none') renderTripGroupModal();
}
function renderTripGroupModal(){
  const shell = document.getElementById('tripGroupShell');
  const el = document.getElementById('tripGroupContent');
  const tabs = document.getElementById('tripGroupTabs');
  const live = document.getElementById('tripGroupLive');
  if(!el) return;
  const grp = _groupState(); const acct = _accountState(); const ui = _tripGroupUI();
  const res = _tripGroupBodyHtml(acct);
  if(shell){ shell.dataset.state = res.state; shell.dataset.tab = ui.tab || 'people'; }
  el.innerHTML = res.html;
  if(tabs){
    if(res.state === 'room'){ tabs.hidden = false; tabs.innerHTML = _tripGroupTabsHtml(grp, ui.tab || 'people'); }
    else { tabs.hidden = true; tabs.innerHTML = ''; }
  }
  if(res.state === 'room'){
    el.setAttribute('role','tabpanel'); el.setAttribute('aria-labelledby','tripGroupTab-'+(ui.tab||'people')); el.removeAttribute('aria-label');
  }else{
    const groupTitle = typeof _t==='function' ? _t("settings.tripGroup") : _tgT('settings.tripGroup','Trip group');
    el.removeAttribute('role'); el.removeAttribute('aria-labelledby'); el.setAttribute('aria-label', groupTitle);
  }
  if(live){ const msg = ui.message || grp.message || grp.error || ''; if(msg && !ui.messageTab) ui.messageTab = ui.tab || 'people'; live.textContent = _st(grp.message || msg || ''); }
  if(typeof translateDom === 'function') translateDom(el);
  const focusId = ui.focusAfter; ui.focusAfter = '';
  if(focusId){ setTimeout(()=>{ const f=document.getElementById(focusId); if(f && typeof f.focus==='function') f.focus({preventScroll:true}); },30); }
}
async function openTripGroupModal(){
  const ui = _tripGroupUI(); ui.tab='people'; ui.confirmRemove=''; ui.confirmRotate=false; ui.message=''; ui.messageKind=''; ui.messageTab=''; ui.focusAfter='';
  const g = _groupState(); g.loading=true; g.error='';
  openModal('tripGroupModal');
  const shell = document.getElementById('tripGroupShell'); if(shell) shell.dataset.state='loading';
  const el = document.getElementById('tripGroupContent');
  if(el) el.innerHTML = `<div class="tg-gate" data-gate="loading" aria-busy="true"><div class="tg-spinner" aria-hidden="true"></div><p class="tg-gate-text">${esc(_tgT('group.loading','Opening your trip room...'))}</p></div>`;
  try{
    if(typeof loadAccountState === 'function') await loadAccountState();
    else await loadTripGroupState();
  }catch(_){}
  g.loading=false;
  renderTripGroupModal();
  setTimeout(()=>{ if(shell && typeof shell.focus==='function') shell.focus({preventScroll:true}); },30);
}
function closeTripGroupModal(){
  const ui = _tripGroupUI(); ui.confirmRemove=''; ui.confirmRotate=false; ui.inviteCode=null;
  closeModal('tripGroupModal');
}
window.openTripGroupModal = openTripGroupModal;
window.closeTripGroupModal = closeTripGroupModal;
window.renderTripGroupModal = renderTripGroupModal;
