"""Year-long, scenario-based evaluation with Monte Carlo seeds.

    python simulation/run_year.py                 # 30 seeds, sensitivity with 10 seeds
    python simulation/run_year.py --seeds 5 --sens-seeds 3

Results are reported for two explicit regimes (config grid.regimes):

    dt_allocation   the DISCOM keeps the 11 kV feeder on and trims supply per transformer
                    (SAANJH's operating precondition; headline, all seeds; the top-level
                    policy blocks of every annual scenario are this regime)
    feeder_opening  today's practice: every shortfall event opens the whole 11 kV feeder
                    (same four policies, sensitivity seeds)

Four policies are run on identical inputs for every scenario and seed:

    baseline            today's practice (LT-feeder rotation)
    baseline_per_home   per-home rotation through smart meters (SAANJH's granularity)
    saanjh_no_battery   SAANJH without the community battery
    saanjh              SAANJH (headline)

Outputs (single source of truth for docs and UI):
    simulation/results/results.json   sections "annual" and "sensitivity"
    simulation/results/montecarlo.csv one row per scenario x policy x seed
    simulation/results/annual/        seed-0 per-home tables, monthly outages, event log
    simulation/results/timeseries/    seed-0 per-block series (large, not committed)
    simulation/results/allocation_calibration.json  per-seed outage calibration
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulation.config import load_config, repo_path
from simulation.engine import Scenario, run, save_calibrations
from simulation.metrics import run_metrics

RESULTS = repo_path("simulation", "results")
SCENARIOS = ["peri_urban_low_income", "mixed_urban"]
NO_BATTERY = {"capacity_kwh": 0, "power_kw": 0}
# label -> (engine policy, community-battery override)
POLICY_RUNS = {
    "baseline": ("baseline", None),
    "baseline_per_home": ("baseline_per_home", None),
    "saanjh_no_battery": ("saanjh", NO_BATTERY),
    "saanjh": ("saanjh", None),
}
POLICY_LABELS = {
    "baseline": "Today's practice (LT-feeder rotation)",
    "baseline_per_home": "Per-home rotation (smart-meter granularity, no SAANJH flexibility)",
    "saanjh_no_battery": "SAANJH without the community battery",
    "saanjh": "SAANJH with the community battery",
}
HEADLINE = [
    ("essential_supply_availability", "Essential-supply availability in shortfall windows", "%"),
    ("outage_hours_per_home", "Outage hours per home per year (off supply incl. meter trips, shortfall only)", "h"),
    ("outage_hours_in_deficit_per_home", "…of which in shortfall windows", "h"),
    ("feeder_open_hours_per_home", "…of which with the 11 kV feeder open", "h"),
    ("outage_hours_dt_level_per_home", "…of which disconnected at the DT", "h"),
    ("meter_trip_hours_per_home", "…of which smart-meter load-limit trips and lockouts", "h"),
    ("banded_hours_per_home", "Hours on essential band per home per year", "h"),
    ("energy_not_served_kwh", "Energy not served (kWh/year)", "kWh"),
    ("energy_curtailed_above_band_kwh", "Energy curtailed above the band (kWh/year)", "kWh"),
    ("dt_overload_hours", "DT overload hours per year", "h"),
    ("dt_peak_loading_pct", "DT peak loading", "%"),
    ("min_tail_voltage_v", "Minimum tail-end voltage (simplified model, V)", "V"),
    ("low_voltage_hours", "Hours below 0.94 pu tail-end voltage (simplified model)", "h"),
]
SENS_KEYS = ("essential_supply_availability", "outage_hours_per_home", "banded_hours_per_home",
             "meter_trip_hours_per_home", "meter_lockout_hours_per_home", "meter_trips_per_home",
             "meter_trips_per_affected_home_event", "feeder_open_hours_per_home", "energy_not_served_kwh",
             "essential_household_hours", "dt_peak_loading_pct", "dt_overload_hours")
RIGHT_SIZE_TARGET = 0.95


def sensitivity_variants(name):
    """param -> list of (value, config overrides, battery override, labels to run).

    A variant with no overrides and no battery override is the base case; its rows are
    taken from the main runs (same seeds). Variants that cannot change the baseline
    policies (band, battery, participation, meter trips) run SAANJH only and reuse the
    main runs' baselines.
    """
    alt_mix = {"peri_urban_low_income": {"low_income": 0.5, "middle": 0.4, "affluent": 0.1},
               "mixed_urban": {"low_income": 0.2, "middle": 0.5, "affluent": 0.3}}[name]
    ladder = [1000, 750, 500, 300]
    S = ("saanjh",)
    BS = ("baseline", "saanjh")
    ALL = tuple(POLICY_RUNS)
    return {
        "essential_band_w": [
            (300, {"essential_band": {"band_w": 300, "ladder_w": ladder}}, None, S),
            (500, {}, None, BS),
            (1000, {"essential_band": {"band_w": 1000, "ladder_w": ladder}}, None, S),
        ],
        "community_battery_kwh": [
            (0, {}, {"capacity_kwh": 0, "power_kw": 0}, S),
            (25, {}, {"capacity_kwh": 25, "power_kw": 10}, S),
            (50, {}, {"capacity_kwh": 50, "power_kw": 20}, S),
            (75, {}, {"capacity_kwh": 75, "power_kw": 30}, S),
            (100, {}, None, BS),
            (200, {}, {"capacity_kwh": 200, "power_kw": 80}, S),
        ],
        "inverter_relay_participation": [
            (0.0, {"participation": {"inverter_relay": 0.0}}, None, S),
            (0.6, {}, None, BS),
            (1.0, {"participation": {"inverter_relay": 1.0}}, None, S),
        ],
        "segment_mix": [
            ("base", {}, None, BS),
            ("more affluent", {"scenarios": {name: {"segment_mix": alt_mix}}}, None, BS),
        ],
        "deficit_share": [
            (0.3, {"outage_calibration": {"deficit_share": 0.3}}, None, BS),
            (0.5, {}, None, BS),
            (0.7, {"outage_calibration": {"deficit_share": 0.7}}, None, BS),
        ],
        "shortfall_depth": [
            ("15-45%", {}, None, BS),
            ("25-60%", {"dispatch": {"shortfall_depth": [0.25, 0.60]}}, None, BS),
        ],
        "feeder_open_share": [
            (0.0, {}, None, ALL),
            (0.25, {"grid": {"feeder_open_share": 0.25}}, None, ALL),
            (0.5, {"grid": {"feeder_open_share": 0.5}}, None, ALL),
            (0.75, {"grid": {"feeder_open_share": 0.75}}, None, ALL),
            (1.0, {"grid": {"feeder_open_share": 1.0}}, None, ALL),  # = regime feeder_opening
        ],
        "meter_peak_to_average": [
            (1.1, {"essential_band": {"meter_trip": {"peak_to_average_median": 1.1}}}, None, S),
            (1.25, {}, None, BS),
            (1.5, {"essential_band": {"meter_trip": {"peak_to_average_median": 1.5}}}, None, S),
        ],
        "meter_target_share": [
            (0.6, {"essential_band": {"meter_trip": {"target_share": 0.6}}}, None, S),
            (0.8, {}, None, BS),
            (0.9, {"essential_band": {"meter_trip": {"target_share": 0.9}}}, None, S),
        ],
        "meter_lockout_after_trips": [
            (1, {"essential_band": {"meter_trip": {"lockout_after_trips": 1}}}, None, S),
            (3, {}, None, BS),
            (5, {"essential_band": {"meter_trip": {"lockout_after_trips": 5}}}, None, S),
        ],
    }


def _task(args):
    """Run several policies on one scenario/seed (one calibration, identical inputs)."""
    name, seed, labels, overrides, cb_override, keep = args
    sc = Scenario(name, seed, overrides=overrides)
    out = []
    for label in labels:
        policy, cbo = POLICY_RUNS[label]
        if label == "saanjh" and cb_override is not None:
            cbo = cb_override
        r = run(sc, policy, cb_override=cbo, record_days=None if keep else [])
        m = run_metrics(r)
        out.append({"scenario": name, "seed": seed, "policy": label, "metrics": m})
        if keep:
            _save_seed0(sc, r, label)
    cal_key = getattr(sc, "calibration_key", None)
    cal = {cal_key: sc.calibration} if (cal_key and seed != 0) else {}
    return out, cal


def _save_seed0(sc, r, label):
    ann = os.path.join(RESULTS, "annual")
    ts = os.path.join(RESULTS, "timeseries")
    os.makedirs(ann, exist_ok=True)
    os.makedirs(ts, exist_ok=True)
    r.homes.to_csv(os.path.join(ann, f"{sc.name}_{label}_homes.csv"), index=False, float_format="%.12g")
    t = r.timeseries
    if label in ("baseline", "saanjh"):
        t.to_csv(os.path.join(ts, f"{sc.name}_{label}.csv"), index=False)
    t["month"] = pd.to_datetime(t["date"]).dt.month
    monthly = t.groupby("month").agg(
        outage_home_hours=("homes_shed", lambda s: s.sum() * sc.step_h),
        banded_home_hours=("homes_banded", lambda s: s.sum() * sc.step_h),
        meter_trip_home_hours=("meter_trip_minutes", lambda s: s.sum() / 60),
        feeder_open_hours=("feeder_open", lambda s: s.sum() * sc.step_h),
        deficit_hours=("unmanaged_gap_kw", lambda s: (s > 0).sum() * sc.step_h),
        unserved_kwh=("unserved_kw", lambda s: s.sum() * sc.step_h),
    ).reset_index()
    monthly["outage_hours_per_home"] = monthly["outage_home_hours"] / sc.fleet.n
    monthly.to_csv(os.path.join(ann, f"{sc.name}_{label}_monthly.csv"), index=False)
    if label == "saanjh":
        with open(os.path.join(ann, f"{sc.name}_events.json"), "w", encoding="utf-8") as f:
            json.dump(r.log, f, indent=1, default=float)


def summarise(values):
    v = np.array([x for x in values if x is not None], dtype=float)
    if not len(v):
        return None
    return {"mean": float(v.mean()), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90))}


def metric_block(ms, flexibility=False):
    agg = {k: summarise([m[k] for m in ms]) for k, _, _ in HEADLINE}
    agg["fairness_outage_gini"] = summarise([m["fairness_outage_hours"]["gini"] for m in ms])
    agg["fairness_curtailment_gini"] = summarise([m["fairness_total_curtailment_hours"]["gini"] for m in ms])
    agg["share_of_homes_with_outage"] = summarise([m["fairness_outage_hours"]["share_of_homes_affected"] for m in ms])
    agg["essential_household_hours"] = summarise([m["essential_household_hours"] for m in ms])
    for k in ("meter_trips_per_home", "meter_lockout_hours_per_home", "meter_lockouts_per_home",
              "meter_trips_per_affected_home_event", "share_of_homes_capped"):
        agg[k] = summarise([m.get(k) for m in ms])
    ri = [m["reliability_indices"] for m in ms]
    agg["reliability_indices"] = {k: summarise([x.get(k) for x in ri])
                                  for k in ("saifi", "saidi_min", "caidi_min", "planned_min", "unplanned_min",
                                            "meter_trip_min", "meter_lockout_min", "feeder_open_min",
                                            "outage_hours_per_home")}
    agg["reliability_indices"]["note"] = ("mean over seeds of per-run indices; saidi_min / 60 = "
                                          "outage_hours_per_home (same runs)")
    agg["by_segment"] = {
        seg: {k: summarise([m["by_segment"][seg][k] for m in ms if seg in m["by_segment"]])
              for k in ("essential_supply_availability", "outage_hours_per_home", "banded_hours_per_home")}
        for seg in ms[0]["by_segment"]
    }
    if flexibility:
        agg["flexibility"] = {k: summarise([m["flexibility"][k] for m in ms]) for k in ms[0]["flexibility"]}
        agg["household_battery_cycles_added_per_year"] = summarise(
            [m["household_battery_cycles_added_per_year"] for m in ms])
        if "community_battery" in ms[0]:
            agg["community_battery"] = {k: summarise([m["community_battery"][k] for m in ms])
                                        for k in ms[0]["community_battery"]}
    return agg


def aggregate(rows, name):
    out = {}
    for label in POLICY_RUNS:
        ms = [r["metrics"] for r in rows if r["scenario"] == name and r["policy"] == label]
        if not ms:
            continue
        out[label] = {"label": POLICY_LABELS[label],
                      **metric_block(ms, flexibility=label.startswith("saanjh"))}
    by_seed = {pol: {r["seed"]: r["metrics"] for r in rows if r["scenario"] == name and r["policy"] == pol}
               for pol in POLICY_RUNS}

    def preserved(ref):
        if any(s is None for s in by_seed[ref]):  # rows without seed ids: pair by order
            pairs = list(zip([r["metrics"] for r in rows if r["scenario"] == name and r["policy"] == "saanjh"],
                             [r["metrics"] for r in rows if r["scenario"] == name and r["policy"] == ref]))
            return summarise([s["essential_household_hours"] - b["essential_household_hours"] for s, b in pairs])
        seeds = sorted(set(by_seed[ref]) & set(by_seed["saanjh"]))
        return summarise([by_seed["saanjh"][s]["essential_household_hours"] - by_seed[ref][s]["essential_household_hours"]
                          for s in seeds])
    out["essential_household_hours_preserved"] = preserved("baseline")
    if by_seed["baseline_per_home"]:
        out["essential_household_hours_preserved_vs_per_home"] = preserved("baseline_per_home")
    return out


def regimes_cfg(cfg):
    return cfg["grid"].get("regimes") or {
        "dt_allocation": {"label": "DT-level allocation", "feeder_open_share": 0.0},
        "feeder_opening": {"label": "11 kV feeder opening (today's practice)", "feeder_open_share": 1.0}}


def feeder_trip_model(cfg, annual_sc, sens_sc):
    """Description of the 11 kV feeder-open model and its effect on the results."""
    share = cfg["grid"].get("feeder_open_share", 0.0)
    b = annual_sc["baseline"]
    eff = []
    for row in (sens_sc or {}).get("feeder_open_share", []):
        eff.append({"feeder_open_share": row["value"],
                    **{lab: {"essential_supply_availability": row[lab]["essential_supply_availability"]["mean"],
                             "outage_hours_per_home": row[lab]["outage_hours_per_home"]["mean"],
                             "feeder_open_hours_per_home": row[lab]["feeder_open_hours_per_home"]["mean"]}
                       for lab in POLICY_RUNS if lab in row}})
    return {
        "label": ("share of shortfall events delivered by opening the whole 11 kV feeder; not measured, so "
                  "reported as two regimes (0 = DT-level allocation, headline; 1 = feeder opening, today's "
                  "practice) and swept in sensitivity"),
        "feeder_open_share": share,
        "regimes": {k: v["feeder_open_share"] for k, v in regimes_cfg(cfg).items()},
        "description": (
            "Indian DISCOMs today usually shed load by opening whole 11 kV feeders at the substation. In a "
            "feeder-open event the DT has no supply, the smart-meter band cannot act, the community battery is "
            "locked out (anti-islanding, no backfeed onto a dead network) and only homes with their own "
            "inverters keep their backed-up circuits. SAANJH needs the DISCOM to allocate shortfall per "
            "transformer instead ('keep the feeder on, trim per transformer'): the headline results hold only "
            "under that regime. Feeder-open flags are drawn per event from a separate seeded stream, "
            "identically for every policy; each regime is calibrated to the same ESMI outage minutes."),
        "counting": (
            "Feeder-open blocks count as shortfall-window blocks and as full disconnection for every home "
            "(outage_hours_per_home includes feeder_open_hours_per_home). Homes with an inverter count as "
            "having essential supply while their own battery carries the backed-up circuits. In a feeder-open "
            "event SAANJH adds nothing (+0): that inverter ride-through happens identically under every "
            "policy."),
        "feeder_open_hours_per_home": b["feeder_open_hours_per_home"],
        "effect_by_share": eff,
        "effect_seeds": None,
    }


def regime_summary(block):
    """Compact per-policy numbers for one regime (for docs, UI meta and reports)."""
    keys = ("essential_supply_availability", "outage_hours_per_home", "feeder_open_hours_per_home",
            "meter_trip_hours_per_home", "meter_trips_per_affected_home_event", "energy_not_served_kwh",
            "banded_hours_per_home")
    return {lab: {k: block[lab][k]["mean"] for k in keys if block[lab].get(k)} for lab in POLICY_RUNS if lab in block}


def right_size_choice(sens_rows, base_capacity, target=RIGHT_SIZE_TARGET):
    """Smallest simulated battery (sensitivity sweep, regime dt_allocation) whose SAANJH
    availability reaches ``target``; None if none does."""
    ok = sorted((float(r["value"]), r["saanjh"]["essential_supply_availability"]["mean"]) for r in sens_rows
                if "saanjh" in r and float(r["value"]) > 0)
    for cap, avail in ok:
        if avail >= target:
            return {"capacity_kwh": cap, "sensitivity_availability": avail, "target": target,
                    "rule": f"smallest simulated size with SAANJH availability >= {target:.0%} under DT-level "
                            "allocation (feeder-open share 0) in the sensitivity sweep"}
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--sens-seeds", type=int, default=10)
    ap.add_argument("--workers", type=int, default=max(1, min(30, (os.cpu_count() or 2))))
    ap.add_argument("--no-sensitivity", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    cfg = load_config()
    for name in SCENARIOS:
        Scenario(name, 0)
    print(f"Seed-0 calibration done in {time.time() - t0:.0f} s", flush=True)

    tasks = [(name, seed, tuple(POLICY_RUNS), {}, None, seed == 0)
             for name in SCENARIOS for seed in range(a.seeds)]
    variants = {name: sensitivity_variants(name) for name in SCENARIOS}
    regimes = regimes_cfg(cfg)
    b_share = regimes["feeder_opening"]["feeder_open_share"]
    b_ov = {"grid": {"feeder_open_share": b_share}}
    sens_tasks = []
    for name in SCENARIOS:
        if a.no_sensitivity:
            opts_by = {"feeder_open_share": [(b_share, b_ov, None, tuple(POLICY_RUNS))]}
        else:
            opts_by = variants[name]
        for param, opts in opts_by.items():
            for value, ov, cb, labels in opts:
                if not ov and cb is None:
                    continue  # base case: reuse the main runs
                for seed in range(a.sens_seeds):
                    sens_tasks.append(((name, param, str(value)), (name, seed, labels, ov, cb, False)))

    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        main_out = list(ex.map(_task, tasks, chunksize=1))
        main_rows = [r for rows, _ in main_out for r in rows]
        cals = {}
        for _, c in main_out:
            cals.update(c)
        save_calibrations(cals)
        print(f"Main runs done in {time.time() - t0:.0f} s", flush=True)
        sens_out = list(ex.map(_task, [t for _, t in sens_tasks], chunksize=1)) if sens_tasks else []
    print(f"Sensitivity runs done in {time.time() - t0:.0f} s", flush=True)

    mc = pd.DataFrame([{"scenario": r["scenario"], "policy": r["policy"], "seed": r["seed"],
                        **{k: r["metrics"][k] for k, _, _ in HEADLINE}} for r in main_rows])
    mc.to_csv(os.path.join(RESULTS, "montecarlo.csv"), index=False)

    # sensitivity: (name, param, value) -> label -> list of metrics
    sens = {}
    for (key, _), (rows, _) in zip(sens_tasks, sens_out):
        for r in rows:
            sens.setdefault(key, {}).setdefault(r["policy"], []).append(r["metrics"])
    main_by = {}
    for r in main_rows:
        if r["seed"] < a.sens_seeds:
            main_by.setdefault((r["scenario"], r["policy"]), []).append(r["metrics"])
    sens_out_json = {}
    if not a.no_sensitivity:
        for name in SCENARIOS:
            sens_out_json[name] = {}
            for param, opts in variants[name].items():
                sens_out_json[name][param] = []
                for value, ov, cb, labels in opts:
                    key = (name, param, str(value))
                    base = not ov and cb is None
                    row = {"value": value}
                    for lab in POLICY_RUNS:
                        if base and lab in labels:
                            ms = main_by.get((name, lab), [])
                        elif lab in labels:
                            ms = sens.get(key, {}).get(lab, [])
                        elif lab == "baseline":
                            # this input cannot change the baseline: reuse the main runs
                            ms = main_by.get((name, lab), [])
                        else:
                            ms = []
                        if not ms:
                            continue
                        row[lab] = {k: summarise([m[k] for m in ms]) for k in SENS_KEYS}
                        if lab == "saanjh":
                            row[lab]["community_battery"] = (
                                {k: summarise([m["community_battery"][k] for m in ms]) for k in ms[0]["community_battery"]}
                                if "community_battery" in ms[0] else None)
                            row[lab]["inverter_relay_kwh"] = summarise([m["flexibility"]["inverter_relay_kwh"] for m in ms])
                    sens_out_json[name][param].append(row)

    # Right-sized battery: rerun the chosen size on every headline seed (regime A).
    rs_choice, rs_rows = {}, {}
    if sens_out_json:
        cb0 = cfg["community_battery"]
        rs_tasks = []
        for name in SCENARIOS:
            ch = right_size_choice(sens_out_json[name].get("community_battery_kwh", []), cb0["capacity_kwh"])
            if ch is None:
                continue
            ch["power_kw"] = ch["capacity_kwh"] * cb0["power_kw"] / cb0["capacity_kwh"]
            rs_choice[name] = ch
            ov = {"capacity_kwh": ch["capacity_kwh"], "power_kw": ch["power_kw"]}
            rs_tasks += [(name, seed, ("saanjh",), {}, ov, False) for seed in range(a.seeds)]
        if rs_tasks:
            with ProcessPoolExecutor(max_workers=a.workers) as ex:
                for rows, _ in ex.map(_task, rs_tasks, chunksize=1):
                    for r in rows:
                        rs_rows.setdefault(r["scenario"], []).append(r)
        print(f"Right-sized runs done in {time.time() - t0:.0f} s", flush=True)

    annual = {"label": "SIMULATED on inputs CALIBRATED TO REAL DATA (see docs/DATA_SOURCES.md)",
              "seeds": a.seeds, "days": 365, "site": cfg["site"],
              "regime": "dt_allocation",
              "regime_note": ("The top-level policy blocks of every scenario are regime dt_allocation (the "
                              "DISCOM allocates shortfall per transformer, no 11 kV feeder opening). They hold "
                              "only under that operating procedure. scenarios.<name>.regimes.feeder_opening is "
                              "today's practice (every shortfall event opens the 11 kV feeder)."),
              "regimes": {k: {**v, "seeds": a.seeds if k == "dt_allocation" else a.sens_seeds}
                          for k, v in regimes.items()},
              "scope": ("Shortfall-driven outages only (deficit_share of ESMI outage minutes); fault outages "
                        "are not modelled."),
              "policies": POLICY_LABELS,
              "monte_carlo": {
                  "calibration": "per seed: each seed's fleet, weather and event draws are calibrated to ESMI",
                  "weather": cfg["simulation"].get("weather_perturbation"),
                  "weather_note": ("Seed 0 uses the real NASA POWER 2023 year. Only one year is available "
                                   "offline, so seeds >= 1 resample its days within each month and add a "
                                   "year-wide temperature anomaly. This varies day order and the mix of days, "
                                   "not inter-annual climate."),
              },
              "dt_limits": {"dispatch_loading_limit_pct": cfg["transformer"]["dispatch_target_pct"],
                            "cea_monitor_pct": cfg["transformer"].get("cea_monitor_pct"),
                            "cea_augment_pct": cfg["transformer"].get("cea_augment_pct")},
              "scenarios": {}}
    for name in SCENARIOS:
        sc = cfg["scenarios"][name]
        seed0 = next(r["metrics"] for r in main_rows if r["scenario"] == name and r["policy"] == "saanjh" and r["seed"] == 0)
        cal = Scenario(name, 0).calibration
        agg = aggregate(main_rows, name)
        annual["scenarios"][name] = {
            "description": " ".join(sc["description"].split()),
            "homes": sc["num_homes"], "transformer_kva": sc["transformer_kva"],
            "segment_mix": sc["segment_mix"], "esmi_category": sc["esmi_category"],
            "calibration": {k: v for k, v in cal.items() if k != "signature"},
            **agg,
            "seed0_saanjh_fairness": seed0["fairness_outage_hours"],
        }
        ftm = feeder_trip_model(cfg, annual["scenarios"][name], sens_out_json.get(name))
        ftm["effect_seeds"] = a.sens_seeds
        annual["scenarios"][name]["feeder_trip_model"] = ftm
        # regime B: the share-1 runs (sensitivity seeds), aggregated like the headline
        b_rows = [{"scenario": name, "policy": lab, "seed": None, "metrics": m}
                  for lab, ms in sens.get((name, "feeder_open_share", str(b_share)), {}).items() for m in ms]
        rb = aggregate(b_rows, name) if b_rows else {}
        ra = {lab: annual["scenarios"][name][lab] for lab in POLICY_RUNS}
        if name in rs_rows:
            base_rows = [r for r in main_rows if r["scenario"] == name and r["policy"] == "baseline"]
            ms = [r["metrics"] for r in sorted(rs_rows[name], key=lambda r: r["seed"])]
            rs_agg = aggregate(base_rows + [{**r, "policy": "saanjh"} for r in rs_rows[name]], name)
            annual["scenarios"][name]["right_sized"] = {
                **rs_choice[name], "seeds": len(ms), "regime": "dt_allocation",
                "label": f"SAANJH with a right-sized {rs_choice[name]['capacity_kwh']:.0f} kWh / "
                         f"{rs_choice[name]['power_kw']:.0f} kW battery, same seeds as the headline",
                "saanjh": {"label": "SAANJH with the right-sized battery", **metric_block(ms, flexibility=True)},
                "essential_household_hours_preserved": rs_agg["essential_household_hours_preserved"],
            }
        annual["scenarios"][name]["regimes"] = {
            "dt_allocation": {
                "label": regimes["dt_allocation"]["label"],
                "feeder_open_share": regimes["dt_allocation"]["feeder_open_share"], "seeds": a.seeds,
                "same_as_top_level": True, "summary": regime_summary(ra)},
            "feeder_opening": {
                "label": regimes["feeder_opening"]["label"], "feeder_open_share": b_share,
                "seeds": a.sens_seeds, "summary": regime_summary(rb) if rb else None,
                **{k: v for k, v in rb.items() if k in POLICY_RUNS},
                "essential_household_hours_preserved": rb.get("essential_household_hours_preserved")},
        }

    path = os.path.join(RESULTS, "results.json")
    data = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    data["annual"] = annual
    if sens_out_json:
        data["sensitivity"] = {"seeds": a.sens_seeds, "label": "SIMULATED", "scenarios": sens_out_json}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print_summary(annual)
    for name, s in annual["scenarios"].items():
        rb = s["regimes"]["feeder_opening"]["summary"] or {}
        print(f"\n{name} regime feeder_opening ({a.sens_seeds} seeds): " + ", ".join(
            f"{lab} {v['essential_supply_availability'] * 100:.1f}%" for lab, v in rb.items()))
    print(f"\nWrote {path} in {time.time() - t0:.0f} s")


def fmt(x, unit):
    if x is None:
        return "–"
    if unit == "%":
        return f"{x * 100:.1f}%" if x <= 1.0001 else f"{x:.0f}%"
    return f"{x:,.1f}"


def print_summary(annual):
    for name, s in annual["scenarios"].items():
        print(f"\n{name} ({s['homes']} homes, {s['transformer_kva']} kVA) — mean of {annual['seeds']} seeds")
        labs = [lab for lab in POLICY_RUNS if lab in s]
        print(f"{'Metric':60s} " + " ".join(f"{lab[:14]:>14s}" for lab in labs))
        for k, label, unit in HEADLINE:
            vals = [s[lab][k]["mean"] if s[lab][k] else None for lab in labs]
            if k == "dt_peak_loading_pct":
                print(f"{label:60s} " + " ".join(f"{v:13.0f}%" for v in vals))
            else:
                print(f"{label:60s} " + " ".join(f"{fmt(v, unit):>14s}" for v in vals))


if __name__ == "__main__":
    main()
