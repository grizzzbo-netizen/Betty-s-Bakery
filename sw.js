/* ==========================================================================
   Betty's Bakery — service worker
   Lets the family install the site to a home screen and keep using it with
   no signal, which matters when you are standing in a grocery store.

   Strategy per file type:
     HTML pages      network first, cache as the offline fallback
     CSS / JS        stale-while-revalidate, so updates land on the next visit
     images, fonts   cache first, they never change under the same name

   Bump VERSION to force every device to drop its old cache.
   ========================================================================== */

const VERSION = 'betty-v3';
const CACHE = `betty-bakery-${VERSION}`;

/* The shell needed to render the site with no connection at all. */
const SHELL = [
  './',
  './index.html',
  './recipes/index.html',
  './assets/css/style.css',
  './assets/js/site.js',
  './manifest.webmanifest',
  './data/recipes.json',
  './assets/img/favicon.svg',
  './assets/img/icon-192.png',
  './assets/img/icon-512.png',
  './assets/img/apple-touch-icon.png',
  './assets/img/grandma-cartoon.jpg'
];

const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      // Individual requests, not addAll: one missing file must not abort
      // the whole install and leave the site without a worker.
      .then((cache) => Promise.all(
        SHELL.map((url) => cache.add(url).catch(() => null))
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE && k.startsWith('betty-bakery-'))
            .map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

function isFont(request, url) {
  return FONT_HOSTS.includes(url.hostname);
}

function isPage(request) {
  return request.mode === 'navigate' ||
         (request.destination === '' && request.headers.get('accept') &&
          request.headers.get('accept').includes('text/html'));
}

function isShellAsset(url) {
  return /\.(css|js|webmanifest)$/.test(url.pathname) || url.pathname.endsWith('/');
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);

  /* --- cross-origin: only the web fonts, everything else goes straight out */
  if (url.origin !== self.location.origin) {
    if (!isFont(request, url)) return;
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(request);
        if (hit) return hit;
        try {
          const res = await fetch(request);
          if (res && (res.ok || res.type === 'opaque')) cache.put(request, res.clone());
          return res;
        } catch (err) {
          return hit || Response.error();
        }
      })
    );
    return;
  }

  /* --- HTML pages: network first so edits show up straight away */
  if (isPage(request)) {
    event.respondWith(
      (async () => {
        try {
          const res = await fetch(request);
          const cache = await caches.open(CACHE);
          cache.put(request, res.clone());
          return res;
        } catch (err) {
          const cache = await caches.open(CACHE);
          const hit = await cache.match(request) || await cache.match('./index.html');
          return hit || new Response(
            '<h1>You are offline</h1><p>Reconnect once and the recipes will be saved on this device.</p>',
            { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
          );
        }
      })()
    );
    return;
  }

  /* --- CSS / JS: serve from cache instantly, refresh it in the background */
  if (isShellAsset(url)) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(request);
        const network = fetch(request).then((res) => {
          if (res && res.ok) cache.put(request, res.clone());
          return res;
        }).catch(() => hit);
        return hit || network;
      })
    );
    return;
  }

  /* --- images and everything else: cache first */
  event.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const hit = await cache.match(request);
      if (hit) return hit;
      try {
        const res = await fetch(request);
        if (res && res.ok) cache.put(request, res.clone());
        return res;
      } catch (err) {
        return hit || Response.error();
      }
    })
  );
});

/* Let the page tell the worker to skip waiting, so an update applies
   without the family having to close and reopen the app. */
self.addEventListener('message', (event) => {
  if (event.data === 'skip-waiting') self.skipWaiting();
});
