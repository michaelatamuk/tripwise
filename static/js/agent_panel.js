/* ── TripWise 4.0 Agent sheet: proposals, missions and trip brief (MVP UI) ── */
(function () {
  const state = {
    open: false, tab: "proposals", tripId: null, capabilities: null, role: null,
    proposals: [], missions: [], events: [], brief: null, loading: false, busy: false,
    message: "", messageKind: "", briefing: null, opener: null, lastFocus: null,
    eventSource: null, eventPoll: null, watchTripId: null, lastSeq: 0,
    manualCooldown: {}, thread: [], threadTripId: null,
  };
  const EVENT_TYPES = ["proposal.created", "proposal.resolved", "proposal.updated", "mission.updated", "run.done", "run.failed", "shadow.would_notify", "notification.deferred_quiet", "briefing.created"];

  function at(key, fallback) {
    try {
      if (typeof i18nT === "function") {
        const v = i18nT(key, fallback);
        if (v && v !== key) return v;
      }
    } catch (_) {}
    return fallback;
  }
  function escHtml(v) { return typeof esc === "function" ? esc(String(v == null ? "" : v)) : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function uid() { try { if (window.crypto && crypto.randomUUID) return crypto.randomUUID(); } catch (_) {} return "id-" + Date.now() + "-" + Math.random().toString(36).slice(2); }

  async function apiFetch(path, opts) {
    const res = await fetch(path, Object.assign({ headers: { "Content-Type": "application/json" } }, opts || {}));
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) {
      const e = (data && data.error) || {};
      const err = new Error(e.message || at("agent.requestFailed", "Request failed"));
      err.code = e.code || ("http_" + res.status);
      err.details = e.details || {};
      throw err;
    }
    return data;
  }

  async function capabilities() {
    if (state.capabilities) return state.capabilities;
    try {
      state.capabilities = await apiFetch("/api/agent/capabilities");
    } catch (_) { state.capabilities = null; }
    return state.capabilities;
  }

  async function ensureTripId() {
    if (typeof S !== "undefined" && S && S._serverTripId) return S._serverTripId;
    try {
      if (typeof window._tripEnsureBackend === "function") return await window._tripEnsureBackend();
      if (window.TripStore && typeof TripStore.ensureBackend === "function") return await TripStore.ensureBackend();
    } catch (_) {}
    return null;
  }

  function ensureSheet() {
    if (document.getElementById("agentSheetOverlay")) return;
    const el = document.createElement("div");
    el.id = "agentSheetOverlay";
    el.className = "agent-overlay";
    el.hidden = true;
    el.innerHTML = `<aside class="agent-sheet" role="dialog" aria-modal="true" aria-labelledby="agentSheetTitle" tabindex="-1">
      <div class="agent-sheet-handle" aria-hidden="true"></div>
      <div class="agent-sheet-head">
        <div class="agent-sheet-head-main">
          <h2 id="agentSheetTitle" class="agent-sheet-title">${escHtml(at("agent.title", "Assistant"))}</h2>
          <div class="agent-sheet-sub">${escHtml(at("agent.sheetSubtitle", "Ask about your trip or run a quick check."))}</div>
        </div>
        <div class="agent-sheet-head-actions">
          <div class="agent-more-wrap">
            <button type="button" class="agent-icon-btn" id="agentMoreBtn" title="${escHtml(at("agent.more", "More"))}" aria-label="${escHtml(at("agent.more", "More"))}" aria-haspopup="menu" aria-expanded="false">${typeof icon === "function" ? icon("more") : "⋯"}</button>
            <div class="agent-more-menu" id="agentMoreMenu" role="menu" hidden>
              <button type="button" class="agent-more-item" role="menuitem" aria-controls="agentSheetBody" data-agent-tab="missions" data-agent-open-tab="missions">
                <span class="agent-more-ico" aria-hidden="true">${typeof icon === "function" ? icon("refresh") : ""}</span>
                <span class="agent-more-text"><strong>${escHtml(at("agent.tabChecks", "Checks"))}</strong><span>${escHtml(at("agent.moreChecksHint", "Weather, briefings, bookings"))}</span></span>
                <span class="agent-more-chev" aria-hidden="true">${typeof icon === "function" ? icon("chevron") : ""}</span>
              </button>
              <button type="button" class="agent-more-item" role="menuitem" aria-controls="agentSheetBody" data-agent-tab="activity" data-agent-open-tab="activity">
                <span class="agent-more-ico" aria-hidden="true">${typeof icon === "function" ? icon("timeline") : ""}</span>
                <span class="agent-more-text"><strong>${escHtml(at("agent.tabHistory", "History"))}</strong><span>${escHtml(at("agent.moreHistoryHint", "What the assistant did"))}</span></span>
                <span class="agent-more-chev" aria-hidden="true">${typeof icon === "function" ? icon("chevron") : ""}</span>
              </button>
            </div>
          </div>
          <button type="button" class="agent-icon-btn" id="agentSheetClose" title="${escHtml(at("agent.close", "Close"))}" aria-label="${escHtml(at("agent.close", "Close"))}">×</button>
        </div>
      </div>
      <div class="agent-sheet-msg" id="agentSheetMsg" role="status" aria-live="polite" hidden></div>
      <div class="agent-sheet-body" id="agentSheetBody" role="tabpanel"></div>
      <div class="agent-composer" id="agentComposer" hidden></div>
    </aside>`;
    document.body.appendChild(el);
    el.addEventListener("click", (ev) => { if (ev.target === el) closeSheet(); });
    document.getElementById("agentSheetClose").addEventListener("click", closeSheet);
    const moreBtn = document.getElementById("agentMoreBtn");
    const moreMenu = document.getElementById("agentMoreMenu");
    const closeMoreMenu = (restoreFocus) => { if (!moreMenu || !moreBtn) return; moreMenu.hidden = true; moreBtn.setAttribute("aria-expanded", "false"); if (restoreFocus) { try { moreBtn.focus(); } catch (_) {} } };
    if (moreBtn && moreMenu) {
      moreBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const willOpen = moreMenu.hidden;
        moreMenu.hidden = !willOpen;
        moreBtn.setAttribute("aria-expanded", willOpen ? "true" : "false");
        if (willOpen) { const first = moreMenu.querySelector('[role="menuitem"]'); if (first) first.focus(); }
      });
      const menuItems = Array.from(moreMenu.querySelectorAll('[role="menuitem"]'));
      moreMenu.querySelectorAll("[data-agent-open-tab]").forEach((btn) => {
        btn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          state.tab = btn.getAttribute("data-agent-open-tab") || "proposals";
          state.message = "";
          closeMoreMenu();
          renderSheet();
        });
      });
      menuItems.forEach((item, idx) => {
        item.addEventListener("keydown", (ev) => {
          let next = null;
          if (ev.key === "ArrowDown" || ev.key === "ArrowRight") next = menuItems[(idx + 1) % menuItems.length];
          else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") next = menuItems[(idx - 1 + menuItems.length) % menuItems.length];
          else if (ev.key === "Home") next = menuItems[0];
          else if (ev.key === "End") next = menuItems[menuItems.length - 1];
          if (!next) return;
          ev.preventDefault();
          next.focus();
        });
      });
    }
    document.addEventListener("click", (ev) => {
      if (!state.open || !moreMenu || moreMenu.hidden) return;
      if (ev.target && ev.target.closest && ev.target.closest(".agent-more-wrap")) return;
      closeMoreMenu();
    });
    el.addEventListener("keydown", (ev) => {
      if (!state.open || ev.key !== "Tab") return;
      const focusables = Array.from(el.querySelectorAll('button,input,select,textarea,a[href],[tabindex]:not([tabindex="-1"])')).filter((n) => !n.disabled && n.getClientRects().length);
      if (!focusables.length) return;
      const first = focusables[0], last = focusables[focusables.length - 1];
      if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
      else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
    });
    document.addEventListener("keydown", (ev) => {
      if (!state.open) return;
      if (ev.key === "Escape") {
        ev.preventDefault();
        if (moreMenu && !moreMenu.hidden) { closeMoreMenu(true); return; }
        closeSheet();
      }
    });
  }

  function renderMessage() {
    const msg = document.getElementById("agentSheetMsg");
    if (!msg) return;
    if (!state.message) { msg.hidden = true; msg.textContent = ""; msg.className = "agent-sheet-msg"; return; }
    msg.hidden = false;
    msg.className = "agent-sheet-msg" + (state.messageKind ? " is-" + state.messageKind : "");
    msg.innerHTML = `<span class="agent-msg-kicker">${escHtml(at("agent.answerPrefix", "Assistant"))}</span><span class="agent-msg-text"></span>`;
    const txt = msg.querySelector(".agent-msg-text");
    if (txt) txt.textContent = state.message;
  }

  function threadStorageKey(tid) { return "tw_agent_thread_v1:" + String(tid || "local"); }
  function loadThreadForTrip(tid) {
    if (!tid || state.threadTripId === tid) return;
    state.threadTripId = tid;
    state.thread = [];
    try {
      const raw = localStorage.getItem(threadStorageKey(tid));
      const arr = raw ? JSON.parse(raw) : [];
      if (Array.isArray(arr)) state.thread = arr.filter((x) => x && typeof x === "object" && (x.role === "user" || x.role === "assistant")).slice(-30);
    } catch (_) { state.thread = []; }
  }
  function saveThread() {
    try { localStorage.setItem(threadStorageKey(state.tripId), JSON.stringify((state.thread || []).slice(-30))); } catch (_) {}
  }
  function pushThread(entry) {
    state.thread.push(Object.assign({ ts: Date.now() }, entry));
    if (state.thread.length > 30) state.thread = state.thread.slice(-30);
    saveThread();
  }
  function pushUserTurn(text) {
    const clean = String(text == null ? "" : text).trim();
    if (clean) pushThread({ role: "user", text: clean.slice(0, 500) });
  }
  function pushAssistantTurn(payload) {
    pushThread(Object.assign({ role: "assistant", kind: "text" }, payload || {}));
  }
  function scrollThreadToBottom() {
    const body = document.getElementById("agentSheetBody");
    if (!body) return;
    requestAnimationFrame(() => { body.scrollTop = body.scrollHeight; });
  }

  function noProposalText(reason, label) {
    return reason || at("agent.noProposal", "No change proposed.");
  }

  function impactChips(impact) {
    if (!impact || typeof impact !== "object") return "";
    const bits = [];
    if (impact.moneyDelta != null && Number(impact.moneyDelta) !== 0) bits.push((impact.moneyDelta > 0 ? "+" : "") + impact.moneyDelta);
    if (impact.timeDeltaMin != null && Number(impact.timeDeltaMin) !== 0) bits.push((impact.timeDeltaMin > 0 ? "+" : "") + impact.timeDeltaMin + " min");
    if (impact.walkingDeltaKm != null && Number(impact.walkingDeltaKm) !== 0) bits.push((impact.walkingDeltaKm > 0 ? "+" : "") + impact.walkingDeltaKm + " km");
    return bits.map((b) => `<span class="agent-chip">${escHtml(b)}</span>`).join("");
  }

  function proposalDiffRows(p) {
    const fromDiff = p && p.diff && Array.isArray(p.diff.changes) ? p.diff.changes : [];
    const fromPatch = p && p.patch && Array.isArray(p.patch.changes) ? p.patch.changes : [];
    const list = (fromDiff.length ? fromDiff : fromPatch).filter((c) => c && (c.before || c.after)).slice(0, 3);
    if (!list.length) return "";
    return `<div class="agent-diff-list">${list.map((c) => `<div class="agent-diff-row">
      <span class="agent-diff-before">${escHtml(c.before || "—")}</span>
      <span class="agent-diff-arrow" aria-hidden="true">→</span>
      <span class="agent-diff-after">${escHtml(c.after || "—")}</span>
    </div>`).join("")}</div>`;
  }

  function fmtBriefingDate(value) {
    if (!value) return "";
    try {
      if (typeof fmtDate === "function") {
        const v = fmtDate(value);
        if (v && v !== "—") return v;
      }
    } catch (_) {}
    return String(value);
  }

  function renderBriefingCard(b) {
    const next = b.next || null;
    const isToday = b.isToday === true;
    const phase = String(b.tripPhase || "");
    const dateText = fmtBriefingDate(b.date);
    const dayNo = String(b.dayNumber || "");
    const heading = isToday ? at("agent.todayPlan", "Today's plan")
      : (phase === "before" ? at("agent.dayPreview", "Day preview") : at("agent.dayBriefing", "Day briefing"));
    let previewNote = "";
    if (!isToday && phase === "before") {
      previewNote = at("agent.previewBeforeTrip", "Your trip has not started yet — this is a preview of Day {day} ({date}), not today.")
        .replace("{day}", dayNo).replace("{date}", dateText);
    } else if (!isToday && phase === "after") {
      previewNote = at("agent.previewAfterTrip", "This trip day has already passed — showing Day {day} ({date}).")
        .replace("{day}", dayNo).replace("{date}", dateText);
    }
    const weather = b.weatherSummary || {};
    const weatherBits = [];
    if (typeof weather === "string") weatherBits.push(weather);
    else if (weather && typeof weather === "object") {
      if (weather.summary) weatherBits.push(weather.summary);
      else if (weather.peakProbability != null) weatherBits.push(`Rain ${Math.round(Number(weather.peakProbability) * 100)}%`);
    }
    const legsObj = b.legs && !Array.isArray(b.legs) ? b.legs : { legs: Array.isArray(b.legs) ? b.legs : [] };
    const legCount = (legsObj.legs || []).length;
    const codes = Array.isArray(b.bookingCodes) ? b.bookingCodes : [];
    const alerts = Array.isArray(b.alerts) ? b.alerts : [];
    const rows = [];
    const firstAndNextLabel = isToday ? at("agent.nextStop", "Next stop") : at("agent.firstStop", "First stop");
    const noneLabel = isToday ? at("agent.noMoreToday", "No more activities today") : at("agent.noActivitiesDay", "No activities planned for this day");
    rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(firstAndNextLabel)}</span><span>${escHtml(next ? [next.time, next.activity, next.location].filter(Boolean).join(" · ") : noneLabel)}</span></div>`);
    if (b.remainingBudget != null) {
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.remaining", "Remaining"))}</span><span>${escHtml(String(b.remainingBudget))}${b.budgetTotal != null ? " / " + escHtml(String(b.budgetTotal)) : ""}</span></div>`);
    }
    if (weatherBits.length) {
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.weather", "Weather"))}</span><span>${escHtml(weatherBits.join(" · "))}</span></div>`);
    }
    if (legCount) {
      const summary = `${legsObj.totalKm != null ? legsObj.totalKm + " km" : legCount + " legs"}${legsObj.totalMinutes != null ? " · ~" + Math.round(Number(legsObj.totalMinutes)) + " min" : ""} · ${at("agent.estimates", "estimates")}`;
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.gettingAround", "Getting around"))}</span><span>${escHtml(summary)}</span></div>`);
    }
    if (b.transitNote) {
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.transitNote", "Transit note"))}</span><span>${escHtml(b.transitNote)}</span></div>`);
    }
    if (codes.length) {
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.bookingRefs", "Bookings"))}</span><span>${codes.slice(0, 4).map((c) => escHtml([c.type, c.provider, c.confirmation].filter(Boolean).join(" · "))).join("<br>")}</span></div>`);
    }
    if (alerts.length) {
      rows.push(`<div class="agent-today-row"><span class="agent-today-key">${escHtml(at("agent.alerts", "Alerts"))}</span><span>${alerts.map((a) => escHtml(a.title || "")).join("<br>")}</span></div>`);
    }
    return `<section class="agent-briefing-note agent-today-card" data-testid="agent-today-card">
      <div class="agent-today-head"><strong>${escHtml(heading)}</strong><span class="agent-chip">${escHtml(at("agent.briefingForDay", "Day"))} ${escHtml(dayNo)}</span></div>
      ${previewNote ? `<div class="agent-preview-note">${escHtml(previewNote)}</div>` : ""}
      <div class="agent-today-title">${escHtml(b.title || "")}</div>
      <div class="agent-muted">${escHtml(dateText)}</div>
      ${rows.join("")}
    </section>`;
  }

  function proposalCardHtml(p) {
    if (!p) return "";
    if (p.status === "pending") {
      return `<article class="agent-proposal" data-proposal="${escHtml(p.id)}">
        <div class="agent-prop-head"><strong>${escHtml(p.title)}</strong><span class="agent-chip agent-confidence">${escHtml(p.confidence || "")}</span></div>
        <p class="agent-prop-why">${escHtml(p.why || p.summary || "")}</p>
        ${proposalDiffRows(p)}
        <div class="agent-chips">${impactChips(p.impact)}</div>
        <div class="agent-prop-actions">
          <button type="button" class="btn small primary" data-prop-apply="${escHtml(p.id)}">${escHtml(at("agent.apply", "Apply"))}</button>
          <button type="button" class="btn small secondary" data-prop-reject="${escHtml(p.id)}">${escHtml(at("agent.dismiss", "Dismiss"))}</button>
        </div>
      </article>`;
    }
    const rejected = p.status === "rejected";
    return `<div class="agent-proposal is-history" data-proposal="${escHtml(p.id)}">
      <div class="agent-prop-head"><strong>${escHtml(p.title)}</strong><span class="agent-chip${rejected ? " agent-chip-warn" : ""}">${escHtml(statusLabel(p.status))}</span></div>
      <div class="agent-prop-actions">${p.status === "approved" ? `<button type="button" class="agent-link-btn" data-prop-undo="${escHtml(p.id)}">${escHtml(at("agent.undo", "Undo"))}</button>` : ""}</div>
    </div>`;
  }

  function renderThreadTurns() {
    let html = "";
    (state.thread || []).forEach((turn) => {
      if (turn.role === "user") {
        html += `<div class="agent-turn agent-turn-user"><div class="agent-bubble agent-bubble-user">${escHtml(turn.text || "")}</div></div>`;
        return;
      }
      let inner = "";
      if (turn.kind === "briefing" && turn.briefing) {
        inner = renderBriefingCard(turn.briefing);
      } else if (turn.kind === "proposal" && turn.proposalId) {
        const prop = (state.proposals || []).find((x) => x.id === turn.proposalId);
        inner = prop ? proposalCardHtml(prop) : `<div class="agent-bubble agent-bubble-assistant">${escHtml(turn.text || at("agent.proposalReady", "Proposal ready — review it."))}</div>`;
      } else {
        const tone = turn.tone ? ` is-${escHtml(turn.tone)}` : "";
        inner = `<div class="agent-bubble agent-bubble-assistant${tone}">${escHtml(turn.text || "")}</div>`;
      }
      html += `<div class="agent-turn agent-turn-assistant"><span class="agent-turn-avatar" aria-hidden="true">${typeof icon === "function" ? icon("sparkles") : ""}</span><div class="agent-turn-content">${inner}</div></div>`;
    });
    if (state.busy) {
      html += `<div class="agent-turn agent-turn-assistant is-typing"><span class="agent-turn-avatar" aria-hidden="true">${typeof icon === "function" ? icon("sparkles") : ""}</span><div class="agent-turn-content"><div class="agent-bubble agent-bubble-assistant agent-typing"><span class="agent-typing-dots" aria-hidden="true"><i></i><i></i><i></i></span><span>${escHtml(at("agent.working", "Assistant is working…"))}</span></div></div></div>`;
    }
    return html;
  }

  function renderProposalsBody() {
    const rows = state.proposals || [];
    const pending = rows.filter((p) => p.status === "pending");
    const recent = rows.filter((p) => p.status === "approved" || p.status === "undone").slice(0, 5);
    const threadPropIds = new Set((state.thread || []).filter((t) => t.role === "assistant" && t.kind === "proposal" && t.proposalId).map((t) => t.proposalId));
    const orphanPending = pending.filter((p) => !threadPropIds.has(p.id));
    const orphanRecent = recent.filter((p) => !threadPropIds.has(p.id));
    let html = "";
    if (orphanPending.length) {
      html += `<div class="agent-section-label">${escHtml(at("agent.needsApproval", "Needs your approval"))} · ${orphanPending.length}</div>` + orphanPending.map(proposalCardHtml).join("");
    }
    if (orphanRecent.length) {
      html += `<div class="agent-section-label">${escHtml(at("agent.recentApplied", "Recently applied"))}</div>` + orphanRecent.map(proposalCardHtml).join("");
    }
    const turns = renderThreadTurns();
    if (turns) html += `<div class="agent-thread" data-testid="agent-thread">${turns}</div>`;
    if (!html) {
      html = `<div class="agent-zero" data-testid="agent-zero">
        <span class="agent-zero-ico" aria-hidden="true">${typeof icon === "function" ? icon("sparkles") : ""}</span>
        <strong>${escHtml(at("agent.emptyProposals", "Nothing needs your decision."))}</strong>
        <span>${escHtml(at("agent.zeroHint", "Ask a question or pick a quick check below."))}</span>
      </div>`;
    }
    return html;
  }

  function renderProposalsComposer() {
    const capMap = (state.capabilities && state.capabilities.capabilities) || {};
    const memCap = capMap.memory_proposal;
    const showMemory = !memCap || memCap.state !== "disabled";
    const showGroup = !capMap.group_consensus || capMap.group_consensus.state !== "disabled";
    const showDebrief = !capMap.post_trip_debrief || capMap.post_trip_debrief.state !== "disabled";
    return `<div class="agent-composer-inner">
      <div class="agent-quick-label">${escHtml(at("agent.quickChecks", "Quick checks"))}</div>
      <div class="agent-quick-row" role="group" aria-label="${escHtml(at("agent.quickChecks", "Quick checks"))}">
        <button type="button" class="agent-quick-btn" id="agentWeatherBtn">${escHtml(at("agent.watchWeather", "Watch weather"))}</button>
        <button type="button" class="agent-quick-btn" id="agentTodayBtn">${escHtml(at("agent.today", "Day briefing"))}</button>
        <button type="button" class="agent-quick-btn" id="agentBookingBtn">${escHtml(at("agent.checkBooking", "Check booking"))}</button>
        <button type="button" class="agent-quick-btn" id="agentCalendarBtn">${escHtml(at("agent.checkCalendar", "Check calendar"))}</button>
        ${showMemory ? `<button type="button" class="agent-quick-btn" id="agentMemoryBtn">${escHtml(at("agent.suggestMemory", "Suggest memory"))}</button>` : ""}
        ${showGroup ? `<button type="button" class="agent-quick-btn" id="agentGroupBtn">${escHtml(at("agent.summarizeGroup", "Summarize group"))}</button>` : ""}
        ${showDebrief ? `<button type="button" class="agent-quick-btn" id="agentDebriefBtn">${escHtml(at("agent.postTripDebrief", "Trip debrief"))}</button>` : ""}
      </div>
      <div class="agent-ask-row">
        <input type="text" id="agentCommandInput" class="input agent-command-input" placeholder="${escHtml(at("agent.askPhChat", "Ask about your trip or request a change…"))}" aria-label="${escHtml(at("agent.ask", "Ask the agent"))}">
        <button type="button" class="btn small primary" id="agentAskBtn">${escHtml(at("agent.sendBtn", "Send"))}</button>
      </div>
    </div>`;
  }

  function kindLabel(kind) {
    const fallback = {
      plan_trip: "Plan trip", edit_trip: "Edit trip", watch_weather: "Weather watch",
      watch_trip_event: "Trip event watch", today_briefing: "Day briefing",
      reflow_day: "Day reflow", calendar_update: "Calendar update", memory_proposal: "Memory suggestion",
      group_consensus: "Group choices", post_trip_debrief: "Trip debrief", group_choice: "Group choice",
    }[kind] || String(kind || "");
    return at("agent.kind." + kind, fallback);
  }

  function statusLabel(status) {
    const fallback = {
      active: "Active", paused: "Paused", done: "Done", failed: "Failed", disabled: "Disabled",
      pending: "Pending", approved: "Approved", rejected: "Rejected", expired: "Expired",
      stale: "Stale", superseded: "Superseded", error: "Error", applying: "Applying", undone: "Undone",
    }[status] || String(status || "");
    return at("agent.status." + status, fallback);
  }

  function fmtCheckTime(value) {
    if (!value) return at("agent.never", "never");
    return String(value).replace("T", " ").replace("Z", " UTC");
  }

  function missionScheduleNote(m) {
    const sch = m.schedule || {};
    if (!sch.mode || sch.mode === "manual") return at("agent.runsWhenAsked", "Runs when you ask");
    const schedOn = !!(state.capabilities && state.capabilities.schedulerEnabled);
    if (!schedOn) return at("agent.checksWhileOpenShort", "While TripWise is open");
    return at("agent.scheduledActive", "Scheduled checks are active while the server is awake.");
  }

  function missionDisplayTitle(m) {
    const t = String((m && m.title) || "").trim();
    const briefingLabels = ["Today briefing", "Брифинг на сегодня", "תדריך היום", "今日简报"];
    if (m && m.kind === "today_briefing" && (!t || briefingLabels.includes(t) || t === kindLabel("today_briefing"))) {
      return kindLabel("today_briefing");
    }
    return t || kindLabel((m && m.kind) || "");
  }

  function missionGroupKey(m) {
    const g = m.goal || {};
    if (m.kind === "watch_trip_event") return "watch_trip_event|" + String(g.eventType || "");
    if (m.kind === "edit_trip") return "edit_trip|" + String(g.instruction || g.text || "").trim().toLowerCase();
    if (m.kind === "reflow_day") return "reflow_day|" + String(g.dayIndex != null ? g.dayIndex : "") + "|" + String(g.reason || "");
    return String(m.kind || "");
  }

  function missionGroups(sourceRows) {
    const groups = new Map();
    (Array.isArray(sourceRows) ? sourceRows : (state.missions || [])).forEach((m) => {
      const key = missionGroupKey(m);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(m);
    });
    return Array.from(groups.entries()).map(([key, items]) => {
      const active = items.find((m) => m.status === "active");
      const primary = active || items[0];
      return { key, primary, extras: items.filter((m) => m.id !== primary.id) };
    });
  }

  function missionFindReusable(kind, goal) {
    const key = missionGroupKey({ kind, goal: goal || {} });
    const match = (state.missions || []).filter((m) => missionGroupKey(m) === key);
    return match.find((m) => m.status === "active") || match[0] || null;
  }

  function subviewBackHtml() {
    return `<div class="agent-subview-head"><button type="button" class="agent-back-btn" data-agent-back="proposals">${typeof icon === "function" ? icon("chevron", "agent-back-ico") : "←"}<span>${escHtml(at("agent.prefsBack", "Back"))}</span></button></div>`;
  }

  function missionIconName(kind) {
    const map = {
      watch_weather: "sun", today_briefing: "list", watch_trip_event: "ticket",
      calendar_update: "calendar", edit_trip: "edit", reflow_day: "refresh",
      memory_proposal: "sparkles", group_consensus: "users", post_trip_debrief: "book",
      group_choice: "users",
    };
    return map[kind] || "bot";
  }

  function renderMissions() {
    const CHECK_KINDS = new Set(["watch_weather", "today_briefing", "watch_trip_event", "calendar_update", "watch_prices"]);
    const rows = (state.missions || []).filter((m) => CHECK_KINDS.has(String((m && m.kind) || "")));
    const iconFor = (kind) => (typeof icon === "function" ? icon(missionIconName(kind)) : "");
    const alertsNote = (state.capabilities && state.capabilities.shadowWatches)
      ? `<div class="agent-preview-note-line" data-testid="agent-alerts-preview-note"><span class="agent-note-dot" aria-hidden="true"></span><span>${escHtml(at("agent.alertsPreviewNote", "Alerts are preview only — nothing is sent to you."))}</span></div>`
      : "";
    const head = `${subviewBackHtml()}<h3 class="agent-subview-title">${escHtml(at("agent.tabChecks", "Checks"))}</h3><div class="agent-panel-head">
      <p class="agent-panel-sub">${escHtml(at("agent.missionsSub", "Checks the assistant can run for this trip."))}</p>
      <button type="button" class="agent-pill-btn" id="agentNewEditBtn">${typeof icon === "function" ? icon("edit") : ""}<span>${escHtml(at("agent.newEditShort", "Edit trip"))}</span></button>
    </div>${alertsNote}`;
    if (!rows.length) {
      return head + `<div class="agent-empty">${escHtml(at("agent.emptyMissions", "Nothing here yet. Quick checks like Watch weather or Check calendar will appear here."))}</div>`;
    }
    const now = Date.now();
    return head + `<div class="agent-mission-list">` +
      missionGroups(rows).map(({ key, primary: m, extras }) => {
        const until = state.manualCooldown[m.id] || 0;
        const remaining = Math.max(0, Math.ceil((until - now) / 1000));
        const runLabel = remaining > 0
          ? `${at("agent.checkIn", "Check again in")} ${remaining}s`
          : at("agent.checkNow", "Check now");
        const paused = m.status === "paused";
        const canToggle = m.status === "active" || m.status === "paused";
        const nextStatus = paused ? "active" : "paused";
        const toggleLabel = paused ? at("agent.resume", "Resume") : at("agent.pause", "Pause");
        const isScheduled = !!(m.schedule && m.schedule.mode && m.schedule.mode !== "manual");
        const showToggle = canToggle && (isScheduled || paused);
        const statusChip = paused ? `<span class="agent-chip agent-chip-warn">${escHtml(at("agent.status.paused", "Paused"))}</span>` : "";
        const lastChecked = m.lastRunAt
          ? `${escHtml(at("agent.lastChecked", "Last checked"))}: ${escHtml(fmtActivityTime(m.lastRunAt))}`
          : escHtml(at("agent.neverChecked", "Not checked yet"));
        let when = "";
        if (paused) when = escHtml(at("agent.pausedShort", "Paused — won't run"));
        else if (m.nextRunAt) when = `${escHtml(at("agent.nextCheck", "Next check"))}: ${escHtml(fmtActivityTime(m.nextRunAt))}`;
        else when = escHtml(missionScheduleNote(m));
        return `<article class="agent-mission" data-mission="${escHtml(m.id)}">
          <div class="agent-mission-top">
            <span class="agent-mission-ico" aria-hidden="true">${iconFor(m.kind)}</span>
            <div class="agent-mission-body">
              <div class="agent-mission-head"><strong>${escHtml(missionDisplayTitle(m))}</strong>${statusChip}</div>
              <div class="agent-mission-meta">${lastChecked} <span class="agent-dot-sep" aria-hidden="true">·</span> ${when}</div>
            </div>
          </div>
          <div class="agent-mission-actions">
            <button type="button" class="agent-btn-soft" data-mission-run="${escHtml(m.id)}"${remaining > 0 ? " disabled" : ""}>${typeof icon === "function" ? icon("refresh") : ""}<span>${escHtml(runLabel)}</span></button>
            ${showToggle ? `<button type="button" class="agent-btn-soft" data-mission-toggle="${escHtml(m.id)}" data-next-status="${nextStatus}">${escHtml(toggleLabel)}</button>` : ""}
            <button type="button" class="agent-icon-soft agent-mission-remove" data-mission-delete="${escHtml(m.id)}" aria-label="${escHtml(at("agent.removeTask", "Remove"))}" title="${escHtml(at("agent.removeTask", "Remove"))}">${typeof icon === "function" ? icon("trash") : "×"}</button>
          </div>
          ${extras.length ? `<div class="agent-mission-dupes">${escHtml(at("agent.duplicateTasks", "Earlier copies hidden"))}: ${extras.length} <button type="button" class="agent-link-btn" data-mission-tidy="${escHtml(key)}">${escHtml(at("agent.removeExtras", "Remove extra copies"))}</button></div>` : ""}
        </article>`;
      }).join("") + `</div>`;
  }

  function fmtActivityTime(value) {
    if (!value) return "";
    const d = new Date(value);
    if (isNaN(d.getTime())) return "";
    let loc = "en-GB";
    try {
      const l = typeof getLocale === "function" ? getLocale() : "";
      if (l && typeof I18N_LOCALES !== "undefined" && I18N_LOCALES[l]) loc = I18N_LOCALES[l].intl;
    } catch (_) {}
    const now = new Date();
    let timeText = "";
    try { timeText = d.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit" }); }
    catch (_) { timeText = d.toTimeString().slice(0, 5); }
    if (d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate()) {
      return at("agent.timeToday", "Today") + ", " + timeText;
    }
    try {
      const opts = { day: "numeric", month: "short" };
      if (d.getFullYear() !== now.getFullYear()) opts.year = "numeric";
      return d.toLocaleDateString(loc, opts) + ", " + timeText;
    } catch (_) { return timeText; }
  }

  function eventLabel(type) {
    const fallback = {
      "proposal.created": "Proposal ready",
      "proposal.resolved": "Proposal handled",
      "proposal.updated": "Proposal updated",
      "mission.updated": "Task updated",
      "run.done": "Check finished",
      "run.failed": "Check failed",
      "shadow.would_notify": "Watch alert (preview)",
      "notification.deferred_quiet": "Notification held",
      "briefing.created": "Briefing ready",
    }[type] || at("agent.act.genericUpdate", "Update");
    return at("agent.event." + type, fallback);
  }

  function describeActivity(e) {
    const type = String(e.type || "");
    const p = e.payload || {};
    const missionById = {};
    (state.missions || []).forEach((m) => { if (m && m.id) missionById[m.id] = m; });
    const propById = {};
    (state.proposals || []).forEach((pr) => { if (pr && pr.id) propById[pr.id] = pr; });
    const missionTitle = (id) => {
      const m = missionById[id];
      return m && m.title ? String(m.title) : "";
    };
    const propTitle = (id) => {
      const pr = propById[id];
      return pr && pr.title ? String(pr.title) : "";
    };
    const kindText = (kind) => kind ? kindLabel(kind) : at("agent.act.tripCheck", "Trip check");
    const clean = (v) => String(v == null ? "" : v).slice(0, 240);
    let main = "";
    let detail = "";
    if (type === "proposal.created") {
      const pr = propById[p.proposalId];
      main = clean(p.title || (pr && pr.title) || kindText(p.kind || (pr && pr.kind) || ""));
      detail = at("agent.act.noChangeYet", "Ready for your review — nothing has changed yet.");
    } else if (type === "proposal.resolved") {
      const pr = propById[p.proposalId];
      const kind = p.kind || (pr && pr.kind) || "";
      main = clean(p.title || (pr && pr.title) || kindText(kind));
      const status = String(p.status || (pr && pr.status) || "");
      if (status === "rejected") {
        detail = kind === "memory_proposal"
          ? at("agent.act.memoryRejected", "Not saved to travel memory.")
          : at("agent.act.rejected", "You dismissed it. Nothing changed.");
      } else if (kind === "memory_proposal") {
        detail = at("agent.act.memorySaved", "Saved to your travel memory.");
      } else {
        detail = at("agent.act.approved", "You approved it. The change is now in your trip.");
      }
    } else if (type === "proposal.updated") {
      const pr = propById[p.proposalId];
      const kind = p.kind || (pr && pr.kind) || "";
      main = clean(p.title || (pr && pr.title) || kindText(kind));
      detail = kind === "memory_proposal"
        ? at("agent.act.memoryUndone", "Removed from your travel memory.")
        : at("agent.act.undone", "You undid it — the trip is back to how it was.");
    } else if (type === "mission.updated") {
      main = clean(p.title || missionTitle(p.missionId) || kindText(p.kind));
      const action = String(p.action || "");
      const status = String(p.status || "");
      if (action === "created") detail = at("agent.act.taskCreated", "Task started and active.");
      else if (action === "deleted") detail = at("agent.act.taskDeleted", "Task removed from your list.");
      else if (action === "paused" || status === "paused") detail = at("agent.act.taskPaused", "Paused — checks will not run until you resume it.");
      else if (action === "resumed") detail = at("agent.act.taskResumed", "Active again — checks will run on schedule.");
      else if (action === "updated") detail = at("agent.act.taskUpdated", "Task details updated.");
      else if (status === "disabled") detail = at("agent.act.taskOff", "Task is turned off.");
      else detail = at("agent.act.taskActive", "Task is active.");
    } else if (type === "run.done") {
      const kind = String(p.missionKind || "");
      main = clean(p.missionTitle || missionTitle(p.missionId) || kindText(kind));
      const proposalIds = Array.isArray(p.proposalIds) ? p.proposalIds : [];
      if (p.chat) {
        if (proposalIds.length) {
          const firstTitle = clean(p.title || propTitle(proposalIds[0]));
          detail = firstTitle ? at("agent.act.runProposedTitle", "Proposal ready: “{title}” — open Assistant to review.").replace("{title}", firstTitle)
            : at("agent.act.runProposed", "Found something for you — open Assistant to review.");
        } else {
          detail = at("agent.act.chatNoChange", "Answered in chat — no trip changes proposed.");
        }
      } else if (kind === "today_briefing") {
        detail = at("agent.act.briefingReady", "Today's briefing is ready.");
      } else if (proposalIds.length) {
        const firstTitle = clean(p.title || propTitle(proposalIds[0]));
        detail = firstTitle
          ? at("agent.act.runProposedTitle", "Proposal ready: “{title}” — open Proposals to review.").replace("{title}", firstTitle)
          : at("agent.act.runProposed", "Found something for you — open Proposals to review.");
      } else {
        detail = at("agent.act.runNothing", "Checked — no changes needed.");
      }
    } else if (type === "run.failed") {
      main = clean(p.missionTitle || missionTitle(p.missionId) || kindText(p.missionKind));
      detail = at("agent.act.runFailed", "The check could not finish. Nothing was changed.");
    } else if (type === "shadow.would_notify") {
      main = clean(p.title || at("agent.act.watchPreview", "Watch preview"));
      const body = clean(p.body || "");
      detail = body
        ? body + " " + at("agent.act.shadow", "Preview only — no notification was sent.")
        : at("agent.act.shadow", "Preview only — no notification was sent.");
    } else if (type === "notification.deferred_quiet") {
      main = clean(p.title || at("agent.act.notificationHeld", "Notification"));
      detail = at("agent.act.deferred", "Quiet hours are on — notification saved for later.");
    } else {
      main = clean(p.title || p.summary || at("agent.act.genericUpdate", "Update"));
      detail = clean(p.summary || p.body || "");
    }
    return { main, detail };
  }

  function renderActivity() {
    const rows = (state.events || []).slice().sort((a, b) => Number(b.seq || 0) - Number(a.seq || 0));
    const head = `${subviewBackHtml()}<h3 class="agent-subview-title">${escHtml(at("agent.tabHistory", "History"))}</h3><div class="agent-panel-head"><p class="agent-panel-sub">${escHtml(at("agent.activitySub", "What the assistant checked and changed recently."))}</p></div>`;
    if (!rows.length) {
      return head + `<div class="agent-empty">${escHtml(at("agent.emptyActivity", "No recent assistant activity yet."))}</div>`;
    }
    return head + `<div class="agent-activity-feed">` +
      rows.map((e) => {
        const type = String(e.type || "");
        const isChatRun = type === "run.done" && !!(e.payload && e.payload.chat);
        const label = isChatRun ? at("agent.event.chatReply", "Assistant reply") : eventLabel(type);
        const d = describeActivity(e);
        const detail = d.detail && d.detail !== d.main ? d.detail : "";
        return `<div class="agent-activity-row" data-event-type="${escHtml(type)}">
          <span class="agent-activity-dot" aria-hidden="true"></span>
          <div class="agent-activity-body">
            <div class="agent-activity-head"><span class="agent-activity-type">${escHtml(label)}</span><span class="agent-muted agent-activity-time">${escHtml(fmtActivityTime(e.ts))}</span></div>
            ${d.main ? `<div class="agent-activity-main">${escHtml(d.main)}</div>` : ""}
            ${detail ? `<div class="agent-activity-detail">${escHtml(detail)}</div>` : ""}
          </div>
        </div>`;
      }).join("") + `</div>`;
  }

  function detectDeviceTimezone() {
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (tz) return tz;
    } catch (_) {}
    return "UTC";
  }

  function renderBrief(opts) {
    const showTranslate = !(opts && opts.showTranslate === false);
    const b = state.brief || {};
    const q = b.quietHours || {};
    const tz = detectDeviceTimezone();
    const paceOptions = [
      ["relaxed", at("agent.paceRelaxed", "Relaxed — fewer stops, more free time")],
      ["balanced", at("agent.paceBalanced", "Balanced — a mix of plans and free time")],
      ["full", at("agent.paceFull", "Packed — see as much as possible")],
    ];
    const paceShort = (label) => String(label).split(/[—–]/)[0].trim() || String(label);
    const selectedPace = paceOptions.find(([v]) => v === (b.pace || "balanced")) || paceOptions[1];
    const checkIcon = typeof icon === "function" ? icon("check") : "";
    return `<form id="agentBriefForm" class="agent-brief-form settings-assistant-form">
      <div class="agent-form-card">
        <label class="agent-field"><span>${escHtml(at("agent.goal", "What matters most on your trips?"))}</span>
          <textarea id="agentBriefGoal" class="textarea agent-input" rows="2" maxlength="2000" placeholder="${escHtml(at("agent.goalPlaceholder", "e.g. quiet mornings, local food, fewer transfers"))}">${escHtml(b.goal || "")}</textarea>
          <span class="agent-field-hint">${escHtml(at("agent.goalHint", "Optional. Used to shape the assistant's suggestions."))}</span>
        </label>
      </div>
      <div class="agent-form-card">
        <label class="agent-field"><span>${escHtml(at("agent.pace", "How full should your days be?"))}</span><select id="agentBriefPace" class="select agent-input">
          ${paceOptions.map(([v, label]) => `<option value="${v}" data-full="${escHtml(label)}"${b.pace === v ? " selected" : ""}>${escHtml(paceShort(label))}</option>`).join("")}
        </select><span class="agent-field-hint" id="agentPaceHint">${escHtml(selectedPace[1])}</span></label>
        <label class="agent-field"><span>${escHtml(at("agent.walking", "How much walking per day? (km)"))}</span><input id="agentBriefWalking" class="input agent-input" type="number" min="0.5" max="50" step="0.5" value="${escHtml(b.walkingLimitKmPerDay != null ? b.walkingLimitKmPerDay : 6)}">
          <span class="agent-field-hint">${escHtml(at("agent.walkingHint", "Keeps suggested routes realistic for your group."))}</span>
        </label>
      </div>
      <div class="agent-form-card agent-quiet-fieldset" role="group" aria-labelledby="agentQuietTitle">
        <div class="agent-field-label" id="agentQuietTitle">${escHtml(at("agent.quietTitle", "Quiet hours"))}</div>
        <p class="agent-field-hint agent-quiet-hint">${escHtml(at("agent.quietHint", "The assistant won't send notifications during these hours."))}</p>
        <div class="agent-field-row agent-quiet-row">
          <label class="agent-field"><span>${escHtml(at("agent.quietStart", "From"))}</span><input id="agentBriefQuietStart" class="input agent-input" type="time" value="${escHtml(q.start || "22:00")}"></label>
          <label class="agent-field"><span>${escHtml(at("agent.quietEnd", "To"))}</span><input id="agentBriefQuietEnd" class="input agent-input" type="time" value="${escHtml(q.end || "07:00")}"></label>
        </div>
        <input id="agentBriefTz" type="hidden" value="${escHtml(tz)}">
        <div class="agent-muted agent-tz-note">${escHtml(at("agent.timezoneNote", "Times use your device time zone"))}: ${escHtml(tz)}</div>
      </div>
      ${showTranslate ? `<div class="agent-translate-box">
        <span class="agent-field-label">${escHtml(at("agent.translateTitle", "Trip language"))}</span>
        <span class="agent-field-hint">${escHtml(at("agent.translateHint", "Saved trip text keeps the language it was created in. Create a translation proposal for the current UI language — nothing changes until you approve it."))}</span>
        <button type="button" class="btn small secondary" id="agentTranslateBtn">${escHtml(at("agent.translateBtn", "Translate saved trip text"))}</button>
      </div>` : ""}
      <div class="agent-safety-note">${checkIcon}<span>${escHtml(at("agent.safetyNote", "The assistant only suggests changes. You approve every proposal before anything is applied."))}</span></div>
      <div class="agent-form-actions">
        <span class="agent-autosave-note">${escHtml(at("agent.autoSaveNote", "Changes are saved automatically."))}</span>
        <button type="button" class="agent-link-btn agent-reset-btn" id="agentBriefReset">${escHtml(at("agent.resetBrief", "Reset to defaults"))}</button>
      </div>
    </form>`;
  }

  function renderSheet() {
    const body = document.getElementById("agentSheetBody");
    if (!body) return;
    const shadowBadge = document.getElementById("agentShadowBadge");
    if (shadowBadge) shadowBadge.hidden = !(state.capabilities && state.capabilities.shadowWatches);
    const capBadge = document.getElementById("agentCapabilityBadge");
    if (capBadge) {
      const planCap = state.capabilities && state.capabilities.capabilities && state.capabilities.capabilities.plan_trip;
      const sampleOnly = !!(planCap && planCap.state === "sample_only");
      capBadge.hidden = !sampleOnly;
      if (sampleOnly) {
        capBadge.textContent = at("agent.sampleOnlyBadge", "Sample planning only");
        capBadge.title = planCap.reason || at("agent.sampleOnlyHint", "Add a model key for live planning.");
      }
    }
    const moreBtn = document.getElementById("agentMoreBtn");
    if (moreBtn) moreBtn.classList.toggle("is-active", state.tab !== "proposals");
    const moreMenu = document.getElementById("agentMoreMenu");
    if (moreMenu) moreMenu.hidden = true;
    if (moreBtn) moreBtn.setAttribute("aria-expanded", "false");
    const composer = document.getElementById("agentComposer");
    if (state.tab === "brief") state.tab = "proposals";
    if (state.loading) {
      body.innerHTML = `<div class="agent-loading"><span class="spinner small"></span> ${escHtml(at("agent.loading", "Loading…"))}</div>`;
      if (composer) { composer.hidden = true; composer.innerHTML = ""; }
      renderMessage();
      return;
    }
    if (state.tab === "proposals") {
      const oldInput = document.getElementById("agentCommandInput");
      const draft = (oldInput && oldInput.value) ? {
        value: oldInput.value,
        dataset: Object.assign({}, oldInput.dataset),
        focused: document.activeElement === oldInput,
        start: oldInput.selectionStart,
        end: oldInput.selectionEnd,
      } : null;
      body.innerHTML = renderProposalsBody();
      if (composer) {
        composer.hidden = false;
        composer.innerHTML = renderProposalsComposer();
        if (draft) {
          const nextInput = composer.querySelector("#agentCommandInput");
          if (nextInput) {
            nextInput.value = draft.value;
            Object.keys(draft.dataset).forEach((k) => { if (k.indexOf("quick") === 0) nextInput.dataset[k] = draft.dataset[k]; });
            if (draft.focused) nextInput.focus();
            try { nextInput.setSelectionRange(draft.start, draft.end); } catch (_) {}
          }
        }
      }
    } else {
      if (composer) { composer.hidden = true; composer.innerHTML = ""; }
      if (state.tab === "missions") body.innerHTML = renderMissions();
      else body.innerHTML = renderActivity();
    }
    renderMessage();
    bindSheetActions();
    scheduleCooldownTick();
    if (state.tab === "proposals" && (state.thread || []).length) scrollThreadToBottom();
  }

  function scheduleCooldownTick() {
    if (state._cooldownTimer) { clearTimeout(state._cooldownTimer); state._cooldownTimer = null; }
    if (!state.open || state.tab !== "missions") return;
    const now = Date.now();
    const times = Object.values(state.manualCooldown || {}).filter((t) => t > now);
    if (!times.length) return;
    const delay = Math.min(1000, Math.max(100, Math.min(...times) - now + 50));
    state._cooldownTimer = setTimeout(() => {
      state._cooldownTimer = null;
      if (state.open && state.tab === "missions") {
        renderSheet();
        scheduleCooldownTick();
      }
    }, delay);
  }

  function setMessage(text, kind) {
    state.message = text || "";
    state.messageKind = kind || "";
    renderMessage();
  }

  async function loadAll(showLoading) {
    const tid = await ensureTripId();
    state.tripId = tid;
    if (tid) loadThreadForTrip(tid);
    if (!tid) { setMessage(at("agent.saveFirst", "Save or open a trip first."), "error"); renderSheet(); return; }
    if (showLoading !== false) { state.loading = true; renderSheet(); }
    try {
      const [props, missions, brief, evs] = await Promise.all([
        apiFetch(`/api/trips/${tid}/agent/proposals`),
        apiFetch(`/api/trips/${tid}/agent/missions`),
        apiFetch(`/api/trips/${tid}/agent/brief`),
        apiFetch(`/api/trips/${tid}/agent/events?limit=100`),
      ]);
      state.proposals = props.proposals || [];
      state.missions = missions.missions || [];
      state.events = evs.events || [];
      state.brief = brief.brief || null;
      state.role = brief.role || null;
      state.loading = false;
      if (showLoading !== false) setMessage("");
      renderSheet();
      updateDot();
    } catch (e) {
      state.loading = false;
      renderSheet();
      setMessage(e.message || at("agent.loadError", "Could not load agent data"), "error");
    }
  }

  async function reloadTrip() {
    const tid = state.tripId || await ensureTripId();
    if (!tid) return;
    try {
      if (window.TripLibrary && typeof TripLibrary.fetchServerTrip === "function" && typeof TripLibrary.restoreLegacyFromServer === "function") {
        const fresh = await TripLibrary.fetchServerTrip(tid);
        const ok = await TripLibrary.restoreLegacyFromServer(fresh);
        if (ok && typeof render === "function") render();
      }
    } catch (_) {}
  }

  async function runMission(kind, goal, title, schedule) {
    const tid = state.tripId || await ensureTripId();
    if (!tid) { setMessage(at("agent.saveFirst", "Save or open a trip first."), "error"); renderSheet(); return; }
    state.tripId = tid;
    loadThreadForTrip(tid);
    if (state.busy) return;
    const userText = (kind === "edit_trip" && goal && goal.instruction) ? goal.instruction : (title || kindLabel(kind));
    pushUserTurn(userText);
    state.busy = true;
    state.message = "";
    state.messageKind = "";
    renderMessage();
    state.tab = "proposals";
    renderSheet();
    try {
      let mission = missionFindReusable(kind, goal);
      if (mission) {
        if (mission.status === "paused") {
          await apiFetch(`/api/agent/missions/${mission.id}`, { method: "PATCH", body: JSON.stringify({ status: "active" }) });
          mission = Object.assign({}, mission, { status: "active" });
        }
      } else {
        const created = await apiFetch(`/api/trips/${tid}/agent/missions`, { method: "POST", body: JSON.stringify({ kind: kind, goal: goal || {}, title: title || undefined, schedule: schedule || undefined }) });
        mission = created.mission;
      }
      const res = await apiFetch(`/api/agent/missions/${mission.id}/run`, { method: "POST", body: JSON.stringify({}) });
      state.busy = false;
      state.tab = "proposals";
      if (res.status === "proposal_created") {
        pushAssistantTurn({ kind: "proposal", proposalId: (res.proposal && res.proposal.id) || null, text: at("agent.proposalReady", "Proposal ready — review it.") });
      } else if (res.status === "no_proposal") {
        pushAssistantTurn({ kind: "text", tone: "info", text: noProposalText(res.reason, kind === "edit_trip" ? "" : (title || "")) });
      } else if (res.status === "briefing") {
        pushAssistantTurn({ kind: "briefing", briefing: res.briefing });
      } else {
        pushAssistantTurn({ kind: "text", tone: "ok", text: at("agent.done", "Done.") });
      }
      await loadAll(false);
      scrollThreadToBottom();
    } catch (e) {
      state.busy = false;
      pushAssistantTurn({ kind: "text", tone: "error", text: e.message || at("agent.requestFailed", "Assistant request failed") });
      state.loading = false;
      renderSheet();
      scrollThreadToBottom();
    }
  }

  async function runChatEdit(instruction) {
    const text = String(instruction || "").trim();
    const tid = state.tripId || await ensureTripId();
    if (!tid) { setMessage(at("agent.saveFirst", "Save or open a trip first."), "error"); renderSheet(); return; }
    if (!text) return;
    state.tripId = tid;
    loadThreadForTrip(tid);
    if (state.busy) return;
    pushUserTurn(text);
    state.busy = true;
    state.message = "";
    state.messageKind = "";
    renderMessage();
    state.tab = "proposals";
    renderSheet();
    try {
      const res = await apiFetch(`/api/trips/${tid}/agent/chat`, { method: "POST", body: JSON.stringify({ instruction: text }) });
      state.busy = false;
      state.tab = "proposals";
      if (res.status === "proposal_created") {
        pushAssistantTurn({ kind: "proposal", proposalId: (res.proposal && res.proposal.id) || null, text: at("agent.proposalReady", "Proposal ready — review it.") });
      } else if (res.status === "no_proposal") {
        pushAssistantTurn({ kind: "text", tone: "info", text: noProposalText(res.reason, "") });
      } else {
        pushAssistantTurn({ kind: "text", tone: "ok", text: at("agent.done", "Done.") });
      }
      await loadAll(false);
      scrollThreadToBottom();
    } catch (e) {
      state.busy = false;
      pushAssistantTurn({ kind: "text", tone: "error", text: e.message || at("agent.requestFailed", "Assistant request failed") });
      state.loading = false;
      renderSheet();
      scrollThreadToBottom();
    }
  }

  function bindSheetActions() {
    const body = document.getElementById("agentSheetBody");
    const sheet = document.getElementById("agentSheetOverlay");
    if (!body || !sheet) return;
    const ask = sheet.querySelector("#agentAskBtn");
    const input = sheet.querySelector("#agentCommandInput");
    if (ask && input) {
      const submit = () => {
        if (state.busy) return;
        const text = input.value.trim();
        if (!text) return;
        const qk = input.dataset.quickKind || "";
        const qTitle = input.dataset.quickTitle || "";
        const isQuick = !!qk && text === qTitle;
        let qGoal = {};
        let qSchedule = {};
        if (isQuick) {
          try { qGoal = JSON.parse(input.dataset.quickGoal || "{}"); } catch (_) { qGoal = {}; }
          try { qSchedule = JSON.parse(input.dataset.quickSchedule || "{}"); } catch (_) { qSchedule = {}; }
        }
        input.value = "";
        delete input.dataset.quickKind;
        delete input.dataset.quickTitle;
        delete input.dataset.quickGoal;
        delete input.dataset.quickSchedule;
        if (isQuick) { runMission(qk, qGoal, qTitle, qSchedule); return; }
        if (/^(remember|save preference|запомни|זכור|记住)/i.test(text)) runMission("memory_proposal", { text }, text.slice(0, 80));
        else runChatEdit(text);
      };
      ask.addEventListener("click", submit);
      input.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); submit(); } });
      input.addEventListener("input", () => {
        if (input.value.trim() !== (input.dataset.quickTitle || "")) delete input.dataset.quickKind;
      });
    }
    const setQuick = (btn, kind, goal, title, schedule) => {
      if (!btn) return;
      btn.addEventListener("click", () => {
        if (!input) return;
        input.value = title;
        input.dataset.quickKind = kind;
        input.dataset.quickTitle = title;
        input.dataset.quickGoal = JSON.stringify(goal || {});
        input.dataset.quickSchedule = JSON.stringify(schedule || {});
        input.focus();
        try { input.setSelectionRange(input.value.length, input.value.length); } catch (_) {}
      });
    };
    setQuick(sheet.querySelector("#agentWeatherBtn") || body.querySelector("#agentWeatherBtn2"), "watch_weather", { threshold: 0.4 }, at("agent.watchWeather", "Watch weather"), { mode: "while_open", everySeconds: 3600 });
    setQuick(sheet.querySelector("#agentTodayBtn"), "today_briefing", {}, at("agent.today", "Day briefing"));
    setQuick(sheet.querySelector("#agentBookingBtn"), "watch_trip_event", { eventType: "booking_mismatch" }, at("agent.checkBooking", "Check booking"));
    setQuick(sheet.querySelector("#agentCalendarBtn"), "calendar_update", {}, at("agent.checkCalendar", "Check calendar"));
    setQuick(sheet.querySelector("#agentMemoryBtn"), "memory_proposal", {}, at("agent.suggestMemory", "Suggest memory"));
    setQuick(sheet.querySelector("#agentGroupBtn"), "group_consensus", {}, at("agent.summarizeGroup", "Summarize group"));
    setQuick(sheet.querySelector("#agentDebriefBtn"), "post_trip_debrief", { suggestMemory: true }, at("agent.postTripDebrief", "Trip debrief"));
    body.querySelectorAll("[data-prop-apply]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-prop-apply");
      const p = state.proposals.find((x) => x.id === id); if (!p || state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        await apiFetch(`/api/agent/proposals/${id}/approve`, { method: "POST", body: JSON.stringify({ previewHash: p.previewHash, baseRevisionSeq: p.baseRevisionSeq, idempotencyKey: uid() }) });
        state.busy = false;
        pushAssistantTurn({ kind: "text", tone: "ok", text: at("agent.applied", "Applied.") });
        await reloadTrip();
        await loadAll(false);
      } catch (e) {
        state.busy = false;
        pushAssistantTurn({ kind: "text", tone: "error", text: e.message || at("agent.applyError", "Could not apply") });
        renderSheet();
      }
    }));
    body.querySelectorAll("[data-prop-reject]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-prop-reject"); if (state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        await apiFetch(`/api/agent/proposals/${id}/reject`, { method: "POST", body: JSON.stringify({ reason: at("agent.dismissReason", "Dismissed in Assistant panel") }) });
        state.busy = false;
        pushAssistantTurn({ kind: "text", text: at("agent.dismissed", "Dismissed.") });
        await loadAll(false);
      } catch (e) {
        state.busy = false;
        pushAssistantTurn({ kind: "text", tone: "error", text: e.message || at("agent.dismissError", "Could not dismiss") });
        renderSheet();
      }
    }));
    body.querySelectorAll("[data-prop-undo]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-prop-undo"); if (state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        await apiFetch(`/api/agent/proposals/${id}/undo`, { method: "POST", body: JSON.stringify({ idempotencyKey: uid() }) });
        state.busy = false;
        pushAssistantTurn({ kind: "text", text: at("agent.undone", "Undone.") });
        await reloadTrip(); await loadAll(false);
      } catch (e) {
        state.busy = false;
        pushAssistantTurn({ kind: "text", tone: "error", text: e.message || at("agent.undoError", "Could not undo") });
        renderSheet();
      }
    }));
    body.querySelectorAll("[data-mission-run]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-mission-run"); if (state.busy) return;
      const missionObj = (state.missions || []).find((m) => m.id === id);
      const actionLabel = missionObj && missionObj.kind !== "edit_trip" ? missionDisplayTitle(missionObj) : "";
      state.busy = true; btn.disabled = true; state.briefing = null;
      setMessage(at("agent.working", "Assistant is working…"), "");
      try {
        const res = await apiFetch(`/api/agent/missions/${id}/run`, { method: "POST", body: JSON.stringify({ manualCheck: true }) });
        state.busy = false;
        state.manualCooldown[id] = Date.now() + 30000;
        if (res.status === "proposal_created") { state.tab = "proposals"; setMessage(at("agent.proposalReady", "Proposal ready — review it."), "ok"); }
        else if (res.status === "no_proposal") setMessage(noProposalText(res.reason, actionLabel), "info");
        else if (res.status === "briefing") { state.briefing = res.briefing; state.tab = "proposals"; setMessage(""); }
        else setMessage(at("agent.done", "Done."), "ok");
        await loadAll(false);
        scheduleCooldownTick();
      } catch (e) {
        state.busy = false;
        if (e.code === "manual_check_rate_limited") {
          const retry = Math.max(1, Number((e.details && e.details.retryAfterSec) || 30));
          state.manualCooldown[id] = Date.now() + retry * 1000;
          setMessage(at("agent.manualRateLimited", "Please wait before checking this mission again."), "");
        } else {
          setMessage(e.message || at("agent.requestFailed", "Assistant request failed"), "error");
        }
        state.loading = false;
        renderSheet();
        scheduleCooldownTick();
      }
    }));
    body.querySelectorAll("[data-mission-toggle]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-mission-toggle");
      const nextStatus = btn.getAttribute("data-next-status") || "paused";
      if (state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        await apiFetch(`/api/agent/missions/${id}`, { method: "PATCH", body: JSON.stringify({ status: nextStatus }) });
        state.busy = false;
        setMessage(nextStatus === "paused" ? at("agent.missionPaused", "Mission paused") : at("agent.missionResumed", "Mission resumed"), "ok");
        await loadAll(false);
      } catch (e) {
        state.busy = false;
        setMessage(e.message || at("agent.requestFailed", "Assistant request failed"), "error");
        state.loading = false;
        renderSheet();
      }
    }));
    const newEdit = body.querySelector("#agentNewEditBtn");
    if (newEdit) newEdit.addEventListener("click", () => { state.tab = "proposals"; renderSheet(); const inp = document.getElementById("agentCommandInput"); if (inp) inp.focus(); });
    body.querySelectorAll("[data-mission-delete]").forEach((btn) => btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-mission-delete");
      if (!id || state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        await apiFetch(`/api/agent/missions/${id}`, { method: "DELETE" });
        state.busy = false;
        setMessage(at("agent.missionTaskRemoved", "Task removed."), "ok");
        await loadAll(false);
      } catch (e) {
        state.busy = false;
        setMessage(e.message || at("agent.requestFailed", "Assistant request failed"), "error");
        renderSheet();
      }
    }));
    body.querySelectorAll("[data-mission-tidy]").forEach((btn) => btn.addEventListener("click", async () => {
      const key = btn.getAttribute("data-mission-tidy");
      const group = missionGroups().find((g) => g.key === key);
      if (!group || !group.extras.length || state.busy) return;
      state.busy = true; btn.disabled = true;
      try {
        for (const extra of group.extras) {
          await apiFetch(`/api/agent/missions/${extra.id}`, { method: "DELETE" });
        }
        state.busy = false;
        setMessage(at("agent.extrasRemoved", "Extra copies removed."), "ok");
        await loadAll(false);
      } catch (e) {
        state.busy = false;
        setMessage(e.message || at("agent.requestFailed", "Assistant request failed"), "error");
        renderSheet();
      }
    }));
    body.querySelectorAll("[data-agent-back]").forEach((btn) => btn.addEventListener("click", () => {
      state.tab = "proposals";
      state.message = "";
      renderSheet();
    }));
  }

  function btnDisabled(btn, val) { if (btn) btn.disabled = !!val; }

  function updateDot() {
    const dot = document.getElementById("agentPendingDot");
    const btn = document.getElementById("agentOpenBtn");
    if (!dot || !btn) return;
    const pending = (state.proposals || []).filter((p) => p.status === "pending").length;
    dot.hidden = pending <= 0;
    btn.setAttribute("aria-label", pending > 0 ? at("agent.title", "Assistant") + ` — ${pending} ${pending === 1 ? at("agent.pendingNeedYouOne", "proposal needs you") : at("agent.pendingNeedYou", "proposals need you")}` : at("agent.title", "Assistant"));
  }

  async function refreshProposalDot() {
    if (typeof S === "undefined" || !S || S.phase !== 9 || !S._serverTripId) { updateDot(); return; }
    try {
      const data = await apiFetch(`/api/trips/${S._serverTripId}/agent/proposals?status=pending`);
      state.proposals = data.proposals || [];
      updateDot();
    } catch (_) {}
  }

  async function pollAgentEvents() {
    const tid = state.watchTripId;
    if (!tid) return;
    try {
      const data = await apiFetch(`/api/trips/${encodeURIComponent(tid)}/agent/events?afterSeq=${state.lastSeq}&limit=100`);
      (data.events || []).forEach((evt) => handleAgentEvent(evt));
    } catch (_) {}
  }

  function handleAgentEvent(evt) {
    if (!evt || typeof evt !== "object") return;
    const seq = Number(evt.seq || 0);
    if (seq && seq <= state.lastSeq) return;
    if (seq) state.lastSeq = seq;
    const type = String(evt.type || "");
    const userTyping = ["INPUT", "TEXTAREA", "SELECT"].includes((document.activeElement && document.activeElement.tagName) || "");
    if (type.startsWith("proposal.")) refreshProposalDot();
    const refreshes = type.startsWith("proposal.") || type === "run.done" || type === "mission.updated"
      || type === "shadow.would_notify" || type === "notification.deferred_quiet";
    if (refreshes && state.open && !state.busy && !userTyping) loadAll(false);
  }

  function startEventPolling() {
    if (state.eventPoll) return;
    state.eventPoll = setInterval(pollAgentEvents, 12000);
  }

  function stopEventWatch() {
    if (state.eventSource) { try { state.eventSource.close(); } catch (_) {} state.eventSource = null; }
    if (state.eventPoll) { clearInterval(state.eventPoll); state.eventPoll = null; }
    state.watchTripId = null;
  }

  function startEventWatch(tripId) {
    if (!tripId) return;
    if (state.watchTripId === tripId && (state.eventSource || state.eventPoll)) return;
    stopEventWatch();
    state.watchTripId = tripId;
    state.lastSeq = 0;
    if (typeof EventSource === "undefined") { startEventPolling(); return; }
    try {
      const es = new EventSource(`/api/trips/${encodeURIComponent(tripId)}/agent/events/stream?afterSeq=0`);
      state.eventSource = es;
      const onEvent = (ev) => {
        try { handleAgentEvent(JSON.parse(ev.data)); } catch (_) {}
      };
      EVENT_TYPES.forEach((t) => es.addEventListener(t, onEvent));
      es.onerror = () => { startEventPolling(); };
    } catch (_) { startEventPolling(); }
  }

  async function openSheet() {
    const caps = await capabilities();
    if (!caps || !caps.agentEnabled) return;
    ensureSheet();
    state.opener = document.activeElement;
    state.lastFocus = document.activeElement;
    state.open = true; state.message = ""; state.briefing = null; state.tab = "proposals";
    const overlay = document.getElementById("agentSheetOverlay");
    overlay.hidden = false;
    document.body.classList.add("agent-sheet-open");
    const trigger = document.getElementById("agentOpenBtn");
    if (trigger) trigger.setAttribute("aria-expanded", "true");
    const closeBtn = document.getElementById("agentSheetClose");
    if (closeBtn) closeBtn.focus();
    await loadAll(true);
  }

  function closeSheet() {
    state.open = false;
    const overlay = document.getElementById("agentSheetOverlay");
    if (overlay) overlay.hidden = true;
    document.body.classList.remove("agent-sheet-open");
    const trigger = document.getElementById("agentOpenBtn");
    if (trigger) trigger.setAttribute("aria-expanded", "false");
    const target = trigger || state.opener;
    if (target && typeof target.focus === "function") { try { target.focus(); } catch (_) {} }
  }

  async function refreshAgentShell() {
    const caps = await capabilities();
    const mast = document.querySelector(".trip-masthead");
    const existing = document.getElementById("agentOpenBtn");
    const s = (typeof S !== "undefined") ? S : null;
    const onTrip = !!(s && Number(s.phase) === 9);
    const show = !!(caps && caps.agentEnabled && mast && onTrip);
    if (!show) {
      if (existing) existing.remove();
      mast?.querySelectorAll(".agent-masthead-divider").forEach((el) => el.remove());
      // A sheet opened explicitly from planning (phase <= 8) must survive
      // normal re-renders; close it only when there is no saved trip context.
      const keepOpenFromPlanning = !!(state.open && s && Number(s.phase) <= 8 && s._serverTripId);
      if (state.open && !keepOpenFromPlanning) closeSheet();
      if (!keepOpenFromPlanning) stopEventWatch();
      return;
    }
    if (existing && !mast.contains(existing)) existing.remove();
    if (!document.getElementById("agentOpenBtn")) {
      const sw = mast.querySelector(".trip-mode-switch");
      if (!sw) return;
      const iconSvg = typeof icon === "function" ? icon("sparkles") : "";
      sw.insertAdjacentHTML("afterend", `<span class="agent-masthead-divider" aria-hidden="true"></span><button type="button" id="agentOpenBtn" class="agent-masthead-btn" aria-label="${escHtml(at("agent.open", "Open assistant"))}" aria-haspopup="dialog" aria-controls="agentSheetOverlay" aria-expanded="false" title="${escHtml(at("agent.open", "Open assistant"))}"><span class="agent-masthead-ico" aria-hidden="true">${iconSvg}</span><span class="agent-masthead-label">${escHtml(at("agent.title", "Assistant"))}</span><span class="agent-pending-dot" id="agentPendingDot" hidden></span></button>`);
      document.getElementById("agentOpenBtn").addEventListener("click", openSheet);
    }
    refreshProposalDot();
    if (S._serverTripId) startEventWatch(S._serverTripId);
  }

  function bindBriefForm(root, tid, handlers) {
    const opts = handlers || {};
    const notify = (text, kind) => { if (typeof opts.notify === "function") opts.notify(text || "", kind || ""); };
    const form = root.querySelector("#agentBriefForm");
    const paceSelect = root.querySelector("#agentBriefPace");
    const paceHint = root.querySelector("#agentPaceHint");
    if (paceSelect && paceHint) paceSelect.addEventListener("change", () => {
      const opt = paceSelect.options[paceSelect.selectedIndex];
      if (opt) paceHint.textContent = opt.getAttribute("data-full") || opt.textContent || "";
    });
    const resetBrief = root.querySelector("#agentBriefReset");
    if (resetBrief) resetBrief.addEventListener("click", async () => {
      if (state.busy) return;
      state.busy = true; resetBrief.disabled = true;
      try {
        const res = await apiFetch(`/api/agent/preferences`, { method: "DELETE" });
        state.busy = false; state.brief = (res && res.preferences) || null;
        notify(at("agent.briefReset", "Preferences reset to defaults."), "ok");
        if (typeof opts.after === "function") await opts.after();
      } catch (e) {
        state.busy = false; resetBrief.disabled = false;
        notify(e.message || at("agent.saveBriefError", "Could not save brief"), "error");
      }
    });
    const translateBtn = root.querySelector("#agentTranslateBtn");
    if (translateBtn) translateBtn.addEventListener("click", async () => {
      if (state.busy) return;
      if (!tid) { notify(at("agent.saveFirst", "Open a trip first to translate its text."), "info"); return; }
      state.busy = true; translateBtn.disabled = true;
      notify(at("agent.translating", "Translating…"), "");
      try {
        const language = (typeof getLocale === "function" ? getLocale() : "en");
        await apiFetch(`/api/trips/${tid}/translate`, { method: "POST", body: JSON.stringify({ language: language }) });
        state.busy = false; translateBtn.disabled = false;
        notify(at("agent.translationReady", "Translation proposal ready — review it in Assistant."), "ok");
      } catch (e) {
        state.busy = false; translateBtn.disabled = false;
        const msg = e.code === "translation_unavailable"
          ? at("agent.translationUnavailable", "Translation needs a model key. Add one in Settings → Quick Planning.")
          : (e.message || at("agent.requestFailed", "Assistant request failed"));
        notify(msg, "info");
      }
    });
    const savePreferences = async () => {
      if (state.busy) return;
      const payload = {
        goal: (root.querySelector("#agentBriefGoal") || {}).value || "",
        pace: (root.querySelector("#agentBriefPace") || {}).value || "balanced",
        walkingLimitKmPerDay: Number((root.querySelector("#agentBriefWalking") || {}).value || 6),
        quietHours: {
          timezone: String((root.querySelector("#agentBriefTz") || {}).value || "UTC").trim() || "UTC",
          start: (root.querySelector("#agentBriefQuietStart") || {}).value || "22:00",
          end: (root.querySelector("#agentBriefQuietEnd") || {}).value || "07:00",
        },
      };
      state.busy = true; notify(at("agent.saving", "Saving…"), "");
      try {
        const res = await apiFetch(`/api/agent/preferences`, { method: "PUT", body: JSON.stringify(payload) });
        state.busy = false; state.brief = (res && res.preferences) || state.brief;
        notify(at("agent.briefSaved", "Preferences saved."), "ok");
      } catch (e) {
        state.busy = false;
        notify(e.message || at("agent.saveBriefError", "Could not save preferences"), "error");
      }
    };
    if (form) {
      form.addEventListener("submit", (ev) => { ev.preventDefault(); savePreferences(); });
      form.addEventListener("change", (ev) => {
        if (ev.target && ev.target.matches && ev.target.matches("#agentBriefGoal,#agentBriefPace,#agentBriefWalking,#agentBriefQuietStart,#agentBriefQuietEnd")) savePreferences();
      });
    }
  }

  async function mountAssistantSettingsPane() {
    const host = document.getElementById("settingsAssistantHost");
    if (!host) return;
    const setStatus = (text, kind) => {
      const el = document.getElementById("settingsAssistantStatus");
      if (!el) return;
      el.hidden = !text;
      el.textContent = text || "";
      el.className = "muted settings-test-result" + (kind ? " is-" + kind : "");
    };
    host.innerHTML = `<div class="agent-loading"><span class="spinner small"></span> ${escHtml(at("agent.loading", "Loading…"))}</div>`;
    const tid = (typeof S !== "undefined" && S && S._serverTripId) ? S._serverTripId : null;
    if (tid) state.tripId = tid;
    try {
      const res = await apiFetch(`/api/agent/preferences`);
      state.brief = res.preferences || null;
      host.innerHTML = renderBrief({ showTranslate: !!tid });
      bindBriefForm(host, tid, {
        notify: setStatus,
        after: () => mountAssistantSettingsPane(),
      });
    } catch (e) {
      host.innerHTML = `<div class="agent-empty">${escHtml(e.message || at("agent.loadError", "Could not load assistant preferences"))}</div>`;
    }
  }

  window.mountAssistantSettingsPane = mountAssistantSettingsPane;
  window.tripwiseAgentCapabilities = capabilities;
  window.openAgentSheet = openSheet;
  window.closeAgentSheet = closeSheet;
  window.refreshAgentShell = refreshAgentShell;
  window.stopAgentEventWatch = stopEventWatch;
})();
