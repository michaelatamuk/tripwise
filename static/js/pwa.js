/* ── PWA registration + offline banner ────────────────────────────── */
(function () {
  function ensureBanner() {
    let el = document.getElementById('offlineBanner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'offlineBanner';
      el.className = 'offline-banner';
      el.setAttribute('role', 'status');
      el.setAttribute('data-testid', 'offline-banner');
      el.innerHTML = '<strong>You\'re offline.</strong> Showing your last opened trip and cached pages — open your downloaded Offline Trip Pack for the full itinerary.';
      document.body.prepend(el);
    }
    return el;
  }
  function sync() {
    const el = ensureBanner();
    const off = typeof navigator !== 'undefined' && navigator.onLine === false;
    el.hidden = !off;
    if (off) el.classList.add('show'); else el.classList.remove('show');
  }
  window.addEventListener('online', sync);
  window.addEventListener('offline', sync);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync); else sync();
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () { /* PWA optional on http or unsupported */ });
    });
  }
})();
