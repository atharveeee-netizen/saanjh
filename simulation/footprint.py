"""How do CO2 emissions and local technical losses change with SAANJH? A range, not a claim.

    python -m simulation.footprint                # 3 seeds, both DTs, about a minute
    python -m simulation.footprint --seeds 5

Runs today's LT-feeder rotation and SAANJH (right-sized battery, DT-level allocation) on the
same homes, weather and shortfalls, then compares what each draws from the grid:

* CO2: the extra grid energy, valued at three emission factors, against three comparisons
  (homes sitting in the dark; homes buying their own inverters; homes running small gensets).
* Losses: I2R loss in the transformer and the lumped LT feeder, block by block.

Writes simulation/results/footprint.json. It never touches results.json.
"""
import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from simulation.config import load_config, repo_path
from simulation.engine import Scenario, run
from simulation.metrics import run_metrics

OUT = repo_path("simulation", "results", "footprint.json")
SCENARIOS = {"peri_urban_low_income": (75, 30), "mixed_urban": (50, 20)}  # right-sized batteries
# kg CO2 per kWh. [SOURCE: CEA CO2 Baseline Database, User Guide v19.0 (Dec 2023), FY 2022-23,
# Tables S-1 and S-2, adjusted for cross-border transfers]
EF_AVERAGE = 0.716      # all generation including renewables and captive injection
EF_MARGIN = 0.971       # simple operating margin: the thermal stations that follow load
EF_CURTAILED = 0.0      # [ASSUMPTION] best case: midday solar that would otherwise be switched off
MIDDAY_H = (9, 16)      # [ASSUMPTION] solar charging window, as in docs/CARBON.md
# Small genset: IPCC 2006 default for diesel 74,100 kg CO2/TJ = 0.267 kg per kWh of fuel heat.
DIESEL_KG_PER_KWH_HEAT = 74100 / 277777.78
GENSET_EFFICIENCY = {"low": 0.30, "base": 0.25, "high": 0.20}  # [ASSUMPTION] small sets at part load
# Battery manufacture. [SOURCE: Emilsson and Dahllof, IVL C444 (2019): 61-106 kg CO2e per kWh of
# vehicle lithium-ion capacity; not an LFP-specific figure]
EMBODIED_KG_PER_KWH = {"low": 61, "high": 106}
BATTERY_LIFE_Y = 10     # [ASSUMPTION] same horizon as the economics
DT_FULL_LOAD_COPPER_KW = 1.5  # [ASSUMPTION] order of magnitude for a 100 kVA 11/0.433 kV unit; check the nameplate


def _task(args):
    name, seed = args
    kwh, kw = SCENARIOS[name]
    sc = Scenario(name, seed)
    cfg = sc.cfg
    pf, v = cfg["electrical"]["power_factor"], cfg["electrical"]["voltage_nominal_v"]
    r_lt, rating = cfg["electrical"]["lt_feeder"]["r_ohm"], cfg["transformer"]["rating_kva"]
    out = {"scenario": name, "seed": seed}
    for policy in ("baseline", "saanjh"):
        over = {"cb_override": {"capacity_kwh": kwh, "power_kw": kw}} if policy == "saanjh" else {}
        r = run(sc, policy, **over)
        m = run_metrics(r)
        net = r.timeseries["net_kw"].to_numpy(float)
        hour = (np.arange(len(net)) % 96) / 4
        imp = np.maximum(net, 0) * 0.25
        mid = (hour >= MIDDAY_H[0]) & (hour < MIDDAY_H[1])
        kva = np.abs(net) / pf
        amps = kva * 1000 / (3 * v)
        out[policy] = {
            "import_kwh": imp.sum(), "import_midday_kwh": imp[mid].sum(),
            "export_kwh": (np.maximum(-net, 0) * 0.25).sum(),
            "dt_copper_loss_kwh": (DT_FULL_LOAD_COPPER_KW * (kva / rating) ** 2).sum() * 0.25,
            "lt_line_loss_kwh": (3 * amps ** 2 * r_lt / 1000).sum() * 0.25,
            "energy_not_served_kwh": m["energy_not_served_kwh"],
            "cb_out_kwh": (m.get("community_battery") or {}).get("discharged_kwh", 0.0),
            "cb_in_kwh": (m.get("community_battery") or {}).get("charged_kwh", 0.0),
        }
    return out


def _range(row, kwh):
    """kg CO2 per year, added (+) or avoided (-), for one DT and seed."""
    b, s = row["baseline"], row["saanjh"]
    extra = s["import_kwh"] - b["import_kwh"]
    extra_mid = s["import_midday_kwh"] - b["import_midday_kwh"]
    served = b["energy_not_served_kwh"] - s["energy_not_served_kwh"]
    eta_home = load_config()["inverter_battery"]["round_trip_efficiency"]
    genset = {k: DIESEL_KG_PER_KWH_HEAT / e for k, e in GENSET_EFFICIENCY.items()}
    add = {"low": max(extra - max(extra_mid, 0), 0) * EF_AVERAGE + max(extra_mid, 0) * EF_CURTAILED,
           "average_grid": extra * EF_AVERAGE, "high": extra * EF_MARGIN}
    return {
        "extra_grid_kwh": extra, "extra_grid_midday_kwh": extra_mid, "extra_energy_served_kwh": served,
        "vs_homes_in_the_dark_kg": add,
        # The same extra energy, delivered by home inverters charged from the same grid.
        "vs_home_inverters_kg": {"average_grid": (extra - served / eta_home) * EF_AVERAGE,
                                 "high": (extra - served / eta_home) * EF_MARGIN},
        # The same extra energy from small diesel sets, and the share of it that breaks even.
        "vs_gensets_kg": {"average_grid": add["average_grid"] - served * genset["base"],
                          "high": add["high"] - served * genset["low"]},
        "genset_share_to_break_even": {"average_grid": add["average_grid"] / (served * genset["base"]),
                                       "high": add["high"] / (served * genset["low"])},
        "embodied_kg_per_year": {k: v * kwh / BATTERY_LIFE_Y for k, v in EMBODIED_KG_PER_KWH.items()},
    }


def _losses(row):
    out = {}
    for p in ("baseline", "saanjh"):
        q = row[p]
        loss = q["dt_copper_loss_kwh"] + q["lt_line_loss_kwh"]
        out[p] = {"dt_copper_kwh": q["dt_copper_loss_kwh"], "lt_line_kwh": q["lt_line_loss_kwh"], "total_kwh": loss,
                  "pct_of_import": 100 * loss / q["import_kwh"]}
    return out


def _mean(items):
    if isinstance(items[0], dict):
        return {k: _mean([i[k] for i in items]) for k in items[0]}
    return float(np.mean(items))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) // 3)))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(_task, [(n, s) for s in range(a.seeds) for n in SCENARIOS]))
    out = {"label": ("SIMULATED range, added after the December 2026 submission. Not a carbon-saving claim: no emissions, "
                     "generator use or losses were measured."),
           "seeds": a.seeds, "regime": "dt_allocation",
           "inputs": {"ef_average_kg_per_kwh": EF_AVERAGE, "ef_operating_margin_kg_per_kwh": EF_MARGIN,
                      "ef_curtailed_midday_kg_per_kwh": EF_CURTAILED, "midday_hours": list(MIDDAY_H),
                      "genset_kg_per_kwh": {k: DIESEL_KG_PER_KWH_HEAT / e for k, e in GENSET_EFFICIENCY.items()},
                      "embodied_kg_per_kwh": EMBODIED_KG_PER_KWH, "battery_life_years": BATTERY_LIFE_Y,
                      "dt_full_load_copper_kw": DT_FULL_LOAD_COPPER_KW,
                      "lt_feeder_r_ohm": load_config()["electrical"]["lt_feeder"]["r_ohm"],
                      "source_grid": "CEA CO2 Baseline Database User Guide v19.0, FY 2022-23, Tables S-1 and S-2"},
           "scenarios": {}}
    for n, (kwh, kw) in SCENARIOS.items():
        mine = [r for r in rows if r["scenario"] == n]
        out["scenarios"][n] = {"battery": {"capacity_kwh": kwh, "power_kw": kw},
                               "energy": {p: _mean([r[p] for r in mine]) for p in ("baseline", "saanjh")},
                               "co2": _mean([_range(r, kwh) for r in mine]),
                               "losses": _mean([_losses(r) for r in mine])}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"Wrote {a.out} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
