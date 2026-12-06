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


def pct_text(x):
    """Percent for generated text: whole numbers, but one decimal above 99% so that, e.g.,
    99.54% is never shown as 100%."""
    if x is None:
        return "–"
    return f"{x:.1f}%" if x > 99 else f"{x:.0f}%"


def _rs_signed(x):
    return ("−" if x < 0 else "+") + f"Rs {abs(x):.1f}"


def _voll(x):
    return "never (no energy avoided)" if x is None else f"Rs {x:,.0f}/kWh"


def _base_label(m):
    b = m["battery"]
    return f"{b['capacity_kwh']:.0f} kWh / {b['power_kw']:.0f} kW new LFP"


def render_economics(res):
    ec = res.get("economics")
    if not ec:
        return "*Not yet computed.*"
    names = list(ec["scenarios"])
    S = ec["scenarios"]
    rel = {n: S[n]["reliability_only"] for n in names}
    sizes = ", ".join(f"{SCEN[n]} {_base_label(rel[n])}" for n in names)
    lines = ["*Computed by simulation/economics_engine.py from config/economics.yaml (base case) and the "
             "year-long results under DT-level allocation (the regime in which SAANJH can work; the NPV under "
             "today's 11 kV feeder opening is the last row). Per DT, DISCOM-owned. **Base case: a right-sized new "
             f"LFP battery** ({sizes}: the smallest simulated size that keeps essential supply at or above 95%), "
             "availability from a rerun of that size on every headline seed. **Primary figures exclude the DFPO "
             "credit**: Uttar Pradesh, the modelled state, has no Demand Flexibility Portfolio Obligation; the "
             "with-DFPO figures are secondary. Payback counts every replacement (pack only; the PCS at the end of "
             "its own life); NPV credits the remaining value of anything bought inside the 10 years.*", "",
             "| | " + " | ".join(SCEN[n] for n in names) + " |", "|---|" + "---:|" * len(names)]
    rows = [
        ("Base-case battery", lambda m: _base_label(m)),
        ("Essential-supply availability with that battery", lambda m: pct_text(m["essential_supply_availability"] * 100)),
        ("Up-front cost (community battery + edge + enrolment)", lambda m: rupees(m["capex"]["total"])),
        ("…of which community battery (pack / PCS / enclosure and civil)",
         lambda m: f"{rupees(m['capex']['community_battery'])} ({rupees(m['capex']['battery_pack'])} / "
                   f"{rupees(m['capex']['battery_pcs'])} / {rupees(m['capex']['battery_balance_of_system'])})"),
        ("Annual DISCOM benefits without DFPO", lambda m: rupees(m["annual"]["benefits_total"] - m["annual"]["benefit_dfpo"])),
        ("Annual operating cost", lambda m: rupees(m["annual"]["opex_total"])),
        ("…evening power bought for the extra energy served",
         lambda m: rupees(m["annual"]["cost_energy_purchase"])),
        ("…compensation to homes capped at the band or tripped [ASSUMPTION rate]",
         lambda m: rupees(m["annual"]["cost_band_compensation"])),
        ("…local operator fee [ASSUMPTION Rs 4,500/month]", lambda m: rupees(m["annual"]["cost_local_operator"])),
        ("**DISCOM NPV over 10 years, without DFPO (primary)**", lambda m: f"**{rupees(m['primary_npv'])}**"),
        ("**Payback without DFPO, incl. replacement (primary)**", lambda m: f"**{_payback(m['primary_payback_years'])}**"),
        ("DISCOM NPV with a DFPO credit (secondary; states with a DFPO)", lambda m: rupees(m["discom_npv"])),
        ("Payback with DFPO", lambda m: _payback(m["payback_years"])),
        ("Pack replaced every", lambda m: f"{m['battery_life_years']:.1f} years"),
        ("DISCOM margin per extra kWh served from the grid in the evening",
         lambda m: f"{_rs_signed(m['discom_margin']['grid_served_per_kwh'])} (tariff Rs "
                   f"{m['discom_margin']['tariff_per_kwh']:.1f} − purchase Rs "
                   f"{m['discom_margin']['evening_purchase_per_kwh']:.1f})"),
        ("Up-front cost to a low-income household", lambda m: rupees(m["household"]["low_income_upfront"])),
        ("Net cost per home per month if spread across the DT (no DFPO)",
         lambda m: rupees(m["net_cost_per_home_per_month_no_dfpo"])),
        ("Cost per household-hour of essential supply preserved",
         lambda m: rupees(m["cost_per_household_hour_preserved"]) if m["cost_per_household_hour_preserved"] else "–"),
        ("Same hour from a home inverter the family buys itself",
         lambda m: rupees(m["home_inverter_cost_per_backup_hour"]) if m["home_inverter_cost_per_backup_hour"] else "–"),
        ("Up-front cost per kW of flexibility (utility BESS benchmark)",
         lambda m: f"{rupees(m['capex_per_dfpo_kw'])} ({rupees(m['utility_bess_per_kw'])})"),
        ("Payment to an inverter home per kWh lent (wear + charging loss)",
         lambda m: f"Rs {m['household']['inverter_compensation_rate_per_kwh']:.1f} "
                   f"(Rs {m['household']['inverter_wear_per_kwh']:.1f} + Rs {m['household']['inverter_charging_loss_per_kwh']:.1f})"),
        ("Compensation per capped or tripped home per month [ASSUMPTION rates]",
         lambda m: rupees(m["household"]["household_compensation_month_rs"])
         if m["household"].get("household_compensation_month_rs") is not None else "–"),
        ("Unserved energy avoided per year (kWh)", lambda m: f"{m['societal']['unserved_kwh_avoided_per_year']:,.0f}"),
        ("Societal value of lost load avoided per year at the segment VoLL assumptions (not DISCOM cash)",
         lambda m: rupees(m["societal_voll_benefit"]) if m["societal_voll_benefit"] is not None else "–"),
        ("**Blended VoLL at which the societal NPV is zero (break-even)**",
         lambda m: f"**{_voll(m['societal']['voll_breakeven_per_kwh'])}**"
                   + (f" (assumed blended VoLL Rs {m['societal']['blended_voll_per_kwh']:,.0f}/kWh)"
                      if m["societal"].get("blended_voll_per_kwh") is not None else "")),
    ]
    for label, fn in rows:
        lines.append(f"| {label} | " + " | ".join(fn(rel[n]) for n in names) + " |")
    slab = {n: S[n].get("tariff_slab_sensitivity") for n in names}
    if all(slab.values()):
        lines.append("| NPV without DFPO with slab tariffs instead of a flat Rs 6.5 [ASSUMPTION slabs] | " + " | ".join(
            f"{rupees(slab[n]['primary_npv'])} (marginal tariff Rs {slab[n]['blended_marginal_tariff_per_kwh']:.2f})"
            for n in names) + " |")
    if all(S[n].get("regime_feeder_opening") for n in names):
        rb = {n: S[n]["regime_feeder_opening"] for n in names}
        lines.append("| DISCOM NPV under 11 kV feeder opening, today's practice (no DFPO credit: the battery is "
                     "locked out in every shortfall event) | " + " | ".join(rupees(rb[n]["primary_npv"]) for n in names)
                     + " |")
        lines += ["", "Under feeder opening the NPV is no worse than under DT-level allocation only because SAANJH "
                  "then serves no extra energy, so it loses nothing on the tariff gap; it also removes no outage "
                  "minutes (+0 availability), so there is no societal benefit to set against the cost."]
    m0 = rel[names[0]]["discom_margin"]
    lines += ["", f"**The case is societal, not commercial.** {m0['note']} SAANJH therefore never pays back to the "
              "DISCOM on energy sales; it is worth doing where the value of the outage minutes it removes (VoLL) "
              "exceeds the break-even above.",
              "", "**Battery options** (same simulation; primary NPV without DFPO, with-DFPO NPV in brackets):", "",
              "| Option | " + " | ".join(SCEN[n] for n in names) + " |", "|---|" + "---:|" * len(names)]
    opt_label = {"right_sized_new_lfp": "Right-sized new LFP pack (base case)",
                 "new_lfp": "New LFP pack, 100 kWh (simulated size)",
                 "second_life": "Second-life EV pack, 100 kWh"}
    for key in ("right_sized_new_lfp", "new_lfp", "second_life"):
        cells = []
        for n in names:
            o = S[n].get("battery_options", {}).get(key)
            if not o or o.get("available") is False:
                cells.append("–")
                continue
            cells.append(f"{o['capacity_kwh']:.0f} kWh / {o['power_kw']:.0f} kW: capex {rupees(o['capex'])}, "
                         f"NPV {rupees(o['primary_npv'])} ({rupees(o['npv'])}), "
                         f"payback {_payback(o['payback_no_dfpo'])}, "
                         f"availability {pct_text(o['essential_supply_availability'] * 100)}")
        lines.append(f"| {opt_label[key]} | " + " | ".join(cells) + " |")
    rs = [S[n].get("battery_options", {}).get("right_sized_new_lfp", {}) for n in names]
    if any(r.get("sizing") for r in rs):
        lines += ["", "Right-sizing rule: " + next(r["sizing"]["rule"] for r in rs if r.get("sizing"))
                  + "; the chosen size was then rerun on every headline seed ("
                  + "; ".join(f"{SCEN[n]}: {r.get('inputs_from')}" for n, r in zip(names, rs) if r.get("sizing"))
                  + "). The availability simulation in the results tables keeps the 100 kWh pack."]
    lines.append("")
    for n, s in S.items():
        p = s["with_peak_shaving"]
        if s["peak_shaving_policy"]:
            lines.append(f"{SCEN[n]}: if the 100 kWh new LFP battery also shaves the evening peak, using the reserve "
                         f"policy that shaves most while keeping availability within 0.5 points of a fully reserved "
                         f"battery ({_model_label(s['peak_shaving_policy'])}), its NPV without DFPO becomes "
                         f"{rupees(p['primary_npv'])} (with DFPO {rupees(p['discom_npv'])}).")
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
    lines = ["*Base case: right-sized new LFP battery. DISCOM NPV without DFPO is the primary figure (Uttar Pradesh "
             "has no DFPO); with DFPO is secondary.*", ""]
    for n, s in ec["scenarios"].items():
        b = s["reliability_only"]["battery"]
        lines += [f"**{SCEN[n]}** ({b['capacity_kwh']:.0f} kWh / {b['power_kw']:.0f} kW new LFP)", "",
                  "| Model | Owner of battery and nodes | Availability fee paid by DISCOM | "
                  "DISCOM NPV, 10 years, without DFPO (primary) | With DFPO (secondary) |",
                  "|---|---|---:|---:|---:|"]
        for k, m in s["ownership"].items():
            fee = "–" if m["fee_per_kw_month"] is None else f"Rs {m['fee_per_kw_month']:,.0f} per kW-month"
            lines.append(f"| {m['name']} | {owner[k]} | {fee} | {rupees(m['discom_npv'])} | "
                         f"{rupees(m.get('discom_npv_with_dfpo', m['discom_npv']))} |")
        rec = s["ownership"][s["recommended_ownership"]]["name"]
        lines += ["", f"Highest DISCOM NPV without DFPO and without an outside grant: **{rec}**.", ""]
    return "\n".join(lines).rstrip()


def render_tornado(res):
    ec = res.get("economics")
    if not ec:
        return "*Not yet computed.*"
    lines = ["*One input at a time from low to high; DISCOM NPV without DFPO (primary), base case right-sized new "
             "LFP. The DFPO value moves only the secondary with-DFPO NPV, so it is not a row here.*", ""]
    for n, s in ec["scenarios"].items():
        t = s["tornado"]
        lines += [f"**{SCEN[n]}** (base DISCOM NPV without DFPO {rupees(t['base_npv'])})", "",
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


def _gains(s):
    b, ph, nb, v = s["baseline"], s.get("baseline_per_home"), s.get("saanjh_no_battery"), s["saanjh"]
    if ph is None or nb is None:
        return None
    gb, gp, gn, gs = _pc(b), _pc(ph), _pc(nb), _pc(v)
    return (gb, gp, gn, gs), {"granularity": gp - gb, "coordination": gn - gp, "battery": gs - gn}


def _deficit_share(a):
    try:
        return a[next(iter(a))]["calibration"].get("deficit_share")
    except (StopIteration, KeyError):
        return None


def render_headline(res):
    """Short headline (about 120 words): the precondition, the four-policy availability for
    each DT under DT-level allocation (regime A), the +0 under 11 kV feeder opening, the
    battery share of the gain and the shortfall-only scope. Detail: render_headline_detail."""
    ann = res["annual"]
    a = ann["scenarios"]
    parts = ["**Precondition: these results hold only if the DISCOM allocates a supply shortfall per transformer, "
             "keeping the 11 kV feeder on (regime A), instead of opening whole 11 kV feeders as is common today.**",
             "Essential supply kept during shortfall time (LT-feeder rotation → per-home rotation → SAANJH without "
             "its battery → SAANJH):"]
    rows, batt, feeder, batt_top = [], [], [], True
    for n, s in a.items():
        g = _gains(s)
        if g is None:
            continue
        (gb, gp, gn, gs), gains = g
        rows.append(f"{_lc(SCEN[n])} {pct_text(gb)} → {pct_text(gp)} → {pct_text(gn)} → {pct_text(gs)}")
        batt.append(f"{gains['battery']:.1f} of {gs - gb:.1f} points")
        batt_top = batt_top and max(gains, key=gains.get) == "battery"
        rb = s.get("regimes", {}).get("feeder_opening", {})
        if "saanjh" in rb and "baseline" in rb:
            feeder.append(f"{_pc(rb['saanjh']) - _pc(rb['baseline']):+.1f}")
    parts.append("; ".join(rows) + ".")
    parts.append(("The community battery gives the largest share of the gain" if batt_top
                  else "The community battery's share of the gain is") + f" ({' and '.join(batt)}).")
    if feeder:
        added = (f"{feeder[0]} points on {'both DTs' if len(feeder) == 2 else 'every DT'}" if len(set(feeder)) == 1
                 else f"{' / '.join(feeder)} points")
        parts.append(f"Under 11 kV feeder opening, today's practice, SAANJH adds {added}.")
    parts.append(f"Shortfall outages only; fault outages excluded. Mean of {ann['seeds']} runs; SIMULATED. "
                 "Detail below.")
    return " ".join(parts)


def render_headline_detail(res):
    """Detail behind the headline: outage hours, meter trips, the right-sized battery, the
    feeder-opening comparison, the economics and the deficit-share scope, per DT."""
    ann = res["annual"]
    a = ann["scenarios"]
    ec = res.get("economics", {}).get("scenarios", {})
    parts = []
    for n, s in a.items():
        b, ph, nb, v = s["baseline"], s.get("baseline_per_home"), s.get("saanjh_no_battery"), s["saanjh"]
        g = _gains(s)
        if g is None:
            continue
        (gb, gp, gn, gs), gains = g
        top = max(gains, key=gains.get)
        why = {"battery": "most of the gain comes from the community battery",
               "granularity": "most of the gain comes from switching homes one at a time (granularity), not from SAANJH",
               "coordination": "most of the gain comes from SAANJH's coordination of household flexibility"}[top]
        trips = v.get("meter_trips_per_affected_home_event") or {}
        txt = (
            f"Under DT-level allocation (regime A), on the simulated {_lc(SCEN[n])} ({s['homes']} homes), essential "
            f"supply was kept during {pct_text(gb)} of shortfall time with today's LT-feeder rotation, "
            f"{pct_text(gp)} with per-home rotation at the same smart-meter granularity SAANJH uses, "
            f"{pct_text(gn)} with SAANJH without its community battery and {pct_text(gs)} with SAANJH (100 kWh "
            f"battery): {why} (+{gains['battery']:.1f} points, against +{gains['coordination']:.1f} from "
            f"coordination and +{gains['granularity']:.1f} from granularity). "
            f"Time off supply was {b['outage_hours_per_home']['mean']:.0f} → {ph['outage_hours_per_home']['mean']:.0f} → "
            f"{nb['outage_hours_per_home']['mean']:.0f} → {v['outage_hours_per_home']['mean']:.1f} hours per home per "
            f"year, counting smart-meter load-limit trips and lockouts as outage ("
            f"{v['meter_trip_hours_per_home']['mean']:.2f} h of SAANJH's figure"
            + (f"; {trips['mean']:.1f} trips per affected home per event" if trips.get("mean") is not None else "")
            + ").")
        rs = s.get("right_sized")
        if rs and rs.get("saanjh"):
            txt += (f" With the right-sized {rs['capacity_kwh']:.0f} kWh battery used in the economics, availability "
                    f"is {pct_text(_pc(rs['saanjh']))} ({rs['seeds']} seeds).")
        rb = s.get("regimes", {}).get("feeder_opening", {})
        if "saanjh" in rb and "baseline" in rb:
            bb, bs = _pc(rb["baseline"]), _pc(rb["saanjh"])
            txt += (f" Under 11 kV feeder opening (today's practice, every shortfall event) SAANJH adds "
                    f"{bs - bb:+.1f} points ({pct_text(bb)} → {pct_text(bs)}): the band cannot act and the battery "
                    "is locked out when the feeder is dead; homes with their own inverters ride through under every "
                    "policy, so that is not a SAANJH gain.")
        e = ec.get(n)
        if e:
            m = e["reliability_only"]
            txt += (f" Economics (base case {_base_label(m)}, DISCOM-owned, without DFPO since Uttar Pradesh has none): "
                    f"10-year NPV {rupees(m['primary_npv'])}, "
                    + ("never pays back" if m['primary_payback_years'] is None
                       else f"payback {m['primary_payback_years']:.1f} years") + "; each "
                    f"extra kWh served from the grid costs the DISCOM Rs "
                    f"{-m['discom_margin']['grid_served_per_kwh']:.1f}, so the case is societal: it breaks even at a "
                    f"blended value of lost load of {_voll(m['societal']['voll_breakeven_per_kwh'])}.")
        parts.append(txt)
    ds = _deficit_share(a)
    parts.append(
        f"All outage hours are shortfall outages only: fault outages are excluded (the model attributes "
        f"deficit_share = {ds if ds is not None else 0.5:.0%} of ESMI outage minutes to supply shortfall). "
        f"Mean of {ann['seeds']} Monte Carlo runs (feeder-opening regime: "
        f"{ann.get('regimes', {}).get('feeder_opening', {}).get('seeds', '–')}); SIMULATED on inputs calibrated "
        "to real data.")
    return "\n\n".join(parts)


EXTRA["headline"] = render_headline
EXTRA["headline_detail"] = render_headline_detail


def render_readme_results(res):
    a = res["annual"]["scenarios"]
    names = list(a)
    order = ["baseline", "baseline_per_home", "saanjh_no_battery", "saanjh"]
    lines = [f"*SIMULATED on inputs calibrated to real data. Mean of {res['annual']['seeds']} Monte Carlo runs over one year "
             "(Lucknow 2023 weather, resampled within month for seeds ≥ 1). Shortfall outages only; fault outages "
             "are not modelled. Regime: DT-level allocation (the DISCOM trims supply per transformer instead of "
             "opening the 11 kV feeder); the availability row marked 'feeder opening' is today's practice. Columns: "
             "today's practice (LT-feeder rotation) → per-home rotation → SAANJH without battery → SAANJH (100 kWh). "
             "Outage hours count meter trips and lockouts. Economics: base case a right-sized new LFP battery; "
             "primary NPV without DFPO (Uttar Pradesh has none). Full tables, ranges and sensitivity: "
             "[docs/WRITEUP.md](docs/WRITEUP.md).*", "",
             "| Metric | " + " | ".join(SCEN[n] for n in names) + " |",
             "|---|" + "---:|" * len(names)]

    def chain(s, fn):
        return " → ".join(fn(s[p]) for p in order if p in s)

    rows = [
        ("Essential-supply availability in shortfall windows",
         lambda b: pct_text(b['essential_supply_availability']['mean'] * 100)),
        ("Outage hours per home per year (incl. meter trips)", lambda b: f"{b['outage_hours_per_home']['mean']:.1f}"),
        ("…of which meter trips and lockouts", lambda b: f"{b['meter_trip_hours_per_home']['mean']:.2f}"),
        ("Energy not served (kWh/year)", lambda b: f"{b['energy_not_served_kwh']['mean']:,.0f}"),
        ("Hours on essential band per home per year", lambda b: f"{b['banded_hours_per_home']['mean']:.1f}"),
        ("DT peak loading", lambda b: f"{b['dt_peak_loading_pct']['mean']:.0f}%"),
    ]
    for label, fn in rows:
        lines.append(f"| {label} | " + " | ".join(chain(a[n], fn) for n in names) + " |")
    rsz = {n: a[n].get("right_sized") for n in names}
    if all(r and r.get("saanjh") for r in rsz.values()):
        lines.append("| SAANJH availability with the right-sized battery (economics base case) | " + " | ".join(
            f"{pct_text(rsz[n]['saanjh']['essential_supply_availability']['mean'] * 100)} "
            f"({rsz[n]['capacity_kwh']:.0f} kWh)" for n in names) + " |")
    rb = {n: a[n].get("regimes", {}).get("feeder_opening", {}) for n in names}
    if all("saanjh" in r for r in rb.values()):
        lines.append("| Availability under 11 kV feeder opening (today's practice) | " + " | ".join(
            chain(rb[n], rows[0][1]) for n in names) + " |")
    ec = res.get("economics", {}).get("scenarios", {})
    if ec:
        rel = {n: ec[n]["reliability_only"] for n in names}
        lines.append("| DISCOM NPV, 10 years, without DFPO (primary) / with DFPO | " + " | ".join(
            f"{rupees(rel[n]['primary_npv'])} / {rupees(rel[n]['discom_npv'])}" for n in names) + " |")
        if all(ec[n].get("regime_feeder_opening") for n in names):
            lines.append("| DISCOM NPV under 11 kV feeder opening (no DFPO: battery locked out) | " + " | ".join(
                rupees(ec[n]['regime_feeder_opening']['primary_npv']) for n in names) + " |")
        lines.append("| Payback without DFPO, incl. replacement | " + " | ".join(
            _payback(rel[n]["primary_payback_years"]) for n in names) + " |")
        lines.append("| DISCOM margin per extra kWh served from the grid | " + " | ".join(
            _rs_signed(rel[n]['discom_margin']['grid_served_per_kwh']) for n in names) + " |")
        lines.append("| Blended VoLL break-even (societal NPV = 0) | " + " | ".join(
            _voll(rel[n]["societal"]["voll_breakeven_per_kwh"]) for n in names) + " |")
        lines.append("| Net cost per home per month (DISCOM-owned, no DFPO) | " + " | ".join(
            rupees(rel[n]["net_cost_per_home_per_month_no_dfpo"]) for n in names) + " |")
        lines.append("| Cost per household-hour of essential supply preserved | " + " | ".join(
            rupees(rel[n]["cost_per_household_hour_preserved"]) if rel[n]["cost_per_household_hour_preserved"]
            else "–" for n in names) + " |")
    return "\n".join(lines)


EXTRA["readme_results"] = render_readme_results
