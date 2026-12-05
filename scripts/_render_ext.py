"""Renderers for forecasting and economics sections (imported by render_results.py)."""

SCEN = {"peri_urban_low_income": "Peri-urban low-income DT", "mixed_urban": "Mixed urban DT"}
MODEL = {"seasonal_naive": "Seasonal naive", "weekly_naive": "Weekly naive",
         "xgboost_quantile": "XGBoost quantile", "chronos2": "Chronos-2 (zero-shot)",
         "chronos_bolt": "Chronos-Bolt (zero-shot)"}


def rupees(x):
    """Indian digit grouping: Rs 12,34,567."""
    neg = x < 0
    s = str(int(round(abs(x))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("−" if neg else "") + "Rs " + s


def _model_label(text):
    for k, m in MODEL.items():
        text = text.replace(k, m)
    return text


def render_forecast_accuracy(res):
    f = res.get("forecast")
    if not f:
        return "*Not yet evaluated.*"
    lines = [f"*{f['label']}. Day-ahead, 96 blocks, issued at midnight; test days 28–364 of seed 0. "
             f"MASE below 1 beats yesterday's profile. Chronos: {f['chronos']}.*", ""]
    for c in f.get("caveats", []):
        lines.append(f"- {c}")
    if f.get("caveats"):
        lines.append("")
    for name, acc in f["accuracy"].items():
        lines += [f"**{SCEN.get(name, name)}**", "",
                  "| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |", "|---|---:|---:|---:|---:|"]
        for m, v in acc.items():
            cov = "–" if v.get("coverage_p10_p90") is None else f"{v['coverage_p10_p90'] * 100:.0f}%"
            lines.append(f"| {MODEL.get(m, m)} | {v['mase']:.2f} | {v['mae_kw']:.1f} | {v['pinball_kw']:.2f} | {cov} |")
        cal = f["deficit_calibration"].get(name, {})
        if cal:
            lines += ["", "| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |",
                      "|---|---:|---:|---:|---:|"]
            for m, v in cal.items():
                lines.append(f"| {MODEL.get(m, m)} | {v['coverage_p10_p90'] * 100:.0f}% | {v['share_of_days_above_p90'] * 100:.0f}% | "
                             f"{v['mean_p90_kwh']:.1f} | {v['mean_realised_kwh']:.1f} |")
        lines.append("")
    return "\n".join(lines).rstrip()


def render_forecast_decision(res):
    f = res.get("forecast")
    if not f:
        return "*Not yet evaluated.*"
    names = list(f["decision_value"])
    lines = [f"*SIMULATED. Year-long SAANJH runs, mean of {f['decision_value_seeds']} seeds. The community battery "
             "shaves the 18:00–22:00 peak but keeps a deficit reserve set by each policy.*", "",
             "| Reserve policy | " + " | ".join(f"{SCEN[n]}: availability / outage h / peak shaved (MWh)" for n in names) + " |",
             "|---|" + "---:|" * len(names)]
    for pol in f["decision_value"][names[0]]:
        cells = []
        for n in names:
            v = f["decision_value"][n].get(pol)
            cells.append("–" if v is None else f"{v['essential_supply_availability'] * 100:.1f}% / "
                         f"{v['outage_hours_per_home']:.1f} h / {v['peak_shaving_kwh'] / 1000:.1f}")
        lines.append(f"| {_model_label(pol)} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _payback(x):
    return "does not pay back" if x is None else f"{x:.1f} years"


def render_economics(res):
    ec = res.get("economics")
    if not ec:
        return "*Not yet computed.*"
    names = list(ec["scenarios"])
    lines = ["*Computed by simulation/economics_engine.py from config/economics.yaml (base case) and the "
             "year-long results under DT-level allocation (the regime in which SAANJH can work; the NPV under "
             "today's 11 kV feeder opening is the last row). Per DT, DISCOM-owned model, simulated 100 kWh "
             "second-life battery. Payback counts "
             "every battery replacement; NPV credits the replacement battery's remaining value at year 10. "
             "Uttar Pradesh (the modelled state) has no Demand Flexibility Portfolio Obligation, so the NPV "
             "without the DFPO credit is the relevant one there.*", "",
             "| | " + " | ".join(SCEN[n] for n in names) + " |", "|---|" + "---:|" * len(names)]
    rows = [
        ("Up-front cost (community battery + edge)", lambda m: rupees(m["capex"]["total"])),
        ("…of which community battery", lambda m: rupees(m["capex"]["community_battery"])),
        ("Annual DISCOM benefits", lambda m: rupees(m["annual"]["benefits_total"])),
        ("…of which DFPO credit", lambda m: rupees(m["annual"]["benefit_dfpo"])),
        ("Annual operating cost", lambda m: rupees(m["annual"]["opex_total"])),
        ("…evening power bought for the extra energy served",
         lambda m: rupees(m["annual"]["cost_energy_purchase"])),
        ("…compensation to homes capped at the band or tripped [ASSUMPTION rate]",
         lambda m: rupees(m["annual"]["cost_band_compensation"])),
        ("DISCOM NPV over 10 years", lambda m: rupees(m["discom_npv"])),
        ("DISCOM NPV without the DFPO credit", lambda m: rupees(m["no_dfpo_npv"])),
        ("Payback including battery replacement", lambda m: _payback(m["payback_years"])),
        ("Battery replaced every", lambda m: f"{m['battery_life_years']:.1f} years"),
        ("Up-front cost to a low-income household", lambda m: rupees(m["household"]["low_income_upfront"])),
        ("Net cost per home per month if spread across the DT", lambda m: rupees(m["net_cost_per_home_per_month"])),
        ("Cost per household-hour of essential supply preserved",
         lambda m: rupees(m["cost_per_household_hour_preserved"]) if m["cost_per_household_hour_preserved"] else "–"),
        ("Same hour from a home inverter the family buys itself",
         lambda m: rupees(m["home_inverter_cost_per_backup_hour"]) if m["home_inverter_cost_per_backup_hour"] else "–"),
        ("Up-front cost per kW of flexibility (utility BESS benchmark)",
         lambda m: f"{rupees(m['capex_per_dfpo_kw'])} ({rupees(m['utility_bess_per_kw'])})"),
        ("Payment to an inverter home per kWh lent (wear + charging loss)",
         lambda m: f"Rs {m['household']['inverter_compensation_rate_per_kwh']:.1f} "
                   f"(Rs {m['household']['inverter_wear_per_kwh']:.1f} + Rs {m['household']['inverter_charging_loss_per_kwh']:.1f})"),
        ("Societal value of lost load avoided per year (not DISCOM cash)",
         lambda m: rupees(m["societal_voll_benefit"]) if m["societal_voll_benefit"] is not None else "–"),
    ]
    for label, fn in rows:
        lines.append(f"| {label} | " + " | ".join(fn(ec["scenarios"][n]["reliability_only"]) for n in names) + " |")
    if all(ec["scenarios"][n].get("regime_feeder_opening") for n in names):
        rb = {n: ec["scenarios"][n]["regime_feeder_opening"] for n in names}
        lines.append("| DISCOM NPV under 11 kV feeder opening, today's practice (with / without DFPO) | " + " | ".join(
            f"{rupees(rb[n]['discom_npv'])} / {rupees(rb[n]['no_dfpo_npv'])}" for n in names) + " |")
    lines += ["", "**Battery options** (same simulation; new LFP lasts longer and, at current prices, costs little "
              "more than a repurposed pack):", "",
              "| Option | " + " | ".join(SCEN[n] for n in names) + " |", "|---|" + "---:|" * len(names)]
    opt_label = {"second_life": "Second-life pack (base)", "new_lfp": "New LFP pack, same size",
                 "right_sized_new_lfp": "Right-sized new LFP pack"}
    for key in ("second_life", "new_lfp", "right_sized_new_lfp"):
        cells = []
        for n in names:
            o = ec["scenarios"][n].get("battery_options", {}).get(key)
            if not o or o.get("available") is False:
                cells.append("–")
                continue
            cells.append(f"{o['capacity_kwh']:.0f} kWh / {o['power_kw']:.0f} kW: capex {rupees(o['capex'])}, "
                         f"NPV {rupees(o['npv'])} (no DFPO {rupees(o['no_dfpo_npv'])}), payback {_payback(o['payback'])}, "
                         f"availability {o['essential_supply_availability'] * 100:.0f}%"
                         + (f" (simulated size on the same {o['inputs_from'].split('(')[-1].rstrip(')')}: "
                            f"{o['simulated_size_availability_same_seeds'] * 100:.0f}%)"
                            if o.get("simulated_size_availability_same_seeds") is not None else ""))
        lines.append(f"| {opt_label[key]} | " + " | ".join(cells) + " |")
    rs = [ec["scenarios"][n].get("battery_options", {}).get("right_sized_new_lfp", {}) for n in names]
    if any(r.get("sizing") for r in rs):
        lines += ["", "Right-sizing rule: " + next(r["sizing"]["rule"] for r in rs if r.get("sizing"))
                  + "; its economics use the sensitivity runs."]
    lines.append("")
    for n, s in ec["scenarios"].items():
        p = s["with_peak_shaving"]
        if s["peak_shaving_policy"]:
            lines.append(f"{SCEN[n]}: if the community battery also shaves the evening peak, using the reserve policy that "
                         f"shaves most while keeping availability within 0.5 points of a fully reserved battery "
                         f"({_model_label(s['peak_shaving_policy'])}), "
                         f"the DISCOM NPV becomes {rupees(p['discom_npv'])} and the net cost per home "
                         f"{rupees(p['net_cost_per_home_per_month'])} per month.")
        else:
            lines.append(f"{SCEN[n]}: no forecast policy shaved the peak while keeping availability within 0.5 points "
                         "of the fully reserved battery, so no peak-shaving value is counted.")
        lines.append("")
    return "\n".join(lines).rstrip()


def render_ownership(res):
    ec = res.get("economics")
    if not ec:
        return "*Not yet computed.*"
    owner = {"A_discom": "DISCOM", "B_community": "Community cooperative / SHG (30% capital grant assumed)",
             "B_community_no_grant": "Community cooperative / SHG, no grant",
             "C_aggregator": "Registered aggregator"}
    lines = []
    for n, s in ec["scenarios"].items():
        lines += [f"**{SCEN[n]}**", "", "| Model | Owner of battery and nodes | Availability fee paid by DISCOM | DISCOM NPV (10 years) |",
                  "|---|---|---:|---:|"]
        for k, m in s["ownership"].items():
            fee = "–" if m["fee_per_kw_month"] is None else f"Rs {m['fee_per_kw_month']:,.0f} per kW-month"
            lines.append(f"| {m['name']} | {owner[k]} | {fee} | {rupees(m['discom_npv'])} |")
        rec = s["ownership"][s["recommended_ownership"]]["name"]
        lines += ["", f"Highest DISCOM NPV without an outside grant: **{rec}**.", ""]
    return "\n".join(lines).rstrip()


def render_tornado(res):
    ec = res.get("economics")
    if not ec:
        return "*Not yet computed.*"
    lines = []
    for n, s in ec["scenarios"].items():
        t = s["tornado"]
        lines += [f"**{SCEN[n]}** (base DISCOM NPV {rupees(t['base_npv'])})", "",
                  "| Input | Low → high | DISCOM NPV at low | DISCOM NPV at high |", "|---|---|---:|---:|"]
        for r in t["rows"][:5]:
            lines.append(f"| `{r['input']}` | {r['low_value']:,} → {r['high_value']:,} | "
                         f"{rupees(r['npv_at_low'])} | {rupees(r['npv_at_high'])} |")
        lines.append("")
    return "\n".join(lines).rstrip()


EXTRA = {
    "forecast_accuracy": render_forecast_accuracy,
    "forecast_decision": render_forecast_decision,
    "economics": render_economics,
    "ownership": render_ownership,
    "tornado": render_tornado,
}


def _lc(name):
    return name[0].lower() + name[1:]


def _pc(block, key="essential_supply_availability"):
    return block[key]["mean"] * 100


def _sens_row(res, name, param, value):
    rows = res.get("sensitivity", {}).get("scenarios", {}).get(name, {}).get(param, [])
    return next((r for r in rows if str(r["value"]) == str(value)), None)


def render_headline(res):
    """Headline: regime DT-level allocation (four policies, battery share of the gain), the
    precondition, the feeder-opening comparison, and the shortfall-only scope."""
    ann = res["annual"]
    a = ann["scenarios"]
    parts = ["**These results hold only if the DISCOM allocates a supply shortfall per transformer (keeping the "
             "11 kV feeder on) instead of opening whole 11 kV feeders, as is common today.**"]
    for n, s in a.items():
        b, ph, nb, v = s["baseline"], s.get("baseline_per_home"), s.get("saanjh_no_battery"), s["saanjh"]
        if ph is None or nb is None:
            continue
        gb, gp, gn, gs = _pc(b), _pc(ph), _pc(nb), _pc(v)
        gains = {"granularity": gp - gb, "coordination": gn - gp, "battery": gs - gn}
        top = max(gains, key=gains.get)
        why = {"battery": "most of the gain comes from the community battery",
               "granularity": "most of the gain comes from switching homes one at a time (granularity), not from SAANJH",
               "coordination": "most of the gain comes from SAANJH's coordination of household flexibility"}[top]
        txt = (
            f"Under that DT-level allocation, on the simulated {_lc(SCEN[n])} ({s['homes']} homes), essential "
            f"supply was kept during {gb:.0f}% of shortfall time with today's LT-feeder rotation, {gp:.0f}% with "
            f"per-home rotation at the same smart-meter granularity SAANJH uses, {gn:.0f}% with SAANJH without its "
            f"community battery and {gs:.0f}% with SAANJH: {why} (+{gains['battery']:.0f} points, against "
            f"+{gains['coordination']:.0f} from coordination and +{gains['granularity']:.0f} from granularity). "
            f"Full disconnection was {b['outage_hours_per_home']['mean']:.0f} → {ph['outage_hours_per_home']['mean']:.0f} → "
            f"{nb['outage_hours_per_home']['mean']:.0f} → {v['outage_hours_per_home']['mean']:.1f} hours per home per "
            f"year; smart-meter trips added {v['meter_trip_hours_per_home']['mean']:.2f} h.")
        rb = s.get("regimes", {}).get("feeder_opening", {})
        if "saanjh" in rb and "baseline" in rb:
            bb, bs = _pc(rb["baseline"]), _pc(rb["saanjh"])
            txt += (f" Under 11 kV feeder opening (today's practice) SAANJH's gain is {bs - bb:+.1f} points "
                    f"({bb:.0f}% → {bs:.0f}%): the band cannot act and the battery is locked out when the feeder "
                    "is dead, so only homes with their own inverters keep essential supply, under every policy.")
        parts.append(txt)
    ds = None
    try:
        ds = a[next(iter(a))]["calibration"].get("deficit_share")
    except (StopIteration, KeyError):
        pass
    parts.append(
        f"All outage hours are shortfall outages only: fault outages are excluded (the model attributes "
        f"deficit_share = {ds if ds is not None else 0.5:.0%} of ESMI outage minutes to supply shortfall). "
        f"Mean of {ann['seeds']} Monte Carlo runs (feeder-opening regime: "
        f"{ann.get('regimes', {}).get('feeder_opening', {}).get('seeds', '–')}); SIMULATED on inputs calibrated "
        "to real data.")
    return " ".join(parts)


EXTRA["headline"] = render_headline


def render_readme_results(res):
    a = res["annual"]["scenarios"]
    names = list(a)
    order = ["baseline", "baseline_per_home", "saanjh_no_battery", "saanjh"]
    lines = [f"*SIMULATED on inputs calibrated to real data. Mean of {res['annual']['seeds']} Monte Carlo runs over one year "
             "(Lucknow 2023 weather, resampled within month for seeds ≥ 1). Shortfall outages only; fault outages "
             "are not modelled. Regime: DT-level allocation (the DISCOM trims supply per transformer instead of "
             "opening the 11 kV feeder); the last availability row is today's 11 kV feeder opening. Columns: "
             "today's practice (LT-feeder rotation) → per-home rotation → SAANJH without battery → SAANJH. Full "
             "tables, ranges and sensitivity: [docs/WRITEUP.md](docs/WRITEUP.md).*", "",
             "| Metric | " + " | ".join(SCEN[n] for n in names) + " |",
             "|---|" + "---:|" * len(names)]

    def chain(s, fn):
        return " → ".join(fn(s[p]) for p in order if p in s)

    rows = [
        ("Essential-supply availability in shortfall windows", lambda b: f"{b['essential_supply_availability']['mean'] * 100:.0f}%"),
        ("Outage hours per home per year", lambda b: f"{b['outage_hours_per_home']['mean']:.1f}"),
        ("Meter-trip hours per home per year", lambda b: f"{b['meter_trip_hours_per_home']['mean']:.2f}"),
        ("Energy not served (kWh/year)", lambda b: f"{b['energy_not_served_kwh']['mean']:,.0f}"),
        ("Hours on essential band per home per year", lambda b: f"{b['banded_hours_per_home']['mean']:.1f}"),
        ("DT peak loading", lambda b: f"{b['dt_peak_loading_pct']['mean']:.0f}%"),
    ]
    for label, fn in rows:
        lines.append(f"| {label} | " + " | ".join(chain(a[n], fn) for n in names) + " |")
    rb = {n: a[n].get("regimes", {}).get("feeder_opening", {}) for n in names}
    if all("saanjh" in r for r in rb.values()):
        lines.append("| Availability under 11 kV feeder opening (today's practice) | " + " | ".join(
            chain(rb[n], rows[0][1]) for n in names) + " |")
    ec = res.get("economics", {}).get("scenarios", {})
    if ec:
        lines.append("| DISCOM NPV, 10 years (with / without DFPO credit) | " + " | ".join(
            f"{rupees(ec[n]['reliability_only']['discom_npv'])} / {rupees(ec[n]['no_dfpo_npv'])}" for n in names) + " |")
        if all(ec[n].get("regime_feeder_opening") for n in names):
            lines.append("| DISCOM NPV under 11 kV feeder opening (with / without DFPO) | " + " | ".join(
                f"{rupees(ec[n]['regime_feeder_opening']['discom_npv'])} / "
                f"{rupees(ec[n]['regime_feeder_opening']['no_dfpo_npv'])}" for n in names) + " |")
        lines.append("| Payback incl. battery replacement | " + " | ".join(
            _payback(ec[n]["reliability_only"]["payback_years"]) for n in names) + " |")
        lines.append("| Net cost per home per month (DISCOM-owned) | " + " | ".join(
            rupees(ec[n]["reliability_only"]["net_cost_per_home_per_month"]) for n in names) + " |")
        lines.append("| Cost per household-hour of essential supply preserved | " + " | ".join(
            rupees(ec[n]["reliability_only"]["cost_per_household_hour_preserved"]) for n in names) + " |")
    return "\n".join(lines)


EXTRA["readme_results"] = render_readme_results
