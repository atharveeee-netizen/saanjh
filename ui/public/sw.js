/* SAANJH service worker: offline support for the SHG operator app (#/operator).
 *
 * VERSION and PRECACHE are written at build time by the saanjh-sw-version plugin in vite.config.ts.
 * Every build gets a new VERSION, so a deploy always produces a byte-different sw.js and the browser
 * installs the new worker. Registered in production builds only.
 *
 * Strategy
 *   /api/*            never intercepted (always the network; never cached)
 *   navigations       network first, cached app shell when offline
 *   ./data/*.json     network first (revalidated), cached copy when offline
 *   other same-origin hashed build assets: cache first, then network (cached on first use)
 *
 * Updates: the first install activates at once. A later install waits until the page asks for it
 * ("New version available – reload" calls postMessage({type: "SKIP_WAITING"})), so a page never runs
 * code from two builds at once.
 */
const VERSION = "dev";
const PRECACHE = [];

const PREFIX = "saanjh-precache-";
const CURRENT = PREFIX + VERSION;
const RUNTIME = "saanjh-runtime-" + VERSION;

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CURRENT);
    await cache.addAll(PRECACHE.map((f) => new Request(f, { cache: "reload" })));
    // No worker controls any page yet (first visit): take over straight away.
    if (!self.registration.active) await self.skipWaiting();
  })());
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
  if (event.data && event.data.type === "VERSION" && event.ports[0]) event.ports[0].postMessage(VERSION);
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => k.startsWith("saanjh-") && k !== CURRENT && k !== RUNTIME).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

/**
 * The freshest copy first (runtime cache of this version), then the precache.
 * ignoreVary: the preview/static server answers with "Vary: Origin", and fonts and module scripts are
 * requested in CORS mode (with an Origin header) while the precache stored them without one; honouring
 * Vary would make every offline font/script lookup miss.
 */
const MATCH = { ignoreSearch: true, ignoreVary: true };
async function fromCache(req) {
  return (await (await caches.open(RUNTIME)).match(req, MATCH)) || (await caches.match(req, MATCH));
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  const scope = new URL(self.registration.scope);
  const path = url.pathname.slice(scope.pathname.length - 1);
  // The API is live data with its own auth: never answer it from a cache.
  if (path.startsWith("/api/") || path === "/api") return;

  if (req.mode === "navigate") {
    event.respondWith((async () => {
      try {
        return await fetch(req);
      } catch {
        return (await caches.match("./index.html", MATCH)) || (await caches.match("./", MATCH)) || Response.error();
      }
    })());
    return;
  }

  if (path.startsWith("/data/")) {
    // Network first so a deploy with new data is seen on the next load; the cache only when offline.
    event.respondWith((async () => {
      try {
        const res = await fetch(req, { cache: "no-cache" });
        if (res.ok) {
          const copy = res.clone();
          caches.open(RUNTIME).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      } catch {
        return (await fromCache(req))
          || new Response(JSON.stringify({ detail: "Offline and not cached." }), { status: 503, headers: { "Content-Type": "application/json" } });
      }
    })());
    return;
  }

  event.respondWith((async () => {
    const hit = await fromCache(req);
    if (hit) return hit;
    try {
      const res = await fetch(req);
      if (res.ok && res.type === "basic") {
        const copy = res.clone();
        caches.open(RUNTIME).then((c) => c.put(req, copy)).catch(() => {});
      }
      return res;
    } catch {
      return new Response("Offline and not cached.", { status: 503, headers: { "Content-Type": "text/plain" } });
    }
  })());
});
