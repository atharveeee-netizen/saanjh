import { useQuery } from "@tanstack/react-query";
import { api, SYNC_HINT } from "./api";

export interface FleetRow {
  dt_id: string;
  name: string;
  location_label: string;
  homes: number;
  rating_kva: number;
  segment_mix: string;
  risk_p90_kwh: number;
  risk_p50_kwh: number;
  p_any: number;
  /** Hourly P50 forecast of net DT load for the forecast date (24 values, kW). */
  forecast_p50: number[];
  drillable: boolean;
  /** The DT's simulated year under the policy it runs: SAANJH (trips and lockouts included) if equipped, else baseline. */
  outage_hours_year: number | null;
  /** False for a DT without a SAANJH gateway (counted at baseline). Absent in older bundles. */
  equipped?: boolean;
  outage_case?: string;
  /** What-if for an unequipped DT: its SAANJH outage hours had it been equipped. */
  outage_hours_year_if_equipped?: number | null;
  feeder_11kv?: string;
  /** "seed0_replay" | "mean_30_seeds" (FR-B). */
  basis?: string;
}

export interface FleetBundle {
  date: string;
  label: string;
  rows: FleetRow[];
  basis?: string;
}

function isFleet(x: unknown): x is FleetBundle {
  return typeof x === "object" && x !== null && Array.isArray((x as FleetBundle).rows)
    && (x as FleetBundle).rows.every((r) => typeof r?.dt_id === "string" && Array.isArray(r.forecast_p50));
}

export function useFleet() {
  return useQuery({
    queryKey: ["fleet"],
    queryFn: async () => {
      let d: unknown;
      try { d = await api.fleet(); } catch { throw new Error(`fleet.json is missing. ${SYNC_HINT}`); }
      if (!isFleet(d)) throw new Error(`fleet.json has an unexpected shape. ${SYNC_HINT}`);
      return d;
    },
  });
}
