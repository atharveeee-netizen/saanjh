import { ASSUMED_PF } from "../data/thresholds";

/**
 * SLDC/ALDC load-relief instruction → per-transformer DT import caps.
 * Pure functions, shared by the Transformers page and the tests.
 */

/** Essential band per home (W), the floor of the 1000/750/500 W ladder. */
export const ESSENTIAL_BAND_W = 500;
/**
 * [ASSUMPTION] Average draw of a banded home as a share of its band. A home on a 500 W band runs fans,
 * lights and a fridge, not 500 W flat; 0.4 (200 W) is a central guess, to be replaced by metered data.
 */
export const BANDED_DIVERSITY = 0.4;
/** Battery lower SoC limit used for energy available (10%, as in dts.json usable = 80% of 100 kWh). */
export const SOC_MIN_PCT = 10;

export interface SldcDt {
  dt_id: string; rating_kva: number; homes: number;
  /** 11 kV feeder from dts.json / fleet.json; null when the bundle does not record it. */
  feeder: string | null;
  /** True when a SAANJH gateway (and community battery) is installed: only these can hold a cap. */
  gateway: boolean;
  /** Hourly P50 forecast of net DT load (24 values, kW). */
  forecast_p50: number[];
  battery_usable_kwh?: number; battery_power_kw?: number; battery_capacity_kwh?: number;
  /** State of charge at the window start, if known (replay day); else the battery is assumed full. */
  soc_pct?: number | null;
}

export interface SldcInstruction {
  ref: string; received: string; feeder: string; mw: number; from: string; to: string; feederOpen: boolean;
  /** Power factor for kW ↔ kVA; defaults to ASSUMED_PF. */
  pf?: number;
}

export interface DtAllocation {
  dt_id: string; rating_kva: number; homes: number;
  /** Forecast P50 at the combined-peak hour of the window (kW). */
  forecast_kw: number;
  cut_kw: number; cap_kw: number; cap_kva: number; cap_pct_rating: number;
  /** Essential floor: what the homes draw when all are on the band (homes × 500 W × diversity), capped at the forecast. */
  essential_floor_kw: number;
  /** Battery power it can hold for the whole window, from energy available and rated power. */
  battery_kw: number;
  /** Lowest cap the DT can hold with every home on its band (floor − battery). */
  min_hold_kw: number;
  /** Estimated homes disconnected because the cap is below min_hold. */
  homes_off: number;
  holds: boolean;
}

export interface NoGatewayDt { dt_id: string; rating_kva: number; forecast_kw: number }

export interface SldcResult {
  ok: true;
  window_h: number; hours: number[]; peak_hour: number; pf: number;
  requested_kw: number;
  /** Combined forecast of the gateway DTs at their combined peak hour. */
  combined_peak_kw: number;
  /** Total cut the gateway DTs can give without disconnecting anyone. */
  headroom_kw: number;
  total_cut_kw: number;
  /** The cut fits in the combined peak (else only opening the feeder meets it). */
  feasible: boolean;
  /**
   * kW of the instruction that SAANJH caps cannot meet (requested − total cut; 0 when feasible). Needs a manual
   * cut or opening the feeder. DTs without a gateway are not capped, so their share is part of this residual.
   */
  unmet_kw: number;
  homes_off: number;
  rows: DtAllocation[];
  noGateway: NoGatewayDt[];
  /** DTs whose 11 kV feeder the bundle does not record (left out). */
  unmapped: string[];
  feederOpen: boolean;
  /** Feeder open: forecast load disconnected (all DTs on the feeder, at the peak hour). */
  open_kw: number;
}
export type SldcOutcome = SldcResult | { ok: false; error: string };

export const toMinutes = (hhmm: string) => {
  const m = /^(\d{2}):(\d{2})$/.exec(hhmm);
  if (!m) return null;
  const h = Number(m[1]), mi = Number(m[2]);
  return h < 24 && mi < 60 ? h * 60 + mi : null;
};

/**
 * Duration in hours (minutes honoured; past midnight wraps) and the clock hours the window touches.
 * from = to is not a window: null.
 */
export function windowSpan(from: string, to: string): { hours: number[]; window_h: number } | null {
  const a = toMinutes(from), b = toMinutes(to);
  if (a == null || b == null || a === b) return null;
  const dur = (b - a + 1440) % 1440;
  const hours: number[] = [];
  for (let k = 0; k < dur; k++) {
    const h = Math.floor(((a + k) % 1440) / 60);
    if (!hours.includes(h)) hours.push(h);
  }
  return { hours, window_h: dur / 60 };
}

/** Hours of the day covered by from–to (kept for older callers). */
export function windowHours(from: string, to: string) {
  return windowSpan(from, to)?.hours ?? [];
}

function batteryKw(d: SldcDt, window_h: number) {
  const power = d.battery_power_kw ?? 0;
  const usable = d.battery_usable_kwh ?? 0;
  const energy = d.soc_pct != null && d.battery_capacity_kwh
    ? Math.min(usable, Math.max(0, ((d.soc_pct - SOC_MIN_PCT) / 100) * d.battery_capacity_kwh))
    : usable;
  return Math.max(0, Math.min(power, energy / Math.max(window_h, 0.25)));
}

/**
 * Split an SLDC/ALDC "reduce feeder X by Y MW from–to" instruction across the SAANJH DTs on that feeder.
 *
 * - Only DTs on the instructed feeder count. DTs without a gateway cannot hold a cap: they are listed as
 *   "not capped" and are NOT shed while the feeder stays on, so anything the gateway DTs cannot give is an
 *   unmet residual (manual cut or feeder open). DTs with no recorded feeder are left out and listed.
 * - Feasibility uses the combined peak: the hour in the window where the gateway DTs' summed forecast is highest.
 * - Each DT can give its headroom (forecast at that hour − the lowest import it can hold with every home on
 *   the band, after its battery) without disconnecting anyone. The cut goes pro-rata to headroom first;
 *   anything beyond the total headroom is spread pro-rata to load and disconnects homes (estimated). A cut
 *   beyond the combined peak is capped there (every gateway DT at 0 kW) and the rest is reported as unmet_kw.
 * - Feeder open: every DT on the feeder goes to 0 kW and the batteries are locked out (anti-islanding).
 */
export function allocateCut(dts: SldcDt[], ins: SldcInstruction): SldcOutcome {
  if (!Number.isFinite(ins.mw) || ins.mw < 0) return { ok: false, error: "Enter the reduction in MW (0 or more)." };
  const span = windowSpan(ins.from, ins.to);
  if (!span) return { ok: false, error: "Enter From and To as HH:MM; they must differ." };
  const pf = ins.pf ?? ASSUMED_PF;
  const onFeeder = dts.filter((d) => d.feeder === ins.feeder);
  const unmapped = dts.filter((d) => d.feeder == null).map((d) => d.dt_id);
  const gw = onFeeder.filter((d) => d.gateway);
  const at = (d: SldcDt, h: number) => Math.max(0, d.forecast_p50[h] ?? 0);
  // Combined peak of the gateway DTs (all DTs on the feeder when none has a gateway).
  const basis = gw.length ? gw : onFeeder;
  const peak_hour = span.hours.reduce((best, h) => (basis.reduce((s, d) => s + at(d, h), 0) > basis.reduce((s, d) => s + at(d, best), 0) ? h : best), span.hours[0]);
  const requested = ins.mw * 1000;
  const noGateway = onFeeder.filter((d) => !d.gateway).map((d) => ({ dt_id: d.dt_id, rating_kva: d.rating_kva, forecast_kw: at(d, peak_hour) }));
  const open_kw = onFeeder.reduce((s, d) => s + at(d, peak_hour), 0);

  const base = gw.map((d) => {
    const load = at(d, peak_hour);
    const floor = Math.min(load, (d.homes * ESSENTIAL_BAND_W * BANDED_DIVERSITY) / 1000);
    const batt = batteryKw(d, span.window_h);
    const minHold = Math.max(0, floor - batt);
    return { d, load, floor, batt, minHold, headroom: Math.max(0, load - minHold) };
  });
  const combined = base.reduce((s, x) => s + x.load, 0);
  const headroom = base.reduce((s, x) => s + x.headroom, 0);

  const mk = (x: (typeof base)[number], cut: number, cap: number): DtAllocation => {
    const short = Math.max(0, x.minHold - cap);
    const perHome = (ESSENTIAL_BAND_W * BANDED_DIVERSITY) / 1000;
    const homesOff = short > 1e-9 ? Math.min(x.d.homes, Math.ceil(short / perHome - 1e-9)) : 0;
    return {
      dt_id: x.d.dt_id, rating_kva: x.d.rating_kva, homes: x.d.homes, forecast_kw: x.load, cut_kw: cut, cap_kw: cap,
      cap_kva: cap / pf, cap_pct_rating: (cap / pf / x.d.rating_kva) * 100, essential_floor_kw: x.floor, battery_kw: x.batt,
      min_hold_kw: x.minHold, homes_off: homesOff, holds: homesOff === 0,
    };
  };

  if (ins.feederOpen) {
    const rows = base.map((x) => ({ ...mk(x, x.load, 0), battery_kw: 0, min_hold_kw: x.floor, homes_off: x.d.homes, holds: false }));
    return {
      ok: true, ...span, peak_hour, pf, requested_kw: requested, combined_peak_kw: combined, headroom_kw: headroom,
      total_cut_kw: open_kw, feasible: true, unmet_kw: Math.max(0, requested - open_kw), homes_off: onFeeder.reduce((s, d) => s + d.homes, 0), rows, noGateway, unmapped,
      feederOpen: true, open_kw,
    };
  }

  const feasible = combined > 0 && requested <= combined + 1e-9;
  const target = Math.min(requested, combined);
  const fromHeadroom = Math.min(target, headroom);
  const beyond = target - fromHeadroom;
  const restLoad = base.reduce((s, x) => s + (x.load - x.headroom), 0);
  const rows = base.map((x) => {
    let cut = headroom > 0 ? (fromHeadroom * x.headroom) / headroom : 0;
    if (beyond > 0 && restLoad > 0) cut += (beyond * (x.load - x.headroom)) / restLoad;
    cut = Math.min(x.load, cut);
    return mk(x, cut, Math.max(0, x.load - cut));
  });
  const total = rows.reduce((s, r) => s + r.cut_kw, 0);
  return {
    ok: true, ...span, peak_hour, pf, requested_kw: requested, combined_peak_kw: combined, headroom_kw: headroom,
    total_cut_kw: total, feasible, unmet_kw: Math.max(0, requested - total), homes_off: rows.reduce((s, r) => s + r.homes_off, 0),
    rows, noGateway, unmapped, feederOpen: false, open_kw,
  };
}

const r1 = (x: number) => Math.round(x * 10) / 10;

/** CSV rows (rounded, units in the header) for the caps, including the non-SAANJH DTs on the feeder. */
export function capsCsv(res: SldcResult, ins: SldcInstruction) {
  const header = ["instruction_ref", "received", "feeder_11kv", "window_ist", "feeder_open", "dt_id", "saanjh_gateway",
    "forecast_p50_kw", "cut_kw", "cap_kw", "cap_kva", "cap_pct_of_rated_kva", "essential_floor_kw", "battery_kw_sustained",
    "min_hold_kw", "homes_off_est", "unmet_kw_instruction", "power_factor"];
  const common = { instruction_ref: ins.ref, received: ins.received, feeder_11kv: ins.feeder, window_ist: `${ins.from}-${ins.to}`, feeder_open: res.feederOpen ? "yes" : "no", unmet_kw_instruction: r1(res.unmet_kw), power_factor: res.pf };
  const rows: Record<string, string | number>[] = [
    ...res.rows.map((r) => ({ ...common, dt_id: r.dt_id, saanjh_gateway: "yes", forecast_p50_kw: r1(r.forecast_kw), cut_kw: r1(r.cut_kw), cap_kw: r1(r.cap_kw),
      cap_kva: r1(r.cap_kva), cap_pct_of_rated_kva: r1(r.cap_pct_rating), essential_floor_kw: r1(r.essential_floor_kw), battery_kw_sustained: r1(r.battery_kw),
      min_hold_kw: r1(r.min_hold_kw), homes_off_est: r.homes_off })),
    ...res.noGateway.map((r) => ({ ...common, dt_id: r.dt_id, saanjh_gateway: res.feederOpen ? "no (feeder open)" : "no (not capped; counts toward the unmet residual)", forecast_p50_kw: r1(r.forecast_kw), cut_kw: "", cap_kw: "",
      cap_kva: "", cap_pct_of_rated_kva: "", essential_floor_kw: "", battery_kw_sustained: "", min_hold_kw: "", homes_off_est: "" })),
  ];
  return { header, rows };
}
