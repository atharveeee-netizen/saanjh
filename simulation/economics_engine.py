"""Unit economics and ownership models, computed from simulation outputs.

    python simulation/economics_engine.py

Inputs: config/economics.yaml (every value with a low/base/high range and a source or
ASSUMPTION note) and simulation/results/results.json (energy, hours and cycles from the
year-long runs and the forecast decision-value runs). Nothing here is hardcoded as a
result: paybacks, NPVs and per-household costs are all computed.

Base case: a right-sized NEW LFP pack (the smallest simulated size that keeps essential
supply >= 95% under DT-level allocation; its availability comes from a rerun of that
size on every headline seed, ``annual.scenarios.<sc>.right_sized``), DISCOM-owned. The
simulated 100 kWh pack, new or second-life, is a compared option (``battery_options``).

Primary figures: Uttar Pradesh (the modelled state) has no Demand Flexibility Portfolio
Obligation, so ``primary_npv`` / ``primary_payback_years`` EXCLUDE the DFPO credit; the
with-DFPO NPV (``discom_npv``) is secondary.

Cash-flow conventions (per DT, per year, rupees):
* DISCOM energy-sales gain: energy that baseline load shedding would have left unserved
  but SAANJH serves, sold at the residential tariff. The part not supplied by the community
  battery is bought from the grid in the evening (cost_energy_purchase, at the evening
  purchase price); the battery's share is paid through its solar-hours charging cost.
  The flat tariff (Rs 6.5) is below the evening purchase price (Rs 10), so every extra kWh
  served from the grid LOWERS DISCOM cash: the case is societal, not commercial
  (``discom_margin``, ``societal.voll_breakeven_per_kwh``).
* Replacements: when the pack reaches end of life only the pack (and, for a second-life
  pack, its repurposing/BMS) is bought again; the PCS is replaced at the end of its own
  life (config pcs_life_years), and the enclosure and civil works outlive the period.
  Every item bought inside the period is credited at the end with its straight-line
  remaining value (salvage).
* Payback (``payback_years``) is cumulative undiscounted cash including every replacement.
* Households capped at the essential band are paid per capped hour and per meter trip
  [ASSUMPTION rates in config/economics.yaml].
* Community-battery charging is bought in solar hours; peak shaving avoids evening
  purchases (simulated for the 100 kWh pack only, so ``with_peak_shaving`` is that pack).
* Households that lend their inverter batteries are paid per kWh at least their battery
  wear plus the extra electricity lost in charging (a margin above cost).
* Value of lost load (VoLL) is a societal benefit and is never counted as DISCOM cash.
* Regime feeder_opening (today's 11 kV practice): the battery is locked out in every
  shortfall event, so no DFPO credit is counted there.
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
    "right_sized_new_lfp": "Right-sized new LFP pack (base case)",
    "new_lfp": "New LFP pack, simulated size",
    "second_life": "Second-life EV pack, simulated size",
}
BASE_OPTION = "right_sized_new_lfp"
RIGHT_SIZE_TARGET = 0.95
PAYBACK_SEARCH_YEARS = 40
PRIMARY_BASIS = ("without the DFPO credit: Uttar Pradesh, the modelled state, has no Demand Flexibility "
                 "Portfolio Obligation; the with-DFPO NPV is secondary")


def _pack(option):
    return "second_life" if option == "second_life" else "new_lfp"


def battery_costs(e, option, capacity_kwh, power_kw):
    """Installed cost of the community battery split into pack (incl. BMS), PCS and
    balance of system (enclosure, fire safety, civil works)."""
    hw = e["hardware"]
    if capacity_kwh <= 0:
        return {"pack": 0.0, "pcs": 0.0, "balance": 0.0, "total": 0.0}
    if _pack(option) == "second_life":
        per_kwh = hw["lfp_new_pack_per_kwh"] * hw["second_life_share_of_new"] + hw["repurposing_bms_per_kwh"]
    else:
        per_kwh = hw["lfp_new_pack_per_kwh"]
    c = {"pack": capacity_kwh * per_kwh, "pcs": power_kw * hw["pcs_per_kw"],
         "balance": hw["enclosure_fire_safety"] + hw["battery_installation_civil"]}
    c["total"] = c["pack"] + c["pcs"] + c["balance"]
    return c


def battery_capex(e, option, capacity_kwh, power_kw):
    """Installed cost of the community battery for a pack option."""
    return battery_costs(e, option, capacity_kwh, power_kw)["total"]


def battery_life(e, cb_cfg, option, efc):
    """Years to pack replacement: the earlier of calendar life and cycle-fade end of life."""
    op = e["operations"]
    if _pack(option) == "second_life":
        fade, eol, cal = cb_cfg["fade_per_efc"], op["battery_end_of_life_capacity"], op["battery_calendar_life_years"]
    else:
        fade, eol, cal = op["new_lfp_fade_per_efc"], op["new_lfp_end_of_life_capacity"], op["new_lfp_calendar_life_years"]
    years_to_eol = (1 - eol) / (fade * efc) if efc > 0 else float("inf")
    return min(cal, years_to_eol)


def replacements(e, costs, pack_life):
    """(cost, life) of each battery item that is bought again at the end of its life."""
    hw = e["hardware"]
    return [(costs["pack"], pack_life), (costs["pcs"], hw.get("pcs_life_years", pack_life)),
            (costs["balance"], hw.get("enclosure_civil_life_years", 25))]


def cash_flows(capex, items, net_annual, years, salvage=True):
    """Undiscounted DISCOM cash flows, year 0..years: up-front cost, net annual cash, each
    item in ``items`` [(cost, life)] bought again at the end of each of its lives, and
    (``salvage``) the straight-line value left in each item at the end of the period."""
    flows = [-capex] + [net_annual] * years
    for cost, life in items:
        if cost <= 0 or not life or life <= 0:
            continue
        k, last = life, 0.0
        while k < years:
            flows[int(math.ceil(k))] -= cost
            last = k
            k += life
        if salvage:
            left = life - (years - last)
            if left > 0:
                flows[years] += cost * left / life
    return flows


def payback_with_replacement(capex, items, net_annual, horizon=PAYBACK_SEARCH_YEARS):
    """First year the cumulative undiscounted cash (including every replacement) turns
    non-negative; None if it never does within ``horizon`` years."""
    flows = cash_flows(capex, items, net_annual, horizon, salvage=False)
    cum = flows[0]
    for t in range(1, len(flows)):
        prev = cum
        cum += flows[t]
        if cum >= 0:
            return t - 1 + (-prev / flows[t] if flows[t] > 0 else 1.0)
    return None


def _pv_annuity(rate, years):
    return sum(1 / (1 + rate) ** t for t in range(1, years + 1))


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


def saanjh_inputs(ann, basis="mean_30_seeds"):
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
        "meter_trip_hours_per_home": (sa.get("meter_trip_hours_per_home") or {}).get("mean", 0.0),
        "share_of_homes_capped": (sa.get("share_of_homes_capped") or {}).get("mean"),
        "dt_overload_hours": sa["dt_overload_hours"]["mean"],
        "preserved": ann["essential_household_hours_preserved"]["mean"],
        "basis": basis,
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
    g = lambda k: (s.get(k) or {}).get("mean")
    return {
        "relay_kwh": s["inverter_relay_kwh"]["mean"],
        "cb_out": m("discharged_kwh"), "cb_in": m("charged_kwh"), "efc": m("equivalent_full_cycles"),
        "energy_not_served_kwh": s["energy_not_served_kwh"]["mean"],
        "baseline_energy_not_served_kwh": b["energy_not_served_kwh"]["mean"],
        "essential_supply_availability": s["essential_supply_availability"]["mean"],
        "outage_hours_per_home": s["outage_hours_per_home"]["mean"],
        "banded_hours_per_home": s["banded_hours_per_home"]["mean"],
        "meter_trips_per_home": g("meter_trips_per_home"),
        "meter_trip_hours_per_home": s["meter_trip_hours_per_home"]["mean"],
        "share_of_homes_capped": None,
        "dt_overload_hours": g("dt_overload_hours") if g("dt_overload_hours") is not None else 0.0,
        "preserved": s["essential_household_hours"]["mean"] - b["essential_household_hours"]["mean"],
        "seeds": res["sensitivity"]["seeds"],
        "basis": f"mean_{res['sensitivity']['seeds']}_seeds",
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


def base_battery(res, cfg, scenario):
    """Size and simulation inputs of the base-case (right-sized new LFP) battery.

    Prefers the right-sized rerun on every headline seed (annual.right_sized); falls back
    to the sensitivity runs of that size. None if no size reached the target."""
    ann = res["annual"]["scenarios"][scenario]
    cb = cfg["community_battery"]
    rs = ann.get("right_sized")
    if rs and "saanjh" in rs:
        x = saanjh_inputs({"saanjh": rs["saanjh"],
                           "essential_household_hours_preserved": rs["essential_household_hours_preserved"]},
                          basis=f"mean_{rs['seeds']}_seeds")
        return {"capacity_kwh": rs["capacity_kwh"], "power_kw": rs["power_kw"], "inputs": x,
                "sizing": {k: rs.get(k) for k in ("rule", "target", "sensitivity_availability")},
                "inputs_from": f"right-sized rerun on all {rs['seeds']} headline seeds (annual.right_sized)",
                "seeds": rs["seeds"]}
    sz = right_size(res, scenario)
    if not sz:
        return None
    cap = sz["capacity_kwh"]
    cap_key = int(cap) if float(cap).is_integer() else cap
    x = sensitivity_inputs(res, scenario, cap_key)
    if x is None:
        return None
    return {"capacity_kwh": cap, "power_kw": cap * cb["power_kw"] / cb["capacity_kwh"], "inputs": x,
            "sizing": sz, "inputs_from": f"sensitivity runs ({x['seeds']} seeds)", "seeds": x["seeds"]}


def _segment_shares(scenario):
    """Share of the reduction in unserved energy by segment (seed-0 per-home tables,
    simulated 100 kWh battery). None if the tables are missing."""
    import pandas as pd
    base = repo_path("simulation", "results", "annual", f"{scenario}_baseline_homes.csv")
    sa = repo_path("simulation", "results", "annual", f"{scenario}_saanjh_homes.csv")
    if not (os.path.exists(base) and os.path.exists(sa)):
        return None
    b, s = pd.read_csv(base), pd.read_csv(sa)
    d = {seg: b.loc[b.segment == seg, "unserved_kwh"].sum() - s.loc[s.segment == seg, "unserved_kwh"].sum()
         for seg in b["segment"].unique()}
    tot = sum(d.values())
    return {k: float(v / tot) for k, v in d.items()} if tot > 0 else None


def blended_voll(e, scenario):
    """VoLL per kWh weighted by each segment's share of the unserved energy avoided."""
    sh = _segment_shares(scenario)
    if not sh:
        return None
    return float(sum(w * e["value_streams"]["voll_per_kwh"][seg] for seg, w in sh.items()))


def blended_slab_tariff(e, scenario):
    sh = _segment_shares(scenario)
    slab = e["tariffs"].get("tariff_slab_marginal_per_kwh")
    if not sh or not slab:
        return None
    return float(sum(w * slab[seg] for seg, w in sh.items()))


def scenario_economics(res, cfg, scenario, mode="reliability_only", e=None, option=None,
                       battery=None, inputs=None, dfpo=True, tariff_override=None):
    """Per-DT economics.

    With no ``option`` the base case is used: the right-sized new LFP pack for
    ``reliability_only``, and the simulated-size new LFP pack for ``with_peak_shaving``
    (peak shaving was simulated for that size only). ``option`` picks a pack
    (right_sized_new_lfp / new_lfp / second_life); ``battery`` overrides the size
    {capacity_kwh, power_kw}; ``inputs`` overrides the simulation quantities;
    ``dfpo=False`` counts no DFPO credit at all (regime feeder_opening);
    ``tariff_override`` prices the extra energy sold (tariff-slab sensitivity)."""
    e = e or load_inputs()[0]
    ann = res["annual"]["scenarios"][scenario]
    sizing = None
    if option is None:
        option = BASE_OPTION if mode == "reliability_only" else "new_lfp"
    if option == BASE_OPTION and battery is None:
        bb = base_battery(res, cfg, scenario)
        if bb is not None:
            battery = {"capacity_kwh": bb["capacity_kwh"], "power_kw": bb["power_kw"]}
            inputs = inputs or bb["inputs"]
            sizing = {k: bb[k] for k in ("sizing", "inputs_from", "seeds")}
        else:
            option = "new_lfp"
    counts = expected_counts(cfg, scenario)
    cb_cfg = {**cfg["community_battery"], **cfg["scenarios"][scenario].get("community_battery", {}),
              **(battery or {})}
    hw, t, op, vs = e["hardware"], e["tariffs"], e["operations"], e["value_streams"]
    r, years = e["general"]["discount_rate"], int(e["general"]["horizon_years"])

    costs = battery_costs(e, option, cb_cfg["capacity_kwh"], cb_cfg["power_kw"])
    battery_capex_ = costs["total"]
    enrolled = counts["homes"] - cfg["scenarios"][scenario].get("opted_out_homes", 0)
    honoraria = enrolled * op.get("operator_honorarium_per_enrolment", 0.0)
    edge_capex = hw["dt_gateway"] + hw["head_end_integration_per_dt"] \
        + counts["relay_nodes"] * hw["relay_node"] + counts["actuators"] * hw["appliance_actuator"] \
        + counts["homes"] * hw["smart_meter_load_limit_per_home"] + honoraria
    capex = battery_capex_ + edge_capex

    x = inputs or saanjh_inputs(ann)
    ba = ann["baseline"]
    base_ens = x.get("baseline_energy_not_served_kwh") or ba["energy_not_served_kwh"]["mean"]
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
    tariff = t["residential_tariff_per_kwh"] if tariff_override is None else tariff_override
    revenue_sales = unserved_gain * tariff
    # Energy served that the baseline would have shed comes either from the community
    # battery (bought earlier in solar hours: cost_battery_charging) or from the grid in the
    # evening (bought at the evening price: cost_energy_purchase). Not double counted.
    grid_served_kwh = max(0.0, unserved_gain - deficit_battery_kwh)
    energy_purchase = grid_served_kwh * t["peak_power_purchase_per_kwh"]
    avoided_peak = peak_shaving * t["peak_power_purchase_per_kwh"]
    dfpo_kw = cb_cfg["power_kw"]
    dfpo_value = dfpo_kw * vs["dfpo_value_per_kw_month"] * 12 if dfpo else 0.0
    dt_deferral = 0.0
    if ba["dt_overload_hours"]["mean"] > 0 and x["dt_overload_hours"] == 0:
        dt_deferral = vs["dt_augmentation_cost"] * r
    benefits = revenue_sales + avoided_peak + dfpo_value + dt_deferral
    charging_cost = cb_in * t["solar_hours_purchase_per_kwh"]
    compensation = relay_kwh * comp["rate_per_kwh"]
    trips = x.get("meter_trips_per_home")
    if trips is None:
        trips = x.get("meter_trip_hours_per_home", 0.0) * 60 / 6.0  # ~6 min per trip
    band_comp = counts["homes"] * (x["banded_hours_per_home"] * op["band_compensation_per_home_hour"]
                                   + trips * op["meter_trip_compensation_per_trip"])
    operator = op["local_operator_fee_per_month"] * 12
    technician = op["technician_visits_per_year"] * op["technician_visit_cost"]
    maintenance = op["node_maintenance_share"] * (edge_capex - honoraria) + op["battery_om_share"] * battery_capex_
    opex = (charging_cost + energy_purchase + compensation + band_comp + operator + technician + maintenance
            + op["communications_per_year"])

    life = battery_life(e, cb_cfg, option, efc) if battery_capex_ > 0 else float(years)
    items = replacements(e, costs, life)
    net_annual = benefits - opex
    flows = cash_flows(capex, items, net_annual, years)
    discom_npv = npv(r, flows)
    no_dfpo_npv = npv(r, cash_flows(capex, items, net_annual - dfpo_value, years))
    annualised_cost = edge_capex * annuity(r, years) + opex + sum(
        c * annuity(r, min(lf, 50)) for c, lf in items if c > 0)
    payback = capex / net_annual if net_annual > 0 else None
    payback_repl = payback_with_replacement(capex, items, net_annual)
    payback_repl_no_dfpo = payback_with_replacement(capex, items, net_annual - dfpo_value)

    preserved = x["preserved"]
    homes = counts["homes"]
    net_cost_per_year = max(0.0, annualised_cost - benefits)
    net_cost_per_year_no_dfpo = max(0.0, annualised_cost - (benefits - dfpo_value))
    peak, solar, eta = t["peak_power_purchase_per_kwh"], t["solar_hours_purchase_per_kwh"], cb_cfg["round_trip_efficiency"]
    # societal view: VoLL x unserved energy avoided, less the real resource costs. Tariff
    # revenue and payments to households are transfers; the DFPO credit is not a resource.
    pv = _pv_annuity(r, years)
    real_household_cost = relay_kwh * (comp["wear_per_kwh"] + comp["charging_loss_per_kwh"])
    societal_base = no_dfpo_npv + pv * (-revenue_sales + compensation + band_comp - real_household_cost)
    bv = blended_voll(e, scenario)
    bv = None if bv is None else float(bv)
    voll_breakeven = (-societal_base / (pv * unserved_gain)) if unserved_gain > 0 else None
    share_capped = x.get("share_of_homes_capped")
    capped_homes = homes * share_capped if share_capped else None
    return {
        "scenario": scenario, "mode": mode, "battery_option": option,
        "battery": {"capacity_kwh": cb_cfg["capacity_kwh"], "power_kw": cb_cfg["power_kw"],
                    "label": BATTERY_OPTIONS.get(option, option), **({"sizing": sizing} if sizing else {})},
        "inputs_basis": x.get("basis", "mean_30_seeds"),
        "counts": {k2: round(v, 1) for k2, v in counts.items()},
        "capex": {"community_battery": battery_capex_, "battery_pack": costs["pack"], "battery_pcs": costs["pcs"],
                  "battery_balance_of_system": costs["balance"], "edge_and_integration": edge_capex,
                  "enrolment_honoraria": honoraria, "total": capex},
        "replacements": [{"item": k, "cost": c, "life_years": lf}
                         for k, (c, lf) in zip(("pack", "pcs", "balance_of_system"), items)],
        "replacement_note": ("a battery replacement buys the pack only (incl. BMS; for a second-life pack its "
                             "repurposing and new BMS); the PCS is replaced at the end of its own life "
                             f"({hw.get('pcs_life_years')} years, ASSUMPTION) and the enclosure and civil works "
                             f"({hw.get('enclosure_civil_life_years')} years) outlive the period"),
        "annual": {
            "benefit_energy_sales": revenue_sales, "benefit_avoided_peak_purchase": avoided_peak,
            "benefit_dfpo": dfpo_value, "benefit_dt_deferral": dt_deferral, "benefits_total": benefits,
            "cost_battery_charging": charging_cost, "cost_energy_purchase": energy_purchase,
            "energy_purchase_kwh": grid_served_kwh, "energy_served_extra_kwh": unserved_gain,
            "cost_household_compensation": compensation, "cost_band_compensation": band_comp,
            "cost_local_operator": operator, "cost_technician": technician, "cost_maintenance": maintenance,
            "cost_communications": op["communications_per_year"], "opex_total": opex,
            "net_cash": net_annual, "net_cash_no_dfpo": net_annual - dfpo_value,
        },
        "battery_life_years": life, "battery_equivalent_full_cycles_per_year": efc,
        "discom_npv": discom_npv, "no_dfpo_npv": no_dfpo_npv,
        "primary_npv": no_dfpo_npv, "primary_payback_years": payback_repl_no_dfpo, "primary_basis": PRIMARY_BASIS,
        "payback_years": payback_repl, "payback_years_no_dfpo": payback_repl_no_dfpo,
        "simple_payback_years": payback,
        "payback_note": ("payback_years counts every replacement (cumulative undiscounted cash, "
                         f"searched over {PAYBACK_SEARCH_YEARS} years; null = never pays back). "
                         "simple_payback_years = up-front cost / net annual cash and EXCLUDES replacement; "
                         "do not quote it on its own."),
        "cash_flows": flows,
        "annualised_cost": annualised_cost,
        "net_cost_per_home_per_month": net_cost_per_year / homes / 12,
        "net_cost_per_home_per_month_no_dfpo": net_cost_per_year_no_dfpo / homes / 12,
        "cost_per_household_hour_preserved": annualised_cost / preserved if preserved > 0 else None,
        "net_cost_per_household_hour_preserved": net_cost_per_year / preserved if preserved > 0 else None,
        "household_hours_preserved": preserved,
        "capex_per_dfpo_kw": capex / dfpo_kw if dfpo_kw else None,
        "home_inverter_cost_per_backup_hour": home_inverter_benchmark(e, ba["outage_hours_per_home"]["mean"]),
        "utility_bess_per_kw": e["benchmarks"]["utility_bess_per_kw"],
        "essential_supply_availability": availability, "outage_hours_per_home": outage_hours,
        "peak_shaving_kwh": peak_shaving,
        "discom_margin": {
            "grid_served_per_kwh": tariff - peak, "battery_served_per_kwh": tariff - solar / eta,
            "tariff_per_kwh": tariff, "evening_purchase_per_kwh": peak,
            "note": (f"Each extra kWh served from the grid in the evening is bought at Rs {peak:.1f} and sold at "
                     f"Rs {tariff:.1f}: it LOWERS DISCOM cash by Rs {peak - tariff:.1f}. A kWh from the community "
                     f"battery earns Rs {tariff - solar / eta:.1f} over its solar-hours charging cost, which does not "
                     "pay for the battery. The case for SAANJH is societal (value of lost load), not commercial."),
        },
        "household": {
            "low_income_upfront": 0.0, "low_income_monthly_charge": 0.0,
            "inverter_compensation_rate_per_kwh": comp["rate_per_kwh"],
            "inverter_wear_per_kwh": comp["wear_per_kwh"],
            "inverter_charging_loss_per_kwh": comp["charging_loss_per_kwh"],
            "inverter_home_annual_payment": compensation / counts["relay_nodes"] if counts["relay_nodes"] else 0.0,
            "inverter_home_annual_net": (compensation - real_household_cost) / counts["relay_nodes"]
            if counts["relay_nodes"] else 0.0,
            "band_compensation_per_home_hour": op["band_compensation_per_home_hour"],
            "meter_trip_compensation_per_trip": op["meter_trip_compensation_per_trip"],
            "capped_home_annual_payment": band_comp / homes,
            "share_of_homes_capped": share_capped,
            "household_compensation_month_rs": (band_comp / capped_homes / 12) if capped_homes else None,
            "household_compensation_month_note": ("mean monthly band and meter-trip compensation per home that was "
                                                  "capped or tripped at least once in the year; ASSUMPTION rates"),
        },
        "local_operator": {"annual_fee": operator, "monthly_fee": op["local_operator_fee_per_month"],
                           "honorarium_per_enrolment": op.get("operator_honorarium_per_enrolment", 0.0),
                           "note": "ASSUMPTION rates (config/economics.yaml operations)"},
        "societal_voll_benefit": bv * unserved_gain if bv is not None else None,
        "societal": {
            "unserved_kwh_avoided_per_year": unserved_gain,
            "blended_voll_per_kwh": bv,
            "societal_npv_at_base_voll": (societal_base + pv * bv * unserved_gain) if bv is not None else None,
            "voll_breakeven_per_kwh": voll_breakeven,
            "note": ("Societal NPV = DISCOM NPV without DFPO, with tariff revenue and household payments treated "
                     "as transfers (households' real battery wear and charging losses kept as costs), plus "
                     "VoLL x unserved energy avoided. voll_breakeven_per_kwh is the blended VoLL at which it is "
                     "zero; blended_voll_per_kwh weights the segment VoLL assumptions by each segment's share of "
                     "the energy avoided (seed-0 per-home tables, simulated battery)."),
        },
    }


def battery_options(res, cfg, scenario, e):
    """Right-sized new LFP (base case) vs the simulated-size new LFP and second-life packs."""
    out = {}
    base = scenario_economics(res, cfg, scenario, "reliability_only", e)
    if base["battery_option"] == BASE_OPTION:
        sz = base["battery"].get("sizing") or {}
        if "annual.right_sized" in str(sz.get("inputs_from")):
            # rerun on the headline seeds: compare with the headline (same seeds)
            same = res["annual"]["scenarios"][scenario]["saanjh"]["essential_supply_availability"]["mean"]
        else:
            ref = sensitivity_inputs(res, scenario, cfg["community_battery"]["capacity_kwh"])
            same = ref["essential_supply_availability"] if ref else None
        out[BASE_OPTION] = {**_option_summary(base), "sizing": sz.get("sizing"),
                            "inputs_from": sz.get("inputs_from"), "seeds": sz.get("seeds"),
                            "simulated_size_availability_same_seeds": same, "base_case": True}
    else:
        out[BASE_OPTION] = {"available": False, "note": "no simulated size reached the availability target"}
    for option in ("new_lfp", "second_life"):
        m = scenario_economics(res, cfg, scenario, "reliability_only", e, option=option)
        out[option] = {**_option_summary(m), "base_case": False}
    return out


def _option_summary(m):
    return {"label": m["battery"]["label"], "capacity_kwh": m["battery"]["capacity_kwh"],
            "power_kw": m["battery"]["power_kw"], "capex": m["capex"]["total"],
            "battery_capex": m["capex"]["community_battery"], "battery_life_years": m["battery_life_years"],
            "npv": m["discom_npv"], "no_dfpo_npv": m["no_dfpo_npv"], "primary_npv": m["primary_npv"],
            "payback": m["payback_years"], "payback_no_dfpo": m["payback_years_no_dfpo"],
            "net_cost_per_home_per_month": m["net_cost_per_home_per_month"],
            "net_cost_per_home_per_month_no_dfpo": m["net_cost_per_home_per_month_no_dfpo"],
            "essential_supply_availability": m["essential_supply_availability"],
            "outage_hours_per_home": m["outage_hours_per_home"], "inputs_basis": m["inputs_basis"],
            "voll_breakeven_per_kwh": m["societal"]["voll_breakeven_per_kwh"],
            "blended_voll_per_kwh": m["societal"]["blended_voll_per_kwh"],
            "societal_voll_benefit": m["societal_voll_benefit"],
            "societal_npv_at_base_voll": m["societal"]["societal_npv_at_base_voll"],
            "unserved_kwh_avoided_per_year": m["societal"]["unserved_kwh_avoided_per_year"],
            "annualised_cost": m["annualised_cost"],
            "household_hours_preserved": m["household_hours_preserved"],
            "cost_per_household_hour_preserved": m["cost_per_household_hour_preserved"],
            "net_cost_per_household_hour_preserved": m["net_cost_per_household_hour_preserved"]}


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
    """Highest primary (no-DFPO) DISCOM NPV among models that need no outside grant."""
    fair = {k: v for k, v in models.items() if v.get("grant_share", 0.0) == 0.0}
    return max(fair, key=lambda k: fair[k]["discom_npv"])


def ownership_models(base_econ, e):
    """Cash flows under three ownership models for one scenario's base economics.

    In B and C the owner buys the battery and nodes and runs the service; the DISCOM pays
    an availability fee per kW-month plus the household compensation pass-through. The fee
    is set so the owner earns its required return (NPV = 0 at its discount rate).
    B may receive a capital grant (e.g. a state or CSR scheme) [ASSUMPTION grant_share].
    ``discom_npv`` is the primary figure, WITHOUT the DFPO credit (Uttar Pradesh has no
    DFPO); ``discom_npv_with_dfpo`` is secondary.
    """
    years = int(e["general"]["horizon_years"])
    r_d = e["general"]["discount_rate"]
    kw = base_econ["battery"]["power_kw"]
    a = base_econ["annual"]
    dfpo = a["benefit_dfpo"]
    benefit_no_dfpo = a["benefits_total"] - dfpo
    owner_opex = a["opex_total"]
    items = [(x["cost"], x["life_years"]) for x in base_econ.get("replacements", [])]
    out = {}
    for key, m in OWNERSHIP.items():
        if key == "A_discom":
            out[key] = {"name": m["name"], "owner": "DISCOM", "discom_npv": base_econ["no_dfpo_npv"],
                        "discom_npv_with_dfpo": base_econ["discom_npv"],
                        "fee_per_kw_month": None, "owner_npv": base_econ["no_dfpo_npv"]}
            continue
        r_o = m["owner_discount_rate"]
        capex = base_econ["capex"]["total"] * (1 - m["grant_share"])
        cost = [-f for f in cash_flows(capex, items, -owner_opex, years)]
        need = npv(r_o, cost) * annuity(r_o, years)
        fee = need / (kw * 12)
        flows = [0.0] + [benefit_no_dfpo - fee * kw * 12] * years
        out[key] = {"name": m["name"], "owner": m["name"].split(". ", 1)[1], "fee_per_kw_month": fee,
                    "discom_npv": npv(r_d, flows),
                    "discom_npv_with_dfpo": npv(r_d, [0.0] + [benefit_no_dfpo + dfpo - fee * kw * 12] * years),
                    "owner_npv": 0.0, "owner_discount_rate": r_o, "grant_share": m["grant_share"]}
    return out


TORNADO_INPUTS = [
    "hardware.lfp_new_pack_per_kwh", "hardware.pcs_per_kw", "hardware.pcs_life_years",
    "hardware.enclosure_fire_safety", "hardware.battery_installation_civil", "hardware.relay_node",
    "hardware.head_end_integration_per_dt",
    "tariffs.residential_tariff_per_kwh", "tariffs.solar_hours_purchase_per_kwh",
    "tariffs.peak_power_purchase_per_kwh",
    "operations.local_operator_fee_per_month", "operations.new_lfp_calendar_life_years",
    "household_battery.cycle_life_at_shallow_dod", "general.discount_rate",
    "operations.band_compensation_per_home_hour", "operations.meter_trip_compensation_per_trip",
]


def tornado(res, cfg, scenario, mode):
    """One-at-a-time swings of the PRIMARY (no-DFPO) NPV of the base case. The DFPO value
    moves only the secondary with-DFPO NPV, so it is not a row here."""
    base_vals, raw = load_inputs()
    base = scenario_economics(res, cfg, scenario, mode, base_vals)["primary_npv"]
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
            out[case] = scenario_economics(res, cfg, scenario, mode, vals)["primary_npv"]
        rows.append({"input": path, "low_value": node["low"], "high_value": node["high"],
                     "npv_at_low": out["low"], "npv_at_high": out["high"],
                     "swing": abs(out["high"] - out["low"]), "note": node.get("note", "")})
    rows.sort(key=lambda x: -x["swing"])
    return {"base_npv": base, "metric": "primary_npv (without DFPO), base case right-sized new LFP", "rows": rows}


def regime_b_economics(res, cfg, scenario, e):
    """Same DISCOM economics under regime feeder_opening (today's 11 kV practice), from the
    share-1 runs (fewer seeds), with the base-case battery. The battery is locked out in
    every shortfall event (anti-islanding), so no DFPO credit is counted. Returns None
    when the regime was not simulated."""
    rb = res["annual"]["scenarios"][scenario].get("regimes", {}).get("feeder_opening") or {}
    if "saanjh" not in rb or "baseline" not in rb:
        return None
    x = {**saanjh_inputs(rb, basis=f"mean_{rb.get('seeds')}_seeds"),
         "baseline_energy_not_served_kwh": rb["baseline"]["energy_not_served_kwh"]["mean"]}
    bb = base_battery(res, cfg, scenario)
    battery = {"capacity_kwh": bb["capacity_kwh"], "power_kw": bb["power_kw"]} if bb else None
    m = scenario_economics(res, cfg, scenario, "reliability_only", e,
                           option=BASE_OPTION if bb else "new_lfp", battery=battery, inputs=x, dfpo=False)
    return {"label": "regime feeder_opening (today's 11 kV practice), base-case battery "
                     f"({m['battery']['capacity_kwh']:.0f} kWh new LFP), {rb.get('seeds')} seeds; no DFPO credit "
                     "(the battery is locked out in every shortfall event); no peak-shaving value",
            "battery_option": m["battery_option"], "capacity_kwh": m["battery"]["capacity_kwh"],
            "discom_npv": m["discom_npv"], "no_dfpo_npv": m["no_dfpo_npv"], "primary_npv": m["primary_npv"],
            "dfpo_credited": False, "payback_years": m["payback_years"],
            "annual_benefits": m["annual"]["benefits_total"], "annual_opex": m["annual"]["opex_total"],
            "net_cost_per_home_per_month": m["net_cost_per_home_per_month"],
            "cost_per_household_hour_preserved": m["cost_per_household_hour_preserved"],
            "voll_breakeven_per_kwh": m["societal"]["voll_breakeven_per_kwh"],
            "basis": x["basis"]}


def tariff_slab_sensitivity(res, cfg, scenario, e):
    """Base case with the extra energy sold at each segment's marginal slab rate instead of
    the flat tariff [ASSUMPTION indicative slabs, config tariffs.tariff_slab_marginal_per_kwh]."""
    tar = blended_slab_tariff(e, scenario)
    if tar is None:
        return None
    m = scenario_economics(res, cfg, scenario, "reliability_only", e, tariff_override=tar)
    return {"blended_marginal_tariff_per_kwh": tar, "flat_tariff_per_kwh": e["tariffs"]["residential_tariff_per_kwh"],
            "primary_npv": m["primary_npv"], "discom_npv": m["discom_npv"],
            "voll_breakeven_per_kwh": m["societal"]["voll_breakeven_per_kwh"],
            "note": ("extra energy priced at the marginal slab of the homes it reaches (weights: each segment's "
                     "share of the energy avoided, seed 0); ASSUMPTION indicative slab rates")}


def run_all():
    with open(RESULTS, "r", encoding="utf-8") as f:
        res = json.load(f)
    cfg = load_config()
    e, raw = load_inputs()
    out = {"label": "Computed from config/economics.yaml and simulation results",
           "base_case": BASE_OPTION, "primary_basis": PRIMARY_BASIS, "scenarios": {}}
    for name in res["annual"]["scenarios"]:
        modes = {}
        for mode in ("reliability_only", "with_peak_shaving"):
            modes[mode] = scenario_economics(res, cfg, name, mode, e)
        dv = res.get("forecast", {}).get("decision_value", {}).get(name, {})
        rel = modes["reliability_only"]
        own = ownership_models(rel, e)
        out["scenarios"][name] = {
            **modes,
            "base_case": rel["battery_option"],
            "primary_npv": rel["primary_npv"], "primary_payback_years": rel["primary_payback_years"],
            "primary_basis": PRIMARY_BASIS,
            "no_dfpo_npv": rel["no_dfpo_npv"],
            "payback_years": rel["payback_years"],
            "discom_margin": rel["discom_margin"],
            "societal": rel["societal"],
            "battery_options": battery_options(res, cfg, name, e),
            "tariff_slab_sensitivity": tariff_slab_sensitivity(res, cfg, name, e),
            "regime": "dt_allocation",
            "regime_feeder_opening": regime_b_economics(res, cfg, name, e),
            "peak_shaving_policy": best_peak_policy(dv),
            "ownership": own,
            "recommended_ownership": recommended_model(own),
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
        print(f"\n{name}: base {m['battery_option']} {m['battery']['capacity_kwh']:.0f} kWh, capex Rs "
              f"{m['capex']['total']:,.0f}, benefits Rs {m['annual']['benefits_total']:,.0f}/yr, "
              f"opex Rs {m['annual']['opex_total']:,.0f}/yr, primary NPV (no DFPO) Rs {m['primary_npv']:,.0f}, "
              f"with DFPO Rs {m['discom_npv']:,.0f}, VoLL break-even Rs {m['societal']['voll_breakeven_per_kwh']}")
        rb = s["regime_feeder_opening"]
        if rb:
            print(f"  regime B: NPV Rs {rb['discom_npv']:,.0f}")
        for k, v in s["ownership"].items():
            print(f"  {v['name']}: DISCOM NPV Rs {v['discom_npv']:,.0f}"
                  + (f", fee Rs {v['fee_per_kw_month']:,.0f}/kW-month" if v["fee_per_kw_month"] else ""))
        for row in s["tornado"]["rows"][:5]:
            print(f"  tornado {row['input']}: {row['npv_at_low']:,.0f} .. {row['npv_at_high']:,.0f}")
