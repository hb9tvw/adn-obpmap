self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => self.clients.claim());
self.addEventListener('fetch', e => {
  if (e.request.mode === 'navigate')
    e.respondWith(fetch(e.request).catch(() => new Response('<h1 style="font-family:sans-serif">ADN OpenBridge map offline</h1>', {headers: {'Content-Type': 'text/html'}})));
});
self.addEventListener('notificationclick', e => {     // "notify me when…": a click brings the map page back
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(cs => {
    for (const c of cs) if (c.url.indexOf('/obpmap/') >= 0 && 'focus' in c) return c.focus();
    return self.clients.openWindow((e.notification.data && e.notification.data.url) || '/obpmap/');
  }));
});
