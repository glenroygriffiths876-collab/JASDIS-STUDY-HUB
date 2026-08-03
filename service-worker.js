const CACHE_NAME = "jasdis-study-hub-v2-11-3";

const CORE = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./jasdis-app-icon-192-v211.png",
  "./jasdis-app-icon-512-v211.png",
  "./jasdis-app-maskable-512-v211.png",
  "./jasdis-apple-touch-v211.png",
  "./jasdis-favicon-64-v211.png",
  "./jasdis-install-logo-v211.png",
  "./jasdis-official-logo-certificate.png"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(CORE))
  );

  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys
          .filter(key => key !== CACHE_NAME)
          .map(key => caches.delete(key))
      )
    )
  );

  self.clients.claim();
});

self.addEventListener("fetch", event => {
  if (event.request.method !== "GET") return;

  const url = new URL(event.request.url);

  const isManifestOrIcon =
    url.pathname.endsWith("manifest.webmanifest") ||
    /jasdis-(app|apple|favicon|install)/.test(url.pathname);

  if (isManifestOrIcon) {
    event.respondWith(
      fetch(event.request, { cache: "reload" })
        .then(response => {
          const copy = response.clone();

          caches.open(CACHE_NAME).then(cache => {
            cache.put(event.request, copy);
          });

          return response;
        })
        .catch(() => caches.match(event.request))
    );

    return;
  }

  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;

      return fetch(event.request)
        .then(response => {
          if (response && response.status === 200) {
            const copy = response.clone();

            caches.open(CACHE_NAME).then(cache => {
              cache.put(event.request, copy);
            });
          }

          return response;
        })
        .catch(() => {
          if (event.request.mode === "navigate") {
            return caches.match("./index.html");
          }
        });
    })
  );
});
