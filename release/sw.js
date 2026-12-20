// Only the public app shell belongs here. Never cache scans, speech or arbitrary URLs.
const cachePrefix = 'thaibraille-shell-' + self.registration.scope + '-';
const shell = cachePrefix + 'v1';
const assets = ['index.html', 'manifest.webmanifest', 'icon.svg', 'icon-192.png', 'icon-512.png'];
self.addEventListener('install', event => event.waitUntil((async () => {
  const cache = await caches.open(shell);
  await cache.addAll(assets.map(path => new Request(new URL(path, self.registration.scope), {cache:'reload'})));
  await self.skipWaiting();
})()));
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const key of await caches.keys()) {
    if (key.startsWith(cachePrefix) && key !== shell) await caches.delete(key);
  }
  await self.clients.claim();
})()));
self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const scope = new URL(self.registration.scope);
  if (url.origin !== scope.origin || !url.pathname.startsWith(scope.pathname)) return;
  const asset = url.pathname.slice(scope.pathname.length) || 'index.html';
  if (!assets.includes(asset)) return;
  // Use a canonical key even for a launch with a query string.
  const key = new URL(asset, scope).href;
  event.respondWith((async () => {
    const cache = await caches.open(shell);
    if (asset === 'index.html') {
      try {
        const response = await fetch(key, {cache:'no-store', redirect:'error'});
        if (response.ok && response.headers.get('Content-Type')?.startsWith('text/html')) {
          try { await cache.put(key, response.clone()); } catch {}
          return response;
        }
      } catch {}
    }
    return (await cache.match(key)) || fetch(req);
  })());
});
