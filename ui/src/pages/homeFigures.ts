// Headline figures for the Home page, read from meta.json (regime_comparison), never typed in.
// Regime A = DT-level allocation (11 kV feeder kept on); regime B = 11 kV feeder opening.

export interface RegimeFigures {
  dt: string;
  baseline: number; // essential-supply availability, 0..1
  saanjh: number;
  baselineOutageH: number; // full-outage hours per home per year
  saanjhOutageH: number;
  feederOpenBaseline: number | null; // regime B availability (baseline = SAANJH)
  feederOpenSaanjh: number | null;
  noDfpoNpv: number | null; // rupees, DISCOM view without DFPO credit
  seeds: number | null;
}

/** Cost of the right-sized battery case: rupees per household-hour kept, against a home inverter. */
export function costFigures(meta: Record<string, any> | undefined, scenario = "peri_urban_low_income") {
  const e = meta?.economics?.scenarios?.[scenario]?.reliability_only;
  const r = meta?.annual?.scenarios?.[scenario]?.right_sized;
  if (!e?.cost_per_household_hour_preserved || !r?.capacity_kwh) return null;
  return {
    perHour: e.cost_per_household_hour_preserved as number,
    inverterPerHour: e.home_inverter_cost_per_backup_hour as number,
    capacityKwh: r.capacity_kwh as number,
    availability: r.saanjh.essential_supply_availability.mean as number,
  };
}

/** One step of the guided demo, built by scripts/render_finale.py from the replay data. */
export interface DemoStep { dt: string; date: string; open_at: string; start: string; end: string; hours: number; baseline_homes_off: number; baseline_homes_off_avg: number; homes_off: number; homes_off_avg: number; meter_trips: number }
/** Work added after the December 2026 submission (backend/data/finale.json; absent in older bundles). */
export interface Finale {
  label: string;
  demo: { calm: DemoStep; hard: DemoStep };
  islanding: { seeds: number; battery: string; peri_locked_out: number; peri_island: number; mixed_locked_out: number; mixed_island: number };
}

export const HOME_DTS = { periUrban: "DT-0423", mixedUrban: "DT-0187" } as const;

/** Percent with one decimal ("97.9%"), so 99.6% is never rounded to 100%. */
export const pct1 = (x: number | null | undefined) => (x == null ? "–" : `${(x * 100).toFixed(1)}%`);
/** Rupees in lakh with one decimal and a real minus sign ("−₹22.1 lakh"). */
export const lakh1 = (x: number | null | undefined) =>
  x == null ? "–" : `${x < 0 ? "−" : ""}₹${(Math.abs(x) / 1e5).toFixed(1)} lakh`;

export function regimeFigures(meta: Record<string, any> | undefined, dt: string): RegimeFigures | null {
  const rc = meta?.regime_comparison?.[dt];
  const a = rc?.dt_allocation?.policies;
  const b = rc?.feeder_opening?.policies;
  if (!a?.baseline || !a?.saanjh) return null;
  return {
    dt,
    baseline: a.baseline.essential_supply_availability,
    saanjh: a.saanjh.essential_supply_availability,
    baselineOutageH: a.baseline.outage_hours_per_home,
    saanjhOutageH: a.saanjh.outage_hours_per_home,
    feederOpenBaseline: b?.baseline?.essential_supply_availability ?? null,
    feederOpenSaanjh: b?.saanjh?.essential_supply_availability ?? null,
    noDfpoNpv: rc?.dt_allocation?.no_dfpo_npv ?? null,
    seeds: rc?.dt_allocation?.seeds ?? null,
  };
}
