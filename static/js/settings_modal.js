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

/* ── Control Room shell: panes, nav, search, disclosures ── */
const _SETTINGS_NAV=[
  {group:'navPlan', id:'planning', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 13.7 9l5.5 1.7-5.5 1.7L12 18l-1.7-5.6L4.8 10.7 10.3 9z"/><path d="M18.5 16.5v4M16.5 18.5h4"/></svg>', titleKey:'settings.pane.planning', titleDef:'Planning & AI', descKey:'settings.pane.planningDesc', descDef:'Choose how TripWise plans your trip.'},
  {group:'navTrip', id:'account', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.4"/><path d="M5.2 19.2c.9-3 3.4-4.6 6.8-4.6s5.9 1.6 6.8 4.6"/></svg>', titleKey:'settings.pane.account', titleDef:'Account & sync', descKey:'settings.pane.accountDesc', descDef:'Sign in to sync trips across devices and plan together.'},
  {group:'navTrip', id:'group', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="9" r="2.8"/><circle cx="17" cy="10" r="2.2"/><path d="M3.8 19c.7-2.7 2.6-4.1 5.2-4.1s4.5 1.4 5.2 4.1M15.2 15.3c2.2.1 3.8 1.3 4.6 3.7"/></svg>', titleKey:'settings.tripGroup', titleDef:'Trip group', descKey:'settings.pane.groupDesc', descDef:'Invite people, discuss changes and vote on options.'},
  {group:'navApp', id:'region', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.2"/><path d="M3.8 12h16.4M12 3.8c2.3 2.4 3.4 5.2 3.4 8.2s-1.1 5.8-3.4 8.2c-2.3-2.4-3.4-5.2-3.4-8.2S9.7 6.2 12 3.8z"/></svg>', titleKey:'settings.pane.region', titleDef:'Language & region', descKey:'settings.pane.regionDesc', descDef:'Language, distance units and exchange rates.'},
  {group:'navApp', id:'notifications', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6.2 16.4V11a5.8 5.8 0 0 1 11.6 0v5.4l1.5 1.6H4.7z"/><path d="M10 20.2a2.2 2.2 0 0 0 4 0"/></svg>', titleKey:'settings.notifications', titleDef:'Notifications', descKey:'settings.pane.notificationsDesc', descDef:'Choose where Trip Watch alerts reach you.'},
  {group:'navApp', id:'privacy', icon:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.6 19 6v5.4c0 4.3-2.8 7.4-7 9-4.2-1.6-7-4.7-7-9V6z"/><path d="m9.2 12 2 2 3.7-4"/></svg>', titleKey:'settings.data', titleDef:'Privacy & data', descKey:'settings.pane.privacyDesc', descDef:'Your trips stay on this device. Back them up or take them with you.'}
];
const _SETTINGS_SEARCH_INDEX=[
  {section:'planning', title:'Planning mode', keywords:'deep quick instant preview engine planning mode', target:''},
  {section:'planning', title:'Results per step', keywords:'destinations flights hotels car rentals attractions counts results', target:'.counts-strip'},
  {section:'planning', title:'AI connection', keywords:'api key model base url openjiuwen quick planning', target:'#setOpenjiuwenKey'},
  {section:'account', title:'Sign in', keywords:'account email magic link sign in code login', target:'#settingsAccountEmail'},
  {section:'account', title:'Sync between devices', keywords:'sync devices version conflict upload', target:'#settingsSyncNowBtn'},
  {section:'group', title:'Trip group', keywords:'invite members comments votes forwarding email confirmations', target:'#settingsInviteEmail'},
  {section:'region', title:'Language', keywords:'language english русский עברית 中文 locale region', target:'#settingsLanguage'},
  {section:'region', title:'Distance units', keywords:'units metric imperial kilometres miles km mi', target:'#settingsUnits'},
  {section:'region', title:'Exchange rates', keywords:'currency fx rates refresh snapshot exchange', target:'#settingsFxRefreshBtn'},
  {section:'notifications', title:'Browser push', keywords:'push notifications browser permission', target:'#settingsPushEnableBtn'},
  {section:'notifications', title:'Email alerts', keywords:'notifications email smtp mail server', target:'#setNotifyEmail'},
  {section:'notifications', title:'Mail server (SMTP)', keywords:'smtp host port user password mail server email', target:'#setSmtpHost'},
  {section:'notifications', title:'Phone webhook', keywords:'webhook ntfy phone token url notifications', target:'#setWebhookUrl'},
  {section:'notifications', title:'Send test notification', keywords:'test notification email push webhook', target:'#settingsSendTestBtn'},
  {section:'privacy', title:'Backup & restore', keywords:'backup restore export data privacy download upload json', target:'#settingsBackupBtn'},
  {section:'privacy', title:'Booking partner tags', keywords:'affiliate partner tags hotel flight car booking', target:'#setAffiliateHotel'}
];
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
  if(id==='group'){ const a=_accountState(), g=_groupState(); return a.user && g.members && g.members.length ? String(g.members.length) : ''; }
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
    html+=`<button type="button" class="settings-nav-item${active?' active':''}" data-settings-nav="${n.id}" ${active?'aria-current="page"':''} onclick="settingsSelectPane('${n.id}')">${n.icon}<span>${esc(_settingsT(n.titleKey,n.titleDef))}</span>${sub?`<span class="sc-nav-sub">${esc(sub)}</span>`:''}</button>`;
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
  const foot=document.getElementById('settingsNavFoot');
  if(foot){
    const loc=typeof getLocale==='function'?getLocale():'en';
    const label=(window.LOCALES&&window.LOCALES[loc]&&window.LOCALES[loc].label)||(loc==='ru'?'Русский':loc==='he'?'עברית':loc==='zh'?'简体中文':'English');
    foot.innerHTML=`<span>${esc(_settingsT('settings.interfaceLanguage','Interface language'))}: ${esc(label)} · </span><button type="button" onclick="settingsOpenLanguagePane()">${esc(_settingsT('settings.changeInSettings','Change in Settings'))}</button>`;
  }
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
  if(!S._groupUI) S._groupUI = { members: [], pending: [], comments: [], voteTopics: [], inboundToken: '', inboundPath: '', inboundMessage: '', loadedFor: '', message: '', error: '', busy: false };
  return S._groupUI;
}
async function loadTripGroupState(){
  const g = _groupState();
  const a = _accountState();
  const tripId = S._serverTripId || '';
  g.message = g.message || '';
  if(!a.user || !tripId){ g.members = []; g.pending = []; g.comments = []; g.voteTopics = []; g.inboundToken = ''; g.inboundPath = ''; g.loadedFor = ''; return; }
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/members`);
    g.members = (res && res.members) || [];
    g.pending = (res && res.pendingInvites) || [];
    const inboundRes = await window.TripLibrary.api(`/trips/${tripId}/inbound-token`).catch(() => null);
    g.inboundToken = (inboundRes && inboundRes.token) || '';
    g.inboundPath = (inboundRes && inboundRes.path) || '';
    const isMember = g.members.some(m => m.userId === a.user.id || (m.email || '').toLowerCase() === (a.user.email || '').toLowerCase());
    if(isMember){
      const [commentsRes, votesRes] = await Promise.all([
        window.TripLibrary.api(`/trips/${tripId}/comments`).catch(() => ({ comments: [] })),
        window.TripLibrary.api(`/trips/${tripId}/votes`).catch(() => ({ topics: [] })),
      ]);
      g.comments = (commentsRes && commentsRes.comments) || [];
      g.voteTopics = (votesRes && votesRes.topics) || [];
    } else {
      g.comments = []; g.voteTopics = [];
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
    renderSettingsModal();
  }catch(e){ g.inboundMessage = e.message || 'Could not create a new forwarding code'; renderSettingsModal(); }
}
async function settingsImportForwardedEmail(){
  const g = _groupState();
  const el = document.getElementById('settingsInboundText');
  const text = el ? String(el.value || '').trim() : '';
  if(!text){ g.inboundMessage = 'Paste the confirmation email text first.'; renderSettingsModal(); return; }
  if(!g.inboundToken){ g.inboundMessage = 'Forwarding code is not ready yet.'; renderSettingsModal(); return; }
  g.inboundMessage = 'Reading forwarded email…'; renderSettingsModal();
  try{
    const res = await window.TripLibrary.api(`/inbound/email/${g.inboundToken}`, { method:'POST', body: JSON.stringify({ text }) });
    const b = (res && res.bookings && res.bookings[0]) || {};
    g.inboundMessage = `Parsed ${b.type || 'booking'} confirmation: ${b.provider || 'provider'} ${b.confirmation || ''} · total ${b.currency || 'USD'} ${b.price || 0}. It is saved in Booking Inbox documents; open Booking Inbox to review and apply it.`;
    renderSettingsModal();
    if(typeof showToast === 'function') showToast('Forwarded email parsed');
  }catch(e){ g.inboundMessage = e.message || 'Could not read a booking confirmation in this email'; renderSettingsModal(); }
}
async function settingsAddComment(){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const el = document.getElementById('settingsCommentInput');
  const body = el ? String(el.value || '').trim() : '';
  if(!body){ g.message = 'Write a comment first.'; renderSettingsModal(); return; }
  try{
    await window.TripLibrary.api(`/trips/${tripId}/comments`, { method:'POST', body: JSON.stringify({ body }) });
    g.message = 'Comment posted.'; await loadTripGroupState(); renderSettingsModal();
  }catch(e){ g.message = e.message || 'Could not post comment'; renderSettingsModal(); }
}
async function settingsDeleteComment(id){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/comments/${id}`, { method:'DELETE' });
    await loadTripGroupState(); renderSettingsModal();
  }catch(e){ g.message = e.message || 'Could not delete comment'; renderSettingsModal(); }
}
function _syncState(){
  if(!S._syncUI) S._syncUI = { busy: false, message: '', conflict: null };
  return S._syncUI;
}
async function settingsSyncNow(){
  const u = _syncState(); const a = _accountState();
  if(!a.user){ u.message = 'Sign in above first.'; renderSettingsModal(); return; }
  if(!S._serverTripId){ u.message = 'Open or save a trip first.'; renderSettingsModal(); return; }
  u.busy = true; u.message = 'Syncing…'; u.conflict = null; renderSettingsModal();
  try{
    const res = await window.TripStore.pushSync('Synced from this device');
    u.busy = false;
    if(res.status === 'synced'){ u.message = `Synced. This trip is at version ${res.revisionSeq}.`; showToast('Trip synced'); }
    else if(res.status === 'queued'){ u.message = 'No internet right now — your changes are saved on this device and will upload automatically when connection returns.'; }
    else if(res.status === 'conflict'){
      u.conflict = res;
      u.message = 'Another device changed this trip first. Load the latest version, then make your changes again.';
    }
    renderSettingsModal();
  }catch(e){ u.busy = false; u.message = e.message || 'Could not sync this trip'; renderSettingsModal(); }
}
async function settingsLoadLatestVersion(){
  const u = _syncState();
  const conflict = u.conflict;
  if(!conflict || !conflict.serverState){ u.message = 'No newer version to load.'; renderSettingsModal(); return; }
  try{
    const ok = await window.TripLibrary.restoreLegacyFromServer(conflict.serverState);
    S._serverRevisionSeq = conflict.serverRevisionSeq || S._serverRevisionSeq;
    if(ok){ if(window.TripStore) TripStore._clearPending && TripStore._clearPending(S._serverTripId); }
    u.conflict = null;
    u.message = ok ? `Loaded the latest version (version ${S._serverRevisionSeq}).` : 'Could not load the latest version on this screen.';
    if(typeof render === 'function') render();
    renderSettingsModal(); showToast('Loaded latest version');
  }catch(e){ u.message = e.message || 'Could not load latest version'; renderSettingsModal(); }
}
async function settingsApplyVoteWinner(topicRef, choice){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const key = String(choice || '').trim().toLowerCase();
  const variantId = (key === 'value' || key === 'balanced' || key === 'experience') ? key : '';
  if(!tripId || !variantId){ g.message = 'Only plan choices Value / Balanced / Experience can be applied automatically.'; renderSettingsModal(); return; }
  try{
    const res = await window.TripLibrary.api(`/trips/${tripId}/scenarios/choose`, {
      method:'POST', body: JSON.stringify({ variantId, baseRevisionSeq: S._serverRevisionSeq }),
    });
    S._serverRevisionSeq = res.revisionSeq || (res.revision && res.revision.seq) || S._serverRevisionSeq;
    if(window.TripStore && res && res.trip){ try{ TripStore.set(res.trip); }catch(_){} }
    if(window._refreshRichLegacyView) await window._refreshRichLegacyView();
    if(window.TripLibrary && res && res.trip && S._richDemo === false){ try{ await window.TripLibrary.restoreLegacyFromServer(res.trip); }catch(_){} }
    g.message = `Applied winning plan choice: ${variantId}.`;
    await loadTripGroupState(); renderSettingsModal();
    if(typeof render === 'function') render();
    showToast(`Plan updated: ${variantId}`);
  }catch(e){ g.message = e.message || 'Could not apply plan choice'; renderSettingsModal(); }
}
async function settingsCastVote(){
  const g = _groupState();
  const tripId = S._serverTripId || '';
  const topicEl = document.getElementById('settingsVoteTopic');
  const choiceEl = document.getElementById('settingsVoteChoice');
  const optionRef = topicEl ? String(topicEl.value || '').trim() : '';
  const choice = choiceEl ? String(choiceEl.value || '').trim() : '';
  if(!optionRef || !choice){ g.message = 'Enter a vote topic and your choice.'; renderSettingsModal(); return; }
  try{
    await window.TripLibrary.api(`/trips/${tripId}/votes`, { method:'POST', body: JSON.stringify({ optionRef, choice }) });
    g.message = 'Vote saved.'; await loadTripGroupState(); renderSettingsModal();
  }catch(e){ g.message = e.message || 'Could not save vote'; renderSettingsModal(); }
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
}
async function settingsInviteMember(){
  const g = _groupState(); const a = _accountState();
  const tripId = S._serverTripId || '';
  if(!a.user || !tripId){ g.message = 'Sign in and open a trip first.'; renderSettingsModal(); return; }
  const emailEl = document.getElementById('settingsInviteEmail');
  const roleEl = document.getElementById('settingsInviteRole');
  const email = emailEl ? String(emailEl.value||'').trim() : '';
  const role = roleEl ? roleEl.value : 'editor';
  if(!email){ g.message = 'Enter an email to invite.'; renderSettingsModal(); return; }
  g.busy = true; renderSettingsModal();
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
    renderSettingsModal(); showToast('Invitation created');
  }catch(e){ g.busy = false; g.message = e.message || 'Could not invite this person'; renderSettingsModal(); }
}
async function settingsAcceptInvite(){
  const g = _groupState(); const a = _accountState();
  if(!a.user){ g.message = 'Sign in first, then enter the invite code.'; renderSettingsModal(); return; }
  const codeEl = document.getElementById('settingsInviteCode');
  const token = codeEl ? String(codeEl.value||'').trim() : '';
  if(!token){ g.message = 'Enter the invite code.'; renderSettingsModal(); return; }
  g.busy = true; renderSettingsModal();
  try{
    const res = await window.TripLibrary.api('/invites/accept', { method:'POST', body: JSON.stringify({ token }) });
    g.busy = false; g.message = `You joined the trip as ${res && res.role ? res.role : 'member'}.`;
    await loadTripGroupState(); renderSettingsModal(); showToast('Invite accepted');
  }catch(e){ g.busy = false; g.message = e.message || 'Could not accept invite'; renderSettingsModal(); }
}
async function settingsChangeMemberRole(userId, role){
  const g = _groupState(); const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/members/${userId}`, { method:'PATCH', body: JSON.stringify({ role }) });
    g.message = 'Role updated.'; await loadTripGroupState(); renderSettingsModal();
  }catch(e){ g.message = e.message || 'Could not change role'; renderSettingsModal(); }
}
async function settingsRemoveMember(userId){
  const g = _groupState(); const tripId = S._serverTripId || '';
  try{
    await window.TripLibrary.api(`/trips/${tripId}/members/${userId}`, { method:'DELETE' });
    g.message = 'Member removed.'; await loadTripGroupState(); renderSettingsModal();
  }catch(e){ g.message = e.message || 'Could not remove member'; renderSettingsModal(); }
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
    if (kind === 'memory' && typeof openMemoryModal === 'function') openMemoryModal();
    else if (kind === 'debrief' && typeof openDebriefModal === 'function') openDebriefModal();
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
        <div class="chat-hint">Explores longer and uses more tokens — a step can take a few minutes. Needs a local JiuwenSwarm gateway.</div>
      </div>`;
  }else if(mode==='openjiuwen'){
    contextHtml=`<div class="sc-helper"><strong>Quick Planning</strong> — fast and in-process with your model API key. No gateway needed.</div>`;
  }else if(mode==='sample'){
    contextHtml=`<div class="sc-helper"><strong>Instant Preview</strong> — loads a finished Paris → Barcelona plan with fixed sample values. No AI model, API key or gateway.</div>`;
  }

  const _countLabel=(l)=>l==='Car Rentals'?'Cars':l;
  const countCells=_COUNT_FIELDS.map(([label,key])=>`
      <div class="count-cell" data-count-key="${key}">
        <span class="count-label">${esc(_countLabel(label))}</span>
        <div class="count-control">
          <button type="button" class="count-step" aria-label="Decrease ${esc(label)} per step" ${isSample?'disabled':''} onclick="settingsStepCount('${key}',-1)">−</button>
          <input class="count-input" id="settingsCount_${key}" type="number" inputmode="numeric" min="1" max="10" step="1" value="${S[key]||2}" aria-label="${esc(label)} per step" ${isSample?'disabled':''}
            onfocus="this.select()"
            oninput="S.${key}=Math.max(1,Math.min(10,parseInt(this.value)||2));_saveSettings()"
            onchange="var v=Math.max(1,Math.min(10,parseInt(this.value)||2));S.${key}=v;this.value=v;_saveSettings()">
          <button type="button" class="count-step" aria-label="Increase ${esc(label)} per step" ${isSample?'disabled':''} onclick="settingsStepCount('${key}',1)">+</button>
        </div>
      </div>`).join('');

  const grp=_groupState();
  const myEmail=(acct.user && acct.user.email || '').toLowerCase();
  const myMember=grp.members.find(m => (m.email||'').toLowerCase() === myEmail);
  const isOwner=!!(myMember && myMember.role === 'owner');
  let groupBodyHtml='';
  if(!acct.user){
    groupBodyHtml=`<div class="settings-subpanel context-panel">${_ICON_INFO}<span>Sign in above to invite people to your trip and see who is joining.</span></div>`;
  }else if(!S._serverTripId){
    groupBodyHtml=`<div class="settings-subpanel context-panel">${_ICON_INFO}<span>Open or save a trip first — then you can invite people into it here.</span></div>`;
  }else{
    const memberRows=(grp.members||[]).map(m=>{
      const canManage=isOwner && m.role !== 'owner';
      return `<div class="settings-member-row" data-member-email="${esc(m.email)}" style="display:flex;align-items:center;gap:8px;justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--border)">
        <span><strong>${esc(m.email)}</strong></span>
        ${canManage
          ? `<span style="display:flex;gap:6px;align-items:center"><select data-member-role="${esc(m.userId)}" onchange="settingsChangeMemberRole('${esc(m.userId)}', this.value)" aria-label="Role for ${esc(m.email)}"><option value="editor" ${m.role==='editor'?'selected':''}>Can edit</option><option value="viewer" ${m.role==='viewer'?'selected':''}>Can view</option></select><button type="button" class="btn small" onclick="settingsRemoveMember('${esc(m.userId)}')">Remove</button></span>`
          : `<span class="chip">${m.role==='owner'?'Owner':(m.role==='editor'?'Can edit':'Can view')}</span>`}
      </div>`;
    }).join('');
    const pendingHtml=(grp.pending||[]).length ? `<div class="muted" style="font-size:12.5px;margin-top:6px">Waiting for: ${grp.pending.map(p=>esc(p.email)+' ('+(p.role==='editor'?'Can edit':'Can view')+')').join(', ')}</div>` : '';
    groupBodyHtml=`
      <div class="settings-subpanel context-panel">${_ICON_INFO}<span>This trip: <strong>${(grp.members||[]).length}</strong> member(s). Invite by email; you can choose Can edit or Can view. You can also paste an invite code from someone else.</span></div>
      <div style="margin:8px 0">${memberRows || '<span class="muted">No members yet — inviting someone will make you the owner.</span>'}${pendingHtml}</div>
      <div class="settings-form-grid">
        <label>Invite email<input id="settingsInviteEmail" type="email" placeholder="friend@example.com"></label>
        <label>Role<select id="settingsInviteRole"><option value="editor">Can edit</option><option value="viewer">Can view</option></select></label>
      </div>
      <div class="settings-data-actions"><button type="button" class="btn small" id="settingsInviteBtn" onclick="settingsInviteMember()" ${grp.busy?'disabled':''}>Invite to this trip</button></div>
      <div class="settings-form-grid">
        <label>Invite code<input id="settingsInviteCode" type="text" placeholder="Paste invite code from email"></label>
      </div>
      <div class="settings-data-actions"><button type="button" class="btn small" id="settingsAcceptInviteBtn" onclick="settingsAcceptInvite()" ${grp.busy?'disabled':''}>Accept invite</button></div>
      <div class="settings-group-sub" id="settingsGroupComments" style="margin-top:10px">
        <div class="label" style="margin-bottom:4px"><strong>Comments</strong></div>
        <div id="settingsCommentList" style="display:flex;flex-direction:column;gap:4px;margin-bottom:6px">
          ${(grp.comments||[]).length ? grp.comments.map(c=>`<div class="spend-row" data-comment-id="${esc(c.id)}"><span><strong>${esc(c.email)}</strong>: ${esc(c.body)}</span>${c.mine||isOwner?`<button type="button" class="btn small" onclick="settingsDeleteComment('${esc(c.id)}')">Delete</button>`:''}</div>`).join('') : '<span class="muted" style="font-size:12.5px">No comments yet.</span>'}
        </div>
        <div class="spend-quick">
          <input id="settingsCommentInput" type="text" placeholder="Write a comment for the group" aria-label="Group comment">
          <button type="button" class="btn small" id="settingsCommentPostBtn" onclick="settingsAddComment()">Post comment</button>
        </div>
      </div>
      <div class="settings-group-sub" id="settingsGroupVotes" style="margin-top:10px">
        <div class="label" style="margin-bottom:4px"><strong>Group vote</strong></div>
        <div id="settingsVoteList" style="display:flex;flex-direction:column;gap:4px;margin-bottom:6px">
          ${(grp.voteTopics||[]).length ? grp.voteTopics.map(t=>{
            const isPlanTopic = ['plan','scenario','scenario compare','which plan'].includes(String(t.optionRef||'').trim().toLowerCase());
            const canApply = isPlanTopic && !t.tie && t.winner && myMember && (myMember.role === 'owner' || myMember.role === 'editor') && ['value','balanced','experience'].includes(String(t.winner||'').trim().toLowerCase());
            return `<div class="muted" style="font-size:12.5px" data-vote-topic="${esc(t.optionRef)}"><strong>${esc(t.optionRef)}</strong>: ${(t.counts||[]).map(c=>esc(c.choice)+' ('+c.count+')').join(', ')}${t.tie?' — tie':(t.winner?' — leading: '+esc(t.winner):'')}${canApply?` <button type="button" class="btn small" id="settingsApplyVoteBtn" onclick="settingsApplyVoteWinner('${esc(t.optionRef)}','${esc(t.winner)}')">Apply winning plan: ${esc(t.winner)}</button>`:''}</div>`;
          }).join('') : '<span class="muted" style="font-size:12.5px">No votes yet.</span>'}
        </div>
        <div class="settings-form-grid">
          <label>Vote topic<input id="settingsVoteTopic" type="text" placeholder="e.g. hotel or plan"></label>
          <label>Your choice<input id="settingsVoteChoice" type="text" placeholder="e.g. Hotel Arts or Balanced"></label>
        </div>
        <div class="settings-data-actions"><button type="button" class="btn small" id="settingsVoteBtn" onclick="settingsCastVote()">Save vote</button></div>
      </div>
      <div class="settings-group-sub" id="settingsInbound" style="margin-top:10px">
        <div class="label" style="margin-bottom:4px"><strong>Forward booking confirmations</strong></div>
        <div class="muted" style="font-size:12.5px">Your email service can POST forwarded confirmation emails to this trip's private address. Locally, paste the confirmation email text here and press Import.</div>
        ${grp.inboundPath ? `<div class="muted" style="font-size:12px;margin:4px 0;word-break:break-all"><code>${esc(window.location.origin + grp.inboundPath)}</code></div><div class="settings-data-actions"><button type="button" class="btn small" id="settingsRotateInboundBtn" onclick="settingsRotateInbound()">New forwarding code</button></div>` : '<div class="muted" style="font-size:12.5px">Forwarding code is not ready.</div>'}
        <textarea id="settingsInboundText" rows="3" style="width:100%;box-sizing:border-box;margin-top:6px" placeholder="Paste confirmation email text (confirmation code, dates, total)"></textarea>
        <div class="settings-data-actions"><button type="button" class="btn small" id="settingsInboundImportBtn" onclick="settingsImportForwardedEmail()">Import forwarded email</button></div>
        <div id="settingsInboundResult" class="muted settings-test-result" data-testid="settings-inbound-result">${esc(_st(grp.inboundMessage || ''))}</div>
      </div>`;
  }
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
  const langChoices=[['en','English'],['ru','Русский'],['he','עברית'],['zh','简体中文']].map(([code,label])=>`<button type="button" class="sc-choice${_loc===code?' is-active':''}" role="radio" aria-checked="${_loc===code}" data-locale="${code}" onclick="settingsSetLocale('${code}')"><span>${label}</span><span class="sc-choice-code">${code.toUpperCase()}</span><span class="sc-choice-check" aria-hidden="true"></span></button>`).join('');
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
          ${engineCard('jiuwenswarm','Deep Planning',_t("engine.jiuwenswarm.desc","JiuwenSwarm · slow, thorough, more tokens"),_ICON_SWARM,'Deep Planning — connects to a local JiuwenSwarm gateway; slower, uses more tokens, most thorough')}
          ${engineCard('openjiuwen','Quick Planning',_t("engine.openjiuwen.desc","openJiuwen Native · fast, in-process, API key"),_ICON_NATIVE,'Quick Planning — runs openJiuwen Native in-process with a model API key')}
          ${engineCard('sample','Instant Preview',_t("engine.sample.desc","Sample Trip · pre-built, no AI model"),_ICON_PLAY,'Instant Preview — loads a pre-built example trip instantly, no AI model, API key or gateway')}
        </div>
        ${contextHtml}
        <div id="settingsConnections">${_settingsDisclosure('ai', esc(_t("settings.aiConnection","AI connection")), aiSummary, aiBody, aiOpenDefault)}</div>
      </div>
      <div class="sc-card">
        <div class="results-head">
          <h4 class="sc-card-title">${esc(_t("settings.resultsPerStep","Results per step"))}</h4>
          <span class="results-hint">${isSample
            ? "Not used in Instant Preview · applies to AI planning"
            : 'Options shown at each step · 1–10 · default 2'}</span>
        </div>
        <div class="counts-strip" role="group" aria-label="Results per planning step">${countCells}</div>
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

    <section class="settings-pane" data-settings-pane="group" ${active==='group'?'':'hidden'}>
      <div class="sc-card" id="settingsTripGroup">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("settings.tripGroup","Trip group"))}</h4><span class="sc-chip">${esc(_t('settings.planTogether','Plan together'))}</span></div>
        ${groupBodyHtml}
        <div id="settingsGroupResult" class="muted settings-test-result" data-testid="settings-group-result" role="status" aria-live="polite">${esc(_st(grp.message || grp.error || ''))}</div>
      </div>
    </section>

    <section class="settings-pane" data-settings-pane="region" ${active==='region'?'':'hidden'}>
      <div class="sc-card" id="settingsLanguage">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t('settings.language.title','Language'))}</h4><span class="sc-chip">${_loc.toUpperCase()}</span></div>
        <div class="sc-choice-grid" role="radiogroup" aria-label="${esc(_t('settings.language.title','Language'))}">${langChoices}</div>
        <select id="settingsLanguageSelect" class="sc-native-fallback" data-testid="settings-language-select" tabindex="-1" aria-hidden="true" onchange="setLocale(this.value)">${typeof localeOptionsHtml === 'function' ? localeOptionsHtml(_loc) : ''}</select>
        <div class="sc-helper">${esc(_t('settings.language.note','Changes the interface right away. Some trip details and AI answers may still be in English.'))}</div>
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
        <div class="sc-helper">All trips, revisions, documents and memories stay local on this machine (<code>data/tripwise.db</code>). Back up or restore everything below.</div>
        <div class="settings-data-actions">
          <button type="button" class="btn small primary" id="settingsBackupBtn" onclick="downloadTripWiseBackup()">Download backup</button>
          <label class="btn small settings-data-file">Restore backup<input type="file" id="settingsRestoreInput" accept=".json,application/json" onchange="restoreTripWiseBackup(this)" hidden></label>
          <button type="button" class="btn small" id="settingsExportCurrentBtn" onclick="exportCurrentTripJson()">Export current trip</button>
        </div>
      </div>
      <div class="sc-card" id="settingsUtilities">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("tools.groupMemory","Memory & feedback"))}</h4><span class="sc-chip">Travel preferences</span></div>
        <div class="sc-helper">${esc(_t("settings.utilitiesNote","Travel preferences used in future plans and feedback about TripWise — kept with your data only."))}</div>
        <div class="settings-data-actions">
          <button type="button" class="btn small" id="memoryOpenBtn" onclick="settingsOpenUtility('memory')">${esc(_t("tools.memory","For You — Memory"))}</button>
          <button type="button" class="btn small" id="debriefOpenBtn" onclick="settingsOpenUtility('debrief')">${esc(_t("tools.saveMemory","Save a memory"))}</button>
          <button type="button" class="btn small" id="feedbackOpenBtn" onclick="settingsOpenUtility('feedback')">${esc(_t("feedback.button","Send feedback"))}</button>
        </div>
      </div>
      <div class="sc-card" id="settingsAffiliate">
        <div class="sc-card-head"><h4 class="sc-card-title">${esc(_t("settings.affiliate","Booking partner tags"))}</h4><span class="sc-chip ${affiliateConfigured?'accent':''}">${affiliateConfigured?'Tags set':'No partner tags'}</span></div>
        ${_settingsDisclosure('affiliate', esc(_t('settings.partnerTags','Partner tags')), `<span class="sc-chip">${affiliateConfigured?'Configured':'Optional'}</span>`, affiliateBody, affiliateConfigured)}
      </div>
    </section>`;
  _settingsUpdateChrome();
  if(typeof translateDom==='function') translateDom(el);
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
