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
