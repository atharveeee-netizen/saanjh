import type { DEvent } from "./api";

/** Blocks are 15-minute slots; 00:00 = 0 and block 96 is 00:00 of the next day. */
export const BLOCKS_PER_DAY = 96;

export function hhmmToBlock(hhmm: string): number {
  if (hhmm === "24:00") return BLOCKS_PER_DAY;
  const [h, m] = hhmm.split(":").map(Number);
  return h * 4 + Math.floor((m || 0) / 15);
}

/**
 * Start (inclusive) and end (exclusive) block of an event within its own `date`.
 * Uses `start_block`/`end_block` from the export when present (CONTRACT.md). Older bundles only carry
 * display strings, where an event ending at midnight is written "00:00": treat any end at or before the
 * start as belonging to the next day.
 */
export function eventBlocks(ev: Pick<DEvent, "start" | "end"> & { start_block?: number; end_block?: number }) {
  const start = typeof ev.start_block === "number" ? ev.start_block : hhmmToBlock(ev.start);
  let end: number;
  if (typeof ev.end_block === "number") end = ev.end_block;
  else {
    end = hhmmToBlock(ev.end);
    if (end <= start) end += BLOCKS_PER_DAY;
  }
  return { start, end };
}

/** Display string for the event end; "24:00" when it ends exactly at midnight. */
export function eventEndLabel(ev: Pick<DEvent, "start" | "end"> & { start_block?: number; end_block?: number }) {
  const { end } = eventBlocks(ev);
  return end === BLOCKS_PER_DAY ? "24:00" : ev.end;
}

/** Whole days between two ISO dates (b − a). */
export function dayDiff(a: string, b: string) {
  const ms = Date.parse(`${b}T00:00:00Z`) - Date.parse(`${a}T00:00:00Z`);
  return Math.round(ms / 86_400_000);
}

export const LIFECYCLE_STEPS = ["Forecast", "Plan", "Approved", "Dispatching", "Completed", "Verified"];
export type LifecycleLabel = "Planned" | "Modified, awaiting approval" | "Approved" | "Dispatching" | "Completed" | "Verified" | "Cancelled";

export interface Lifecycle {
  /** Index into LIFECYCLE_STEPS. */
  step: number;
  label: LifecycleLabel;
  tone: "ok" | "warn" | "offline";
  /** The plan can still be approved, modified or cancelled. */
  canAct: boolean;
  /** The event has ended by the replay clock. */
  past: boolean;
}

/**
 * One lifecycle for every screen (Events list, Event detail, Overview, Fleet bulk approval).
 * The replay clock is (replayDate, block). The `status` in the data only records the operator
 * decision; the position of the replay clock decides Dispatching / Completed / Verified.
 */
export function eventLifecycle(ev: DEvent, replayDate: string | null | undefined, block: number): Lifecycle {
  const { start, end } = eventBlocks(ev);
  const now = replayDate ? dayDiff(ev.date, replayDate) * BLOCKS_PER_DAY + block : Number.POSITIVE_INFINITY;
  if (ev.status === "cancelled") return { step: 1, label: "Cancelled", tone: "offline", canAct: false, past: now >= end };
  if (now < start) {
    if (ev.status === "approved") return { step: 2, label: "Approved", tone: "ok", canAct: true, past: false };
    if (ev.status === "modified") return { step: 1, label: "Modified, awaiting approval", tone: "warn", canAct: true, past: false };
    return { step: 1, label: "Planned", tone: "warn", canAct: true, past: false };
  }
  if (now < end) return { step: 3, label: "Dispatching", tone: "warn", canAct: false, past: false };
  // One hour after the end the M&V numbers are final.
  if (now < end + 4) return { step: 4, label: "Completed", tone: "ok", canAct: false, past: true };
  return { step: 5, label: "Verified", tone: "ok", canAct: false, past: true };
}

/** True when this event's M&V numbers may be wrong because of the pre-remediation midnight export bug. */
export function mvPendingReexport(ev: Pick<DEvent, "end"> & { end_block?: number }) {
  return typeof ev.end_block !== "number" && ev.end === "00:00";
}
