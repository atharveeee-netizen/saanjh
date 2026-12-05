"""AC power-flow check of a feeder load profile with PyPSA.

Model: the DT low-voltage bus is the slack bus at nominal voltage; one lumped, balanced
three-phase LT line feeds a load-centre bus carrying the whole neighbourhood load at the
configured power factor. Results are tail-end phase voltage and line losses. This is a
simplified feeder (no per-phase imbalance, no distributed loads along the line); every
result that uses it states so.

The year-long engine uses a cheaper linear voltage-drop model (simulation/voltage.py);
``validate_annual`` checks it against this power flow on the exported replay days.
"""
import logging
import warnings

import numpy as np
import pandas as pd

logging.getLogger("pypsa").setLevel(logging.WARNING)
logging.getLogger("linopy").setLevel(logging.WARNING)


def run_power_flow(load_kw, cfg):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        return _run_power_flow(load_kw, cfg)


def _run_power_flow(load_kw, cfg):
    import pypsa

    elec = cfg["electrical"]
    v_phase = elec["voltage_nominal_v"]
    v_ll_kv = v_phase * np.sqrt(3) / 1000.0
    pf = elec["power_factor"]
    line = elec["lt_feeder"]

    load_kw = np.asarray(load_kw, dtype=float)
    n = pypsa.Network()
    n.set_snapshots(pd.RangeIndex(len(load_kw)))
    n.add("Bus", "dt_lv", v_nom=v_ll_kv)
    n.add("Generator", "dt_secondary", bus="dt_lv", control="Slack")
    n.add("Bus", "load_centre", v_nom=v_ll_kv)
    n.add("Line", "lt_feeder", bus0="dt_lv", bus1="load_centre",
          r=line["r_ohm"], x=line["x_ohm"], s_nom=line["s_nom_mva"])
    p_mw = load_kw / 1000.0
    q_mvar = p_mw * np.tan(np.arccos(pf))
    n.add("Load", "neighbourhood", bus="load_centre", p_set=p_mw, q_set=q_mvar)
    n.pf()

    v_pu = n.buses_t.v_mag_pu["load_centre"].to_numpy()
    loss_kw = (n.lines_t.p0["lt_feeder"].to_numpy() + n.lines_t.p1["lt_feeder"].to_numpy()) * 1000.0
    return pd.DataFrame({
        "voltage_pu": v_pu,
        "voltage_v": v_pu * v_phase,
        "line_loss_kw": np.maximum(0.0, loss_kw),
    })


def compare_with_linear_model(net_kw, cfg):
    """AC power flow vs the engine's linear tail-voltage model for one load series."""
    from simulation.voltage import linear_tail_voltage
    net_kw = np.asarray(net_kw, dtype=float)
    pf = run_power_flow(net_kw, cfg)
    lin = linear_tail_voltage(net_kw, cfg)
    err = pf["voltage_v"].to_numpy() - lin
    v_low = cfg["electrical"]["voltage_nominal_v"] * cfg["electrical"]["voltage_low_limit_pu"]
    return {
        "blocks": int(len(net_kw)),
        "max_abs_error_v": float(np.abs(err).max()),
        "mean_error_v": float(err.mean()),
        "min_voltage_pypsa_v": float(pf["voltage_v"].min()),
        "min_voltage_linear_v": float(lin.min()),
        "low_voltage_blocks_pypsa": int((pf["voltage_v"] < v_low).sum()),
        "low_voltage_blocks_linear": int((lin < v_low).sum()),
        "line_loss_kwh": float(pf["line_loss_kw"].sum() * 0.25),
    }


def validate_annual(scenarios=("peri_urban_low_income", "mixed_urban")):
    """Validate the engine's simplified voltage model on the exported replay days.

    Reads the seed-0 year-long timeseries written by simulation/run_year.py, takes the
    replay days chosen by backend/export.py, and runs a PyPSA AC power flow on the DT net
    load (baseline and SAANJH) for every block of those days. Writes the comparison to
    results.json["pypsa_validation"]. The year-long results use the linear model
    (min_tail_voltage_v, low_voltage_hours); this checks it.
    """
    import json
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from backend.export import pick_days
    from simulation.config import load_config, repo_path

    cfg = load_config()
    out = {"label": "SIMULATED: AC power flow (PyPSA, lumped balanced LT feeder) vs the linear model",
           "method": ("PyPSA AC power flow of the seed-0 DT net load on every exported replay day, compared "
                      "block by block with the linear voltage-drop model the year-long engine uses for "
                      "min_tail_voltage_v and low_voltage_hours. Blocks with the 11 kV feeder open (no "
                      "supply) are excluded. The feeder is one lumped balanced line, so per-phase imbalance "
                      "and distributed loads are not represented."),
           "scenarios": {}}
    for name in scenarios:
        ts = {p: pd.read_csv(repo_path("simulation", "results", "timeseries", f"{name}_{p}.csv"))
              for p in ("baseline", "saanjh")}
        days, _, _ = pick_days(ts["saanjh"])
        out["scenarios"][name] = {"days": [str(ts["saanjh"].loc[ts["saanjh"].day == d, "date"].iloc[0]) for d in days]}
        for p, t in ts.items():
            sel = t[t.day.isin(days) & ~t["feeder_open"].astype(bool)]
            out["scenarios"][name][p] = compare_with_linear_model(sel["net_kw"].to_numpy(), cfg)
    path = repo_path("simulation", "results", "results.json")
    with open(path, encoding="utf-8") as f:
        res = json.load(f)
    res["pypsa_validation"] = out
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    return out


if __name__ == "__main__":
    import json as _json
    print(_json.dumps(validate_annual(), indent=1))
