// Illustrative City Grid model: the TypeScript copy of dashboard/city_sim.py (not the validated engine).
// Both read config/city_grid.json; e2e/unit.spec.ts checks this copy against the golden file the Python
// copy writes (ui/e2e/fixtures/city_sim_golden.json), and tests/test_city_sim.py checks the Python side.
import params from "../../../config/city_grid.json" with { type: "json" };

export type ScenarioKey = "normal" | "deficit" | "heatwave" | "feeder_open";
export type DispatchMode = "saanjh" | "baseline";
export type CityStatus = "OK" | "HIGH" | "BANDED" | "SHED" | "FEEDER OPEN";

export interface CityDtSpec {
  id: string; feeder: string; feeder_short: string; ward: string; segment: string;
  rating_kva: number; homes: number; kw_per_home: number; lt_feeders: number;
  bess_kwh: number; bess_kw: number; pv_kwp: number; lora_nodes: number; r_ohm: number; commercial: boolean;
  x: number; y: number; replay: boolean;
}
export interface Scenario { label: string; load_mult: number; cut: number; from: number; to: number; feeder_open: boolean }

export interface DtBlockState {
  spec: CityDtSpec;
  demandKw: number; pvKw: number; netKw: number; allocKw: number | null;
  bessKw: number; bessSocPct: number; loraKw: number; loadingPct: number; tailVoltageV: number;
  homesOk: number; homesBanded: number; homesShed: number; bandW: number;
  status: CityStatus; inDeficit: boolean;
}

export const CITY_DTS = params.dts as CityDtSpec[];
export const SCENARIOS = params.scenarios as Record<ScenarioKey, Scenario>;
export const SCENARIO_KEYS = Object.keys(SCENARIOS) as ScenarioKey[];
export const STEPS: number = params.steps_per_day;
const RESERVE_SOC_PCT = 12;
const BAND_SHARE: Record<number, number> = { 500: 0.55, 750: 0.4, 1000: 0.25 };

function diurnalFactor(t: number, commercial: boolean) {
  const h = t / 4;
  const morning = 0.26 * Math.exp(-(((h - 8.2) / 1.9) ** 2));
  const evening = 0.52 * Math.exp(-(((h - 20.3) / 2.2) ** 2));
  const afternoon = 0.16 * Math.exp(-(((h - 14.5) / 2.6) ** 2));
  return (commercial ? 0.34 : 0.26) + morning + evening + afternoon;
}

function pvFactor(t: number) {
  const h = t / 4;
  if (h < 6 || h > 18.25) return 0;
  return Math.sin((Math.PI * (h - 6)) / 12.25) ** 1.35;
}

function ltSizes(homes: number, lt: number) {
  const base = Math.floor(homes / lt), extra = homes % lt;
  return Array.from({ length: lt }, (_, i) => base + (i < extra ? 1 : 0));
}

/** One DT over the day; the same steps, in the same order, as _simulate_dt in dashboard/city_sim.py. */
export function simulateDt(d: CityDtSpec, sc: Scenario, mode: DispatchMode): DtBlockState[] {
  const ratingKw = d.rating_kva * params.rating_pf;
  const saanjh = mode === "saanjh";
  const hasBess = saanjh && d.bess_kwh > 0;
  let soc = hasBess ? 88 : 0;
  let poolKwh = saanjh ? d.lora_nodes * 0.43 : 0;
  const lt = ltSizes(d.homes, d.lt_feeders);
  const out: DtBlockState[] = [];
  for (let t = 0; t < STEPS; t++) {
    const inShort = sc.from <= t && t < sc.to;
    const demand = (d.homes * d.kw_per_home * diurnalFactor(t, d.commercial)) / params.peak_diurnal * sc.load_mult;
    const pv = d.pv_kwp * 0.82 * pvFactor(t);
    const net = Math.max(4, demand - pv);
    let bess = 0, lora = 0, curtail = 0, banded = 0, shed = 0, bandW = 0, served: number;
    let alloc: number | null = null;
    let status: CityStatus;

    if (hasBess && !inShort && t >= 36 && t < 62 && soc < 92) {
      const chg = Math.min(d.bess_kw * 0.55, ((92 - soc) / 100) * d.bess_kwh * 4);
      bess = -chg;
      soc = Math.min(92, soc + ((chg * 0.25) / d.bess_kwh) * 100);
    }

    if (inShort && sc.feeder_open) {
      // Regime B: the 11 kV feeder is open, the DT is dead, the battery is locked out (no islanding).
      shed = d.homes; served = 0; status = "FEEDER OPEN";
    } else {
      let gap = 0;
      if (inShort) { alloc = net * (1 - sc.cut); gap = net - alloc; }
      const homeKw = net / d.homes;
      if (!saanjh) {
        let n = 0;
        if (gap > 1e-9) n = Math.min(d.lt_feeders, Math.ceil(gap / (net / d.lt_feeders) - 1e-9));
        shed = lt.slice(0, n).reduce((a, b) => a + b, 0);
        served = net * (1 - n / d.lt_feeders);
      } else {
        let rem = gap;
        if (rem > 0.2 && hasBess && soc > RESERVE_SOC_PCT) {
          bess = Math.min(rem, d.bess_kw, ((soc - RESERVE_SOC_PCT) / 100) * d.bess_kwh * 4);
          soc = Math.max(RESERVE_SOC_PCT, soc - ((bess * 0.25) / d.bess_kwh) * 100);
          rem -= bess;
        }
        if (rem > 0.2 && poolKwh > 0.05) {
          lora = Math.min(rem * 0.45, d.lora_nodes * 0.35, poolKwh * 4);
          poolKwh = Math.max(0, poolKwh - lora * 0.25);
          rem -= lora;
        }
        if (rem > 0.2) {
          bandW = rem > ratingKw * 0.16 ? 500 : rem > ratingKw * 0.08 ? 750 : 1000;
          const perHome = homeKw * BAND_SHARE[bandW];
          banded = Math.min(d.homes, Math.ceil(rem / perHome - 1e-9));
          curtail = Math.min(rem, banded * perHome);
          rem -= curtail;
        }
        if (rem > 0.2) shed = Math.min(d.homes - banded, Math.ceil(rem / homeKw - 1e-9));
        served = Math.max(0, net - Math.max(bess, 0) - lora - curtail - shed * homeKw);
      }
      status = shed > 0 ? "SHED" : banded > 0 ? "BANDED" : served > ratingKw * 0.9 ? "HIGH" : "OK";
    }

    out.push({
      spec: d, demandKw: demand, pvKw: pv, netKw: served, allocKw: alloc, bessKw: bess, bessSocPct: soc, loraKw: lora,
      loadingPct: (served / ratingKw) * 100,
      tailVoltageV: shed >= d.homes ? 0 : 232 - (served / ratingKw) * d.r_ohm * 22,
      homesOk: d.homes - banded - shed, homesBanded: banded, homesShed: shed, bandW, status, inDeficit: inShort,
    });
  }
  return out;
}

/** timeline[t] = the six DTs at block t. */
export function simulateCity(scenario: ScenarioKey, mode: DispatchMode): DtBlockState[][] {
  const perDt = CITY_DTS.map((d) => simulateDt(d, SCENARIOS[scenario], mode));
  return Array.from({ length: STEPS }, (_, t) => perDt.map((rows) => rows[t]));
}
