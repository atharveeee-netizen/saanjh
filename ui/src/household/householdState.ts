import { useSyncExternalStore } from "react";

/**
 * The demo household's choices, shared by the USSD menu, the status page and the SMS view, so a STOP sent
 * in one shows everywhere (and survives a reload). Stored in this browser only.
 *
 * - With an inverter, STOP only stops lending the inverter; the home stays on the essential band.
 * - Without an inverter, STOP (or "opt out") takes the home off the band: in load-shedding it may be fully cut.
 * - START rejoins: inverter lending back on, or the 500 W band back.
 */
export type HomeType = "inv" | "noinv";
export type NoInvBand = 500 | 750 | "out";
export interface HouseholdChoice { home: HomeType; invOptedOut: boolean; noinvBand: NoInvBand }

const KEY = "saanjh.household.demo.v1";
const DEFAULT: HouseholdChoice = { home: "inv", invOptedOut: false, noinvBand: 500 };
const listeners = new Set<() => void>();
let current: HouseholdChoice = read();

function valid(x: unknown): x is HouseholdChoice {
  const o = x as HouseholdChoice;
  return !!o && (o.home === "inv" || o.home === "noinv") && typeof o.invOptedOut === "boolean"
    && (o.noinvBand === 500 || o.noinvBand === 750 || o.noinvBand === "out");
}
function read(): HouseholdChoice {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "null");
    return valid(v) ? v : DEFAULT;
  } catch { return DEFAULT; }
}
function set(next: HouseholdChoice) {
  current = next;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* memory only */ }
  listeners.forEach((l) => l());
}
if (typeof window !== "undefined") {
  window.addEventListener("storage", (e) => { if (e.key === KEY || e.key === null) { current = read(); listeners.forEach((l) => l()); } });
}

/** Is this home off the essential band (no-inverter home that sent STOP / opted out)? */
export const offBand = (c: HouseholdChoice) => c.home === "noinv" && c.noinvBand === "out";
/** Has the home opted out of anything (inverter lending, or the band)? */
export const optedOut = (c: HouseholdChoice) => (c.home === "inv" ? c.invOptedOut : c.noinvBand === "out");

export const household = {
  get: () => current,
  setHome: (home: HomeType) => set({ ...DEFAULT, home }),
  /** STOP: inverter homes stop lending; no-inverter homes leave the band. */
  stop: () => set(current.home === "inv" ? { ...current, invOptedOut: true } : { ...current, noinvBand: "out" }),
  /** START: rejoin (inverter lending on; band back to 500 W). */
  start: () => set({ ...current, invOptedOut: false, noinvBand: 500 }),
  setBand: (b: NoInvBand) => set({ ...current, noinvBand: b }),
  reset: () => set(DEFAULT),
};

export function useHousehold(): HouseholdChoice {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
