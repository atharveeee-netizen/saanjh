import { useCallback, useEffect, useRef, useState } from "react";
import { API } from "./api";
import { idb } from "./idb";

export type QueueKind = "enrol" | "install" | "call";
export interface QueuedItem { id: string; kind: QueueKind; created: string; payload: Record<string, unknown> }

const KEY = "operator-queue";

export async function readQueue(): Promise<QueuedItem[]> {
  try { return (await idb.get<QueuedItem[]>(KEY)) ?? []; } catch { return []; }
}
async function writeQueue(items: QueuedItem[]) {
  await idb.set(KEY, items);
}

/** Upload queued items. Static demo has no server: the upload is simulated once the browser is online. */
async function upload(items: QueuedItem[]) {
  if (API) {
    const r = await fetch(`${API}/api/operator/sync`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(items) });
    if (!r.ok) throw new Error(`Sync failed (HTTP ${r.status}).`);
    return;
  }
  await new Promise((r) => setTimeout(r, 600));
}

export type SyncState = "offline" | "pending" | "syncing" | "synced" | "error";

/**
 * The operator app's sync status comes from navigator.onLine and the real IndexedDB queue.
 * It only reports "synced" when the browser is online and the queue is empty.
 */
export function useOfflineQueue() {
  const [online, setOnline] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine));
  const [items, setItems] = useState<QueuedItem[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const busy = useRef(false);

  useEffect(() => {
    let alive = true;
    readQueue().then((q) => { if (alive) { setItems(q); setLoaded(true); } });
    const on = () => setOnline(true), off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { alive = false; window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);

  const sync = useCallback(async () => {
    if (busy.current || !navigator.onLine) return;
    const q = await readQueue();
    if (!q.length) return;
    busy.current = true; setSyncing(true); setError(null);
    try {
      await upload(q);
      // Keep anything queued while the upload was running.
      const after = await readQueue();
      const rest = after.filter((x) => !q.some((y) => y.id === x.id));
      await writeQueue(rest);
      setItems(rest);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      busy.current = false; setSyncing(false);
    }
  }, []);

  useEffect(() => { if (online && loaded && items.length) void sync(); }, [online, loaded, items.length, sync]);

  const enqueue = useCallback(async (kind: QueueKind, payload: Record<string, unknown>) => {
    const item: QueuedItem = { id: `${kind}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, kind, created: new Date().toISOString(), payload };
    const q = [...(await readQueue()), item];
    await writeQueue(q);
    setItems(q);
    return item;
  }, []);

  const state: SyncState = !online ? "offline" : syncing ? "syncing" : error && items.length ? "error" : items.length ? "pending" : "synced";
  return { online, items, loaded, state, error, enqueue, sync };
}
