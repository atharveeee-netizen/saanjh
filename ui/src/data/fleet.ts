import { useQuery } from "@tanstack/react-query";
import { API, apiJson } from "./api";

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
  forecast_p50: number[];
  drillable: boolean;
  outage_hours_year: number | null;
}

export interface FleetBundle {
  date: string;
  label: string;
  rows: FleetRow[];
}

export function useFleet() {
  return useQuery({
    queryKey: ["fleet"],
    queryFn: () =>
      API
        ? apiJson<FleetBundle>("/api/fleet")
        : fetch("./data/fleet.json").then((r) => {
            if (!r.ok) throw new Error("fleet.json is missing. Run python backend/export.py.");
            return r.json() as Promise<FleetBundle>;
          }),
  });
}
