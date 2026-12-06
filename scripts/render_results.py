"""Render result tables from simulation/results/results.json into marked doc sections.

A section in a Markdown file looks like:

    <!-- results:evening_peak:start -->
    ...generated content...
    <!-- results:evening_peak:end -->

Run ``python scripts/render_results.py`` after any simulation run. ``--check`` exits
non-zero if any file is out of date (used by the tests).
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "simulation", "results", "results.json")
TARGETS = ["README.md", os.path.join("docs", "WRITEUP.md"), os.path.join("ai_forecasting", "README.md"),
           os.path.join("docs", "OWNERSHIP_MODEL.md")]


def kw(x):
    return f"{x:,.1f}"


def pct(x):
    return f"{x:,.0f}%"


def change(a, b, unit=""):
    d = b - a
    sign = "+" if d > 0 else ("−" if d < 0 else "±")
    if unit == "%":
        return f"{sign}{abs(d):,.0f} pts"
    return f"{sign}{abs(d):,.1f}{unit}"


def render_evening_peak(res):
    r = res["evening_peak_case"]
    b, s, f = r["baseline"], r["saanjh"], r["flexibility"]
    hh = r["households"]
    lines = [
        f"*{r['label']}. Scenario `{r['scenario']}`: {hh['homes']} homes on a "
        f"{r['transformer_rating_kva']} kVA DT, one day, seed {r['seed']}. "
        f"Forecast: {r['forecast']}.*",
        "",
        "| Metric | Baseline | SAANJH | Change |",
        "|---|---:|---:|---:|",
        f"| Peak DT load (kW) | {kw(b['peak_kw'])} | {kw(s['peak_kw'])} | {change(b['peak_kw'], s['peak_kw'])} |",
        f"| Peak DT loading | {pct(b['peak_loading_pct'])} | {pct(s['peak_loading_pct'])} | {change(b['peak_loading_pct'], s['peak_loading_pct'], '%')} |",
        f"| Time above DT rating (min) | {b['overload_minutes']} | {s['overload_minutes']} | {change(b['overload_minutes'], s['overload_minutes'])} |",
        f"| Energy above DT rating (kWh) | {kw(b['energy_above_rating_kwh'])} | {kw(s['energy_above_rating_kwh'])} | {change(b['energy_above_rating_kwh'], s['energy_above_rating_kwh'])} |",
        f"| Minimum tail-end voltage (V) | {kw(b['min_voltage_v'])} | {kw(s['min_voltage_v'])} | {change(b['min_voltage_v'], s['min_voltage_v'])} |",
        f"| Time below {kw(r['voltage_low_limit_v'])} V (min) | {b['low_voltage_minutes']} | {s['low_voltage_minutes']} | {change(b['low_voltage_minutes'], s['low_voltage_minutes'])} |",
        "",
        "| Flexibility ledger | Value |",
        "|---|---:|",
        f"| Flexibility requested (kWh) | {kw(f['required_kwh'])} |",
        f"| Flexibility delivered (kWh) | {kw(f['delivered_kwh'])} |",
        f"| … from inverter batteries (kWh) | {kw(f['battery_delivered_kwh'])} |",
        f"| … from deferred appliances (kWh) | {kw(f['appliance_deferred_kwh'])} |",
        f"| … from AC setpoint raise (kWh) | {kw(f['ac_setpoint_avoided_kwh'])} |",
        f"| Rebound added back later (kWh) | {kw(f['rebound_kwh'])} |",
        f"| Battery recharge added back (kWh) | {kw(f['recharge_kwh'])} |",
        f"| Battery conversion losses (kWh) | {kw(f['battery_losses_kwh'])} |",
        f"| Peak battery output / sum of inverter ratings (kW) | {kw(f['battery_peak_kw'])} / {kw(f['sum_inverter_ratings_kw'])} |",
        f"| Homes with inverter / with actuator / opted out | {hh['homes_with_inverter']} / {hh['homes_with_actuator']} / {hh['homes_opted_out']} |",
    ]
    return "\n".join(lines)


RENDERERS = {
    "evening_peak": render_evening_peak,
}


SCEN = {"peri_urban_low_income": "Peri-urban low-income DT", "mixed_urban": "Mixed urban DT"}
SEG = {"low_income": "Low-income", "middle": "Middle", "affluent": "Affluent"}


def _m(block, key):
    v = block.get(key)
    return None if v is None else v["mean"]


def pct_text(x):
    """Percent for generated text: whole numbers, one decimal above 99% (99.54% is never
    shown as 100%)."""
    if x is None:
        return "–"
    return f"{x:.1f}%" if x > 99 else f"{x:.0f}%"


def _rng(block, key, scale=1.0, fmt="{:.1f}", unit=""):
    v = block.get(key)
    if v is None:
        return "–"
    if fmt == "pct":
        f = lambda x: pct_text(x * scale)
    else:
        f = lambda x: fmt.format(x * scale) + unit
    return f"{f(v['mean'])} ({f(v['p10'])}–{f(v['p90'])})"


POL = [("baseline", "Today's practice (LT-feeder rotation)"),
       ("baseline_per_home", "Per-home rotation"),
       ("saanjh_no_battery", "SAANJH, no battery"),
       ("saanjh", "SAANJH")]


def render_annual(res):
    a = res["annual"]
    mc = a.get("monte_carlo", {})
    lines = [f"*{a['label']}. Mean over {a['seeds']} Monte Carlo seeds, 365 days at 15-minute resolution, "
             f"weather for {a['site']['name'].title()} {a['site']['year']} (seed 0; other seeds resample its days "
             f"within each month); P10–P90 across seeds in brackets. {a.get('scope', '')} "
             f"Calibration: {mc.get('calibration', 'seed 0')}.*", ""]
    lims = a.get("dt_limits", {})
    for name, s in a["scenarios"].items():
        pols = [(k, lab) for k, lab in POL if k in s]
        b, v = s["baseline"], s["saanjh"]
        cal = s["calibration"]
        ftm = s.get("feeder_trip_model", {})
        lines += [
            f"**{SCEN.get(name, name)}**: {s['homes']} homes on a {s['transformer_kva']} kVA DT "
            f"(segment mix {', '.join(f'{SEG[k]} {int(round(x * 100))}%' for k, x in s['segment_mix'].items())}). "
            f"The LT-feeder baseline is calibrated to ESMI '{s['esmi_category'].replace('_', ' ')}' locations: "
            f"{cal['evening_minutes']:.0f} shortfall outage minutes per evening (target {cal['target_evening_minutes']:.1f}), "
            f"{cal['daily_minutes']:.0f} per day (target {cal['target_daily_minutes']:.1f}). "
            "Regime: **DT-level allocation**: the DISCOM keeps the 11 kV feeder on and trims supply per "
            "transformer (feeder-open share "
            f"{ftm.get('feeder_open_share', 0):.0%}). These results hold only under that operating procedure; "
            "today's 11 kV feeder opening is shown below the table.",
            "",
            "| Metric | " + " | ".join(lab for _, lab in pols) + " |",
            "|---|" + "---:|" * len(pols),
        ]

        def row(label, key, scale=1.0, fmt="{:.1f}", unit=""):
            return f"| {label} | " + " | ".join(_rng(s[k], key, scale, fmt, unit) for k, _ in pols) + " |"

        lines += [
            row("Essential-supply availability in shortfall windows", "essential_supply_availability", 100, "pct"),
            row("Outage hours per home per year (off supply incl. meter trips and lockouts, shortfall only)",
                "outage_hours_per_home"),
            row("…of which 11 kV feeder open (same for every policy)", "feeder_open_hours_per_home"),
            row("…of which disconnected at the DT", "outage_hours_dt_level_per_home"),
            row("…of which smart-meter load-limit trips and lockouts", "meter_trip_hours_per_home", fmt="{:.2f}"),
            row("Meter trips per affected home per event", "meter_trips_per_affected_home_event", fmt="{:.2f}"),
            row("Hours on essential band per home per year", "banded_hours_per_home"),
            row("Energy not served (kWh/year)", "energy_not_served_kwh", fmt="{:,.0f}"),
            row("Energy curtailed above the band (kWh/year)", "energy_curtailed_above_band_kwh", fmt="{:,.0f}"),
            f"| DT peak loading (dispatch limit {lims.get('dispatch_loading_limit_pct', 90):.0f}%; CEA: monitor above "
            f"{lims.get('cea_monitor_pct', 80):.0f}%, augment above {lims.get('cea_augment_pct', 90):.0f}%) | "
            + " | ".join(f"{_m(s[k], 'dt_peak_loading_pct'):.0f}%" for k, _ in pols) + " |",
            "| Minimum tail-end voltage, simplified model (V) | "
            + " | ".join(f"{_m(s[k], 'min_tail_voltage_v'):.0f}" if s[k].get('min_tail_voltage_v') else "–" for k, _ in pols) + " |",
            "| Fairness of outage hours across homes (Gini, 0 = equal) | "
            + " | ".join(f"{_m(s[k], 'fairness_outage_gini'):.2f}" for k, _ in pols) + " |",
            "| SAIFI / SAIDI per home per year (one interruption per spell off supply; SAIDI = outage hours × 60) | "
            + " | ".join(f"{s[k]['reliability_indices']['saifi']['mean']:.1f} / {s[k]['reliability_indices']['saidi_min']['mean']:,.0f}"
                         if s[k].get("reliability_indices") else "–" for k, _ in pols) + " |",
            "",
            "| Essential-supply availability by segment | " + " | ".join(lab for _, lab in pols) + " |",
            "|---|" + "---:|" * len(pols),
        ]
        for seg in [k for k in SEG if k in b["by_segment"]]:
            lines.append(f"| {SEG.get(seg, seg)} | " + " | ".join(
                pct_text(s[k]['by_segment'][seg]['essential_supply_availability']['mean'] * 100) for k, _ in pols) + " |")
        rs = s.get("right_sized")
        if rs and rs.get("saanjh"):
            same = " (the same size as simulated above)" if abs(rs["capacity_kwh"] - 100) < 1e-9 else ""
            lines += ["", f"Right-sized battery (economics base case): SAANJH with a {rs['capacity_kwh']:.0f} kWh / "
                      f"{rs['power_kw']:.0f} kW battery{same}, rerun on the same {rs['seeds']} seeds: availability "
                      f"{_rng(rs['saanjh'], 'essential_supply_availability', 100, 'pct')}, outage "
                      f"{_rng(rs['saanjh'], 'outage_hours_per_home')} h per home "
                      f"(of which meter trips and lockouts {_rng(rs['saanjh'], 'meter_trip_hours_per_home', fmt='{:.2f}')} h)."]
        rb = s.get("regimes", {}).get("feeder_opening", {})
        if "saanjh" in rb:
            bpols = [(k, lab) for k, lab in POL if k in rb]
            lines += [
                "",
                f"Regime **11 kV feeder opening (today's practice)**: every shortfall event opens the whole 11 kV "
                f"feeder (feeder-open share 1.0), so the DT has no supply, the band cannot act and the community "
                f"battery is locked out. SAANJH adds nothing (+0): homes with their own inverter keep essential "
                f"supply under every policy. Mean of {rb['seeds']} seeds.",
                "",
                "| Metric | " + " | ".join(lab for _, lab in bpols) + " |",
                "|---|" + "---:|" * len(bpols),
                "| Essential-supply availability in shortfall windows | " + " | ".join(
                    _rng(rb[k], "essential_supply_availability", 100, "pct") for k, _ in bpols) + " |",
                "| Outage hours per home per year (shortfall only) | " + " | ".join(
                    _rng(rb[k], "outage_hours_per_home") for k, _ in bpols) + " |",
                "| Energy not served (kWh/year) | " + " | ".join(
                    _rng(rb[k], "energy_not_served_kwh", fmt="{:,.0f}") for k, _ in bpols) + " |",
            ]
        f = v["flexibility"]
        cb = v.get("community_battery", {})
        pres_ph = s.get("essential_household_hours_preserved_vs_per_home")
        lines += [
            "",
            f"Household-hours of essential supply preserved per year: "
            f"{s['essential_household_hours_preserved']['mean']:,.0f} against the LT-feeder baseline"
            + (f", {pres_ph['mean']:,.0f} against per-home rotation" if pres_ph else "") + ". "
            f"Flexibility delivered per year: {f['demand_flexibility_mwh']['mean']:.1f} MWh of demand flexibility "
            f"(inverter relays {f['inverter_relay_kwh']['mean'] / 1000:.1f} MWh, essential band "
            f"{f['essential_band_kwh']['mean'] / 1000:.2f} MWh, appliances "
            f"{(f['appliance_deferred_kwh']['mean'] + f['ac_setpoint_kwh']['mean']) / 1000:.2f} MWh) plus "
            f"{f['community_battery_kwh']['mean'] / 1000:.1f} MWh from the community battery"
            + (f" ({cb['equivalent_full_cycles']['mean']:.0f} equivalent full cycles)" if cb else "")
            + f". Extra cycles on household inverter batteries (average over homes with an inverter): "
            f"{v['household_battery_cycles_added_per_year']['mean']:.1f} per year.",
            "",
        ]
    return "\n".join(lines).rstrip()


def render_sensitivity(res):
    sens = res.get("sensitivity")
    if not sens:
        return "*Sensitivity runs not yet available.*"
    label = {"essential_band_w": "Essential band floor (W)", "community_battery_kwh": "Community battery (kWh)",
             "inverter_relay_participation": "Inverter owners enrolled", "segment_mix": "Segment mix",
             "deficit_share": "Share of outages caused by shortfall", "shortfall_depth": "Shortfall depth",
             "feeder_open_share": "Share of shortfall events that open the 11 kV feeder",
             "meter_peak_to_average": "Meter-trip peak-to-average factor (median)",
             "meter_target_share": "Homes' self-limiting share of the band [ASSUMPTION]",
             "meter_lockout_after_trips": "Meter lockout after N trips in one event [ASSUMPTION]",
             "forecast": "Battery reserve policy"}
    names = list(sens["scenarios"])
    lines = [f"*SIMULATED. Each row changes one input; mean of {sens['seeds']} seeds. Base: DT-level "
             "allocation (no 11 kV feeder opening); the feeder-open share row 1.0 is today's practice. "
             "Availability = essential-supply availability in shortfall windows. Inputs that cannot change the "
             "LT-feeder baseline reuse its main runs.*", "",
             "| Input | Value | " + " | ".join(f"{SCEN[n]}: baseline / SAANJH availability, SAANJH outage h, trips per affected home per event" for n in names) + " |",
             "|---|---|" + "---:|" * len(names)]
    params = list(sens["scenarios"][names[0]])
    for p in params:
        for i, row in enumerate(sens["scenarios"][names[0]][p]):
            cells = []
            for n in names:
                r = sens["scenarios"][n][p][i]
                tr = r["saanjh"].get("meter_trips_per_affected_home_event")
                cells.append(f"{pct_text(r['baseline']['essential_supply_availability']['mean'] * 100)} / "
                             f"{pct_text(r['saanjh']['essential_supply_availability']['mean'] * 100)}, "
                             f"{r['saanjh']['outage_hours_per_home']['mean']:.1f} h"
                             + (f", {tr['mean']:.1f} trips/event" if tr else ""))
            lines.append(f"| {label.get(p, p)} | {row['value']} | " + " | ".join(cells) + " |")
    fo = {n: sens["scenarios"][n].get("feeder_open_share") for n in names}
    if all(fo.values()):
        lines += ["", "Essential-supply availability by share of feeder-open events, all four policies "
                  "(LT-feeder → per-home → SAANJH no battery → SAANJH):", "",
                  "| Feeder-open share | " + " | ".join(SCEN[n] for n in names) + " |",
                  "|---|" + "---:|" * len(names)]
        for i, row in enumerate(fo[names[0]]):
            cells = []
            for n in names:
                r = fo[n][i]
                cells.append(" → ".join(pct_text(r[k]['essential_supply_availability']['mean'] * 100)
                                        for k, _ in POL if k in r))
            lines.append(f"| {row['value']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


RENDERERS["annual"] = render_annual
RENDERERS["sensitivity"] = render_sensitivity

try:
    from scripts._render_ext import EXTRA
except ImportError:
    from _render_ext import EXTRA
RENDERERS.update(EXTRA)


def load_results():
    with open(RESULTS, "r", encoding="utf-8") as f:
        return json.load(f)


def render_file(path, res):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    pattern = re.compile(r"(<!-- results:(\w+):start -->\n)(.*?)(<!-- results:\2:end -->)", re.S)

    def sub(m):
        name = m.group(2)
        if name not in RENDERERS:
            raise KeyError(f"No renderer for section '{name}' in {path}")
        return m.group(1) + RENDERERS[name](res) + "\n" + m.group(4)

    starts = len(re.findall(r"<!-- results:\w+:start -->", text))
    new, n = pattern.subn(sub, text)
    if n != starts:
        raise ValueError(f"{path}: {starts} result markers but only {n} well-formed sections")
    return text, new


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if any file is out of date")
    args = ap.parse_args(argv)
    res = load_results()
    stale = []
    for rel in TARGETS:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        old, new = render_file(path, res)
        if old != new:
            if args.check:
                stale.append(rel)
            else:
                with open(path, "rb") as f:
                    crlf = b"\r\n" in f.read()
                with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
                    f.write(new)
                print(f"Updated {rel}")
    if stale:
        print("Out of date: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
