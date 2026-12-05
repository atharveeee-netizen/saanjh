import type { FleetRow } from "../data/fleet";

export interface SldcInstruction { feeder: string; mw: number; from: string; to: string; feederOpen: boolean }
export interface DtAllocation {
  dt_id: string; rating_kva: number; forecast_kw: number; cut_kw: number; cap_kw: number; cap_pct_rating: number;
}
export interface SldcResult { rows: DtAllocation[]; total_forecast_kw: number; total_cut_kw: number; feasible: boolean; hours: number[] }

const hourOf = (hhmm: string) => Number(hhmm.slice(0, 2)) || 0;

/** Hours of the day covered by from–to (to exclusive), wrapping past midnight. */
export function windowHours(from: string, to: string) {
  const a = hourOf(from), b = hourOf(to);
  const hs: number[] = [];
  for (let h = a; hs.length < 24; h = (h + 1) % 24) {
    if (hs.length && h === b) break;
    hs.push(h);
    if (a === b) break;
  }
  return hs;
}

/**
 * Split an SLDC/ALDC "reduce by X MW" instruction across the DTs on a feeder, pro-rata to each DT's
 * forecast P50 net load over the window (peak hour of the window, so the cap holds for the whole window).
 * cap = forecast − share of the cut. With "whole feeder open" every DT goes to 0 kW and batteries are
 * locked out by anti-islanding.
 */
export function allocateCut(rows: FleetRow[], ins: SldcInstruction): SldcResult {
  const hours = windowHours(ins.from, ins.to);
  const load = rows.map((r) => Math.max(0, ...hours.map((h) => r.forecast_p50[h] ?? 0)));
  const total = load.reduce((s, x) => s + x, 0);
  const cut = Math.max(0, ins.mw) * 1000;
  if (ins.feederOpen) {
    return {
      hours, total_forecast_kw: total, total_cut_kw: total, feasible: true,
      rows: rows.map((r, i) => ({ dt_id: r.dt_id, rating_kva: r.rating_kva, forecast_kw: load[i], cut_kw: load[i], cap_kw: 0, cap_pct_rating: 0 })),
    };
  }
  const feasible = cut <= total && total > 0;
  return {
    hours, total_forecast_kw: total, total_cut_kw: feasible ? cut : total, feasible,
    rows: rows.map((r, i) => {
      const c = total > 0 ? Math.min(load[i], (cut * load[i]) / total) : 0;
      const cap = Math.max(0, load[i] - c);
      return { dt_id: r.dt_id, rating_kva: r.rating_kva, forecast_kw: load[i], cut_kw: c, cap_kw: cap, cap_pct_rating: (cap / r.rating_kva) * 100 };
    }),
  };
}
