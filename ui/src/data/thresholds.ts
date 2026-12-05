import type { DT } from "./api";

/** Fleet risk on the P90 evening deficit (kWh). One place for the thresholds and words. */
export const RISK = { high: 40, watch: 10 } as const;
export type RiskStatus = "alarm" | "warn" | "ok";
export function riskStatus(p90Kwh: number): RiskStatus {
  if (p90Kwh > RISK.high) return "alarm";
  if (p90Kwh > RISK.watch) return "warn";
  return "ok";
}
export const RISK_LABEL: Record<RiskStatus, string> = { alarm: "High risk", warn: "Watch", ok: "Low risk" };

/**
 * Transformer loading limits. CEA practice: above 80% monitor, above 90% plan augmentation.
 * The dispatch limit is what SAANJH holds the DT to; values come from dts.json when exported.
 */
export function loadingLimits(dt: Pick<DT, "rating_kva"> & Partial<DT>) {
  const monitor = dt.cea_monitor_pct ?? 80;
  const augment = dt.cea_augment_pct ?? 90;
  const dispatch = dt.dispatch_loading_limit_pct ?? 95;
  return { monitor, augment, dispatch, kw: (pct: number) => (dt.rating_kva * pct) / 100 };
}

export type LoadingStatus = "ok" | "warn" | "alarm";
export function loadingStatus(pct: number, dt?: Partial<DT>): { status: LoadingStatus; word: string } {
  const monitor = dt?.cea_monitor_pct ?? 80, augment = dt?.cea_augment_pct ?? 90;
  if (pct > 100) return { status: "alarm", word: "Overloaded" };
  if (pct > augment) return { status: "alarm", word: `Above ${augment}%: augment` };
  if (pct > monitor) return { status: "warn", word: `Above ${monitor}%: monitor` };
  return { status: "ok", word: "Within rating" };
}

/** Usable community battery energy. Fallback 80 kWh = 100 kWh pack used between 10% and 90% SoC. */
export function batteryUsableKwh(dt: Partial<DT> | null | undefined) {
  return dt?.battery_usable_kwh ?? 80;
}

// ---------------------------------------------------------------- DT alarms (Overview → Alarms)
/**
 * Power factor used to turn kW into kVA. 0.95 is the simulation's residential aggregate
 * (config/saanjh.yaml → electrical.power_factor [ASSUMPTION]), and the exported loading_pct is already
 * net kW / (pf × rated kVA). A dts.json `power_factor` overrides it.
 */
export const ASSUMED_PF = 0.95;
export const powerFactor = (dt?: (Partial<DT> & { power_factor?: number }) | null) =>
  (typeof dt?.power_factor === "number" && dt.power_factor > 0 && dt.power_factor <= 1 ? dt.power_factor : ASSUMED_PF);
/** kW → kVA at the stated power factor. */
export const kwToKva = (kw: number, pf: number = ASSUMED_PF) => kw / pf;
/** kVA → kW at the stated power factor. */
export const kvaToKw = (kva: number, pf: number = ASSUMED_PF) => kva * pf;

/** [ASSUMPTION] Phase imbalance alarm: (max − min) / mean phase current above 15%. Common DISCOM practice, not a CEA figure. */
export const IMBALANCE_ALARM_PCT = 15;
/** [ASSUMPTION] Neutral current alarm: above 20% of the DT's rated phase current. Not a CEA figure. */
export const NEUTRAL_ALARM_PCT_OF_RATED = 20;
/** LT line-to-line voltage for the rated-current calculation. */
export const LT_VOLTS = 433;
export const ratedPhaseCurrent = (ratingKva: number) => (ratingKva * 1000) / (Math.sqrt(3) * LT_VOLTS);
export const neutralLimitA = (ratingKva: number) => (ratedPhaseCurrent(ratingKva) * NEUTRAL_ALARM_PCT_OF_RATED) / 100;

export interface DtAlarm { key: "loading" | "imbalance" | "neutral"; status: "warn" | "alarm"; text: string }

/** Alarms for one 15-minute block. Loading is on a kVA basis (CEA 80% monitor / 90% augment). */
export function blockAlarms(b: { loading_pct: number; imbalance_pct?: number; neutral_a?: number }, dt: Pick<DT, "rating_kva"> & Partial<DT>): DtAlarm[] {
  const out: DtAlarm[] = [];
  const ls = loadingStatus(b.loading_pct, dt);
  if (ls.status !== "ok") out.push({ key: "loading", status: ls.status, text: `Loading ${Math.round(b.loading_pct)}% of rated kVA (${ls.word})` });
  if (typeof b.imbalance_pct === "number" && b.imbalance_pct > IMBALANCE_ALARM_PCT) {
    out.push({ key: "imbalance", status: "warn", text: `Phase imbalance ${Math.round(b.imbalance_pct)}% (above ${IMBALANCE_ALARM_PCT}%)` });
  }
  const nLimit = neutralLimitA(dt.rating_kva);
  if (typeof b.neutral_a === "number" && b.neutral_a > nLimit) {
    out.push({ key: "neutral", status: "warn", text: `Neutral current ${Math.round(b.neutral_a)} A (above ${Math.round(nLimit)} A)` });
  }
  return out;
}
