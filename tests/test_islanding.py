"""Phase-2 islanding (docs/ISLANDING.md): off by default, and physically consistent when on."""
import copy
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from simulation.config import load_config, repo_path
from simulation.engine import Scenario, run
from simulation.metrics import run_metrics

CB = {"capacity_kwh": 100, "power_kw": 40}


@pytest.fixture(scope="module")
def pair():
    """One year with every shortfall delivered as an 11 kV feeder opening: locked out, then islanded."""
    sc = Scenario("peri_urban_low_income", seed=0, overrides={"grid": {"feeder_open_share": 1.0}})
    off = run(sc, "saanjh", cb_override=CB)
    sc.cfg = copy.deepcopy(sc.cfg)
    sc.cfg["islanding"]["enabled"] = True
    return sc, off, run(sc, "saanjh", cb_override=CB)


def test_islanding_is_off_by_default_and_not_part_of_the_calibration_key():
    cfg = load_config()
    assert cfg["islanding"]["enabled"] is False
    assert "islanding" not in cfg["grid"]


def test_locked_out_battery_gives_nothing_while_the_feeder_is_open(pair):
    _, off, _ = pair
    ts = off.timeseries
    assert (ts.loc[ts.feeder_open, "battery_kw"] == 0).all()
    assert "islanding" not in off.ledger


def test_island_balances_and_never_exports(pair):
    sc, _, on = pair
    assert on.ledger["max_energy_balance_error_kw"] < 1e-9
    isl = on.timeseries[on.timeseries.feeder_open]
    assert len(isl) and on.ledger["islanding"]["hours"] == pytest.approx(len(isl) / 4)
    np.testing.assert_allclose(isl["net_kw"], 0, atol=1e-9)          # nothing crosses the open isolator
    assert (isl["battery_kw"] >= -1e-9).all()                        # the battery cannot charge from a dead feeder
    headroom = sc.cfg["islanding"]["power_headroom"]
    assert isl["battery_kw"].max() <= CB["power_kw"] * (1 - headroom) + 1e-9
    assert (isl["pv_kw"] == 0).all()                                 # rooftop PV stays off on the island


def test_island_keeps_the_battery_and_inverter_reserves(pair):
    sc, _, on = pair
    lo, hi = on.ledger["community_battery_soc_range"]
    cb = sc.cfg["community_battery"]
    assert lo >= cb["soc_min"] - 1e-9 and hi <= cb["soc_max"] + 1e-9
    assert on.ledger["inverter"]["min_soc_on_relay"] >= sc.cfg["inverter_battery"]["reserve_soc"] - 1e-9


def test_changeover_time_counts_as_outage(pair):
    _, off, on = pair
    assert on.homes["transfer_minutes"].sum() > 0 and off.homes["transfer_minutes"].sum() == 0
    assert on.homes.loc[on.homes.has_inverter, "transfer_minutes"].sum() == 0
    m = run_metrics(on)
    assert m["outage_hours_per_home"] * 60 == pytest.approx(m["reliability_indices"]["saidi_min"], rel=1e-6)


def test_islanding_helps_but_breaks_supply_more_often(pair):
    """The gain is real and partial, and its price (more, shorter interruptions) is reported."""
    _, off, on = (run_metrics(r) if i else r for i, r in enumerate(pair))
    assert on["essential_supply_availability"] > off["essential_supply_availability"] + 0.3
    assert on["essential_supply_availability"] < 0.75
    assert on["reliability_indices"]["saifi"] > off["reliability_indices"]["saifi"]


def test_published_year_is_unchanged_by_the_islanding_code():
    """With islanding off, seed 0 still equals the submitted Monte Carlo row."""
    mc = pd.read_csv(repo_path("simulation", "results", "montecarlo.csv"))
    row = mc[(mc.scenario == "peri_urban_low_income") & (mc.policy == "saanjh") & (mc.seed == 0)].iloc[0]
    m = run_metrics(run(Scenario("peri_urban_low_income", seed=0), "saanjh", record_days=[]))
    for k in ("essential_supply_availability", "outage_hours_per_home", "energy_not_served_kwh"):
        assert m[k] == pytest.approx(row[k], rel=1e-9), k


def test_study_matches_the_submitted_feeder_opening_result():
    """The study's locked-out case is the submitted regime B, so its comparison is like for like."""
    with open(repo_path("simulation", "results", "islanding.json"), encoding="utf-8") as f:
        study = json.load(f)
    for n, s in study["scenarios"].items():
        pub = s["published_feeder_opening"]["summary"]["saanjh"]["essential_supply_availability"]
        assert s["variants"]["locked_out"]["essential_supply_availability"]["mean"] == pytest.approx(pub, abs=1e-6), n


def test_finale_numbers_in_docs_and_ui_match_the_studies():
    script = os.path.join(repo_path(), "scripts", "render_finale.py")
    r = subprocess.run([sys.executable, script, "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
