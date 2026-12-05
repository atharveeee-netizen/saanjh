/* SAANJH service worker: offline support for the SHG operator app (#/operator).
 * Precaches the app shell, self-hosted fonts and the replay data listed in precache-manifest.json
 * (written at build time by the precache plugin in vite.config.ts). Registered in production builds only. */
const PREFIX = "saanjh-precache-";
const RUNTIME = "saanjh-runtime";
const META = "saanjh-meta";

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const res = await fetch("./precache-manifest.json", { cache: "no-store" });
    const manifest = await res.json();
    const cache = await caches.open(PREFIX + manifest.version);
    await cache.addAll(manifest.files.map((f) => new Request(f, { cache: "reload" })));
    await (await caches.open(META)).put("./current-version", new Response(manifest.version));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    const hit = await (await caches.open(META)).match("./current-version");
    const current = hit ? PREFIX + (await hit.text()) : null;
    // Drop older precaches; a new build also clears the runtime cache.
    if (current) await Promise.all(keys.filter((k) => (k.startsWith(PREFIX) && k !== current) || k === RUNTIME).map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (req.mode === "navigate") {
    // Network first so a deployed update is picked up; the cached shell when offline.
    event.respondWith((async () => {
      try {
        return await fetch(req);
      } catch {
        return (await caches.match("./index.html", { ignoreSearch: true })) || (await caches.match("./", { ignoreSearch: true })) || Response.error();
      }
    })());
    return;
  }

  event.respondWith((async () => {
    const hit = await caches.match(req, { ignoreSearch: true });
    if (hit) return hit;
    try {
      const res = await fetch(req);
      if (res.ok && res.type === "basic") {
        const copy = res.clone();
        caches.open(RUNTIME).then((c) => c.put(req, copy)).catch(() => {});
      }
      return res;
    } catch {
      return new Response(JSON.stringify({ detail: "Offline and not cached." }), { status: 503, headers: { "Content-Type": "application/json" } });
    }
  })());
});
