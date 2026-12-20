/* ==========================================================================
   Clean & Safe India - PWA Service Worker (v1.0.0)
   Provides Offline Support, Asset Caching, Push Notifications & Background Sync
   ========================================================================== */

const CACHE_NAME = 'clean-safe-india-v58.6.2';
const STATIC_ASSETS = [
  './',
  './manifest.json',
  './translations/en.json',
  './translations/te.json',
  './js/i18n.js',
  './js/branding-header.js',
  './js/public-portal.js',
  './js/official-directory.js',
  './js/bundle.js',
  './js/representative.js',
  './js/electricity.js',
  './js/civic-chatbot.js',
  './assets/branding/ap_govt_logo.jpg',
  './assets/branding/swachh_bharat_logo.jpg',
  './assets/branding/eastern_power_logo.jpg',
  './assets/branding/southern_power_ap_logo.jpg',
  './assets/branding/food_ministry_logo.jpg',
  './assets/branding/aditya_university_logo.jpg',
  './assets/gallery/gallery_01.jpg',
  './assets/gallery/gallery_02.jpg',
  './assets/gallery/gallery_03.jpg',
  './assets/gallery/gallery_04.jpg',
  './assets/gallery/gallery_05.jpg',
  './assets/gallery/gallery_06.jpg',
  './assets/gallery/gallery_07.jpg',
  './assets/gallery/gallery_08.jpg',
  './assets/gallery/gallery_09.jpg',
  './assets/gallery/gallery_10.jpg',
  './assets/gallery/gallery_11.jpg',
  './assets/gallery/gallery_12.jpg',
  './assets/gallery/gallery_13.jpg',
  './assets/gallery/gallery_14.jpg',
  './assets/gallery/gallery_15.jpg',
  './assets/gallery/gallery_16.jpg',
  './assets/gallery/gallery_17.jpg',
  './css/main.css',
  './css/responsive.css',
  './css/components.css',
  './css/auth.css',
  './css/command-center.css',
  './css/electricity.css',
  './css/iot-simulation.css',
  './css/civic-chatbot.css',
  './assets/logo.png',
  './assets/icon-192.png',
  './assets/icon-512.png',
  './assets/maskable-icon.png',
  './assets/civic/garbage_overflow.jpg',
  './assets/civic/garbage_dump.jpg',
  './assets/civic/garbage_varanasi.jpg',
  './assets/civic/garbage_bin_street.jpg',
  './assets/civic/garbage_market.jpg',
  './assets/civic/garbage_corner.jpg',
  './assets/civic/clean_street.jpg',
  './assets/civic/pothole_damage.jpg',
  './assets/civic/pothole_kolkata.jpg',
  './assets/civic/pothole_bengaluru.jpg',
  './assets/civic/road_repaired.jpg',
  './assets/civic/electric_hazard.jpg',
  './assets/civic/electric_pole_india.jpg',
  './assets/civic/electric_wires_street.jpg',
  './assets/civic/streetlight_fixed.jpg',
  './assets/civic/water_leak.jpg',
  './assets/civic/flooded_drain.jpg',
  './assets/civic/flood_mumbai_drain.jpg',
  './assets/civic/food_stall.jpg',
  './assets/civic/food_market_india.jpg',
  './assets/civic/food_dhaba_kitchen.jpg',
  './assets/civic/food_hygiene_clean.jpg',
  './assets/apple-touch-icon.png'
];

// Install Event: Pre-cache core application shell
self.addEventListener('install', (event) => {
  self.skipWaiting();
});

// Activate Event: Clean up legacy caches immediately
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            console.log('[ServiceWorker] Removing legacy cache:', key);
            return caches.delete(key);
          }
        })
      );
    })
  );
  self.clients.claim();
});

// Fetch Event: Network-First with Cache Fallback for instant updates
self.addEventListener('fetch', (event) => {
  // Never intercept or cache API endpoints, index.html, or JS bundles
  if (event.request.url.includes('/api/') || event.request.url.includes('bundle.js') || event.request.url.includes('index.html') || event.request.mode === 'navigate') return;
  if (event.request.method !== 'GET') return;

  event.respondWith(
    fetch(event.request)
      .then((networkResponse) => {
        // If valid response, clone and update cache in background
        if (networkResponse && networkResponse.status === 200) {
          const responseClone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });
        }
        return networkResponse;
      })
      .catch(() => {
        // Fallback to cache if network is unavailable (offline mode)
        return caches.match(event.request).then((cachedResponse) => {
          if (cachedResponse) {
            return cachedResponse;
          }
          if (event.request.mode === 'navigate') {
            return caches.match('./index.html');
          }
        });
      })
  );
});

// Push Notifications Event
self.addEventListener('push', (event) => {
  let data = { title: 'Smart Civic Alert', body: 'New update from Clean & Safe India', icon: './assets/icon-192.png' };
  if (event.data) {
    try {
      data = event.data.json();
    } catch (e) {
      data.body = event.data.text();
    }
  }

  const options = {
    body: data.body,
    icon: data.icon || './assets/icon-192.png',
    badge: './assets/icon-192.png',
    vibrate: [200, 100, 200],
    data: data.url || './index.html',
    actions: [
      { action: 'open', title: 'Open App 🚀' },
      { action: 'dismiss', title: 'Dismiss' }
    ]
  };

  event.waitUntil(
    self.registration.showNotification(data.title, options)
  );
});

// Notification Click Event
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const urlToOpen = event.notification.data || './index.html';

  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windowClients) => {
      for (let client of windowClients) {
        if (client.url === urlToOpen && 'focus' in client) {
          return client.focus();
        }
      }
      if (clients.openWindow) {
        return clients.openWindow(urlToOpen);
      }
    })
  );
});
