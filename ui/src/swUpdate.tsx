import { useSyncExternalStore } from "react";

/**
 * Service-worker registration and the "new version available" prompt.
 *
 * The worker's first install takes over at once. After a deploy the new worker installs and waits; this
 * module notices it (on load, on `updatefound`, and on a periodic check) and shows a banner. "Reload" asks
 * the waiting worker to activate, and the page reloads once the new worker controls it.
 */
let waiting: ServiceWorker | null = null;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());

function track(reg: ServiceWorkerRegistration) {
  const offer = (w: ServiceWorker | null) => {
    // Only an *update* needs a prompt: with no controller this is the first install.
    if (w && navigator.serviceWorker.controller) { waiting = w; emit(); }
  };
  const watch = (w: ServiceWorker | null) => {
    if (!w) return;
    if (w.state === "installed") offer(w);
    else w.addEventListener("statechange", () => { if (w.state === "installed") offer(w); });
  };
  offer(reg.waiting);
  // An update may already be installing when the page registers (the navigation itself triggers the check).
  watch(reg.installing);
  reg.addEventListener("updatefound", () => watch(reg.installing));
}

export function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  let reloading = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    // Only reload when the user asked for the new version (a first install also changes the controller).
    if (reloading || !applyRequested) return;
    reloading = true;
    window.location.reload();
  });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").then((reg) => {
      track(reg);
      // Long-lived tabs (the operator console stays open all evening) check for a deploy every 30 min.
      window.setInterval(() => { reg.update().catch(() => {}); }, 30 * 60 * 1000);
    }).catch(() => { /* offline support unavailable; the app still works online */ });
  });
}

let applyRequested = false;
export function applyUpdate() {
  if (!waiting) { window.location.reload(); return; }
  applyRequested = true;
  waiting.postMessage({ type: "SKIP_WAITING" });
}

export function useUpdateAvailable() {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => waiting !== null);
}

/** Persistent prompt (not an auto-dismissing toast): a stale console must not be missed. */
export function UpdateBanner() {
  const available = useUpdateAvailable();
  if (!available) return null;
  return (
    <div role="status" data-testid="sw-update"
      className="fixed bottom-4 left-1/2 z-[70] flex w-[min(460px,calc(100vw-32px))] -translate-x-1/2 items-center justify-between gap-3 rounded-ctl border border-rule border-l-4 border-l-warn bg-raised px-4 py-3 text-base shadow-float">
      <span>New version available.</span>
      <button type="button" onClick={applyUpdate}
        className="inline-flex h-8 items-center rounded-ctl border border-accent bg-accent px-3 text-sm font-semibold text-accent-ink">
        Reload
      </button>
    </div>
  );
}
