/* ── Save / Load trips (localStorage + SQLite Trip Library bridge) ───── */
const _SAVE_KEY = 'tripwise_saves';

function getSavedTrips() {
  try { return JSON.parse(localStorage.getItem(_SAVE_KEY) || '[]'); } catch { return []; }
}

function _newTripLocalId() {
  return 'local_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 7);
}
function _ensureTripEntryLocalId(idx) {
  const saves = getSavedTrips();
  if (!saves[idx]) return null;
  if (!saves[idx].localId) {
    saves[idx].localId = _newTripLocalId();
    try { localStorage.setItem(_SAVE_KEY, JSON.stringify(saves)); } catch (_) {}
  }
  return saves[idx].localId;
}
async function saveTrip() {
  if (S._richDemo) {
    showToast('Demo trip is already saved in My Trips');
    return;
  }
  if (S._tripSaving) return;
  S._tripSaving = true;
  const _u = s => typeof uiText === "function" ? uiText(s) : s;
  const btn = document.getElementById('saveTripBtn');
  if (btn) {
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
    btn.innerHTML = `${icon("save")} ${_u("Saving…")}`;
  }
  let savedOk = false, saveFailed = false;
  try {
    const dest = S.selectedDest != null ? S.destinations[S.selectedDest] : null;
    const name = typeof tripDisplayTitle === "function" ? tripDisplayTitle(dest) : (dest ? `${dest.name}, ${dest.country}` : 'My Trip');
    const snap = typeof _compactSnapshot === "function" ? _compactSnapshot() : { ...S };
    const saves = getSavedTrips();
    const now = new Date();
    const mode = ['jiuwenswarm', 'openjiuwen', 'sample'].includes(S.serverMode) ? S.serverMode : '';
    let idx = -1;
    if (S._savedEntryId) idx = saves.findIndex(s => s && s.localId === S._savedEntryId);
    if (idx < 0 && S._serverTripId) idx = saves.findIndex(s => s && s.serverId === S._serverTripId);
    const base = idx >= 0 ? saves[idx] : {};
    const localId = base.localId || S._savedEntryId || _newTripLocalId();
    const entry = {
      ...base,
      localId,
      name,
      date: `${fmtDate(S.budget.dateFrom)} — ${fmtDate(S.budget.dateTo)}`,
      tripDateFrom: S.budget.dateFrom,
      tripDateTo: S.budget.dateTo,
      savedAt: now.toLocaleString(),
      savedAtIso: now.toISOString(),
      mode,
      state: snap,
      serverId: S._serverTripId || base.serverId || null,
      revisionSeq: S._serverRevisionSeq || base.revisionSeq || null,
    };
    if (idx >= 0) saves[idx] = entry;
    else { saves.unshift(entry); idx = 0; }
    if (saves.length > 12) saves.length = 12;
    localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
    S._savedEntryId = localId;
    S._tripTitle = name;
    savedOk = true;
    showToast('Trip saved to My Trips');
    // Mirror to the local SQLite Trip Library in the background (fallback stays local).
    if (window.TripLibrary) {
      const saveIndex = idx;
      const trip = await window.TripLibrary.saveLegacyTripToBackend(entry, saveIndex);
      if (trip) {
        S._serverTripId = trip.id;
        S._serverRevisionSeq = trip.revisionSeq || 1;
        if (typeof window._refreshTripHealth === "function") setTimeout(() => window._refreshTripHealth(true), 60);
      }
    }
  } catch (e) {
    saveFailed = true;
    showToast('Could not save — storage is full.', 'error');
  } finally {
    S._tripSaving = false;
    if (btn) {
      btn.disabled = false;
      btn.classList.remove('success');
      btn.removeAttribute('aria-busy');
    }
    if (savedOk || !saveFailed) {
      _syncSaveTripButton();
    } else if (btn) {
      btn.innerHTML = `${icon("save")} ${_u("Save Trip")}`;
      btn.dataset.saveState = 'new';
    }
  }
}
async function saveTripFromMyTrips() {
  if (S._tripSaving) return;
  const p = saveTrip();
  renderSavedTripsList();
  await p;
  if (document.getElementById('savedTripsModal') && document.getElementById('savedTripsModal').style.display !== 'none') renderSavedTripsList();
}
function _currentTripIsSaved() {
  if (S._richDemo) return true;
  const saves = getSavedTrips();
  if (S._savedEntryId && saves.some(s => s && s.localId === S._savedEntryId)) return true;
  if (S._serverTripId) {
    if (saves.some(s => s && s.serverId === S._serverTripId)) return true;
    if ((S._serverTrips || []).some(t => t && t.id === S._serverTripId)) return true;
    if (S._loadedFromSavedLibrary) return true;
  }
  return false;
}
/* Keep the hero Save Trip button truthful: new trip, unsaved edits or saved. */
function _tripSaveState() {
  if (S._richDemo) return 'saved';
  if (S._tripSaving) return 'saving';
  const saves = getSavedTrips();
  const entry = saves.find(s => s && ((S._savedEntryId && s.localId === S._savedEntryId) || (S._serverTripId && s.serverId === S._serverTripId)));
  if (entry) {
    try {
      return JSON.stringify(entry.state) === JSON.stringify(_compactSnapshot()) ? 'saved' : 'dirty';
    } catch (_) { return 'saved'; }
  }
  if (S._loadedFromSavedLibrary && S._serverTripId) return 'saved';
  return 'new';
}
function _syncSaveTripButton() {
  const btn = document.getElementById('saveTripBtn');
  if (!btn) return;
  if (S._tripSaving) return;
  const _t = (k, d) => typeof i18nT === 'function' ? i18nT(k, d) : d;
  const state = _tripSaveState();
  if (state === 'saved') {
    btn.innerHTML = `${icon('check')} ${_t('trip.saved', 'Saved')}`;
    btn.classList.add('success');
    btn.title = _t('trip.savedHint', 'Saved in My Trips');
  } else if (state === 'dirty') {
    btn.innerHTML = `${icon('save')} ${_t('trip.saveChanges', 'Save changes')}`;
    btn.classList.remove('success');
    btn.title = _t('trip.saveChangesHint', 'You have changes not saved in My Trips yet');
  } else {
    btn.innerHTML = `${icon('save')} ${_t('trip.saveTrip', 'Save Trip')}`;
    btn.classList.remove('success');
    btn.title = _t('trip.saveTripHint', 'Save this trip to My Trips on this device');
  }
  btn.dataset.saveState = state;
  btn.disabled = false;
  btn.removeAttribute('aria-busy');
}
window._syncSaveTripButton = _syncSaveTripButton;
function _currentTripDraft() {
  if (_currentTripIsSaved()) return null;
  const hasDest = S.selectedDest != null && S.destinations && S.destinations[S.selectedDest];
  const hasItin = S.itinerary && typeof S.itinerary === 'object' && Object.keys(S.itinerary).length > 0;
  const hasDates = Number(S.phase) >= 2 && S.budget && S.budget.dateFrom && S.budget.dateTo;
  if (!hasDest && !hasItin && !hasDates) return null;
  const dest = hasDest ? S.destinations[S.selectedDest] : null;
  const name = typeof tripDisplayTitle === 'function' ? tripDisplayTitle(dest) : (dest ? `${dest.name}${dest.country ? ', ' + dest.country : ''}` : _tr('Untitled trip'));
  const dateText = (S.budget && S.budget.dateFrom && S.budget.dateTo) ? `${fmtDate(S.budget.dateFrom)} — ${fmtDate(S.budget.dateTo)}` : '';
  return { name, dateText };
}
function _tripDraftCardHtml(d) {
  const meta = d.dateText || _tr('Draft');
  return `<section class="trips-draft" data-testid="trips-draft-card">
    <div class="trips-draft-copy">
      <div class="trips-draft-kicker">${esc(_tr('Current trip'))} <span class="trips-draft-badge">${esc(_tr('Not saved yet'))}</span></div>
      <strong class="trips-draft-title">${esc(d.name)}</strong>
      <span class="trips-draft-meta">${esc(meta)}</span>
    </div>
    <button type="button" class="trips-draft-save" id="draftSaveBtn" onclick="saveTripFromMyTrips()" ${S._tripSaving ? 'disabled' : ''}>${icon('save')} ${esc(_tr('Save to My Trips'))}</button>
  </section>`;
}
function _tripHasProgress() {
  if (S._richDemo || S._loadedFromSavedLibrary || S._serverTripId || S._savedEntryId) return true;
  if ((Number(S.phase) || 0) > 0 || (Number(S.maxPhase) || 0) > 0) return true;
  if (S.selectedDest != null || S.itinerary) return true;
  if (S.selectedFlight != null || S.selectedHotel != null || S.selectedCar != null) return true;
  if (Array.isArray(S.selectedAttractions) && S.selectedAttractions.length) return true;
  return false;
}
function _newTripConfirmHtml() {
  return `<div class="trips-new-confirm" data-testid="new-trip-confirm" role="alertdialog" aria-label="${esc(_tr('Start a new trip?'))}">
    <div class="trips-new-confirm-copy">
      <strong>${esc(_tr('Start a new trip?'))}</strong>
      <span>${esc(_tr('Your saved trips stay in My Trips. Unsaved changes on the current trip will be lost.'))}</span>
    </div>
    <div class="trips-new-confirm-btns">
      <button type="button" class="trips-confirm-cancel" id="newTripCancelBtn" onclick="cancelNewTrip()">${esc(_tr('Cancel'))}</button>
      <button type="button" class="trips-confirm-start" id="newTripConfirmBtn" onclick="startNewTrip()">${esc(_tr('Start new trip'))}</button>
    </div>
  </div>`;
}
function _syncNewTripButtons() {
  const hasProgress = _tripHasProgress();
  const label = _tr('New trip');
  const hb = document.getElementById('newTripHeaderBtn');
  if (hb) {
    hb.hidden = !hasProgress;
    hb.innerHTML = `${icon('plus')} <span>${esc(label)}</span>`;
    hb.setAttribute('aria-label', label);
    hb.title = label;
  }
  const mb = document.getElementById('newTripBtn');
  if (mb) {
    mb.style.display = hasProgress ? '' : 'none';
    mb.innerHTML = `${icon('plus')} ${esc(label)}`;
    mb.setAttribute('aria-label', label);
  }
}
window._syncNewTripButtons = _syncNewTripButtons;
function askNewTrip() {
  if (!_tripHasProgress()) return;
  const title = document.getElementById('newTripTitle');
  if (title) title.textContent = _tr('Start a new trip?');
  const desc = document.getElementById('newTripDesc');
  if (desc) desc.textContent = _tr('Your saved trips stay in My Trips. Unsaved changes on the current trip will be lost.');
  const cancel = document.getElementById('newTripCancelBtn');
  if (cancel) cancel.textContent = _tr('Cancel');
  const start = document.getElementById('newTripConfirmBtn');
  if (start) start.textContent = _tr('Start new trip');
  openModal('newTripModal');
  setTimeout(() => { const b = document.getElementById('newTripCancelBtn'); if (b) b.focus({ preventScroll: true }); }, 20);
}
function cancelNewTrip() {
  S._confirmNewTrip = false;
  closeModal('newTripModal');
  const modal = document.getElementById('savedTripsModal');
  if (modal && modal.style.display !== 'none') renderSavedTripsList();
}
function startNewTrip() {
  if (typeof window.arenaCancelIfRunning === 'function') window.arenaCancelIfRunning();
  S._confirmNewTrip = false;
  S._confirmDeleteTrip = null;
  closeModal('newTripModal');
  closeModal('savedTripsModal');
  S._richDemo = false; S._richBudget = null;
  S._serverTripId = null; S._serverRevisionSeq = null;
  S._savedEntryId = null; S._loadedFromSavedLibrary = false;
  S._tripTitle = null;
  S.phase = 0; S.maxPhase = 0; S.editingFromSummary = false;
  S._summaryView = 'overview'; S._summaryToolsOpen = false; S._editTool = 'change';
  S.ctxOpen = false; S.error = ''; S.info = '';
  if (typeof resetTripResults === 'function') resetTripResults();
  if (typeof resetPerTripSessionState === 'function') resetPerTripSessionState();
  const d = typeof _defaultTripDates === 'function' ? _defaultTripDates(30, 3) : { dateFrom: S.budget.dateFrom, dateTo: S.budget.dateTo };
  S.profile = { adults: '2', children: '0', childAges: '', specialNeeds: '', origin: 'Paris' };
  S.budget = { total: '2000', currency: 'USD ($)', dateFrom: d.dateFrom, dateTo: d.dateTo, flexibility: '±1 week' };
  S.prefs = { interests: ['Culture', 'Food'], style: 'Mid-range comfort', priority: 'Best experience' };
  if (window.TripStore && typeof TripStore.syncInputFromLegacy === 'function') TripStore.syncInputFromLegacy();
  try { localStorage.removeItem('tripwise_active_trip'); } catch (_) {}
  try { history.replaceState(null, '', location.pathname); } catch (_) {}
  closeSavedTripsModal();
  if (typeof render === 'function') render();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
window.askNewTrip = askNewTrip;
window.cancelNewTrip = cancelNewTrip;
window.startNewTrip = startNewTrip;

function _tripSortTime(iso, fallback) {
  if (iso) {
    const t = Date.parse(iso);
    if (Number.isFinite(t)) return t;
  }
  if (fallback) {
    const t = Date.parse(fallback);
    if (Number.isFinite(t)) return t;
  }
  return 0;
}

function _tripsLocale() {
  const l = typeof getLocale === 'function' ? getLocale() : 'en';
  return l === 'ru' ? 'ru-RU' : l === 'he' ? 'he-IL' : l === 'zh' ? 'zh-CN' : 'en-US';
}
const _TRIPS_STR = {
  'My trips': ['My trips', 'Мои поездки', 'הטיולים שלי', '我的旅行'],
  'Close saved trips': ['Close saved trips', 'Закрыть мои поездки', 'סגירת הטיולים שלי', '关闭我的旅行'],
  'Try a sample trip': ['Try a sample trip', 'Попробовать пример', 'נסו טיול לדוגמה', '试试示例旅行'],
  'Barcelona & Costa Brava · 5 days': ['Barcelona & Costa Brava · 5 days', 'Барселона и Коста-Брава · 5 дней', 'ברצלונה וקוסטה בראווה · 5 ימים', '巴塞罗那与布拉瓦海岸 · 5 天'],
  'Open sample': ['Open sample', 'Открыть пример', 'פתח דוגמה', '打开示例'],
  'Next trip': ['Next trip', 'Следующая поездка', 'הטיול הבא', '下一趟旅行'],
  'Happening now': ['Happening now', 'Идёт сейчас', 'מתרחש עכשיו', '正在进行'],
  'Open trip': ['Open trip', 'Открыть поездку', 'פתח טיול', '打开旅行'],
  'Search trips...': ['Search trips...', 'Поиск поездок…', 'חיפוש טיולים…', '搜索旅行…'],
  'Search trips': ['Search trips', 'Поиск поездок', 'חיפוש טיולים', '搜索旅行'],
  'Filter trips': ['Filter trips', 'Фильтр поездок', 'סינון טיולים', '筛选旅行'],
  'All': ['All', 'Все', 'הכול', '全部'],
  'Upcoming': ['Upcoming', 'Предстоящие', 'בקרוב', '即将出行'],
  'Drafts': ['Drafts', 'Черновики', 'טיוטות', '草稿'],
  'Past': ['Past', 'Прошедшие', 'שעברו', '过往'],
  'No trips saved yet': ['No trips saved yet', 'Сохранённых поездок пока нет', 'אין עדיין טיולים שמורים', '还没有保存的旅行'],
  'Untitled trip': ['Untitled trip', 'Поездка без названия', 'טיול ללא שם', '未命名旅行'],
  'Current trip': ['Current trip', 'Текущая поездка', 'הטיול הנוכחי', '当前旅行'],
  'Not saved yet': ['Not saved yet', 'Ещё не сохранено', 'עדיין לא נשמר', '尚未保存'],
  'Save to My Trips': ['Save to My Trips', 'Сохранить в «Мои поездки»', 'שמירה ב"הטיולים שלי"', '保存到「我的旅行」'],
  'Saving…': ['Saving…', 'Сохраняем…', 'שומר…', '保存中…'],
  'New trip': ['New trip', 'Новая поездка', 'טיול חדש', '新旅行'],
  'Start a new trip?': ['Start a new trip?', 'Начать новую поездку?', 'להתחיל טיול חדש?', '开始新的旅行？'],
  'Your saved trips stay in My Trips. Unsaved changes on the current trip will be lost.': ['Your saved trips stay in My Trips. Unsaved changes on the current trip will be lost.', 'Сохранённые поездки останутся в «Моих поездках». Несохранённые изменения текущей поездки будут потеряны.', 'הטיולים השמורים יישארו ב"הטיולים שלי". שינויים לא שמורים בטיול הנוכחי יאבדו.', '已保存的旅行会保留在「我的旅行」中。当前旅行未保存的更改将丢失。'],
  'Cancel': ['Cancel', 'Отмена', 'ביטול', '取消'],
  'Start new trip': ['Start new trip', 'Начать новую поездку', 'התחלת טיול חדש', '开始新旅行'],
  'Plan a trip, then choose Save Trip to keep it here.': ['Plan a trip, then choose Save Trip to keep it here.', 'Спланируйте поездку и нажмите «Сохранить поездку», чтобы она появилась здесь.', 'תכננו טיול ובחרו "שמירת הטיול" כדי לשמור אותו כאן.', '规划一段旅行后点击“保存旅行”，就会出现在这里。'],
  'No trips match “{q}”': ['No trips match “{q}”', 'По запросу «{q}» ничего не найдено', 'אין טיולים שתואמים ל־"{q}"', '没有与“{q}”匹配的旅行'],
  'Clear search': ['Clear search', 'Очистить поиск', 'ניקוי החיפוש', '清除搜索'],
  'Delete this trip?': ['Delete this trip?', 'Удалить эту поездку?', 'למחוק את הטיול הזה?', '删除这趟旅行？'],
  'Removed from this device and Trip Library.': ['Removed from this device and Trip Library.', 'Исчезнет с этого устройства и из Trip Library.', 'יימחק מהמכשיר ומספריית הטיולים.', '它将从此设备和旅行库中移除。'],
  'Keep': ['Keep', 'Оставить', 'השאר', '保留'],
  'Delete': ['Delete', 'Удалить', 'מחק', '删除'],
  'Draft': ['Draft', 'Черновик', 'טיוטה', '草稿'],
  'Edited': ['Edited', 'Изменено', 'נערך', '编辑于'],
  'Saved': ['Saved', 'Сохранено', 'נשמר', '保存于'],
  'just now': ['just now', 'только что', 'עכשיו', '刚刚'],
  'minute': ['minute', 'минуту', 'דקה', '分钟'],
  'hour': ['hour', 'час', 'שעה', '小时'],
  'day': ['day', 'день', 'יום', '天'],
  'days': ['days', 'дней', 'ימים', '天'],
  'in': ['in', 'через', 'בעוד', '后'],
  '1 more like this': ['1 more like this', 'Ещё 1 похожий', 'עוד 1 דומה', '另有 1 个相似行程'],
  '{n} more like these': ['{n} more like these', 'Ещё {n} похожих', 'עוד {n} דומים', '另有 {n} 个相似行程'],
  'Show': ['Show', 'Показать', 'הצג', '显示'],
  'Hide': ['Hide', 'Скрыть', 'הסתר', '收起'],
  'Also saved in Trip Library': ['Also saved in Trip Library', 'Также сохранено в Trip Library', 'נשמר גם בספריית הטיולים', '也保存在旅行库中'],
  'Mode not saved': ['Mode not saved', 'Режим не сохранён', 'מצב התכנון לא נשמר', '未记录规划模式'],
  'Deep Planning': ['Deep Planning', 'Глубокое планирование', 'תכנון מעמיק', '深度规划'],
  'Quick Planning': ['Quick Planning', 'Быстрое планирование', 'תכנון מהיר', '快速规划'],
  'Instant Preview': ['Instant Preview', 'Готовый пример', 'תצוגה מיידית', '即时预览'],
};
function _tr(s, vars) {
  const l = typeof getLocale === 'function' ? getLocale() : 'en';
  const idx = l === 'ru' ? 1 : l === 'he' ? 2 : l === 'zh' ? 3 : 0;
  const row = _TRIPS_STR[s];
  let out = row ? row[idx] : (typeof translateToast === 'function' ? translateToast(String(s)) : String(s));
  if (vars) for (const k in vars) out = out.replace(new RegExp('\\{' + k + '\\}', 'g'), String(vars[k]));
  return out;
}
function _tripNightsText(n) {
  if (!n) return '';
  const l = typeof getLocale === 'function' ? getLocale() : 'en';
  if (l === 'ru') {
    const m10 = n % 10, m100 = n % 100;
    const w = (m10 === 1 && m100 !== 11) ? 'ночь' : (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) ? 'ночи' : 'ночей';
    return `${n} ${w}`;
  }
  if (l === 'he') return n === 1 ? 'לילה אחד' : `${n} לילות`;
  if (l === 'zh') return `${n} 晚`;
  return `${n} ${n === 1 ? 'night' : 'nights'}`;
}
function _tripYmd(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
  if (!m) return null;
  return { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]) };
}
function _tripDateObj(iso) {
  const p = _tripYmd(iso); if (!p) return null;
  return new Date(p.y, p.m - 1, p.d, 12, 0, 0);
}
function _tripRange(from, to) {
  const a = _tripDateObj(from), b = _tripDateObj(to);
  try {
    if (a && b) {
      const loc = _tripsLocale();
      const sameYear = a.getFullYear() === b.getFullYear();
      const sameMonth = sameYear && a.getMonth() === b.getMonth();
      const f = new Intl.DateTimeFormat(loc, { day: 'numeric', month: 'short', year: sameYear ? undefined : 'numeric' });
      if (sameMonth && a.getDate() === b.getDate()) return f.format(a);
      if (typeof Intl.DateTimeFormat.prototype.formatRange === 'function') return f.formatRange(a, b);
      return f.format(a) + ' – ' + f.format(b);
    }
    if (a) return new Intl.DateTimeFormat(_tripsLocale(), { day: 'numeric', month: 'short', year: 'numeric' }).format(a);
  } catch (_) {}
  return '';
}
function _tripNights(from, to) {
  const a = _tripDateObj(from), b = _tripDateObj(to);
  if (!a || !b) return 0;
  return Math.max(0, Math.round((b - a) / 86400000));
}
function _tripRelative(iso) {
  const d = iso ? new Date(iso) : null;
  if (!d || isNaN(d.getTime())) return '';
  const diff = d.getTime() - Date.now();
  const abs = Math.abs(diff);
  const loc = _tripsLocale();
  let val, unit;
  if (abs < 60000) return _tr('just now');
  if (abs < 3600000) { val = Math.round(diff / 60000); unit = 'minute'; }
  else if (abs < 86400000) { val = Math.round(diff / 3600000); unit = 'hour'; }
  else if (abs < 7 * 86400000) { val = Math.round(diff / 86400000); unit = 'day'; }
  else {
    try { return new Intl.DateTimeFormat(loc, { day: 'numeric', month: 'short' }).format(d); } catch (_) { return d.toLocaleDateString(); }
  }
  try { return new Intl.RelativeTimeFormat(loc, { numeric: 'auto', style: 'narrow' }).format(val, unit); } catch (_) { return String(val) + unit[0]; }
}
function _tripModeMeta(mode) {
  if (mode === 'jiuwenswarm') return { cls: 'deep', label: 'Deep Planning', tipKey: 'mode.deepTip', tip: 'Most thorough — checks more options.' };
  if (mode === 'openjiuwen') return { cls: 'quick', label: 'Quick Planning', tipKey: 'mode.quickTip', tip: 'Faster plan from your model.' };
  if (mode === 'sample') return { cls: 'instant', label: 'Instant Preview', tipKey: 'mode.instantTip', tip: 'Ready-made sample — no AI needed.' };
  return { cls: 'unknown', label: 'Mode not saved', tipKey: '', tip: 'Mode not saved' };
}
function _savedTripEntries() {
  const saves = getSavedTrips();
  const localServerIds = new Set(saves.map(s => s.serverId).filter(Boolean));
  const items = saves.map((t, i) => ({
    kind: 'local', idx: i, name: t.name || 'My Trip',
    dateFrom: t.tripDateFrom || '', dateTo: t.tripDateTo || '', date: t.date || '',
    savedAt: t.savedAt || '', updatedAtIso: t.savedAtIso || '',
    sortAt: _tripSortTime(t.savedAtIso, t.savedAt),
    mode: t.mode || (t.state && (t.state.sm || t.state.serverMode)) || '',
    status: t.status || '', synced: !!t.serverId, serverId: t.serverId || null,
  }));
  const server = Array.isArray(S._serverTrips) ? S._serverTrips : [];
  server.forEach(t => {
    if (localServerIds.has(t.id)) return;
    items.push({
      kind: 'server', id: t.id, name: t.title || 'Trip',
      dateFrom: t.dateFrom || '', dateTo: t.dateTo || '',
      date: t.dateFrom ? `${fmtDate(t.dateFrom)} — ${fmtDate(t.dateTo)}` : '',
      savedAt: t.updatedAt ? new Date(t.updatedAt).toLocaleString() : '',
      updatedAtIso: t.updatedAt || '',
      sortAt: _tripSortTime(t.updatedAt, null),
      status: t.status || '', synced: true,
      mode: t.planningMode || (t.legacySnapshot && (t.legacySnapshot.sm || t.legacySnapshot.serverMode)) || '',
    });
  });
  items.sort((a, b) => (b.sortAt || 0) - (a.sortAt || 0) || String(a.name).localeCompare(String(b.name)));
  return items;
}
function _tripTodayIso() {
  const d = new Date(); const m = String(d.getMonth() + 1).padStart(2, '0'); const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}
function _tripGroupOf(t) {
  if (t.status === 'draft') return 'drafts';
  if (!t.dateTo || !t.dateFrom) return 'drafts';
  if (String(t.dateTo) < _tripTodayIso()) return 'past';
  return 'upcoming';
}
function _tripCountText(shown, total, filtered) {
  const one = (n) => n === 1;
  const loc = typeof getLocale === 'function' ? getLocale() : 'en';
  if (!total) return _tr('No trips saved yet');
  const word = (n) => {
    if (loc === 'ru') {
      const m10 = n % 10, m100 = n % 100;
      if (m10 === 1 && m100 !== 11) return '\u043f\u043e\u0435\u0437\u0434\u043a\u0430';
      if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return '\u043f\u043e\u0435\u0437\u0434\u043a\u0438';
      return '\u043f\u043e\u0435\u0437\u0434\u043e\u043a';
    }
    if (loc === 'he') return '\u05d8\u05d9\u05d5\u05dc\u05d9\u05dd';
    if (loc === 'zh') return '\u4e2a\u65c5\u884c';
    return n === 1 ? 'trip' : 'trips';
  };
  if (loc === 'zh') return filtered ? `${total} \u4e2a\u65c5\u884c\u4e2d\u7684 ${shown} \u4e2a` : `${total} \u4e2a\u65c5\u884c`;
  if (loc === 'he') return filtered ? `${shown} \u05de\u05ea\u05d5\u05da ${total} ${word(total)}` : `${total} ${word(total)}`;
  if (loc === 'ru') return filtered ? `${shown} \u0438\u0437 ${total} ${word(total)}` : `${total} ${word(total)}`;
  return filtered ? `${shown} of ${total} ${word(total)}` : `${total} ${word(total)}`;
}
function _tripOpenCall(t) {
  return t.kind === 'local' ? `loadSavedTrip(${t.idx})` : `loadServerTrip('${esc(t.id)}')`;
}
function _tripDupSig(t) {
  return `${String(t.name || '').trim().toLowerCase()}|${t.dateFrom || ''}|${t.dateTo || ''}`;
}
function _tripRowHtml(t, opts) {
  const o = opts || {};
  const key = `${t.kind}:${t.kind === 'local' ? t.idx : t.id}`;
  const confirming = S._confirmDeleteTrip === key;
  const mode = _tripModeMeta(t.mode);
  const g = _tripGroupOf(t);
  const dateObj = _tripDateObj(t.dateFrom || t.dateTo);
  const month = dateObj ? new Intl.DateTimeFormat(_tripsLocale(), { month: 'short' }).format(dateObj) : '';
  const day = dateObj ? String(dateObj.getDate()) : '';
  const tile = dateObj
    ? `<span class="saved-trip-date${g === 'upcoming' ? ' tone-upcoming' : ''}" aria-hidden="true"><span class="d-month">${esc(month)}</span><span class="d-day">${esc(day)}</span></span>`
    : `<span class="saved-trip-date" aria-hidden="true"><span class="d-icon">${icon('edit')}</span></span>`;
  const range = _tripRange(t.dateFrom, t.dateTo) || t.date || '';
  const nights = _tripNights(t.dateFrom, t.dateTo);
  const nightTxt = nights > 0 ? ` · ${_tripNightsText(nights)}` : '';
  const metaBits = [];
  if (g === 'drafts' && t.status === 'draft') {
    const rel = _tripRelative(t.updatedAtIso);
    metaBits.push(_tr('Draft') + (rel ? ` · ${_tr('Edited')} ${rel}` : ''));
  } else {
    if (range) metaBits.push(range + nightTxt);
    if (o.showSaved && t.updatedAtIso) metaBits.push(`${_tr('Saved')} ${_tripRelative(t.updatedAtIso)}`);
  }
  if (g === 'drafts' && t.status !== 'draft') metaBits.push(_tr('Draft'));
  const syncIcon = t.synced && t.kind === 'local' ? `<span class="saved-trip-synced" title="${esc(_tr('Also saved in Trip Library'))}" aria-label="${esc(_tr('Also saved in Trip Library'))}">${icon('check')}</span>` : '';
  const openCall = _tripOpenCall(t);
  const delCall = `deleteTripEntry('${t.kind}', ${t.kind === 'local' ? t.idx : `'${esc(t.id)}'`}, event)`;
  if (confirming) {
    return `<article class="saved-trip-item is-confirming" data-trip-key="${esc(key)}">
      <div class="saved-trip-confirm">
        <div class="saved-trip-confirm-text"><strong>${esc(_tr('Delete this trip?'))}</strong><span>${esc(_tr('Removed from this device and Trip Library.'))}</span></div>
        <div class="saved-trip-confirm-btns">
          <button type="button" class="saved-trip-cancel" onclick="cancelDeleteTrip(event)" aria-label="${esc(_tr('Keep'))}">${esc(_tr('Keep'))}</button>
          <button type="button" class="saved-trip-del confirm" onclick="${delCall}" aria-label="${esc(_tr('Delete'))} ${esc(t.name)}">${esc(_tr('Delete'))}</button>
        </div>
      </div>
    </article>`;
  }
  return `<article class="saved-trip-item" data-trip-key="${esc(key)}">
    <button type="button" class="saved-trip-open-btn" data-open-trip="${esc(key)}" onclick="${openCall}">
      ${tile}
      <span class="saved-trip-body">
        <span class="saved-trip-name" translate="no">${esc(t.name)}</span>
        <span class="saved-trip-meta">${esc(metaBits.filter(Boolean).join(' · '))} ${syncIcon}</span>
      </span>
      <span class="mode-badge mode-${mode.cls}" title="${esc(mode.tipKey && typeof i18nT==="function" ? i18nT(mode.tipKey, mode.tip) : mode.tip)}"><span class="mode-dot" aria-hidden="true"></span>${esc(_tr(mode.label))}</span>
    </button>
    <div class="saved-trip-actions"><button type="button" class="saved-trip-del" data-del-key="${esc(key)}" onclick="${delCall}" aria-label="${esc(_tr('Delete'))} ${esc(t.name)}" title="${esc(_tr('Delete'))}">${icon('trash')}</button></div>
  </article>`;
}
function _focusSaved(key, selector) {
  const root = document.getElementById('savedTripsModal');
  if (!root) return;
  let el = null;
  if (key) el = root.querySelector(`[data-trip-key="${key}"] ${selector || 'button'}`);
  if (!el) el = root.querySelector('.saved-trip-cancel') || root.querySelector('.saved-trip-open-btn') || document.getElementById('savedTripsCloseBtn');
  if (el && typeof el.focus === 'function') el.focus({ preventScroll: true });
}
function _refocusSavedModal(preferKey, selector) { _focusSaved(preferKey, selector); }
function cancelDeleteTrip(ev) {
  if (ev) ev.stopPropagation();
  const key = S._confirmDeleteTrip;
  S._confirmDeleteTrip = null;
  renderSavedTripsModal();
  _refocusSavedModal(key, '.saved-trip-del');
}
function deleteTripEntry(kind, ref, ev) {
  if (ev) ev.stopPropagation();
  const key = `${kind}:${ref}`;
  if (S._confirmDeleteTrip !== key) {
    S._confirmDeleteTrip = key;
    renderSavedTripsModal();
    const modal = document.getElementById('savedTripsModal');
    const keep = modal ? modal.querySelector('.saved-trip-cancel') : null;
    if (keep) keep.focus({ preventScroll: true });
    return;
  }
  if (kind === 'local') {
    const saves = getSavedTrips();
    const entry = saves[ref];
    if (entry && entry.serverId && window.TripLibrary) window.TripLibrary.deleteServerTrip(entry.serverId);
    saves.splice(ref, 1);
    localStorage.setItem(_SAVE_KEY, JSON.stringify(saves));
  } else if (kind === 'server') {
    if (window.TripLibrary) window.TripLibrary.deleteServerTrip(ref);
    S._serverTrips = (S._serverTrips || []).filter(t => t.id !== ref);
  }
  S._confirmDeleteTrip = null;
  renderSavedTripsModal();
  const modal = document.getElementById('savedTripsModal');
  const nextOpen = modal ? modal.querySelector('.saved-trip-open-btn') : null;
  if (nextOpen) nextOpen.focus({ preventScroll: true });
  else { const close = document.getElementById('savedTripsCloseBtn'); if (close) close.focus({ preventScroll: true }); }
  showToast('Saved trip deleted');
}
function deleteSavedTrip(idx, ev) { return deleteTripEntry('local', idx, ev); }
function toggleSavedDup(sig) {
  if (!S._savedDupOpen) S._savedDupOpen = {};
  S._savedDupOpen[sig] = !S._savedDupOpen[sig];
  renderSavedTripsList();
}
function setSavedTripsFilter(filter) {
  S._savedFilter = ['all', 'upcoming', 'drafts', 'past'].includes(filter) ? filter : 'all';
  S._confirmDeleteTrip = null;
  renderSavedTripsList();
}
function clearSavedTripsSearch() {
  S._savedSearch = '';
  const input = document.getElementById('savedTripsSearch');
  if (input) { input.value = ''; input.focus(); }
  renderSavedTripsList();
}
function _savedHeroHtml(t) {
  if (!t) return '';
  const mode = _tripModeMeta(t.mode);
  const today = _tripTodayIso();
  let eyebrow = _tr('Next trip');
  if (t.dateFrom && t.dateTo) {
    if (today >= t.dateFrom && today <= t.dateTo) eyebrow += ' · ' + _tr('Happening now');
    else if (t.dateFrom > today) {
      const a = _tripDateObj(today), b = _tripDateObj(t.dateFrom);
      const days = Math.max(1, Math.round((b - a) / 86400000));
      if (days <= 45) {
        try { eyebrow += ' · ' + new Intl.RelativeTimeFormat(_tripsLocale(), { numeric: 'always', style: 'long' }).format(days, 'day'); }
        catch (_) { eyebrow += ` · ${_tr('in')} ${days} ${_tr(days === 1 ? 'day' : 'days')}`; }
      }
    }
  }
  const range = _tripRange(t.dateFrom, t.dateTo);
  const nights = _tripNights(t.dateFrom, t.dateTo);
  const meta = [range, nights > 0 ? _tripNightsText(nights) : ''].filter(Boolean).join(' · ');
  const initial = String(t.name || '?').trim().slice(0, 1).toUpperCase();
  const openCall = _tripOpenCall(t);
  const heroKey = `${t.kind}:${t.kind === 'local' ? t.idx : t.id}`;
  const heroDelCall = `deleteTripEntry('${t.kind}', ${t.kind === 'local' ? t.idx : `'${esc(t.id)}'`}, event)`;
  return `<div class="trips-hero" data-initial="${esc(initial)}" data-trip-key="${esc(heroKey)}">
    <div class="trips-hero-copy">
      <div class="trips-hero-eyebrow">${esc(eyebrow)}</div>
      <h3 class="trips-hero-title" translate="no">${esc(t.name)}</h3>
      <div class="trips-hero-meta">${esc(meta)}${meta ? ' · ' : ''}<span class="mode-marker"><span class="mode-dot" style="display:inline-block;width:6px;height:6px;border-radius:50%;margin-inline-end:5px;background:${mode.cls==='deep'?'var(--tr-accent)':mode.cls==='quick'?'var(--tr-teal)':mode.cls==='instant'?'var(--tr-gold)':'var(--tr-text-3)'}"></span>${esc(_tr(mode.label))}</span></div>
    </div>
    <div class="trips-hero-actions">
      <button type="button" class="trips-hero-cta" onclick="${openCall}">${esc(_tr('Open trip'))} <span class="hero-arrow" aria-hidden="true">→</span></button>
      <button type="button" class="saved-trip-del hero-del" data-del-key="${esc(heroKey)}" onclick="${heroDelCall}" aria-label="${esc(_tr('Delete'))} ${esc(t.name)}" title="${esc(_tr('Delete'))}">${icon('trash')}</button>
    </div>
  </div>`;
}
function renderSavedTripsList() {
  const all = _savedTripEntries();
  const q = String(S._savedSearch || '').trim();
  const ql = q.toLowerCase();
  const filter = ['all', 'upcoming', 'drafts', 'past'].includes(S._savedFilter) ? S._savedFilter : 'all';
  const groupsAll = { upcoming: [], drafts: [], past: [] };
  all.forEach(t => groupsAll[_tripGroupOf(t)].push(t));
  groupsAll.upcoming.sort((a, b) => String(a.dateFrom).localeCompare(String(b.dateFrom)) || (b.sortAt || 0) - (a.sortAt || 0));
  groupsAll.drafts.sort((a, b) => (b.sortAt || 0) - (a.sortAt || 0));
  groupsAll.past.sort((a, b) => String(b.dateTo).localeCompare(String(a.dateTo)) || (b.sortAt || 0) - (a.sortAt || 0));
  const base = filter === 'all' ? all : groupsAll[filter];
  const items = ql ? base.filter(t => `${t.name || ''} ${_tripRange(t.dateFrom, t.dateTo)} ${t.date || ''} ${t.savedAt || ''} ${_tripModeMeta(t.mode).label} ${_tripGroupOf(t)} ${_tr('Draft')}`.toLowerCase().includes(ql)) : base;
  const el = document.getElementById('savedTripsList');
  const heroEl = document.getElementById('savedTripsHero');
  const countEl = document.getElementById('savedTripsCount');
  const clearBtn = document.getElementById('savedTripsClear');
  const searchEl = document.getElementById('savedTripsSearch');
  if (searchEl) { searchEl.placeholder = _tr('Search trips...'); searchEl.setAttribute('aria-label', _tr('Search trips')); if (searchEl.value !== q) searchEl.value = q; }
  const titleEl = document.getElementById('savedTripsTitle');
  if (titleEl) titleEl.textContent = _tr('My trips');
  const closeBtn = document.getElementById('savedTripsCloseBtn');
  if (closeBtn) closeBtn.setAttribute('aria-label', _tr('Close saved trips'));
  const filtersEl = document.querySelector('#savedTripsModal .trips-filters');
  if (filtersEl) filtersEl.setAttribute('aria-label', _tr('Filter trips'));
  const demoTitle = document.getElementById('richDemoTitle');
  if (demoTitle) demoTitle.textContent = _tr('Try a sample trip');
  const demoSub = document.getElementById('richDemoSub');
  if (demoSub) demoSub.textContent = _tr('Barcelona & Costa Brava · 5 days');
  const demoBtn = document.getElementById('richDemoLoadBtn');
  if (demoBtn) demoBtn.textContent = _tr('Open sample');
  if (clearBtn) { clearBtn.hidden = !ql; clearBtn.setAttribute('aria-label', _tr('Clear search')); }
  const filtered = !!(ql || filter !== 'all');
  if (countEl) countEl.textContent = _tripCountText(items.length, all.length, filtered);
  document.querySelectorAll('.trips-filter').forEach(btn => {
    const f = btn.getAttribute('data-saved-filter');
    const on = f === filter;
    btn.classList.toggle('is-active', on);
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    const lbl = btn.querySelector('.trips-filter-label');
    const cnt = btn.querySelector('.trips-filter-count');
    if (lbl) lbl.textContent = _tr(f === 'all' ? 'All' : f === 'upcoming' ? 'Upcoming' : f === 'drafts' ? 'Drafts' : 'Past');
    const n = f === 'all' ? all.length : groupsAll[f].length;
    if (cnt) { cnt.textContent = String(n); btn.hidden = f !== 'all' && n === 0; }
  });
  _syncNewTripButtons();
  const hasProgress = _tripHasProgress();
  const confirmHtml = '';
  const draft = (typeof _currentTripDraft === 'function') ? _currentTripDraft() : null;
  const showDraft = !!(draft && !ql && (filter === 'all' || filter === 'drafts'));
  const draftHtml = showDraft ? _tripDraftCardHtml(draft) : '';
  if (!all.length) {
    if (heroEl) heroEl.innerHTML = '';
    if (el) el.innerHTML = confirmHtml + (draftHtml ? draftHtml : `<div class="trips-empty"><div class="trips-empty-icon">${icon('folder')}</div><h3 class="trips-empty-title">${esc(_tr('No saved trips yet'))}</h3><p class="trips-empty-desc">${esc(_tr('Plan a trip, then choose Save Trip to keep it here.'))}</p></div>`);
    return;
  }
  if (!items.length) {
    if (heroEl) heroEl.innerHTML = '';
    if (el) el.innerHTML = confirmHtml + (draftHtml ? draftHtml : `<div class="trips-empty"><div class="trips-empty-icon">${icon('search')}</div><h3 class="trips-empty-title">${esc(_tr('No trips match “{q}”', { q }))}</h3><button type="button" class="btn small" onclick="clearSavedTripsSearch()">${esc(_tr('Clear search'))}</button></div>`);
    return;
  }
  const topUpcoming = groupsAll.upcoming[0] || null;
  const topKey = topUpcoming ? `${topUpcoming.kind}:${topUpcoming.kind === 'local' ? topUpcoming.idx : topUpcoming.id}` : null;
  const heroTrip = (!filtered && topUpcoming && S._confirmDeleteTrip !== topKey) ? topUpcoming : null;
  if (heroEl) heroEl.innerHTML = heroTrip ? _savedHeroHtml(heroTrip) : '';
  const listItems = heroTrip ? items.filter(t => !(t === heroTrip || (t.kind === heroTrip.kind && (t.idx === heroTrip.idx) && t.id === heroTrip.id))) : items;
  if (ql) {
    if (el) el.innerHTML = confirmHtml + listItems.map(t => _tripRowHtml(t)).join('');
    return;
  }
  const showGroups = filter === 'all' ? ['upcoming', 'drafts', 'past'] : [filter];
  const allHiddenKeys = new Set(listItems.map(t => t && t._key));
  let html = confirmHtml + draftHtml;
  const renderedKeys = new Set();
  showGroups.forEach(g => {
    const arr = (filter === 'all' ? groupsAll[g] : items.filter(t => _tripGroupOf(t) === g));
    const visible = arr.filter(t => !(heroTrip && t.kind === heroTrip.kind && t.idx === heroTrip.idx && t.id === heroTrip.id));
    if (!visible.length) return;
    const groupCount = visible.length + (heroTrip && g === 'upcoming' ? 1 : 0);
    html += `<section class="saved-group" data-saved-group="${g}"><div class="saved-group-head">${esc(_tr(g === 'upcoming' ? 'Upcoming' : g === 'drafts' ? 'Drafts' : 'Past'))}<span class="saved-group-count">· ${groupCount}</span></div>`;
    const bySig = new Map();
    visible.forEach(t => {
      const sig = _tripDupSig(t);
      if (!bySig.has(sig)) bySig.set(sig, []);
      bySig.get(sig).push(t);
    });
    bySig.forEach((cluster, sig) => {
      const newest = cluster[0];
      const extra = cluster.slice(1);
      html += _tripRowHtml(newest, { showSaved: extra.length > 0 });
      if (extra.length) {
        const open = !!(S._savedDupOpen && S._savedDupOpen[sig]);
        html += `<button type="button" class="saved-dup-toggle" onclick="toggleSavedDup(decodeURIComponent('${encodeURIComponent(sig).replace(/'/g, '%27')}'))" aria-expanded="${open ? 'true' : 'false'}"><span class="saved-dup-chev${open ? ' is-open' : ''}" aria-hidden="true">${icon('chevron')}</span> ${esc(extra.length === 1 ? _tr('1 more like this') : _tr('{n} more like these', { n: extra.length }))} · ${esc(_tr(open ? 'Hide' : 'Show'))}</button>`;
        html += `<div class="saved-dup-extra" ${open ? '' : 'hidden'}>${extra.map(t => _tripRowHtml(t, { showSaved: true })).join('')}</div>`;
      }
    });
    html += '</section>';
  });
  if (el) el.innerHTML = html;
}
function _openRestoredLegacy(restored) {
  Object.assign(S, restored);
  if (typeof _afterTripRestore === "function") _afterTripRestore();
  S.packingChecked = S.packingChecked || {};
  closeSavedTripsModal();
  render();
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (PHASES[S.phase].id === "summary") { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
}

function loadSavedTrip(idx) {
  const saves = getSavedTrips(); if (!saves[idx]) return;
  const restored = typeof _restoreSnapshot === "function" ? _restoreSnapshot(saves[idx].state) : saves[idx].state;
  S._savedEntryId = _ensureTripEntryLocalId(idx);
  S._loadedFromSavedLibrary = true;
  S._tripTitle = saves[idx].name || null;
  if (saves[idx].serverId) { S._serverTripId = saves[idx].serverId; S._serverRevisionSeq = saves[idx].revisionSeq || null; }
  else { S._serverTripId = null; S._serverRevisionSeq = null; }
  _openRestoredLegacy(restored);
}

async function loadRichDemoTrip() {
  if (!window.TripLibrary) { showToast('Trip Library API unavailable', 'error'); return; }
  try {
    // Always reload a pristine copy of the 5-day demo trip (previous demos may
    // have been edited by Review fixes / scenarios / bookings during a walkthrough).
    // Only delete when it exists so a fresh server does not emit a 404.
    try {
      const existing = await window.TripLibrary.listServerTrips();
      if (Array.isArray(existing) && existing.some(t => t.id === 'sample_bca_5d')) {
        await window.TripLibrary.api('/trips/sample_bca_5d', { method: 'DELETE' });
      }
    } catch (_) {}
    const res = await window.TripLibrary.api('/trips/sample?clean=1', { method: 'POST', body: JSON.stringify({}) });
    const trip = res && res.trip;
    if (!trip) throw new Error('Could not load demo trip');
    let ok = await window.TripLibrary.restoreLegacyFromServer(trip);
    if (!ok) {
      const fresh = await window.TripLibrary.fetchServerTrip(trip.id);
      ok = await window.TripLibrary.restoreLegacyFromServer(fresh);
    }
    if (!ok) throw new Error('Rich demo snapshot unavailable');
    S._summaryToolsOpen = false;
    S._summaryView = 'overview';
    S._savedEntryId = null;
    S._loadedFromSavedLibrary = false;
    closeSavedTripsModal();
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (PHASES[S.phase] && PHASES[S.phase].id === 'summary') { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
    showToast('Loaded 5-day Barcelona & Costa Brava sample');
  } catch (e) {
    showToast(e.message || 'Could not load demo trip', 'error');
  }
}
window.loadRichDemoTrip = loadRichDemoTrip;

async function loadServerTrip(id) {
  if (!window.TripLibrary) return;
  try {
    const trip = await window.TripLibrary.fetchServerTrip(id);
    const ok = await window.TripLibrary.restoreLegacyFromServer(trip);
    if (!ok) { showToast('This saved trip could not be opened in the trip screen.', 'error'); return; }
    S._savedEntryId = null;
    S._loadedFromSavedLibrary = true;
    closeSavedTripsModal();
    render();
    window.scrollTo({ top: 0, behavior: "smooth" });
    if (PHASES[S.phase] && PHASES[S.phase].id === "summary") { setTimeout(initTripMap, 80); startLocalTime(); startCountdown(); }
  } catch (e) {
    showToast('Could not open trip from local library.', 'error');
  }
}

function showSavedTripsModal() {
  S._confirmDeleteTrip = null;
  S._confirmNewTrip = false;
  const search = document.getElementById('savedTripsSearch');
  if (search) search.value = S._savedSearch || '';
  openModal('savedTripsModal');
  renderSavedTripsList();
  if (window.TripLibrary) {
    window.TripLibrary.listServerTrips().then(list => {
      if (list) {
        S._serverTrips = list;
        const modal = document.getElementById('savedTripsModal');
        if (modal && modal.style.display !== 'none') renderSavedTripsList();
      }
    });
  }
}

function closeSavedTripsModal() { S._confirmDeleteTrip = null; S._confirmNewTrip = false; closeModal('savedTripsModal'); }
document.addEventListener('keydown', function(e){
  if (e.key !== 'Escape' || !S._confirmDeleteTrip) return;
  const modal = document.getElementById('savedTripsModal');
  if (!modal || modal.style.display === 'none') return;
  e.preventDefault(); e.stopPropagation();
  cancelDeleteTrip();
}, true);

function renderSavedTripsModal() { renderSavedTripsList(); }

/* ── Active trip snapshot for offline PWA fallback ─────────────────── */
const _ACTIVE_TRIP_KEY = 'tripwise_active_trip';

function saveActiveTripSnapshot() {
  try {
    if (typeof S === 'undefined' || S.selectedDest == null || !S.destinations || !S.destinations[S.selectedDest]) return;
    if (!S.itinerary) return;
    const payload = {
      state: _compactSnapshot(),
      localId: S._savedEntryId || null,
      serverId: S._serverTripId || null,
      revisionSeq: S._serverRevisionSeq || null,
      savedAtIso: new Date().toISOString(),
    };
    localStorage.setItem(_ACTIVE_TRIP_KEY, JSON.stringify(payload));
  } catch (_) { /* storage full / private mode */ }
}

function restoreActiveTripOffline() {
  try {
    if (typeof navigator === 'undefined' || navigator.onLine !== false) return false;
    const raw = localStorage.getItem(_ACTIVE_TRIP_KEY);
    if (!raw) return false;
    const payload = JSON.parse(raw);
    if (!payload || !payload.state) return false;
    const restored = typeof _restoreSnapshot === 'function' ? _restoreSnapshot(payload.state) : payload.state;
    Object.assign(S, restored);
    S._savedEntryId = payload.localId || null;
    S._loadedFromSavedLibrary = false;
    if (payload.serverId) S._serverTripId = payload.serverId;
    if (payload.revisionSeq) S._serverRevisionSeq = payload.revisionSeq;
    S.phase = 9;
    S.maxPhase = Math.max(Number(S.maxPhase) || 9, 9);
    S._summaryToolsOpen = false;
    S._summaryView = 'overview';
    if (typeof _afterTripRestore === 'function') _afterTripRestore();
    S.packingChecked = S.packingChecked || {};
    return true;
  } catch (_) { return false; }
}
window.saveActiveTripSnapshot = saveActiveTripSnapshot;
window.restoreActiveTripOffline = restoreActiveTripOffline;
