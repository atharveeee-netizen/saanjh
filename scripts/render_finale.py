"""Render the post-submission studies into the docs and the UI data bundle.

    python scripts/render_finale.py            # rewrite the generated blocks and backend/data/finale.json
    python scripts/render_finale.py --check    # fail if anything is out of date

Reads simulation/results/islanding.json, footprint.json and results.json, plus the exported
replay days in backend/data. Numbers between ``<!-- finale:name:start -->`` and
``<!-- finale:name:end -->`` are generated; do not edit them by hand.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "simulation", "results")
DATA = os.path.join(ROOT, "backend", "data")
TARGETS = ["README.md", "docs/ISLANDING.md", "docs/CARBON.md", "docs/RELIABILITY_METRICS.md", "docs/FAQ.md"]
NAMES = {"peri_urban_low_income": "Peri-urban low-income DT", "mixed_urban": "Mixed urban DT"}
# The two evenings of the guided demo: one the battery covers, one it does not fully cover.
DEMO = {"calm": ("DT-0423", "EV-0423-0721-1945"), "hard": ("DT-0423", "EV-0423-0413-1830")}
OPEN_BEFORE_BLOCKS = 2  # a demo link opens the replay 30 minutes before the shortfall


def _load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


def _pct(x):
    return f"{100 * x:.0f}%"


def _rs(x):
    return f"Rs {x:,.0f}"


def _t(kg):
    t = kg / 1000
    return f"{'+' if t > 0.05 else '-' if t < -0.05 else ''}{abs(t):.1f} t"


def _hm(block):
    return f"{block // 4:02d}:{block % 4 * 15:02d}"


def render_islanding_headline(isl, fp, res):
    parts = []
    for n, name in NAMES.items():
        v = isl["scenarios"][n]["variants"]
        parts.append(f"{name}: {_pct(v['locked_out']['essential_supply_availability']['mean'])} with the battery locked out, "
                     f"{_pct(v['island_100_40']['essential_supply_availability']['mean'])} as an island")
    return (f"With every shortfall delivered as an 11 kV feeder opening, and a 100 kWh / 40 kW battery (SIMULATED, mean of "
            f"{isl['seeds']} seeds): " + "; ".join(parts) + ".")


def render_islanding_table(isl, fp, res):
    out = []
    for n, name in NAMES.items():
        v = isl["scenarios"][n]["variants"]
        out += [f"**{name}**, {isl['seeds']} seeds (P10 to P90 in brackets):", "",
                "| Case | Essential supply kept in shortfall time | Hours without supply per home per year | Interruptions per home per year |",
                "|---|---:|---:|---:|"]
        for q in v.values():
            a, h = q["essential_supply_availability"], q["outage_hours_per_home"]
            out.append(f"| {q['label']} | {100 * a['mean']:.1f}% ({100 * a['p10']:.1f} to {100 * a['p90']:.1f}) | "
                       f"{h['mean']:.0f} | {q['saifi']['mean']:.0f} |")
        out.append("")
    return "\n".join(out).rstrip()


def render_islanding_cost(isl, fp, res):
    kit = isl["settings"]["kit_cost_rs"]
    out = ["| DT and battery | Up-front cost, battery and islanding kit | Cost per household-hour kept | Same, kit at its low and high cost |",
           "|---|---:|---:|---:|"]
    for n, name in NAMES.items():
        for key, q in isl["scenarios"][n]["variants"].items():
            if "economics" not in q:
                continue
            e = q["economics"]
            out.append(f"| {name}, {q['label'].replace('Islanding, ', '')} | {_rs(e['base']['upfront_rs'])} | "
                       f"{_rs(e['base']['cost_per_household_hour_rs'])} | {_rs(e['low']['cost_per_household_hour_rs'])} to "
                       f"{_rs(e['high']['cost_per_household_hour_rs'])} |")
    inv = [res["economics"]["scenarios"][n]["reliability_only"]["home_inverter_cost_per_backup_hour"] for n in NAMES]
    out += ["", f"Kit cost is an assumption: {_rs(kit['low'])} / {_rs(kit['base'])} / {_rs(kit['high'])} (low / base / high). For comparison, "
            f"an hour from a home inverter costs {_rs(inv[0])} (peri-urban) and {_rs(inv[1])} (mixed urban) in the submitted "
            "economics. Homes lose supply for a similar number of hours under both regimes, so the comparison is fair but approximate."]
    return "\n".join(out)


def render_carbon_range(isl, fp, res):
    out = ["| Compared with | " + " | ".join(f"{NAMES[n]}, {fp['scenarios'][n]['battery']['capacity_kwh']} kWh" for n in NAMES) + " |",
           "|---|" + "---:|" * len(NAMES)]
    c = {n: fp["scenarios"][n]["co2"] for n in NAMES}

    def row(label, f):
        out.append(f"| {label} | " + " | ".join(f(c[n]) for n in NAMES) + " |")
    row("Extra energy served to homes, MWh a year", lambda x: f"{x['extra_energy_served_kwh'] / 1000:.1f}")
    row("Extra energy drawn from the grid, MWh a year", lambda x: f"{x['extra_grid_kwh'] / 1000:.1f}")
    row("**Homes sitting in the dark (today)**, midday solar would have been switched off", lambda x: _t(x["vs_homes_in_the_dark_kg"]["low"]))
    row("Same, average grid mix", lambda x: _t(x["vs_homes_in_the_dark_kg"]["average_grid"]))
    row("Same, coal-heavy marginal mix", lambda x: _t(x["vs_homes_in_the_dark_kg"]["high"]))
    row("**Homes buying their own inverters** for the same energy, average to coal-heavy mix",
        lambda x: f"{_t(x['vs_home_inverters_kg']['average_grid'])} to {_t(x['vs_home_inverters_kg']['high'])}")
    row("**Small diesel sets** for the same energy, average to coal-heavy mix",
        lambda x: f"{_t(x['vs_gensets_kg']['average_grid'])} to {_t(x['vs_gensets_kg']['high'])}")
    row("Making the battery, per year of a 10-year life", lambda x: f"{_t(x['embodied_kg_per_year']['low'])} to {_t(x['embodied_kg_per_year']['high'])}")
    row("Share of the extra energy that must replace diesel to break even", lambda x: f"{_pct(x['genset_share_to_break_even']['average_grid'])} to {_pct(x['genset_share_to_break_even']['high'])}")
    return "\n".join(out) + "\n\nTonnes of CO2 per transformer per year; + means emissions rise, - means they fall. " \
        f"SIMULATED, mean of {fp['seeds']} seeds, right-sized battery, DT-level allocation."


def render_losses(isl, fp, res):
    out = ["| | Today's rotation | SAANJH |", "|---|---:|---:|"]
    for n, name in NAMES.items():
        q = fp["scenarios"][n]["losses"]
        out.append(f"| {name}: transformer copper and LT line loss, kWh a year | {q['baseline']['total_kwh']:,.0f} | {q['saanjh']['total_kwh']:,.0f} |")
        out.append(f"| {name}: same, share of energy drawn | {q['baseline']['pct_of_import']:.2f}% | {q['saanjh']['pct_of_import']:.2f}% |")
    return "\n".join(out)


RENDERERS = {"islanding_headline": render_islanding_headline, "islanding_table": render_islanding_table,
             "islanding_cost": render_islanding_cost, "carbon_range": render_carbon_range, "losses": render_losses}


def demo_step(dt, event_id):
    """Figures of one demo evening, read from the exported replay (never typed in)."""
    ev = next(e for e in _load(DATA, f"dt_{dt}", "events.json") if e["id"] == event_id)
    blocks = [b for b in _load(DATA, f"dt_{dt}", f"day_{ev['date']}.json")["blocks"] if b["event_id"] == event_id]
    first = blocks[0]["t"]
    return {"dt": dt, "event": event_id, "date": ev["date"], "open_at": _hm(max(0, first - OPEN_BEFORE_BLOCKS)),
            "start": ev["start"], "end": ev["end"], "hours": len(blocks) / 4,
            "baseline_homes_off": max(b["baseline_homes_shed"] for b in blocks),
            "baseline_homes_off_avg": round(sum(b["baseline_homes_shed"] for b in blocks) / len(blocks)),
            "homes_off": max(b["homes_shed"] for b in blocks), "homes_off_avg": round(sum(b["homes_shed"] for b in blocks) / len(blocks)),
            "meter_trips": sum(b.get("meter_trips") or 0 for b in blocks)}


def ui_bundle(isl):
    av = lambda n, k: isl["scenarios"][n]["variants"][k]["essential_supply_availability"]["mean"]
    return {"label": isl["label"], "demo": {k: demo_step(*v) for k, v in DEMO.items()},
            "islanding": {"seeds": isl["seeds"], "battery": "100 kWh / 40 kW",
                          "peri_locked_out": av("peri_urban_low_income", "locked_out"),
                          "peri_island": av("peri_urban_low_income", "island_100_40"),
                          "mixed_locked_out": av("mixed_urban", "locked_out"),
                          "mixed_island": av("mixed_urban", "island_100_40")}}


def render_text(text, *data):
    pat = re.compile(r"(<!-- finale:(\w+):start -->\n)(.*?)(<!-- finale:\2:end -->)", re.S)
    return pat.sub(lambda m: m.group(1) + RENDERERS[m.group(2)](*data) + "\n" + m.group(4), text)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if any generated block is out of date")
    a = ap.parse_args(argv)
    isl, fp, res = (_load(RESULTS, f) for f in ("islanding.json", "footprint.json", "results.json"))
    stale = []
    for rel in TARGETS:
        path = os.path.join(ROOT, rel)
        with open(path, encoding="utf-8") as f:
            old = f.read()
        new = render_text(old, isl, fp, res)
        if old != new:
            stale.append(rel)
            if not a.check:
                with open(path, "rb") as f:
                    nl = "\r\n" if b"\r\n" in f.read() else "\n"
                with open(path, "w", encoding="utf-8", newline=nl) as f:
                    f.write(new)
    path = os.path.join(DATA, "finale.json")
    new = json.dumps(ui_bundle(isl), indent=1) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if old != new:
        stale.append("backend/data/finale.json")
        if not a.check:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(new)
    if stale:
        print(("Out of date: " if a.check else "Updated: ") + ", ".join(stale))
    return 1 if stale and a.check else 0


if __name__ == "__main__":
    sys.exit(main())
