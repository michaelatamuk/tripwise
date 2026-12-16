/* P6-5 local user feedback capture */
(function () {
  function _esc(s) { const v = String(s == null ? "" : s); return typeof esc === "function" ? esc(v) : v.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function _t(k, d) { return typeof i18nT === "function" ? i18nT(k, d) : d; }
  function _ui() {
    if (!S._feedbackUI) S._feedbackUI = { rating: "", message: "", result: "", error: "", busy: false, summary: null };
    return S._feedbackUI;
  }
  function _render() {
    const el = document.getElementById("feedbackContent");
    if (!el) return;
    const u = _ui();
    const active = (r) => u.rating === r ? " active" : "";
    el.innerHTML = `<p class="muted" style="font-size:12.5px;line-height:1.5;margin:0">${_esc(_t("feedback.prompt", "How useful was this trip or section?"))}</p>
      <div class="feedback-rating" role="group" aria-label="Feedback rating" style="display:flex;gap:8px;flex-wrap:wrap;margin:10px 0">
        <button type="button" class="btn small${active("useful")}" id="feedbackUsefulBtn" data-testid="feedback-useful" aria-pressed="${u.rating === "useful"}" onclick="setFeedbackRating('useful')">👍 ${_esc(_t("feedback.useful", "Useful"))}</button>
        <button type="button" class="btn small${active("not_useful")}" id="feedbackNotUsefulBtn" data-testid="feedback-not-useful" aria-pressed="${u.rating === "not_useful"}" onclick="setFeedbackRating('not_useful')">👎 ${_esc(_t("feedback.not_useful", "Not useful"))}</button>
      </div>
      <textarea id="feedbackMessage" rows="4" maxlength="2000" style="width:100%;box-sizing:border-box" placeholder="${_esc(_t("feedback.commentPh", "What worked or what should be better? (optional)"))}" aria-label="Feedback comment">${_esc(u.message || "")}</textarea>
      <div class="settings-data-actions" style="margin-top:8px">
        <button type="button" class="btn small primary" id="feedbackSendBtn" data-testid="feedback-send" onclick="sendFeedback()" ${u.busy ? "disabled" : ""}>${_esc(_t("feedback.send", "Save feedback"))}</button>
      </div>
      <div id="feedbackResult" class="muted settings-test-result" data-testid="feedback-result">${_esc(u.error || u.result || "")}</div>
      <div class="muted" style="font-size:11.5px;line-height:1.45;margin-top:8px">${_esc(_t("feedback.note", "Feedback is stored locally on this device and is not sent anywhere."))}</div>`;
  }
  function openFeedbackModal() {
    const u = _ui();
    u.error = ""; u.result = ""; u.busy = false;
    openModal("feedbackModal");
    _render();
  }
  function closeFeedbackModal() { closeModal("feedbackModal"); }
  function setFeedbackRating(r) {
    const u = _ui();
    u.rating = (r === "not_useful") ? "not_useful" : "useful";
    const ta = document.getElementById("feedbackMessage"); if (ta) u.message = ta.value;
    u.error = ""; u.result = "";
    _render();
  }
  async function sendFeedback() {
    const u = _ui();
    if (u.busy) return;
    const ta = document.getElementById("feedbackMessage"); if (ta) u.message = ta.value;
    if (!u.rating) { u.error = _t("feedback.pickRating", "Choose Useful or Not useful first."); _render(); return; }
    u.busy = true; u.error = ""; u.result = ""; _render();
    try {
      const tripId = S._serverTripId || (Array.isArray(S._serverTrips) && S._serverTrips[0] && S._serverTrips[0].id) || null;
      const res = await window.TripLibrary.api("/feedback", {
        method: "POST",
        body: JSON.stringify({ tripId, rating: u.rating, message: u.message || "", area: "trip_tools", context: { phase: S.phase } }),
      });
      u.summary = res && res.summary ? res.summary : null;
      u.busy = false; u.rating = ""; u.message = "";
      u.result = _t("feedback.thanks", "Thanks! Feedback saved on this device only.");
      if (u.summary && u.summary.total) u.result += ` (${u.summary.total} saved locally)`;
      if (typeof showToast === "function") showToast("Thanks for your feedback");
      _render();
    } catch (e) {
      u.busy = false; u.error = (e && e.message) || "Could not save feedback";
      _render();
    }
  }
  window.openFeedbackModal = openFeedbackModal;
  window.closeFeedbackModal = closeFeedbackModal;
  window.setFeedbackRating = setFeedbackRating;
  window.sendFeedback = sendFeedback;
})();
