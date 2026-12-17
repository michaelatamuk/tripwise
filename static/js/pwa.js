/* PWA: offline banner, install prompt, update prompt, service worker registration */
(function () {
  let deferredPrompt = null;
  let reloadPending = false;

  function ensureBanner() {
    let el = document.getElementById('offlineBanner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'offlineBanner';
      el.className = 'offline-banner';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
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

  function showUpdateBanner() {
    if (document.getElementById('pwaUpdateBanner')) return;
    const el = document.createElement('div');
    el.id = 'pwaUpdateBanner';
    el.className = 'update-banner';
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
    el.setAttribute('data-testid', 'pwa-update-banner');
    el.innerHTML = '<span><strong>A new version of TripWise is ready.</strong> Refresh to load the latest version — your saved trips stay on this device.</span><button type="button" class="btn small" id="pwaUpdateReloadBtn" onclick="reloadToUpdate()">Refresh</button>';
    document.body.prepend(el);
  }

  function reloadToUpdate() {
    const btn = document.getElementById('pwaUpdateReloadBtn');
    if (btn) { btn.disabled = true; btn.textContent = 'Refreshing…'; }
    reloadPending = true;
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.getRegistration().then(function (reg) {
        const waiting = reg && reg.waiting;
        if (waiting) waiting.postMessage({ type: 'SKIP_WAITING' });
        else window.location.reload();
      }).catch(function () { window.location.reload(); });
      setTimeout(function () { if (reloadPending) window.location.reload(); }, 1800);
    } else {
      window.location.reload();
    }
  }

  function showInstallButton(show) {
    const btn = document.getElementById('pwaInstallBtn');
    if (btn) btn.hidden = !show;
  }

  async function installTripWiseApp() {
    if (!deferredPrompt) {
      if (typeof showToast === 'function') showToast('Use your browser menu: Install app / Add to Home Screen');
      return;
    }
    const promptEvent = deferredPrompt;
    deferredPrompt = null;
    try {
      promptEvent.prompt();
      const choice = await promptEvent.userChoice.catch(function () { return null; });
      if (choice && choice.outcome === 'accepted' && typeof showToast === 'function') showToast('TripWise installed');
    } catch (_) { /* user dismissed or browser refused */ }
    showInstallButton(false);
  }

  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault();
    deferredPrompt = e;
    showInstallButton(true);
  });
  window.addEventListener('appinstalled', function () {
    deferredPrompt = null;
    showInstallButton(false);
    if (typeof showToast === 'function') showToast('TripWise installed');
  });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync); else sync();

  const _hadSwController = ('serviceWorker' in navigator) && !!navigator.serviceWorker.controller;
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).then(function (reg) {
        if (reg.waiting && navigator.serviceWorker.controller) showUpdateBanner();
        reg.addEventListener('updatefound', function () {
          const nw = reg.installing;
          if (!nw) return;
          nw.addEventListener('statechange', function () {
            if (nw.state === 'installed' && navigator.serviceWorker.controller) showUpdateBanner();
          });
        });
      }).catch(function () { /* PWA optional on http or unsupported */ });
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        if (reloadPending) { window.location.reload(); return; }
        if (_hadSwController && !window.__twSwAutoReloaded) {
          window.__twSwAutoReloaded = true;
          setTimeout(function () { window.location.reload(); }, 60);
        }
      });
    });
  }

  window.installTripWiseApp = installTripWiseApp;
  window.reloadToUpdate = reloadToUpdate;
  window._showPwaUpdateBanner = showUpdateBanner;
})();
