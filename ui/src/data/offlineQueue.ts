import { useCallback, useEffect, useRef, useState } from "react";
import { API, apiHeaders } from "./api";
import { idb } from "./idb";

export type QueueKind = "enrol" | "install" | "call";
/**
 * A queued operator action. Payload values may be Blobs (consent recording, nameplate or installation
 * photo): IndexedDB stores them as they are, so they survive a reload while offline.
 */
export interface QueuedItem { id: string; kind: QueueKind; created: string; payload: Record<string, unknown>; sent?: string }

const KEY = "operator-queue";
const SENT = "operator-sent";

export async function readQueue(): Promise<QueuedItem[]> {
  try { return (await idb.get<QueuedItem[]>(KEY)) ?? []; } catch { return []; }
}
export async function readSent(): Promise<QueuedItem[]> {
  try { return (await idb.get<QueuedItem[]>(SENT)) ?? []; } catch { return []; }
}
async function writeQueue(items: QueuedItem[]) {
  await idb.set(KEY, items);
}

/** Bundled-data demo: there is no server, so "sent" only means moved to this phone's sent log. */
export const DEMO_SYNC = !API;
export const DEMO_SYNC_LABEL = "Demo – no server; kept in local sent log";


/** Upload one Blob to /api/operator/media and return the reference that the sync item carries. */
async function uploadMedia(name: string, v: Blob) {
  const { "Content-Type": _json, ...auth } = apiHeaders();
  const r = await fetch(`${API}/api/operator/media`, { method: "POST", headers: { ...auth, "Content-Type": v.type || "application/octet-stream" }, body: v });
  if (!r.ok) throw new Error(`Media upload failed (HTTP ${r.status}).`);
  const m = await r.json() as { media_id: string; type: string; size: number };
  return { name: v instanceof File ? v.name : name, media_id: m.media_id, type: m.type, size: m.size };
}

/**
 * Upload queued items. API mode: Blobs (consent audio, photos) go first to /api/operator/media; the JSON
 * item sent to /api/operator/sync carries only their media_id. Only IDs the server lists in `accepted`
 * count as synced. Bundled-data mode: no server; nothing leaves the phone.
 */
async function upload(items: QueuedItem[]): Promise<string[]> {
  if (API) {
    const body = await Promise.all(items.map(async (it) => ({
      id: it.id, kind: it.kind, created: it.created,
      payload: Object.fromEntries(await Promise.all(Object.entries(it.payload).map(async ([k, v]) => (v instanceof Blob
        ? [k, await uploadMedia(k, v)]
        : [k, v])))),
    })));
    const r = await fetch(`${API}/api/operator/sync`, { method: "POST", headers: apiHeaders(), body: JSON.stringify(body) });
    if (!r.ok) throw new Error(`Sync failed (HTTP ${r.status}).`);
    const ack = await r.json().catch(() => null) as { accepted?: string[] } | null;
    if (!Array.isArray(ack?.accepted)) throw new Error("The server did not acknowledge the items; they stay queued.");
    return ack!.accepted;
  }
  await new Promise((r) => setTimeout(r, 600));
  return items.map((i) => i.id);
}

export type SyncState = "offline" | "pending" | "syncing" | "synced" | "sent-local" | "error";

/**
 * The operator app's sync status comes from navigator.onLine and the real IndexedDB queue.
 * API mode reports "synced" only after the server acknowledged every item; the bundled demo reports
 * "sent-local" (kept in the local sent log), never "synced".
 */
export function useOfflineQueue() {
  const [online, setOnline] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine));
  const [items, setItems] = useState<QueuedItem[]>([]);
  const [sent, setSent] = useState<QueuedItem[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const busy = useRef(false);

  useEffect(() => {
    let alive = true;
    Promise.all([readQueue(), readSent()]).then(([q, s]) => { if (alive) { setItems(q); setSent(s); setLoaded(true); } });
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
      const acked = new Set(await upload(q));
      const now = new Date().toISOString();
      // Keep anything queued while the upload was running, and anything the server did not acknowledge.
      const after = await readQueue();
      const done = q.filter((x) => acked.has(x.id)).map((x) => ({ ...x, sent: now }));
      const rest = after.filter((x) => !done.some((y) => y.id === x.id));
      const log = [...(await readSent()), ...done];
      await idb.set(SENT, log);
      await writeQueue(rest);
      setItems(rest); setSent(log);
      if (rest.some((x) => q.some((y) => y.id === x.id))) setError("The server did not acknowledge every item; they stay queued.");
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

  const state: SyncState = !online ? "offline" : syncing ? "syncing" : error && items.length ? "error" : items.length ? "pending"
    : DEMO_SYNC ? "sent-local" : "synced";
  return { online, items, sent, loaded, state, error, enqueue, sync, demo: DEMO_SYNC };
}
