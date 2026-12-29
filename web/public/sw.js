// Service Worker for browser notifications
const CACHE_NAME = 'lifeflow-notifications-v1';
const urlsToCache = [
  '/',
  '/api/dashboard',
  '/api/timeline',
  '/api/upcoming',
  '/api/attention',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(urlsToCache))
  );
});

self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request)
      .then((response) => {
        return response || fetch(event.request);
      })
  );
});

// Handle notification clicks
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  
  event.waitUntil(
    clients.matchAll({
      type: 'window',
      includeUncontrolled: true,
    })
      .then((clientList) => {
        const client = clientList[0];
        if (client && 'focus' in client) {
          return client.focus();
        }
        if (client) {
          return client.open('/');
        }
      })
  );
});
