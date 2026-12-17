/* TripWise service worker — app shell offline shell (network-first, cache fallback). */
const CACHE = 'tripwise-shell-v354';
const CORE = [
  '/',
  '/static/css/style.css',
  '/static/assets/hero-entry.svg',
  '/static/css/theme.css',
  '/static/css/app-shell.css',
  '/static/css/components.css',
  '/static/css/itinerary.css',
  '/static/css/events.css',
  '/static/css/responsive.css',
  '/static/css/settings.css',
  '/static/css/help.css',
  '/static/css/trips.css',
  '/static/css/workspace.css',
  '/static/css/group.css',
  '/static/css/agent.css',
  '/static/js/state.js',
  '/static/js/constants.js',
  '/static/js/csrf.js',
  '/static/js/helpers.js',
  '/static/js/ui.js',
  '/static/js/render_helpers.js',
  '/static/js/agent.js',
  '/static/js/agent_panel.js',
  '/static/js/planning_assistant.js',
  '/static/js/trip_rail.js',
  '/static/js/main_renderer.js',
  '/static/js/phase_renderer_summary.js',
  '/static/js/navigation.js',
  '/static/js/save_load_trips.js',
  '/static/js/trip_editing.js',
  '/static/js/trip_store.js',
  '/static/js/replan_copilot.js',
  '/static/js/review_board.js',
  '/static/js/arena_panel.js',
  '/static/js/booking_inbox.js',
  '/static/js/offline_queue_ui.js',
  '/static/js/live_trip.js',
  '/static/js/trip_tools.js',
  '/static/js/tradeoff_demo.js',
  '/static/js/insights.js',
  '/static/js/i18n.js',
  '/static/js/i18n_toasts.js',
  '/static/js/price_quotes.js',
  '/static/js/before_you_go.js',
  '/static/js/booking_links.js',
  '/static/js/feedback.js',
  '/static/js/phase_renderer_profile.js',
  '/static/js/phase_renderer_budget.js',
  '/static/js/phase_renderer_preferences.js',
  '/static/js/phase_renderer_destinations.js',
  '/static/js/phase_renderer_flights.js',
  '/static/js/phase_renderer_hotels.js',
  '/static/js/phase_renderer_cars.js',
  '/static/js/phase_renderer_attractions.js',
  '/static/js/phase_renderer_itinerary.js',
  '/static/js/optimizer.js',
  '/static/js/multicity.js',
  '/static/js/help.js',
  '/static/js/pwa.js',
  '/static/manifest.webmanifest',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE);
      await Promise.allSettled(CORE.map((u) => cache.add(u)));
      // Discover cache-busted asset URLs (?v=NN) actually referenced by index.html
      try {
        const res = await fetch('/', { cache: 'no-store' });
        const html = await res.clone().text();
        await cache.put('/', res);
        const urls = new Set();
        const re = /(?:src|href)="(\/static\/[^"#]+)"/g;
        let m;
        while ((m = re.exec(html)) !== null) urls.add(m[1]);
        await Promise.allSettled(Array.from(urls).map((u) => cache.add(u)));
      } catch (_) { /* install still succeeds with CORE */ }
      try { await self.skipWaiting(); } catch (_) {}
    })()
  );
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('push', (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (_) {
    data = { title: 'TripWise', body: event.data ? event.data.text() : '' };
  }
  const title = data.title || 'TripWise';
  const options = {
    body: data.body || '',
    icon: '/static/icons/icon-192.png',
    badge: '/static/icons/icon-192.png',
    data: { url: data.url || '/' }
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil((async () => {
    const list = await clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of list) {
      if ('focus' in c) {
        if ('navigate' in c) { try { await c.navigate(url); } catch (_) {} }
        return c.focus();
      }
    }
    return clients.openWindow(url);
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return; // API stays live; demo preview works from cached shell
  // network-first for navigation & static; always bypass HTTP cache for HTML shell
  const isNav = req.mode === 'navigate' || url.pathname === '/';
  event.respondWith(
    fetch(req, { cache: isNav ? 'no-store' : 'default' }).then((res) => {
      if (res && res.ok) {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
      }
      return res;
    }).catch(() => caches.match(req).then((hit) => {
      if (hit) return hit;
      if (req.mode === 'navigate') return caches.match('/');
      return new Response('Offline', { status: 503, statusText: 'Offline' });
    }))
  );
});
