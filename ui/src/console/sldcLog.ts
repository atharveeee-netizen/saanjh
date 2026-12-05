import { useSyncExternalStore } from "react";

/** One SLDC/ALDC instruction as received and what was done with it. Kept in this browser (static mode). */
export interface SldcLogEntry {
  ref: string; received: string; feeder: string; mw: number; from: string; to: string; feeder_open: boolean;
  logged_at: string; logged_by: string;
  /** Event IDs that got a cap modification awaiting approval. */
  applied: string[];
  /** DTs with a gateway on the feeder but no pending plan in the window. */
  no_plan: string[];
}

const KEY = "saanjh.sldc.log.v1";
const listeners = new Set<() => void>();
let cache: SldcLogEntry[] | null = null;

function read(): SldcLogEntry[] {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}
function snapshot() {
  if (cache === null) cache = read();
  return cache;
}
if (typeof window !== "undefined") {
  window.addEventListener("storage", (e) => { if (e.key === KEY || e.key === null) { cache = null; listeners.forEach((l) => l()); } });
}

/** Append (read-modify-write, so another tab's entries are kept). */
export function appendSldcLog(entry: SldcLogEntry) {
  const next = [...read(), entry];
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage unavailable: memory only */ }
  cache = next;
  listeners.forEach((l) => l());
}

export function clearSldcLog() {
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
  cache = [];
  listeners.forEach((l) => l());
}

export function useSldcLog() {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, snapshot);
}
