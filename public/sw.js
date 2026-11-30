// CuzaPages service worker.
// Network-first for the app shell, with a bounded cache so offline visits still
// work without the cache growing forever.

var CACHE = 'cuza-pages-v5';
var MAX_ENTRIES = 120;
var MAX_CACHE_BYTES = 5 * 1024 * 1024;

self.addEventListener('install', function () {
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    (async function () {
      var names = await caches.keys();
      await Promise.all(
        names
          .filter(function (name) {
            return name !== CACHE;
          })
          .map(function (name) {
            return caches.delete(name);
          }),
      );

      await prune(await caches.open(CACHE));
      await self.clients.claim();
    })(),
  );
});

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  // Range requests (video/PDF seeking) must go straight to the network.
  if (request.headers.has('range')) return;

  var url;
  try {
    url = new URL(request.url);
  } catch (_e) {
    return;
  }

  // Only the same-origin app shell. PDFs live on api.my-lab.ro in a different
  // origin and are covered by their own HTTP caching, not by this worker.
  if (url.origin !== self.location.origin) return;
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;

  event.respondWith(networkFirst(request));
});

async function networkFirst(request) {
  try {
    var response = await fetch(request);
    if (isCacheable(response)) {
      await remember(request, response.clone());
    }
    return response;
  } catch (error) {
    var cached = await caches.match(request);
    if (cached) return cached;
    throw error;
  }
}

function isCacheable(response) {
  if (!response || !response.ok || response.type !== 'basic') return false;
  var length = Number(response.headers.get('content-length'));
  return !Number.isFinite(length) || length <= MAX_CACHE_BYTES;
}

async function remember(request, response) {
  var cache = await caches.open(CACHE);
  await cache.put(request, response);
  await prune(cache);
}

// Cache.keys() is insertion-ordered, so dropping from the front evicts the
// oldest stored entries first and keeps the cache at a fixed size.
async function prune(cache) {
  var keys = await cache.keys();
  var excess = keys.length - MAX_ENTRIES;
  for (var i = 0; i < excess; i += 1) {
    await cache.delete(keys[i]);
  }
}
