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
