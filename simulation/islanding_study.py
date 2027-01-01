"""What changes if the DT can run as an island while the 11 kV feeder is open?

    python -m simulation.islanding_study                # 10 seeds, both DTs
    python -m simulation.islanding_study --seeds 2 --workers 4

The submitted results report +0 for SAANJH under 11 kV feeder opening (today's practice),
because the community battery has to lock out. This study repeats that regime with the
phase-2 islanding mode of simulation/engine.py (config ``islanding``, off by default). It uses
the same homes, weather, outages and calibration as the published feeder-opening runs, and the
same number of seeds.

Writes simulation/results/islanding.json. It never touches results.json.
"""
import argparse
import copy
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from simulation import economics_engine as eco
from simulation.config import load_config, repo_path
from simulation.engine import Scenario, run
from simulation.metrics import run_metrics

OUT = repo_path("simulation", "results", "islanding.json")
SCENARIOS = ["peri_urban_low_income", "mixed_urban"]
ON = {"enabled": True}
# key -> (label, feeder-open share, islanding settings, battery)
VARIANTS = {
    "locked_out": ("Battery locked out (as submitted)", 1.0, {"enabled": False}, (100, 40)),
    "island_75_30": ("Islanding, 75 kWh / 30 kW", 1.0, ON, (75, 30)),
    "island_100_40": ("Islanding, 100 kWh / 40 kW", 1.0, ON, (100, 40)),
    "island_100_60": ("Islanding, 100 kWh / 60 kW", 1.0, ON, (100, 60)),
    "island_150_60": ("Islanding, 150 kWh / 60 kW", 1.0, ON, (150, 60)),
    "island_100_40_band250": ("Islanding, 100 kWh / 40 kW, 250 W band", 1.0, {**ON, "band_w": 250}, (100, 40)),
    "half_open_locked_out": ("Half the events open the feeder, battery locked out", 0.5, {"enabled": False}, (100, 40)),
    "half_open_island_100_40": ("Half the events open the feeder, islanding, 100 kWh / 40 kW", 0.5, ON, (100, 40)),
}
KEYS = ("essential_supply_availability", "outage_hours_per_home", "energy_not_served_kwh",
        "essential_household_hours", "feeder_open_hours_per_home", "meter_trip_hours_per_home",
        "meter_trips_per_home", "banded_hours_per_home", "share_of_homes_capped", "dt_overload_hours")


def _task(args):
    name, seed, share = args
    sc = Scenario(name, seed, overrides={"grid": {"feeder_open_share": share}})
    base_cfg = sc.cfg
    rows = []
    for key, (_, s, isl, (kwh, kw)) in VARIANTS.items():
        if s != share:
            continue
        sc.cfg = copy.deepcopy(base_cfg)
        sc.cfg["islanding"].update(isl)
        r = run(sc, "saanjh", cb_override={"capacity_kwh": kwh, "power_kw": kw}, record_days=[])
        m = run_metrics(r)
        cb = m["community_battery"]
        row = {k: m[k] for k in KEYS}
        row.update({"saifi": m["reliability_indices"]["saifi"], "gini": m["fairness_outage_hours"]["gini"],
                    "relay_kwh": m["flexibility"]["inverter_relay_kwh"],
                    "cb_out": cb["discharged_kwh"], "cb_in": cb["charged_kwh"], "efc": cb["equivalent_full_cycles"],
                    "low_income_availability": m["by_segment"]["low_income"]["essential_supply_availability"],
                    **{f"island_{k}": v for k, v in r.ledger.get("islanding", {}).items()}})
        rows.append({"scenario": name, "seed": seed, "variant": key, "metrics": row})
    return rows


def _stat(v):
    v = np.asarray(v, dtype=float)
    return {"mean": float(v.mean()), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90))}


def _cost(res, cfg, scenario, key, agg, ref, kit):
    """Cost of the battery plus the islanding kit, valued on the feeder-opening regime."""
    _, _, _, (kwh, kw) = VARIANTS[key]
    e = copy.deepcopy(eco.load_inputs()[0])
    e["hardware"]["battery_installation_civil"] += kit
    g = lambda k: agg[k]["mean"]
    x = {"relay_kwh": g("relay_kwh"), "cb_out": g("cb_out"), "cb_in": g("cb_in"), "efc": g("efc"),
         "energy_not_served_kwh": g("energy_not_served_kwh"),
         "baseline_energy_not_served_kwh": ref["energy_not_served_kwh"]["mean"],
         "essential_supply_availability": g("essential_supply_availability"),
         "outage_hours_per_home": g("outage_hours_per_home"), "banded_hours_per_home": g("banded_hours_per_home"),
         "meter_trips_per_home": g("meter_trips_per_home"), "meter_trip_hours_per_home": g("meter_trip_hours_per_home"),
         "share_of_homes_capped": g("share_of_homes_capped"), "dt_overload_hours": g("dt_overload_hours"),
         "preserved": g("essential_household_hours") - ref["essential_household_hours"]["mean"],
         "basis": "islanding study"}
    m = eco.scenario_economics(res, cfg, scenario, "reliability_only", e, option="new_lfp",
                               battery={"capacity_kwh": kwh, "power_kw": kw}, inputs=x, dfpo=False)
    return {"kit_rs": kit, "upfront_rs": m["capex"]["total"], "npv_rs": m["no_dfpo_npv"],
            "annualised_cost_rs": m["annualised_cost"],
            "household_hours_preserved": x["preserved"],
            "cost_per_household_hour_rs": m["cost_per_household_hour_preserved"],
            "net_cost_per_home_month_rs": m["net_cost_per_home_per_month_no_dfpo"],
            "voll_breakeven_rs_per_kwh": m["societal"]["voll_breakeven_per_kwh"],
            "blended_voll_rs_per_kwh": m["societal"]["blended_voll_per_kwh"]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=max(1, min(10, (os.cpu_count() or 2) - 4)))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    t0 = time.time()
    tasks = [(n, s, sh) for s in range(a.seeds) for n in SCENARIOS for sh in (1.0, 0.5)]
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for i, r in enumerate(ex.map(_task, tasks, chunksize=1), 1):
            rows += r
            print(f"{i}/{len(tasks)} tasks, {time.time() - t0:.0f} s", flush=True)

    cfg = load_config()
    with open(repo_path("simulation", "results", "results.json"), "r", encoding="utf-8") as f:
        res = json.load(f)
    out = {"label": ("SIMULATED. Phase-2 islanding study, added after the December 2026 submission. Nothing here "
                     "was tested on hardware, and islanding needs a protection study and DISCOM approval."),
           "seeds": a.seeds, "settings": cfg["islanding"], "scenarios": {}}
    kit = cfg["islanding"]["kit_cost_rs"]
    for n in SCENARIOS:
        block = {}
        for key, (label, share, _, (kwh, kw)) in VARIANTS.items():
            ms = [r["metrics"] for r in rows if r["scenario"] == n and r["variant"] == key]
            agg = {k: _stat([m[k] for m in ms]) for k in ms[0]}
            block[key] = {"label": label, "feeder_open_share": share, "capacity_kwh": kwh, "power_kw": kw, **agg}
        for key in block:
            if key.startswith("island_"):
                block[key]["economics"] = {c: _cost(res, cfg, n, key, block[key], block["locked_out"], v)
                                           for c, v in kit.items()}
        published = res["annual"]["scenarios"][n].get("regimes", {}).get("feeder_opening", {})
        out["scenarios"][n] = {"published_feeder_opening": published, "variants": block}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    print(f"Wrote {a.out} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
