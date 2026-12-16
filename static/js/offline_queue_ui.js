/* ── TW 4.0 offline local queue: pending/synced/failed + idempotent replay ── */
(function () {
  const KEY = "tw_offline_queue_v1";
  const MAX_PER_TRIP = 100;
  const STATUSES = ["pending", "synced", "failed"];

  function at(key, fallback) {
    try {
      if (typeof i18nT === "function") {
        const v = i18nT(key, fallback);
        if (v && v !== key) return v;
      }
    } catch (_) {}
    return fallback;
  }
  function escH(v) {
    return typeof esc === "function" ? esc(String(v == null ? "" : v))
      : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function readAll() {
    try {
      const raw = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(raw) ? raw.filter((x) => x && typeof x === "object" && x.id && x.tripId) : [];
    } catch (_) { return []; }
  }
  function writeAll(items) {
    try { localStorage.setItem(KEY, JSON.stringify(items.slice(-500))); } catch (_) {}
  }
  function newId() {
    try { if (window.crypto && crypto.randomUUID) return "q-" + crypto.randomUUID(); } catch (_) {}
    return "q-" + Date.now() + "-" + Math.random().toString(36).slice(2, 10);
  }
  function atTypeLabel(type) {
    const fallback = { transit_note: "Day transit note", note: "Day transit note",
      expense_draft: "Expense draft", watch_dismiss: "Alert dismissal" }[type] || type;
    return at("offlineQueue.type." + type, fallback);
  }

  const OfflineQueue = {
    list(tripId) {
      return readAll().filter((x) => x.tripId === tripId).sort((a, b) => String(a.createdAt || "").localeCompare(String(b.createdAt || "")));
    },
    pendingCount(tripId) {
      return this.list(tripId).filter((x) => x.status === "pending" || x.status === "failed").length;
    },
    enqueue(tripId, type, payload) {
      if (!tripId) return null;
      if (!["transit_note", "note", "expense_draft", "watch_dismiss"].includes(type)) return null;
      const item = {
        id: newId(), tripId, type, payload: payload || {},
        createdAt: new Date().toISOString(), status: "pending", error: null,
      };
      let all = readAll();
      const mine = all.filter((x) => x.tripId === tripId);
      if (mine.length >= MAX_PER_TRIP) {
        const drop = new Set(mine.slice(0, mine.length - MAX_PER_TRIP + 1).map((x) => x.id));
        all = all.filter((x) => !drop.has(x.id));
      }
      all.push(item);
      writeAll(all);
      return item;
    },
    remove(tripId, id) {
      writeAll(readAll().filter((x) => !(x.tripId === tripId && x.id === id)));
    },
    clearSynced(tripId) {
      writeAll(readAll().filter((x) => !(x.tripId === tripId && x.status === "synced")));
    },
    async replay(tripId) {
      const all = readAll();
      const toSend = all.filter((x) => x.tripId === tripId && (x.status === "pending" || x.status === "failed"))
        .sort((a, b) => String(a.createdAt || "").localeCompare(String(b.createdAt || "")));
      if (!toSend.length) return { counts: { synced: 0, duplicate: 0, failed: 0 }, results: [] };
      const res = await fetch(`/api/trips/${encodeURIComponent(tripId)}/offline-queue/replay`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: toSend.slice(0, 100).map((x) => ({ id: x.id, type: x.type, payload: x.payload, createdAt: x.createdAt })),
        }),
      });
      let data = null;
      try { data = await res.json(); } catch (_) { data = null; }
      if (!res.ok) {
        const e = (data && data.error) || {};
        const err = new Error(e.message || "Replay failed");
        err.code = e.code || ("http_" + res.status);
        throw err;
      }
      const byId = {};
      (data.results || []).forEach((r) => { if (r && r.id) byId[r.id] = r; });
      const updated = readAll().map((x) => {
        if (x.tripId !== tripId) return x;
        const r = byId[x.id];
        if (!r) return x;
        if (r.status === "synced") return Object.assign({}, x, { status: "synced", error: null, duplicate: !!r.duplicate });
        return Object.assign({}, x, { status: "failed", error: (r.error && r.error.message) || at("offlineQueue.failed", "Failed") });
      });
      writeAll(updated);
      return data;
    },
  };
  window.OfflineQueue = OfflineQueue;

  function summaryFor(item) {
    const p = item.payload || {};
    if (item.type === "transit_note" || item.type === "note") {
      return `${at("offlineQueue.day", "Day")} ${Number(p.dayIndex || 0) + 1}: ${p.note || ""}`.slice(0, 160);
    }
    if (item.type === "expense_draft") {
      return p.text ? String(p.text).slice(0, 160)
        : `${p.amount != null ? p.amount : ""} ${p.currency || ""} ${p.note || ""}`.trim().slice(0, 160);
    }
    if (item.type === "watch_dismiss") return `Event ${p.eventId || ""}`;
    return item.type || "";
  }

  async function renderOfflineQueue(message, kind) {
    const el = document.getElementById("offlineQueueContent");
    if (!el) return;
    const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
    if (!tripId) {
      el.innerHTML = `<div class="muted" style="padding:10px 0">${escH(at("agent.saveFirst", "Save or open a trip first."))}</div>`;
      return;
    }
    const items = OfflineQueue.list(tripId);
    const pending = items.filter((x) => x.status === "pending" || x.status === "failed").length;
    const syncedCount = items.filter((x) => x.status === "synced").length;
    const rows = items.slice().reverse().map((item) => {
      const status = STATUSES.includes(item.status) ? item.status : "pending";
      const statusLabel = at("offlineQueue.status." + status, status);
      return `<div class="offline-queue-row is-${escH(status)}" data-queue-id="${escH(item.id)}">
        <div class="offline-queue-main">
          <strong>${escH(atTypeLabel(item.type))}</strong>
          <span class="offline-queue-status">${escH(statusLabel)}</span>
          <div class="muted">${escH(summaryFor(item))}</div>
          ${item.error ? `<div class="offline-queue-error">${escH(item.error)}</div>` : ""}
        </div>
        <button type="button" class="lock-btn" title="${escH(at("offlineQueue.remove", "Remove"))}" aria-label="${escH(at("offlineQueue.remove", "Remove"))}" onclick="removeOfflineQueueItem('${escH(item.id)}')">&times;</button>
      </div>`;
    }).join("");
    el.innerHTML = `<div class="offline-queue-toolbar">
        <span class="muted">${escH(at("offlineQueue.pendingCount", "Pending"))}: <strong>${pending}</strong> · ${escH(at("offlineQueue.syncedCount", "Synced"))}: <strong>${syncedCount}</strong></span>
        <div class="offline-queue-actions">
          <button type="button" class="btn small primary" id="offlineQueueReplayBtn" ${pending ? "" : "disabled"} onclick="replayOfflineQueue()">${escH(at("offlineQueue.replay", "Replay pending"))}</button>
          <button type="button" class="btn small secondary" id="offlineQueueClearBtn" ${syncedCount ? "" : "disabled"} onclick="clearSyncedOfflineQueue()">${escH(at("offlineQueue.clearSynced", "Clear synced"))}</button>
        </div>
      </div>
      <div class="muted offline-queue-note">${escH(at("offlineQueue.note", "Stored only on this device. External actions (booking, payment, messages, approvals) are never queued."))}</div>
      ${message ? `<div class="offline-queue-msg${kind ? " is-" + escH(kind) : ""}" role="status">${escH(message)}</div>` : ""}
      ${rows ? `<div class="offline-queue-list">${rows}</div>` : `<div class="empty-state small" style="padding:16px">${escH(at("offlineQueue.empty", "No offline items queued for this trip."))}</div>`}`;
  }

  window.openOfflineQueueModal = function () {
    if (typeof openModal === "function") openModal("offlineQueueModal");
    renderOfflineQueue();
    if (navigator.onLine !== false) {
      const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
      if (tripId && OfflineQueue.pendingCount(tripId) > 0) {
        OfflineQueue.replay(tripId).then(() => renderOfflineQueue()).catch(() => {});
      }
    }
  };
  window.closeOfflineQueueModal = function () { if (typeof closeModal === "function") closeModal("offlineQueueModal"); };
  window.replayOfflineQueue = async function () {
    const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
    if (!tripId) return;
    try {
      if (navigator.onLine === false) {
        await renderOfflineQueue(at("offlineQueue.stillOffline", "Still offline — items stay queued on this device."), "error");
        return;
      }
      const data = await OfflineQueue.replay(tripId);
      const c = (data && data.counts) || {};
      await renderOfflineQueue(at("offlineQueue.replayDone", "Replay finished"), c.failed ? "error" : "ok");
      try {
        const msg = at("offlineQueue.replayed", "Offline queue replayed");
        if (typeof showToast === "function") showToast(`${msg}: ${c.synced || 0} / ${c.failed || 0}`);
      } catch (_) {}
    } catch (e) {
      await renderOfflineQueue(e.message || at("offlineQueue.replayFailed", "Could not replay the offline queue."), "error");
    }
  };
  window.removeOfflineQueueItem = function (id) {
    const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
    if (!tripId) return;
    OfflineQueue.remove(tripId, id);
    renderOfflineQueue();
  };
  window.clearSyncedOfflineQueue = function () {
    const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
    if (!tripId) return;
    OfflineQueue.clearSynced(tripId);
    renderOfflineQueue();
  };
  window.addEventListener("online", () => {
    try {
      const tripId = (typeof S !== "undefined" && S) ? S._serverTripId : null;
      if (!tripId || OfflineQueue.pendingCount(tripId) <= 0) return;
      OfflineQueue.replay(tripId).then((data) => {
        const c = (data && data.counts) || {};
        if (typeof showToast === "function" && (c.synced || c.failed)) {
          showToast(`${at("offlineQueue.autoSynced", "Offline queue synced")}: ${c.synced || 0}`);
        }
        const modalEl = document.getElementById("offlineQueueModal");
        if (modalEl && modalEl.style.display === "flex") renderOfflineQueue();
      }).catch(() => {});
    } catch (_) {}
  });
})();
