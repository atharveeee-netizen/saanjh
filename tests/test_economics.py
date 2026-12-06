"""Economics must be computed, consistent with results.json, and fair to every household."""
import json
import os

import pytest

from simulation.config import load_config
from simulation.economics_engine import (RESULTS, household_compensation, load_inputs,
                                         ownership_models, recommended_model, scenario_economics)


@pytest.fixture(scope="module")
def res():
    with open(RESULTS, encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("case", ["low", "base", "high"])
def test_compensation_covers_wear_and_charging_losses(case):
    e, _ = load_inputs(case)
    c = household_compensation(e, load_config())
    assert c["rate_per_kwh"] >= c["wear_per_kwh"] + c["charging_loss_per_kwh"]


def test_stored_economics_match_engine(res):
    cfg = load_config()
    e, _ = load_inputs()
    for name, stored in res["economics"]["scenarios"].items():
        for mode in ("reliability_only", "with_peak_shaving"):
            fresh = scenario_economics(res, cfg, name, mode, e)
            assert stored[mode]["discom_npv"] == pytest.approx(fresh["discom_npv"])
            assert stored[mode]["net_cost_per_home_per_month"] == pytest.approx(fresh["net_cost_per_home_per_month"])


def test_payback_is_computed_not_hardcoded(res):
    for s in res["economics"]["scenarios"].values():
        m = s["reliability_only"]
        net = m["annual"]["benefits_total"] - m["annual"]["opex_total"]
        if net <= 0:
            assert m["simple_payback_years"] is None
        else:
            assert m["simple_payback_years"] == pytest.approx(m["capex"]["total"] / net)


def test_no_household_loses_money(res):
    for s in res["economics"]["scenarios"].values():
        h = s["reliability_only"]["household"]
        assert h["low_income_upfront"] == 0 and h["low_income_monthly_charge"] == 0
        assert h["inverter_home_annual_net"] >= 0


def test_recommendation_in_docs_matches_numbers(res):
    e, _ = load_inputs()
    for s in res["economics"]["scenarios"].values():
        models = ownership_models(s["reliability_only"], e)
        assert recommended_model(models) == "A_discom" == s["recommended_ownership"]


# ------------------------------------------------------------ fix round (I1/I2/S1/S6/I4)

def test_base_case_is_right_sized_new_lfp_and_primary_excludes_dfpo(res):
    ec = res["economics"]
    assert ec["base_case"] == "right_sized_new_lfp"
    for name, s in ec["scenarios"].items():
        m = s["reliability_only"]
        assert m["battery_option"] == "right_sized_new_lfp"
        assert m["battery"]["capacity_kwh"] == s["battery_options"]["right_sized_new_lfp"]["capacity_kwh"]
        assert m["battery"]["capacity_kwh"] <= s["battery_options"]["new_lfp"]["capacity_kwh"]
        assert s["primary_npv"] == pytest.approx(m["no_dfpo_npv"])
        assert s["primary_npv"] <= m["discom_npv"]
        assert s["battery_options"]["second_life"]["capacity_kwh"] == s["battery_options"]["new_lfp"]["capacity_kwh"]


def test_regime_b_credits_no_dfpo(res):
    for s in res["economics"]["scenarios"].values():
        rb = s["regime_feeder_opening"]
        assert rb["dfpo_credited"] is False
        assert rb["discom_npv"] == pytest.approx(rb["no_dfpo_npv"])


def test_each_extra_grid_kwh_lowers_discom_cash(res):
    e, _ = load_inputs()
    for s in res["economics"]["scenarios"].values():
        dm = s["reliability_only"]["discom_margin"]
        assert dm["grid_served_per_kwh"] == pytest.approx(
            e["tariffs"]["residential_tariff_per_kwh"] - e["tariffs"]["peak_power_purchase_per_kwh"])
        assert dm["grid_served_per_kwh"] < 0 and "societal" in dm["note"]


def test_voll_breakeven_zeroes_societal_npv(res):
    """At the break-even VoLL the societal NPV is zero; at the assumed blended VoLL it is
    the reported value (linear in VoLL)."""
    for s in res["economics"]["scenarios"].values():
        soc = s["reliability_only"]["societal"]
        v0, vb, npv_b = soc["voll_breakeven_per_kwh"], soc["blended_voll_per_kwh"], soc["societal_npv_at_base_voll"]
        assert v0 is not None and v0 > 0
        e, _ = load_inputs()
        r, years = e["general"]["discount_rate"], int(e["general"]["horizon_years"])
        pv = sum(1 / (1 + r) ** t for t in range(1, years + 1))
        assert npv_b == pytest.approx((vb - v0) * pv * soc["unserved_kwh_avoided_per_year"], rel=1e-6)


def test_replacement_buys_pack_only():
    from simulation.economics_engine import battery_costs, cash_flows, replacements
    e, _ = load_inputs()
    c = battery_costs(e, "new_lfp", 50, 20)
    items = replacements(e, c, 4.0)  # pack life 4 years: replaced at years 4 and 8
    flows = cash_flows(c["total"], items, 0.0, 10, salvage=False)
    assert flows[0] == -c["total"]
    assert flows[4] == pytest.approx(-c["pack"]) and flows[8] == pytest.approx(-c["pack"])
    pcs_life = e["hardware"]["pcs_life_years"]
    assert pcs_life > 10 or flows[int(pcs_life)] <= -c["pcs"]
    assert c["balance"] > 0 and all(f > -c["total"] for f in flows[1:])


def test_sensitivity_inputs_use_real_overload_hours(res):
    from simulation.economics_engine import sensitivity_inputs
    for name in res["annual"]["scenarios"]:
        x = sensitivity_inputs(res, name, 50)
        row = next(r for r in res["sensitivity"]["scenarios"][name]["community_battery_kwh"] if r["value"] == 50)
        assert x["dt_overload_hours"] == pytest.approx(row["saanjh"]["dt_overload_hours"]["mean"])


def test_assumptions_labelled_in_config():
    import yaml
    raw = yaml.safe_load(open(os.path.join(os.path.dirname(RESULTS), "..", "..", "config", "economics.yaml")))
    for path in (("tariffs", "residential_tariff_per_kwh"), ("operations", "band_compensation_per_home_hour"),
                 ("operations", "local_operator_fee_per_month"), ("operations", "operator_honorarium_per_enrolment")):
        assert "[ASSUMPTION]" in raw[path[0]][path[1]]["note"], path


def test_every_battery_option_has_its_own_societal_and_cost_figures(res):
    keys = ("cost_per_household_hour_preserved", "annualised_cost", "voll_breakeven_per_kwh",
            "societal_voll_benefit", "household_hours_preserved")
    for s in res["economics"]["scenarios"].values():
        base = s["battery_options"]["right_sized_new_lfp"]
        for k in keys:
            for o in s["battery_options"].values():
                assert o.get(k) is not None, k
        assert base["annualised_cost"] == pytest.approx(s["reliability_only"]["annualised_cost"])
