"""Unit economics and ownership models, computed from simulation outputs.

    python simulation/economics_engine.py

Inputs: config/economics.yaml (every value with a low/base/high range and a source or
ASSUMPTION note) and simulation/results/results.json (energy, hours and cycles from the
year-long runs and the forecast decision-value runs). Nothing here is hardcoded as a
result: paybacks, NPVs and per-household costs are all computed.

Cash-flow conventions (per DT, per year, rupees):
* DISCOM energy-sales gain: energy that baseline load shedding would have left unserved
  but SAANJH serves, sold at the residential tariff. The part not supplied by the community
  battery is bought from the grid in the evening (cost_energy_purchase, at the evening
  purchase price); the battery's share is paid through its solar-hours charging cost.
* The community battery is a second-life pack in the base case; ``battery_options``
  compares a new LFP pack and a right-sized new LFP pack. Replacements happen at the end
  of each battery life; a battery bought inside the horizon is credited with its
  straight-line remaining value at the end (salvage).
* Payback (``payback_years``) is cumulative undiscounted cash including every battery
  replacement. ``no_dfpo_npv`` drops the DFPO value stream (Uttar Pradesh, the modelled
  state, has no Demand Flexibility Portfolio Obligation).
* Households capped at the essential band are paid per capped hour and per meter trip
  [ASSUMPTION rates in config/economics.yaml].
* Community-battery charging is bought in solar hours; peak shaving avoids evening
  purchases.
* Households that lend their inverter batteries are paid per kWh at least their battery
  wear plus the extra electricity lost in charging (a margin above cost).
* Value of lost load (VoLL) is a societal benefit and is never counted as DISCOM cash.
"""
import copy
import json
import math
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulation.config import load_config, repo_path

ECON_PATH = repo_path("config", "economics.yaml")
RESULTS = repo_path("simulation", "results", "results.json")
OPERATING_MODES = {
    "reliability_only": "full reserve (no peak shaving)",
    "with_peak_shaving": None,
}


def load_inputs(case="base", overrides=None):
    with open(ECON_PATH, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    def pick(node):
        if isinstance(node, dict) and "base" in node:
            return node[case] if case in node else node["base"]
        if isinstance(node, dict):
            return {k: pick(v) for k, v in node.items()}
        return node

    vals = pick(raw)
    for path, value in (overrides or {}).items():
        d = vals
        keys = path.split(".")
        for k in keys[:-1]:
            d = d[k]
        d[keys[-1]] = value
    return vals, raw


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -years) if rate > 0 else 1 / years


def npv(rate, flows):
    return sum(f / (1 + rate) ** t for t, f in enumerate(flows))


def expected_counts(cfg, scenario):
    sc = cfg["scenarios"][scenario]
    n = sc["num_homes"]
    part = cfg.get("participation", {}).get("inverter_relay", 1.0)
    inv = sum(n * share * cfg["segments"][s]["ownership"]["inverter"] for s, share in sc["segment_mix"].items())
    act = sum(n * share * cfg["segments"][s]["ownership"]["actuator"] for s, share in sc["segment_mix"].items())
    return {"homes": n, "inverter_homes": inv, "relay_nodes": inv * part, "actuators": act}


def household_compensation(e, cfg):
    hb, ib = e["household_battery"], cfg["inverter_battery"]
    dod = ib["initial_soc"] - ib["reserve_soc"]
    eta_d = math.sqrt(ib["round_trip_efficiency"])
    wear = hb["battery_price"] / (hb["cycle_life_at_shallow_dod"] * ib["capacity_kwh"] * dod * eta_d)
    charging_loss = e["tariffs"]["residential_tariff_per_kwh"] * (1 / ib["round_trip_efficiency"] - 1)
    return {"wear_per_kwh": wear, "charging_loss_per_kwh": charging_loss,
            "rate_per_kwh": hb["compensation_margin"] * (wear + charging_loss)}


BATTERY_OPTIONS = {
    "second_life": "Second-life EV pack (repurposed)",
    "new_lfp": "New stationary LFP pack",
    "right_sized_new_lfp": "Right-sized new LFP pack",
}
RIGHT_SIZE_TARGET = 0.95
PAYBACK_SEARCH_YEARS = 40


def battery_capex(e, option, capacity_kwh, power_kw):
    """Installed cost of the community battery for a pack option."""
    hw = e["hardware"]
    if capacity_kwh <= 0:
        return 0.0
    if option == "second_life":
        per_kwh = hw["lfp_new_pack_per_kwh"] * hw["second_life_share_of_new"] + hw["repurposing_bms_per_kwh"]
    else:
        per_kwh = hw["lfp_new_pack_per_kwh"]
    return capacity_kwh * per_kwh + power_kw * hw["pcs_per_kw"] + hw["enclosure_fire_safety"] \
        + hw["battery_installation_civil"]


def battery_life(e, cb_cfg, option, efc):
    """Years to replacement: the earlier of calendar life and cycle-fade end of life."""
    op = e["operations"]
    if option == "second_life":
        fade, eol, cal = cb_cfg["fade_per_efc"], op["battery_end_of_life_capacity"], op["battery_calendar_life_years"]
    else:
        fade, eol, cal = op["new_lfp_fade_per_efc"], op["new_lfp_end_of_life_capacity"], op["new_lfp_calendar_life_years"]
    years_to_eol = (1 - eol) / (fade * efc) if efc > 0 else float("inf")
    return min(cal, years_to_eol)


def cash_flows(capex, battery_capex_, net_annual, life, years, salvage=True):
    """Undiscounted DISCOM cash flows, year 0..years: up-front cost, net annual cash,
    battery replacements at the end of each battery life, and (``salvage``) the
    straight-line value left in the last battery at the end of the horizon."""
    flows = [-capex] + [net_annual] * years
    last_install = 0.0
    if battery_capex_ > 0 and life > 0:
        k = life
        while k < years:
            flows[int(math.ceil(k))] -= battery_capex_
            last_install = k
            k += life
        if salvage:
            left = life - (years - last_install)
            if left > 0:
                flows[years] += battery_capex_ * left / life
    return flows


def payback_with_replacement(capex, battery_capex_, net_annual, life, horizon=PAYBACK_SEARCH_YEARS):
    """First year the cumulative undiscounted cash (including every battery replacement)
    turns non-negative; None if it never does within ``horizon`` years."""
    flows = cash_flows(capex, battery_capex_, net_annual, life, horizon, salvage=False)
    cum = flows[0]
    for t in range(1, len(flows)):
        prev = cum
        cum += flows[t]
        if cum >= 0:
            return t - 1 + (-prev / flows[t] if flows[t] > 0 else 1.0)
    return None


def _peak_shaving(res, scenario, cb_cfg, mode):
    if mode != "with_peak_shaving":
        return None
    dv = res.get("forecast", {}).get("decision_value", {}).get(scenario, {})
    full = dv.get(OPERATING_MODES["reliability_only"])
    policy = best_peak_policy(dv)
    if not (full and policy):
        return None
    p = dv[policy]
    return {"peak_shaving_kwh": p["peak_shaving_kwh"],
            "extra_cycles": p["battery_cycles"] - full["battery_cycles"],
            "d_availability": p["essential_supply_availability"] - full["essential_supply_availability"],
            "d_outage": p["outage_hours_per_home"] - full["outage_hours_per_home"]}


def saanjh_inputs(ann):
    """The simulation quantities the economics need, from an annual SAANJH block."""
    sa = ann["saanjh"]
    cb = sa.get("community_battery") or {}
    m = lambda block, k: (block.get(k) or {}).get("mean", 0.0) if block else 0.0
    return {
        "relay_kwh": sa["flexibility"]["inverter_relay_kwh"]["mean"],
        "cb_out": m(cb, "discharged_kwh"), "cb_in": m(cb, "charged_kwh"),
        "efc": m(cb, "equivalent_full_cycles"),
        "energy_not_served_kwh": sa["energy_not_served_kwh"]["mean"],
        "essential_supply_availability": sa["essential_supply_availability"]["mean"],
        "outage_hours_per_home": sa["outage_hours_per_home"]["mean"],
        "banded_hours_per_home": sa["banded_hours_per_home"]["mean"],
        "meter_trips_per_home": (sa.get("meter_trips_per_home") or {}).get("mean", 0.0),
        "dt_overload_hours": sa["dt_overload_hours"]["mean"],
        "preserved": ann["essential_household_hours_preserved"]["mean"],
    }


def sensitivity_inputs(res, scenario, capacity_kwh, param="community_battery_kwh"):
    """SAANJH inputs at another battery size, from the sensitivity runs (fewer seeds)."""
    rows = res.get("sensitivity", {}).get("scenarios", {}).get(scenario, {}).get(param, [])
    row = next((r for r in rows if str(r["value"]) == str(capacity_kwh)), None)
    if row is None or "saanjh" not in row:
        return None
    s, b = row["saanjh"], row["baseline"]
    cb = s.get("community_battery") or {}
    m = lambda k: (cb.get(k) or {}).get("mean", 0.0)
    return {
        "relay_kwh": s["inverter_relay_kwh"]["mean"],
        "cb_out": m("discharged_kwh"), "cb_in": m("charged_kwh"), "efc": m("equivalent_full_cycles"),
        "energy_not_served_kwh": s["energy_not_served_kwh"]["mean"],
        "baseline_energy_not_served_kwh": b["energy_not_served_kwh"]["mean"],
        "essential_supply_availability": s["essential_supply_availability"]["mean"],
        "outage_hours_per_home": s["outage_hours_per_home"]["mean"],
        "banded_hours_per_home": s["banded_hours_per_home"]["mean"],
        "meter_trips_per_home": None,
        "meter_trip_hours_per_home": s["meter_trip_hours_per_home"]["mean"],
        "dt_overload_hours": 0.0,
        "preserved": s["essential_household_hours"]["mean"] - b["essential_household_hours"]["mean"],
        "seeds": res["sensitivity"]["seeds"],
    }


def right_size(res, scenario, target=RIGHT_SIZE_TARGET):
    """Smallest simulated battery size whose SAANJH availability in regime dt_allocation
    (no feeder-open events, i.e. where a battery can act) is at least ``target``."""
    rows = res.get("sensitivity", {}).get("scenarios", {}).get(scenario, {}).get("community_battery_kwh", [])
    ok = sorted((float(r["value"]), r["saanjh"]["essential_supply_availability"]["mean"]) for r in rows
                if "saanjh" in r and float(r["value"]) > 0)
    for cap, avail in ok:
        if avail >= target:
            return {"capacity_kwh": cap, "dt_level_availability": avail, "target": target,
                    "rule": f"smallest simulated size with SAANJH availability >= {target:.0%} under DT-level "
                            "allocation (feeder-open share 0)"}
    return None


def scenario_economics(res, cfg, scenario, mode="reliability_only", e=None, option="second_life",
                       battery=None, inputs=None):
    """Per-DT economics. ``option`` picks the pack (second_life is the simulated base);
    ``battery`` overrides the size {capacity_kwh, power_kw}; ``inputs`` overrides the
    simulation quantities (used for other battery sizes)."""
    e = e or load_inputs()[0]
    ann = res["annual"]["scenarios"][scenario]
    counts = expected_counts(cfg, scenario)
    cb_cfg = {**cfg["community_battery"], **cfg["scenarios"][scenario].get("community_battery", {}),
              **(battery or {})}
    hw, t, op, vs = e["hardware"], e["tariffs"], e["operations"], e["value_streams"]
    r, years = e["general"]["discount_rate"], int(e["general"]["horizon_years"])

    battery_capex_ = battery_capex(e, option, cb_cfg["capacity_kwh"], cb_cfg["power_kw"])
    edge_capex = hw["dt_gateway"] + hw["head_end_integration_per_dt"] \
        + counts["relay_nodes"] * hw["relay_node"] + counts["actuators"] * hw["appliance_actuator"] \
        + counts["homes"] * hw["smart_meter_load_limit_per_home"]
    capex = battery_capex_ + edge_capex

    x = inputs or saanjh_inputs(ann)
    ba = ann["baseline"]
    base_ens = x.get("baseline_energy_not_served_kwh", ba["energy_not_served_kwh"]["mean"])
    relay_kwh, cb_out, cb_in, efc = x["relay_kwh"], x["cb_out"], x["cb_in"], x["efc"]
    unserved_gain = base_ens - x["energy_not_served_kwh"]
    availability, outage_hours = x["essential_supply_availability"], x["outage_hours_per_home"]
    peak_shaving = 0.0
    ps = _peak_shaving(res, scenario, cb_cfg, mode) if inputs is None else None
    deficit_battery_kwh = cb_out
    if ps:
        peak_shaving = ps["peak_shaving_kwh"]
        cb_out += peak_shaving
        cb_in += peak_shaving / cb_cfg["round_trip_efficiency"]
        efc += ps["extra_cycles"]
        availability += ps["d_availability"]
        outage_hours += ps["d_outage"]

    comp = household_compensation(e, cfg)
    revenue_sales = unserved_gain * t["residential_tariff_per_kwh"]
    # Energy served that the baseline would have shed comes either from the community
    # battery (bought earlier in solar hours: cost_battery_charging) or from the grid in the
    # evening (bought at the evening price: cost_energy_purchase). Not double counted.
    grid_served_kwh = max(0.0, unserved_gain - deficit_battery_kwh)
    energy_purchase = grid_served_kwh * t["peak_power_purchase_per_kwh"]
    avoided_peak = peak_shaving * t["peak_power_purchase_per_kwh"]
    dfpo_kw = cb_cfg["power_kw"]
    dfpo_value = dfpo_kw * vs["dfpo_value_per_kw_month"] * 12
    dt_deferral = 0.0
    if ba["dt_overload_hours"]["mean"] > 0 and x["dt_overload_hours"] == 0:
        dt_deferral = vs["dt_augmentation_cost"] * r
    benefits = revenue_sales + avoided_peak + dfpo_value + dt_deferral
    charging_cost = cb_in * t["solar_hours_purchase_per_kwh"]
    compensation = relay_kwh * comp["rate_per_kwh"]
    trips = x["meter_trips_per_home"]
    if trips is None:
        trips = x.get("meter_trip_hours_per_home", 0.0) * 60 / 6.0  # ~6 min per trip
    band_comp = counts["homes"] * (x["banded_hours_per_home"] * op["band_compensation_per_home_hour"]
                                   + trips * op["meter_trip_compensation_per_trip"])
    operator = op["local_operator_fee_per_month"] * 12
    technician = op["technician_visits_per_year"] * op["technician_visit_cost"]
    maintenance = op["node_maintenance_share"] * edge_capex + op["battery_om_share"] * battery_capex_
    opex = (charging_cost + energy_purchase + compensation + band_comp + operator + technician + maintenance
            + op["communications_per_year"])

    life = battery_life(e, cb_cfg, option, efc) if battery_capex_ > 0 else float(years)
    net_annual = benefits - opex
    flows = cash_flows(capex, battery_capex_, net_annual, life, years)
    discom_npv = npv(r, flows)
    no_dfpo_npv = npv(r, cash_flows(capex, battery_capex_, net_annual - dfpo_value, life, years))
    annualised_cost = edge_capex * annuity(r, years) + battery_capex_ * annuity(r, min(life, years)) + opex
    payback = capex / net_annual if net_annual > 0 else None
    payback_repl = payback_with_replacement(capex, battery_capex_, net_annual, life)
    payback_repl_no_dfpo = payback_with_replacement(capex, battery_capex_, net_annual - dfpo_value, life)

    preserved = x["preserved"]
    societal = societal_value(res, scenario, e) if inputs is None else None
    homes = counts["homes"]
    net_cost_per_year = max(0.0, annualised_cost - benefits)
    return {
        "scenario": scenario, "mode": mode, "battery_option": option,
        "battery": {"capacity_kwh": cb_cfg["capacity_kwh"], "power_kw": cb_cfg["power_kw"],
                    "label": BATTERY_OPTIONS.get(option, option)},
        "counts": {k2: round(v, 1) for k2, v in counts.items()},
        "capex": {"community_battery": battery_capex_, "edge_and_integration": edge_capex, "total": capex},
        "annual": {
            "benefit_energy_sales": revenue_sales, "benefit_avoided_peak_purchase": avoided_peak,
            "benefit_dfpo": dfpo_value, "benefit_dt_deferral": dt_deferral, "benefits_total": benefits,
            "cost_battery_charging": charging_cost, "cost_energy_purchase": energy_purchase,
            "energy_purchase_kwh": grid_served_kwh,
            "cost_household_compensation": compensation, "cost_band_compensation": band_comp,
            "cost_local_operator": operator, "cost_technician": technician, "cost_maintenance": maintenance,
            "cost_communications": op["communications_per_year"], "opex_total": opex,
            "net_cash": net_annual,
        },
        "battery_life_years": life, "battery_equivalent_full_cycles_per_year": efc,
        "discom_npv": discom_npv, "no_dfpo_npv": no_dfpo_npv,
        "payback_years": payback_repl, "payback_years_no_dfpo": payback_repl_no_dfpo,
        "simple_payback_years": payback,
        "payback_note": ("payback_years counts every battery replacement (cumulative undiscounted cash, "
                         f"searched over {PAYBACK_SEARCH_YEARS} years; null = never pays back). "
                         "simple_payback_years = up-front cost / net annual cash and EXCLUDES battery "
                         "replacement; do not quote it on its own."),
        "cash_flows": flows,
        "annualised_cost": annualised_cost,
        "net_cost_per_home_per_month": net_cost_per_year / homes / 12,
        "cost_per_household_hour_preserved": annualised_cost / preserved if preserved > 0 else None,
        "net_cost_per_household_hour_preserved": net_cost_per_year / preserved if preserved > 0 else None,
        "household_hours_preserved": preserved,
        "capex_per_dfpo_kw": capex / dfpo_kw if dfpo_kw else None,
        "home_inverter_cost_per_backup_hour": home_inverter_benchmark(e, ba["outage_hours_per_home"]["mean"]),
        "utility_bess_per_kw": e["benchmarks"]["utility_bess_per_kw"],
        "essential_supply_availability": availability, "outage_hours_per_home": outage_hours,
        "peak_shaving_kwh": peak_shaving,
        "household": {
            "low_income_upfront": 0.0, "low_income_monthly_charge": 0.0,
            "inverter_compensation_rate_per_kwh": comp["rate_per_kwh"],
            "inverter_wear_per_kwh": comp["wear_per_kwh"],
            "inverter_charging_loss_per_kwh": comp["charging_loss_per_kwh"],
            "inverter_home_annual_payment": compensation / counts["relay_nodes"] if counts["relay_nodes"] else 0.0,
            "inverter_home_annual_net": (compensation - relay_kwh * (comp["wear_per_kwh"] + comp["charging_loss_per_kwh"]))
            / counts["relay_nodes"] if counts["relay_nodes"] else 0.0,
            "band_compensation_per_home_hour": op["band_compensation_per_home_hour"],
            "meter_trip_compensation_per_trip": op["meter_trip_compensation_per_trip"],
            "capped_home_annual_payment": band_comp / homes,
        },
        "local_operator": {"annual_fee": operator, "monthly_fee": op["local_operator_fee_per_month"]},
        "societal_voll_benefit": societal,
    }


def battery_options(res, cfg, scenario, e):
    """New LFP vs second-life at the simulated size, and a right-sized new LFP pack."""
    out = {}
    for option in ("new_lfp", "second_life"):
        m = scenario_economics(res, cfg, scenario, "reliability_only", e, option=option)
        out[option] = _option_summary(m)
    rs = right_size(res, scenario)
    if rs:
        cap = rs["capacity_kwh"]
        power = cap * cfg["community_battery"]["power_kw"] / cfg["community_battery"]["capacity_kwh"]
        cap_key = int(cap) if float(cap).is_integer() else cap
        x = sensitivity_inputs(res, scenario, cap_key)
        if x is not None:
            m = scenario_economics(res, cfg, scenario, "reliability_only", e, option="new_lfp",
                                   battery={"capacity_kwh": cap, "power_kw": power}, inputs=x)
            out["right_sized_new_lfp"] = {**_option_summary(m), "sizing": rs,
                                          "inputs_from": f"sensitivity runs ({x['seeds']} seeds)",
                                          "simulated_size_availability_same_seeds": (
                                              None if (ref := sensitivity_inputs(res, scenario, cfg["community_battery"]["capacity_kwh"])) is None
                                              else ref["essential_supply_availability"]),
                                          "note": ("availability and NPV come from the sensitivity runs, which use fewer "
                                                   "seeds than the headline: compare with "
                                                   "simulated_size_availability_same_seeds, not with the headline"),
                                          "meter_trip_hours_per_home": x["meter_trip_hours_per_home"]}
    if "right_sized_new_lfp" not in out:
        out["right_sized_new_lfp"] = {"available": False,
                                      "note": "no simulated size reached the availability target"}
    return out


def _option_summary(m):
    return {"label": m["battery"]["label"], "capacity_kwh": m["battery"]["capacity_kwh"],
            "power_kw": m["battery"]["power_kw"], "capex": m["capex"]["total"],
            "battery_capex": m["capex"]["community_battery"], "battery_life_years": m["battery_life_years"],
            "npv": m["discom_npv"], "no_dfpo_npv": m["no_dfpo_npv"], "payback": m["payback_years"],
            "payback_no_dfpo": m["payback_years_no_dfpo"],
            "net_cost_per_home_per_month": m["net_cost_per_home_per_month"],
            "essential_supply_availability": m["essential_supply_availability"],
            "outage_hours_per_home": m["outage_hours_per_home"]}


def home_inverter_benchmark(e, outage_hours):
    """What one household pays per hour of backup if it buys its own inverter and battery
    to ride through the baseline outage hours (charging energy ignored, so a lower bound)."""
    b = e["benchmarks"]
    kit, life = b["home_inverter_kit"], b["home_inverter_battery_life_years"]
    yearly = kit * annuity(e["general"]["discount_rate"], life)
    return yearly / outage_hours if outage_hours > 0 else None


def best_peak_policy(dv):
    """Reserve policy (fixed or forecast-based) with the most peak shaving whose
    availability is within 0.5 percentage points of the full-reserve runs; None if none."""
    full = dv.get(OPERATING_MODES["reliability_only"])
    if not full:
        return None
    ok = [(p, v) for p, v in dv.items() if p != OPERATING_MODES["reliability_only"]
          and v["essential_supply_availability"] >= full["essential_supply_availability"] - 0.005]
    if not ok:
        return None
    return max(ok, key=lambda pv: pv[1]["peak_shaving_kwh"])[0]


def societal_value(res, scenario, e):
    """VoLL x reduction in unserved energy, split by segment using seed-0 per-home tables."""
    import pandas as pd
    base = repo_path("simulation", "results", "annual", f"{scenario}_baseline_homes.csv")
    sa = repo_path("simulation", "results", "annual", f"{scenario}_saanjh_homes.csv")
    if not (os.path.exists(base) and os.path.exists(sa)):
        return None
    b, s = pd.read_csv(base), pd.read_csv(sa)
    total = 0.0
    for seg in b["segment"].unique():
        d = b.loc[b.segment == seg, "unserved_kwh"].sum() - s.loc[s.segment == seg, "unserved_kwh"].sum()
        total += d * e["value_streams"]["voll_per_kwh"][seg]
    return total


OWNERSHIP = {
    "A_discom": {"name": "A. DISCOM-owned", "owner_discount_rate": None},
    "B_community": {"name": "B. Community-owned (RWA / cooperative / SHG)", "owner_discount_rate": 0.12,
                    "grant_share": 0.3},
    "B_community_no_grant": {"name": "B'. Community-owned, no grant", "owner_discount_rate": 0.12,
                             "grant_share": 0.0},
    "C_aggregator": {"name": "C. Third-party aggregator", "owner_discount_rate": 0.15, "grant_share": 0.0},
}


def recommended_model(models):
    """Highest DISCOM NPV among models that need no outside grant."""
    fair = {k: v for k, v in models.items() if v.get("grant_share", 0.0) == 0.0}
    return max(fair, key=lambda k: fair[k]["discom_npv"])


def ownership_models(base_econ, e):
    """Cash flows under three ownership models for one scenario's base economics.

    In B and C the owner buys the battery and nodes and runs the service; the DISCOM pays
    an availability fee per kW-month plus the household compensation pass-through. The fee
    is set so the owner earns its required return (NPV = 0 at its discount rate).
    B may receive a capital grant (e.g. a state or CSR scheme) [ASSUMPTION grant_share].
    """
    years = int(e["general"]["horizon_years"])
    r_d = e["general"]["discount_rate"]
    kw = base_econ["capex"]["total"] / base_econ["capex_per_dfpo_kw"]
    a = base_econ["annual"]
    discom_benefit = a["benefits_total"]
    owner_opex = a["opex_total"]
    out = {}
    for key, m in OWNERSHIP.items():
        if key == "A_discom":
            out[key] = {"name": m["name"], "owner": "DISCOM", "discom_npv": base_econ["discom_npv"],
                        "fee_per_kw_month": None, "owner_npv": base_econ["discom_npv"]}
            continue
        r_o = m["owner_discount_rate"]
        capex = base_econ["capex"]["total"] * (1 - m["grant_share"])
        life = base_econ["battery_life_years"]
        cost = [-f for f in cash_flows(capex, base_econ["capex"]["community_battery"], -owner_opex, life, years)]
        need = npv(r_o, cost) * annuity(r_o, years)
        fee = need / (kw * 12)
        discom_flows = [0.0] + [discom_benefit - fee * kw * 12] * years
        out[key] = {"name": m["name"], "owner": m["name"].split(". ", 1)[1], "fee_per_kw_month": fee,
                    "discom_npv": npv(r_d, discom_flows), "owner_npv": 0.0,
                    "owner_discount_rate": r_o, "grant_share": m["grant_share"]}
    return out


TORNADO_INPUTS = [
    "hardware.lfp_new_pack_per_kwh", "hardware.second_life_share_of_new", "hardware.pcs_per_kw",
    "hardware.enclosure_fire_safety", "hardware.battery_installation_civil", "hardware.relay_node",
    "tariffs.residential_tariff_per_kwh", "tariffs.solar_hours_purchase_per_kwh",
    "tariffs.peak_power_purchase_per_kwh", "value_streams.dfpo_value_per_kw_month",
    "operations.local_operator_fee_per_month", "operations.battery_calendar_life_years",
    "household_battery.cycle_life_at_shallow_dod", "general.discount_rate",
    "operations.band_compensation_per_home_hour",
]


def tornado(res, cfg, scenario, mode):
    base_vals, raw = load_inputs()
    base = scenario_economics(res, cfg, scenario, mode, base_vals)["discom_npv"]
    rows = []
    for path in TORNADO_INPUTS:
        node = raw
        for k in path.split("."):
            node = node[k]
        out = {}
        for case in ("low", "high"):
            vals = copy.deepcopy(base_vals)
            d = vals
            ks = path.split(".")
            for k in ks[:-1]:
                d = d[k]
            d[ks[-1]] = node[case]
            out[case] = scenario_economics(res, cfg, scenario, mode, vals)["discom_npv"]
        rows.append({"input": path, "low_value": node["low"], "high_value": node["high"],
                     "npv_at_low": out["low"], "npv_at_high": out["high"],
                     "swing": abs(out["high"] - out["low"]), "note": node.get("note", "")})
    rows.sort(key=lambda x: -x["swing"])
    return {"base_npv": base, "rows": rows}


def regime_b_economics(res, cfg, scenario, e):
    """Same DISCOM economics under regime feeder_opening (today's 11 kV practice), from the
    share-1 runs (fewer seeds). Returns None when the regime was not simulated."""
    rb = res["annual"]["scenarios"][scenario].get("regimes", {}).get("feeder_opening") or {}
    if "saanjh" not in rb or "baseline" not in rb:
        return None
    x = {**saanjh_inputs(rb), "baseline_energy_not_served_kwh": rb["baseline"]["energy_not_served_kwh"]["mean"],
         "meter_trip_hours_per_home": rb["saanjh"].get("meter_trip_hours_per_home", {}).get("mean", 0.0)}
    m = scenario_economics(res, cfg, scenario, "reliability_only", e, inputs=x)
    return {"label": "regime feeder_opening (today's 11 kV practice), second-life battery, "
                     f"{rb.get('seeds')} seeds; no peak-shaving value",
            "discom_npv": m["discom_npv"], "no_dfpo_npv": m["no_dfpo_npv"], "payback_years": m["payback_years"],
            "annual_benefits": m["annual"]["benefits_total"], "annual_opex": m["annual"]["opex_total"],
            "net_cost_per_home_per_month": m["net_cost_per_home_per_month"],
            "cost_per_household_hour_preserved": m["cost_per_household_hour_preserved"]}


def run_all():
    with open(RESULTS, "r", encoding="utf-8") as f:
        res = json.load(f)
    cfg = load_config()
    e, raw = load_inputs()
    out = {"label": "Computed from config/economics.yaml and simulation results", "scenarios": {}}
    for name in res["annual"]["scenarios"]:
        modes = {}
        for mode in ("reliability_only", "with_peak_shaving"):
            modes[mode] = scenario_economics(res, cfg, name, mode, e)
        dv = res.get("forecast", {}).get("decision_value", {}).get(name, {})
        rel = modes["reliability_only"]
        out["scenarios"][name] = {
            **modes,
            "no_dfpo_npv": rel["no_dfpo_npv"],
            "payback_years": rel["payback_years"],
            "battery_options": battery_options(res, cfg, name, e),
            "regime": "dt_allocation",
            "regime_feeder_opening": regime_b_economics(res, cfg, name, e),
            "peak_shaving_policy": best_peak_policy(dv),
            "ownership": ownership_models(modes["reliability_only"], e),
            "recommended_ownership": recommended_model(ownership_models(modes["reliability_only"], e)),
            "tornado": tornado(res, cfg, name, "reliability_only"),
        }
    res["economics"] = out
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    return out


if __name__ == "__main__":
    out = run_all()
    for name, s in out["scenarios"].items():
        m = s["reliability_only"]
        print(f"\n{name}: capex Rs {m['capex']['total']:,.0f}, benefits Rs {m['annual']['benefits_total']:,.0f}/yr, "
              f"opex Rs {m['annual']['opex_total']:,.0f}/yr, NPV Rs {m['discom_npv']:,.0f}, "
              f"net cost per home Rs {m['net_cost_per_home_per_month']:.0f}/month, "
              f"Rs {m['cost_per_household_hour_preserved']:.1f} per household-hour preserved")
        p = s["with_peak_shaving"]
        print(f"  with peak shaving ({s['peak_shaving_policy']}): NPV Rs {p['discom_npv']:,.0f}, "
              f"net cost per home Rs {p['net_cost_per_home_per_month']:.0f}/month")
        for k, v in s["ownership"].items():
            print(f"  {v['name']}: DISCOM NPV Rs {v['discom_npv']:,.0f}"
                  + (f", fee Rs {v['fee_per_kw_month']:,.0f}/kW-month" if v["fee_per_kw_month"] else ""))
        for row in s["tornado"]["rows"][:5]:
            print(f"  tornado {row['input']}: {row['npv_at_low']:,.0f} .. {row['npv_at_high']:,.0f}")
