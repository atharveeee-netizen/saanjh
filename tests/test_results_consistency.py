"""Numbers shown in docs must come from results.json, and results.json from the code."""
import json
import os

import pytest

from scripts import render_results
from simulation.feeder_sim import RESULTS_DIR, run_simulation, summarise

RESULTS = os.path.join(RESULTS_DIR, "results.json")


@pytest.fixture(scope="module")
def results():
    with open(RESULTS, "r", encoding="utf-8") as f:
        return json.load(f)


def test_results_file_matches_simulation(results):
    stored = results["evening_peak_case"]
    base, _, _, cfg = run_simulation("baseline", stored["scenario"], stored["seed"])
    saanjh, homes, ledger, _ = run_simulation("saanjh", stored["scenario"], stored["seed"], cfg=cfg)
    fresh = summarise(base, saanjh, homes, ledger, cfg, stored["scenario"])
    for block in ("baseline", "saanjh", "flexibility"):
        for key, value in fresh[block].items():
            if isinstance(value, float):
                assert stored[block][key] == pytest.approx(value, rel=1e-6, abs=1e-9), (block, key)
            else:
                assert stored[block][key] == value, (block, key)


def test_docs_are_rendered_from_results():
    assert render_results.main(["--check"]) == 0, "run: python scripts/render_results.py"


def test_annual_summary_matches_montecarlo_rows(results):
    import pandas as pd
    mc = pd.read_csv(os.path.join(RESULTS_DIR, "montecarlo.csv"))
    for name, s in results["annual"]["scenarios"].items():
        for policy in ("baseline", "saanjh"):
            rows = mc[(mc.scenario == name) & (mc.policy == policy)]
            assert len(rows) == results["annual"]["seeds"]
            for key in ("essential_supply_availability", "outage_hours_per_home", "energy_not_served_kwh"):
                assert s[policy][key]["mean"] == pytest.approx(rows[key].mean(), rel=1e-9)


def test_seed0_run_reproduces_saved_homes_table():
    import pandas as pd
    from simulation.engine import Scenario, run
    name = "mixed_urban"
    saved = pd.read_csv(os.path.join(RESULTS_DIR, "annual", f"{name}_saanjh_homes.csv"))
    fresh = run(Scenario(name, 0), "saanjh", record_days=[]).homes
    for col in ("shed_blocks", "ess_ok_blocks", "deficit_blocks", "unserved_kwh"):
        assert fresh[col].to_numpy() == pytest.approx(saved[col].to_numpy(), rel=1e-9, abs=1e-9), col


# ------------------------------------------------------------- fix round (S3/D3/D4/J3)

DATA = os.path.join(os.path.dirname(RESULTS_DIR), "..", "backend", "data")


def _dt_dirs():
    import glob
    return sorted(glob.glob(os.path.join(DATA, "dt_*")))


def test_saidi_equals_outage_hours_and_includes_trips(results):
    for name, s in results["annual"]["scenarios"].items():
        for pol in ("baseline", "baseline_per_home", "saanjh_no_battery", "saanjh"):
            b = s[pol]
            assert b["reliability_indices"]["saidi_min"]["mean"] == pytest.approx(
                b["outage_hours_per_home"]["mean"] * 60, rel=1e-9), (name, pol)
            assert b["outage_hours_per_home"]["mean"] >= b["meter_trip_hours_per_home"]["mean"]
        assert s["saanjh_no_battery"]["meter_trip_hours_per_home"]["mean"] > 0


def test_right_sized_battery_rerun_on_headline_seeds(results):
    for name, s in results["annual"]["scenarios"].items():
        rs = s["right_sized"]
        assert rs["seeds"] == results["annual"]["seeds"]
        assert rs["saanjh"]["essential_supply_availability"]["mean"] >= 0.9


def test_every_event_has_a_household_list_with_affected_homes_only():
    for d in _dt_dirs():
        events = json.load(open(os.path.join(d, "events.json"), encoding="utf-8"))
        homes = len(json.load(open(os.path.join(d, "households.json"), encoding="utf-8")))
        for ev in events:
            assert ev["households_exported"] is True, ev["id"]
            rows = json.load(open(os.path.join(d, ev["households"]["file"]), encoding="utf-8"))
            assert len(rows) == ev["households"]["affected"]
            assert ev["households"]["affected"] + ev["households"]["unaffected"] == homes
            assert all(r["state"] != "normal" for r in rows)
            tripped = sum(1 for r in rows if r["minutes_tripped"] > 0 or r["locked_out"])
            assert ev["plan"]["homes_tripped_max"] <= tripped
            assert ev["basis"] == "seed0_replay"


def test_event_outage_includes_trip_minutes():
    for d in _dt_dirs():
        for ev in json.load(open(os.path.join(d, "events.json"), encoding="utf-8")):
            mv = ev["mv"]
            home_min = ev["duration_min"] * len(json.load(open(os.path.join(d, "households.json"))))
            assert mv["essential_supply_pct"] == pytest.approx(
                100 * (1 - mv["saanjh_outage_home_minutes"] / home_min), abs=0.06)
            assert mv["saanjh_outage_home_minutes"] >= mv["meter_trip_home_minutes"] - 0.06


def test_reports_label_basis_and_regimes():
    for d in _dt_dirs():
        r = json.load(open(os.path.join(d, "reports.json"), encoding="utf-8"))
        assert r["basis"]["reliability_indices"] == "seed0_replay"
        assert r["reliability_indices_mean"]["basis"] == "mean_30_seeds"
        assert r["reliability_indices"]["baseline"]["case"] == "LT-feeder rotation (regime A)"
        assert r["reliability_indices_regime_b"]["regime"] == "feeder_opening"
        for pol in ("baseline", "saanjh"):
            ri = r["reliability_indices"][pol]
            assert ri["saidi_min"] == pytest.approx(ri["outage_hours_per_home"] * 60)


def test_rollup_is_customer_weighted_sum_of_dts():
    from simulation.contracts import RollupBundle
    ru = json.load(open(os.path.join(DATA, "rollup.json"), encoding="utf-8"))
    RollupBundle.model_validate(ru)
    for pol in ("baseline", "saanjh"):
        cm = sum(d[pol]["customer_minutes"] for d in ru["dts"])
        homes = sum(d["homes"] for d in ru["dts"])
        assert ru["subdivision"][pol]["saidi_min"] == pytest.approx(cm / homes)
        assert sum(f[pol]["customer_minutes"] for f in ru["by_feeder_11kv"]) == pytest.approx(cm)


def test_fleet_outage_matches_reports_saidi_for_drillable_dts():
    fleet = json.load(open(os.path.join(DATA, "fleet.json"), encoding="utf-8"))
    for row in fleet["rows"]:
        if row["drillable"]:
            r = json.load(open(os.path.join(DATA, f"dt_{row['dt_id']}", "reports.json"), encoding="utf-8"))
            assert row["outage_basis"] == "seed0_replay"
            assert row["outage_hours_year"] == pytest.approx(
                r["reliability_indices"]["saanjh"]["saidi_min"] / 60, abs=0.06)


def test_rollup_counts_unequipped_dts_at_baseline():
    """X5: SAANJH applies only to DTs with a gateway; the others contribute their baseline
    to the "saanjh" case, so the roll-up never credits SAANJH to an unequipped DT."""
    ru = json.load(open(os.path.join(DATA, "rollup.json"), encoding="utf-8"))
    fleet = json.load(open(os.path.join(DATA, "fleet.json"), encoding="utf-8"))
    gateway = {r["dt_id"]: r["drillable"] for r in fleet["rows"]}
    assert "only to equipped DTs" in ru["note"] and "counted at baseline" in ru["equipped_note"]
    unequipped = [d for d in ru["dts"] if not d["equipped"]]
    assert {d["dt_id"] for d in unequipped} == {k for k, v in gateway.items() if not v} != set()
    for d in ru["dts"]:
        assert d["equipped"] is gateway[d["dt_id"]], d["dt_id"]
    for d in unequipped:
        assert d["saanjh"] == d["baseline"], d["dt_id"]
        assert d["saanjh_if_equipped"]["customer_minutes"] < d["baseline"]["customer_minutes"]
    for f in ru["by_feeder_11kv"]:
        assert set(f["equipped_dt_ids"]) <= set(f["dt_ids"])
    for row in fleet["rows"]:
        assert row["equipped"] is row["drillable"], row["dt_id"]
        if not row["equipped"]:
            d = next(x for x in ru["dts"] if x["dt_id"] == row["dt_id"])
            assert row["outage_hours_year"] == pytest.approx(d["baseline"]["outage_hours_per_home"], abs=0.06)


def test_seed0_outage_hours_agree_across_the_bundle():
    """X3: every seed-0 "outage hours per home" figure counts meter-trip and lockout time,
    so the Reports months add up to SAIDI / 60, fleet.json and dts.json."""
    fleet = {r["dt_id"]: r for r in json.load(open(os.path.join(DATA, "fleet.json"), encoding="utf-8"))["rows"]}
    dts = {d["id"]: d for d in json.load(open(os.path.join(DATA, "dts.json"), encoding="utf-8"))}
    for dt_id, d in dts.items():
        r = json.load(open(os.path.join(DATA, f"dt_{dt_id}", "reports.json"), encoding="utf-8"))
        annual = r["reliability_indices"]["saanjh"]["saidi_min"] / 60
        months = sum(m["saanjh_outage_hours_per_home"] for m in r["months"])
        assert months == pytest.approx(annual, abs=0.06), dt_id
        assert r["months_total"]["saanjh_outage_hours_per_home"] == pytest.approx(annual, abs=0.01), dt_id
        shed_only = sum(m["saanjh_outage_hours_per_home_shed_only"] for m in r["months"])
        trips = sum(m["saanjh_meter_trip_hours_per_home"] for m in r["months"])
        assert shed_only + trips == pytest.approx(months, abs=0.06), dt_id
        base = sum(m["baseline_outage_hours_per_home"] for m in r["months"])
        assert base == pytest.approx(r["reliability_indices"]["baseline"]["saidi_min"] / 60, abs=0.06), dt_id
        assert fleet[dt_id]["outage_hours_year"] == pytest.approx(annual, abs=0.06), dt_id
        assert d["outage_hours_per_home_seed0"] == pytest.approx(annual, abs=0.06), dt_id
