/* ── Trip Health Score ─────────────────────────────────────────────────────
   The single health number on View trip comes from the same deterministic
   Trip check (checker.score_findings) used by Work on trip → Check trip.
   The old client-only budget/activity heuristic stays only as an immediate
   fallback while the JSON review request is in flight. */
function _computeHealthScore(){
  const b=computeBudget();
  const spent=b.total, bgt=b.budget;
  let budgetPts=0;
  if(bgt>0){
    const ratio=spent/bgt;
    if(ratio<=0.7) budgetPts=30;
    else if(ratio<=0.9) budgetPts=25;
    else if(ratio<=1.0) budgetPts=20;
    else if(ratio<=1.1) budgetPts=10;
    else budgetPts=0;
  }
  const hsel=window.TripStore?TripStore.getSelections():{attractions:S.selectedAttractions};
  const hres=window.TripStore?TripStore.getResults():{attractions:S.attractions};
  const numActs=(hsel.attractions||[]).length;
  const actTypes=new Set((hsel.attractions||[]).map(i=>hres.attractions[i]?.type).filter(Boolean));
  const actPts=Math.min(25, numActs*5 + actTypes.size*3);
  let durPts=0;
  const nd=b.days;
  if(nd>=4&&nd<=12) durPts=20;
  else if(nd>=3&&nd<=14) durPts=15;
  else if(nd>=2&&nd<=20) durPts=8;
  else if(nd>0) durPts=4;
  let wxPts=12;
  const w=S.weather;
  if(w&&w.days&&w.days.length>0){
    const avg=w.days.reduce((s,d)=>s+(d.maxTemp+d.minTemp)/2,0)/w.days.length;
    const rainDays=w.days.filter(d=>d.precip>30).length;
    const rainRatio=rainDays/w.days.length;
    const tempScore=avg>=18&&avg<=28?25:avg>=12&&avg<=32?18:avg>=5&&avg<=36?10:5;
    const rainScore=rainRatio<0.2?0:rainRatio<0.4?-5:rainRatio<0.6?-10:-15;
    wxPts=Math.max(0,tempScore+rainScore);
  }
  const total=Math.min(100,budgetPts+actPts+durPts+wxPts);
  return {total,budgetPts,actPts,durPts,wxPts,budget:bgt,spent,numActs,actTypes:actTypes.size,days:nd,fallback:true};
}

function _healthScoreColor(total){
  if(total>=80) return "var(--accent2)";
  if(total>=60) return "var(--gold)";
  if(total>=40) return "#F4A261";
  return "var(--danger)";
}

/* Find the live Check trip number and its lane findings once available. */
function _healthReviewModel(){
  const r = S && S._tripReview;
  if (!r || typeof r.scoreBefore !== "number") return null;
  const findings = Array.isArray(r.findings) ? r.findings : [];
  const lanes = r.lanes || {};
  const laneKeys = [
    ["budget", "Budget", "wallet"],
    ["logistics", "Logistics", "clock"],
    ["weather", "Weather", "sun"],
    ["fit", "Fit", "users"],
    ["evidence", "Evidence", "info"],
  ];
  const TH = (k, d) => typeof i18nT === "function" ? i18nT(k, d) : d;
  const rows = laneKeys.map(([key, label, ico]) => {
    const items = (lanes[key] || findings.filter(f => f.lane === key));
    const blockers = items.filter(f => f.severity === "blocker").length;
    const warnings = items.filter(f => f.severity === "warning").length;
    const infos = items.filter(f => f.severity !== "blocker" && f.severity !== "warning").length;
    let status = TH("health.state.clear", "Clear");
    if (blockers) status = TH("health.state.blockers", "Blockers: {n}").replace("{n}", String(blockers));
    else if (warnings) status = TH("health.state.warnings", "Warnings: {n}").replace("{n}", String(warnings));
    else if (infos) status = TH("health.state.notes", "Notes: {n}").replace("{n}", String(infos));
    const labelTx = TH("health.lane." + key, label);
    return { key, label: labelTx, ico, blockers, warnings, infos, items, status };
  });
  return { score: Math.max(0, Math.min(100, Math.round(r.scoreBefore))), rows, findings };
}

function renderSummaryHealthAlerts(){
  const m = _healthReviewModel();
  if (!m) return "";
  const important = m.findings.filter(f => f.severity === "blocker" || f.severity === "warning");
  if (!important.length) return "";
  const SEV = { blocker: "Blocker", warning: "Warning" };
  const ordered = important.slice().sort((a, b) => {
    const rank = f => (f.severity === "blocker" ? 0 : 1);
    return rank(a) - rank(b);
  });
  const rows = ordered.slice(0, 3).map(f => `<div class="summary-health-alert sev-${esc(f.severity || "warning")}" data-finding-id="${esc(f.id || '')}">
    <span class="summary-health-sev">${esc(SEV[f.severity] || f.severity)}</span>
    <span class="summary-health-alert-text">${esc(f.title || f.detail || "")}</span>
  </div>`).join("");
  const more = important.length > 3 ? `<span class="summary-health-more">+${important.length - 3}</span>` : "";
  const blockers = important.filter(f => f.severity === "blocker").length;
  const warnings = important.filter(f => f.severity === "warning").length;
  const counts = [blockers ? `${blockers} blocker${blockers === 1 ? "" : "s"}` : "", warnings ? `${warnings} warning${warnings === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ");
  return `<section class="card summary-health-alert-card" data-testid="summary-health-alerts" aria-label="${esc(typeof i18nT === "function" ? i18nT("summary.tripAlerts", "Trip check alerts") : "Trip check alerts")}">
    <div class="summary-health-alert-head">
      <strong>${icon("warning")} ${esc(typeof i18nT === "function" ? i18nT("summary.tripAlerts", "Trip check alerts") : "Trip check alerts")}<span class="summary-health-counts">${esc(counts)}</span></strong>
      <button type="button" class="btn small" id="summaryOpenCheckBtn" onclick="openSummaryCheck()">${esc(typeof i18nT === "function" ? i18nT("summary.openCheck", "Review in Check trip") : "Review in Check trip")}</button>
    </div>
    <div class="summary-health-alert-rows">${rows}</div>
    ${more}
  </section>`;
}
function renderSummaryGlance(){
  const tx=(k,d)=>typeof i18nT==="function"?i18nT(k,d):d;
  const b=(typeof computeBudget==="function")?computeBudget():null;
  const m=_healthReviewModel();
  let healthValue="", healthSub="", healthCls="ok";
  if(m){
    const blockers=(m.findings||[]).filter(f=>f.severity==="blocker").length;
    const warnings=(m.findings||[]).filter(f=>f.severity==="warning").length;
    if(blockers){
      healthValue = blockers===1 ? tx("summary.oneBlocker","1 blocker") : blockers + " " + tx("summary.blockers","blockers");
      healthSub = warnings ? (warnings===1 ? tx("summary.oneWarning","1 warning") : warnings + " " + tx("summary.warnings","warnings")) : tx("summary.tapReview","Tap to review");
      healthCls="danger";
    } else if(warnings){
      healthValue = warnings===1 ? tx("summary.oneWarning","1 warning") : warnings + " " + tx("summary.warnings","warnings");
      healthSub = tx("summary.tapReview","Tap to review");
      healthCls="warn";
    } else {
      healthValue = tx("summary.glanceClear","No issues");
      healthSub = tx("summary.glanceNoBlockers","No blockers or warnings");
      healthCls="ok";
    }
  } else if(typeof _computeHealthScore==="function"){
    healthValue = tx("summary.glanceClear","No issues");
    healthSub = tx("summary.tapReview","Tap to review");
  }
  let budgetValue="", budgetSub="";
  if(b && b.budget){
    budgetValue = fmtMoney(b.total);
    if(b.remaining>=0) budgetSub = `${tx("of","of")} ${fmtMoney(b.budget)} \u00b7 ${fmtMoney(b.remaining)} ${tx("ctx.left","left")}`;
    else budgetSub = `${tx("of","of")} ${fmtMoney(b.budget)} \u00b7 ${fmtMoney(b.over)} ${tx("rail.overBudget","over budget")}`;
  }
  if(!healthValue && !budgetValue) return "";
  return `<div class="summary-glance" data-testid="summary-glance">
    <button type="button" class="glance-tile glance-health is-${healthCls}" onclick="openSummaryCheck()">
      <span class="glance-label">${icon("heart")} ${esc(tx("summary.glanceTripCheck","Trip check"))}</span>
      <strong class="glance-value">${esc(healthValue)}</strong>
      <span class="glance-sub">${esc(healthSub || tx("summary.tapReview","Tap to review"))}</span>
    </button>
    ${budgetValue?`<a class="glance-tile glance-budget" href="#sm-budget">
      <span class="glance-label">${icon("wallet")} ${esc(tx("summary.glanceBudget","Estimated cost"))}</span>
      <strong class="glance-value">${esc(budgetValue)}</strong>
      <span class="glance-sub">${esc(budgetSub)}</span>
    </a>`:""}
  </div>`;
}
function openSummaryCheck(){
  if (typeof setEditTool === "function") setEditTool("check", { focus: true });
}
window.openSummaryCheck = openSummaryCheck;

function renderTripHealthScore(){
  const m = _healthReviewModel();
  const h = m ? null : _computeHealthScore();
  const total = m ? m.score : h.total;
  const color = _healthScoreColor(total);
  const T = (k, d) => typeof i18nT === "function" ? i18nT(k, d) : d;
  const t = T;
  const label = total >= 80 ? T("health.rating.excellent", "Excellent") : total >= 60 ? T("health.rating.good", "Good") : total >= 40 ? T("health.rating.fair", "Fair") : T("health.rating.needsAttention", "Needs attention");
  let rowsHtml = "";
  if (m) {
    rowsHtml = m.rows.map(r => {
      const stateCls = r.blockers ? "danger" : (r.warnings ? "warn" : (r.infos ? "info" : "ok"));
      const itemText = r.items.slice(0, 2).map(f => f.title || f.detail || "").filter(Boolean).join(" · ");
      return `<div class="health-row health-lane is-${stateCls}" data-health-lane="${esc(r.key)}">
        <div class="health-row-top">
          <span class="health-row-name">${icon(r.ico)} ${esc(r.label)}</span>
          <span class="health-lane-state">${esc(r.status)}</span>
        </div>
        ${itemText ? `<div class="health-row-hint">${esc(itemText)}</div>` : `<div class="health-row-hint">${esc(T("summary.healthClear", "No issues in this check"))}</div>`}
      </div>`;
    }).join("");
  } else {
    const {budgetPts,actPts,durPts,wxPts,budget:bgt,spent,numActs,actTypes,days:nd} = h;
    const spentPct = bgt > 0 ? Math.round(spent / bgt * 100) : 0;
    const row = (ico, name, pts, max, hint) => {
      const col = _ptsColor(pts, max);
      return `<div class="health-row">
      <div class="health-row-top">
        <span class="health-row-name">${icon(ico)} ${name}</span>
        <span class="health-bar-track"><span class="health-bar-fill" style="width:${Math.round(pts/max*100)}%;background:${col}"></span></span>
        <span class="health-row-pts" style="color:${col}">${pts}/${max}</span>
      </div>
      <div class="health-row-hint">${hint}</div>
    </div>`;
    };
    rowsHtml = `
      ${row("wallet", T("health.lane.budget", "Budget"), budgetPts, 30, bgt > 0 ? T("health.fallback.budgetHint", "All-in estimate is {pct}% of your budget — under 90% leaves a comfortable buffer").replace("{pct}", String(spentPct)) : T("health.fallback.noBudget", "No budget entered"))}
      ${row("ticket", T("health.fallback.activities", "Activities"), actPts, 25, numActs > 0 ? T("health.fallback.activitiesHint", "Attractions: {a} · types: {t}").replace("{a}", String(numActs)).replace("{t}", String(actTypes)) : T("health.fallback.noAttractions", "No attractions selected"))}
      ${row("calendar", T("health.fallback.duration", "Duration"), durPts, 20, nd > 0 ? T("health.fallback.durationHint", "Days: {d} · nights: {n} — 4–12 days is the sweet spot").replace("{d}", String(nd)).replace("{n}", String(Math.max(0, nd - 1))) : T("health.fallback.noDates", "No dates set"))}
      ${row("sun", T("health.lane.weather", "Weather"), wxPts, 25, S.weather ? T("health.fallback.weatherHint", "Average temperature and rain for your travel dates (ideal: 18–28°C, low rain)") : T("health.fallback.weatherPending", "Weather not loaded yet"))}`;
  }
  const sourceNote = m
    ? T("summary.healthSource", "Same score as Work on trip → Check trip (deterministic checks).")
    : T("summary.healthDraft", "Draft estimate — save the trip to run Check trip.");
  const btn = m ? `<button type="button" class="btn small" id="healthOpenCheckBtn" onclick="openSummaryCheck()">${esc(T("summary.openCheck", "Review in Check trip"))}</button>` : "";
  const healthClean = !!(m && !(m.findings||[]).some(f => f.severity === "blocker" || f.severity === "warning"));
  return `<section class="card health-card" data-health-clean="${healthClean ? "true" : "false"}" aria-labelledby="healthTitle">
    <h3 class="section-title" id="healthTitle">${icon("heart")} ${esc(t("summary.tripHealth", "Trip health"))}</h3>
    <div class="health-top">
      <div class="health-ring" style="background:conic-gradient(${color} ${total * 3.6}deg,var(--border) 0deg)">
        <div class="health-ring-inner"><span class="health-num" style="color:${color}">${total}</span><span class="health-outof">/100</span></div>
      </div>
      <div>
        <div class="health-label" style="color:${color}">${esc(label)}</div>
        <div class="muted health-sub">${esc(sourceNote)}</div>
      </div>
    </div>
    <div class="health-rows">${rowsHtml}</div>
    ${btn ? `<div class="health-actions">${btn}</div>` : ""}
  </section>`;
}
function _ptsColor(pts,max){
  const r=max>0?pts/max:0;
  if(r>=0.8) return "var(--accent2)";
  if(r>=0.5) return "var(--gold)";
  return "var(--accent)";
}

function _syncSummaryHealth(){
  const card = document.querySelector(".health-card");
  if (card) {
    const wrap = document.createElement("div");
    wrap.innerHTML = renderTripHealthScore();
    if (wrap.firstElementChild) card.replaceWith(wrap.firstElementChild);
  }
  const host = document.getElementById("summaryHealthAlerts");
  if (host) host.innerHTML = renderSummaryHealthAlerts();
  const glance = document.getElementById("summaryGlance");
  if (glance && typeof renderSummaryGlance === "function") glance.innerHTML = renderSummaryGlance();
}

async function _refreshTripHealth(force){
  if (!S || S.phase !== 9 || typeof window.TripLibrary === "undefined") return;
  if (S._tripHealthBusy) return;
  if (!force && S._tripReview && S._tripReviewKey === _tripHealthKey()) return;
  /* Read-only: never save a draft just to render the health score. */
  const tripId = S._serverTripId;
  if (!tripId) return;
  S._tripHealthBusy = true;
  try {
    const mode = S.serverMode === "sample" ? "sample" : "auto";
    const res = await fetch("/api/travel/review", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tripId, mode }),
    });
    if (!res.ok) throw new Error("review unavailable");
    const review = await res.json();
    if (S.phase !== 9) return;
    S._tripReview = review;
    S._tripReviewKey = _tripHealthKey();
    _syncSummaryHealth();
  } catch (_) {
    /* Keep the local fallback score if the local library is unavailable. */
  } finally {
    S._tripHealthBusy = false;
  }
}
function _tripHealthKey(){
  const it = S && S.itinerary ? (S.itinerary.days || []).length + ":" + ((S.itinerary.days || [])[0] ? (S.itinerary.days[0].items || []).length : 0) : "";
  return `${S && S._serverTripId || "local"}:${S && S._serverRevisionSeq || 0}:${it}`;
}
function _invalidateTripHealth(){ if (S) { S._tripReview = null; S._tripReviewKey = ""; } }
window._refreshTripHealth = _refreshTripHealth;
window._invalidateTripHealth = _invalidateTripHealth;
window.renderSummaryHealthAlerts = renderSummaryHealthAlerts;
window.renderSummaryGlance = renderSummaryGlance;
window._syncSummaryHealth = _syncSummaryHealth;
