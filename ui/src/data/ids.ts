/**
 * Identifier helpers shared by the console and the tests.
 *
 * Two home-ID schemes exist in the bundle:
 *   event_households/<event>.json  "H-0423-0001"  (DT number, 4-digit home number)
 *   households.json                "HH-0423-001"  (DT number, 3-digit home number)
 * Both name the same home: DT 0423, home 1. The UI maps between them here until the export uses one scheme.
 */
const HOME = /^H{1,2}-(\d{3,4})-(\d{1,5})$/;

export interface HomeKey { dt: string; n: number }

/** DT number and home number from either scheme; null for anything else. */
export function parseHomeId(id: string | null | undefined): HomeKey | null {
  const m = HOME.exec((id ?? "").trim());
  if (!m) return null;
  const n = Number(m[2]);
  return Number.isInteger(n) && n > 0 ? { dt: m[1], n } : null;
}

/** Scheme-independent key, e.g. "0423/1". */
export function homeKey(id: string | null | undefined): string | null {
  const k = parseHomeId(id);
  return k ? `${k.dt}/${k.n}` : null;
}

/** households.json form ("HH-0423-001") of a home ID in either scheme; the input unchanged if it does not parse. */
export function toHouseholdId(id: string): string {
  const k = parseHomeId(id);
  return k ? `HH-${k.dt}-${String(k.n).padStart(3, "0")}` : id;
}

/** event_households form ("H-0423-0001") of a home ID in either scheme; the input unchanged if it does not parse. */
export function toEventHomeId(id: string): string {
  const k = parseHomeId(id);
  return k ? `H-${k.dt}-${String(k.n).padStart(4, "0")}` : id;
}

/** True when two IDs, in either scheme, name the same home. */
export function sameHome(a: string, b: string): boolean {
  const ka = homeKey(a);
  return ka !== null && ka === homeKey(b);
}

/** "EV-0187-0706-1915" → "DT-0187": event IDs carry their transformer's number. */
export function dtFromEventId(id: string | null | undefined): string | null {
  const m = /^EV-(\d{3,4})-/.exec(id ?? "");
  return m ? `DT-${m[1]}` : null;
}
