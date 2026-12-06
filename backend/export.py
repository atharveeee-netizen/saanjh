"""Build the replay data served by the API and bundled into the static UI.

    python backend/export.py

Reads the year-long results and re-runs seed 0 of each scenario for a handful of replay
days, recording per-phase load and running a PyPSA power flow for tail-end voltage.
Event block ranges always come from the event's start block and block count over an
absolute (day * 96 + block) index, so events that end at midnight or cross it are
exported with their full metrics. For EVERY event of the year a per-household outcome
list (affected homes only; synthetic consumer numbers) is written to
dt_*/event_households/<event_id>.json; events.json says how many homes were unaffected.
Writes backend/data/ (including rollup.json, the 11 kV feeder and sub-division roll-up)
and copies it to ui/public/data/ (for the static build).

Every figure carries its basis: ``seed0_replay`` (the one simulated year the replay
days, events, households and per-DT reports come from) or ``mean_30_seeds`` (the
Monte Carlo mean in results.json; regime B uses fewer seeds, stated alongside).
All values are SIMULATED; identifiers are anonymised demo IDs.
"""
import glob
import json
import math
import os
import shutil
import sys
from datetime import date as Date

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from simulation.config import load_config
from simulation.economics_engine import household_compensation, load_inputs
from simulation.engine import STATE_BANDED, STATE_LOCKED, STATE_SHED, STATE_TRIPPED, Scenario, run
from simulation.metrics import reliability_indices, run_metrics
from simulation.validators.pypsa_validator import run_power_flow

OUT = os.path.join(ROOT, "backend", "data")
UI_DATA = os.path.join(ROOT, "ui", "public", "data")
RES = os.path.join(ROOT, "simulation", "results")
LABEL = "SIMULATED on inputs calibrated to real data"
STEPS = 96
SEED0 = "seed0_replay"
MEAN30 = "mean_30_seeds"
CASE_NAMES = {
    "baseline": "LT-feeder rotation (regime A)",
    "baseline_per_home": "Per-home rotation (regime A)",
    "saanjh_no_battery": "SAANJH without the community battery (regime A)",
    "saanjh": "SAANJH (regime A)",
}
REGIME_NOTE = ("Replay days, events and households are simulated under DT-level allocation (regime A: the DISCOM "
               "trims supply per transformer, SAANJH's precondition). feeder_opening (regime B, feeder-open share "
               "1.0) is today's practice: every shortfall event opens the whole 11 kV feeder, the band and the "
               "community battery cannot act on a dead DT, and SAANJH adds nothing (+0). Homes with inverters ride "
               "through on their own batteries under every policy, so that is not a SAANJH gain.")

DTS = {
    "peri_urban_low_income": {
        "id": "DT-0423", "name": "DT-0423, 100 kVA", "location_label": "Peri-urban ward, Lucknow district",
        "feeder_11kv": "FDR-11kV-07", "circle": "Demo Circle", "division": "Division 2",
        "subdivision": "Sub-division 4"},
    "mixed_urban": {
        "id": "DT-0187", "name": "DT-0187, 100 kVA", "location_label": "Urban ward, Lucknow",
        "feeder_11kv": "FDR-11kV-07", "circle": "Demo Circle", "division": "Division 2",
        "subdivision": "Sub-division 4"},
}
SEG = {"low_income": "Low-income", "middle": "Middle", "affluent": "Affluent"}


def r1(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 1)


def pick_days(ts_s, n_events=8):
    """Replay days: the deepest shortfall evenings across seasons, a heatwave and a calm day."""
    ts = ts_s.copy()
    ts["deficit_kwh"] = ts["unmanaged_gap_kw"].clip(lower=0) * 0.25
    daily = ts.groupby(["day", "date", "season", "day_type"])["deficit_kwh"].sum().reset_index()
    chosen = []
    for season in ["summer", "monsoon", "post_monsoon", "winter", "spring"]:
        g = daily[(daily.season == season) & (daily.deficit_kwh > 0)].sort_values("deficit_kwh")
        if len(g):
            chosen.append(int(g.iloc[int(len(g) * 0.85)]["day"]))
            if len(g) > 4:
                chosen.append(int(g.iloc[len(g) // 2]["day"]))
    calm = daily[daily.deficit_kwh == 0]
    if len(calm):
        chosen.append(int(calm.iloc[len(calm) // 2]["day"]))
    hw = daily[(daily.day_type == "heatwave") & (daily.deficit_kwh > 0)]
    if len(hw):
        chosen.append(int(hw.sort_values("deficit_kwh").iloc[-1]["day"]))
    chosen = sorted(set(chosen))[: n_events + 2]
    cands = featured_candidates(ts)
    if len(cands):
        # a representative (70th-percentile deficit) evening that shows every mechanism
        feat = daily[daily.day.isin(list(cands))].sort_values("deficit_kwh")
        featured = int(feat.iloc[int(len(feat) * 0.7)]["day"])
        if featured not in chosen:
            chosen = sorted(set(chosen[:-1]) | {featured})
    else:
        feat = daily[daily.day.isin(chosen) & (daily.deficit_kwh > 0)]
        featured = int(feat.sort_values("deficit_kwh").iloc[int(len(feat) * 0.7)]["day"]) if len(feat) else chosen[0]
    return chosen, featured, daily.set_index("day")


FEATURED_START = (19 * 4, 22 * 4 + 2)  # event start between 19:00 and 22:30 (block index)


def featured_candidates(ts):
    """Prefer evenings where SAANJH sheds no home; fall back to any qualifying evening."""
    return _featured_candidates(ts, no_shed=True) or _featured_candidates(ts, no_shed=False)


def _featured_candidates(ts, no_shed):
    """Days with an evening shortfall event (start 19:00-22:30) that is a DT-level cut (the
    11 kV feeder stays on) during which the community battery discharges and some homes are
    on the essential band."""
    out = {}
    for day, g in ts.groupby("day"):
        g = g.sort_values("step")
        gap = g["unmanaged_gap_kw"].to_numpy() > 1e-6
        steps = g["step"].to_numpy()
        is_open = g["feeder_open"].to_numpy().astype(bool) if "feeder_open" in g else np.zeros(len(g), bool)
        batt = g["battery_kw"].to_numpy()
        band = g["homes_banded"].to_numpy()
        shed = g["homes_shed"].to_numpy()
        i = 0
        while i < len(g):
            if gap[i] and (i == 0 or not gap[i - 1]):
                j = i
                while j < len(g) and gap[j]:
                    j += 1
                if (FEATURED_START[0] <= steps[i] <= FEATURED_START[1] and not is_open[i:j].any()
                        and (batt[i:j] > 0.1).any() and (band[i:j] > 0).any()
                        and (not no_shed or not shed[i:j].any())):
                    out[int(day)] = int(steps[i])  # start block of the qualifying event
                    break
                i = j
            else:
                i += 1
    return out


def forecasts_for(scenario):
    path = os.path.join(ROOT, "ai_forecasting", "forecasts", f"{scenario}_seed0.json")
    if not os.path.exists(path):
        return {}, None
    with open(path, encoding="utf-8") as f:
        fc = json.load(f)
    model = "chronos2" if "chronos2" in fc else ("xgboost_quantile" if "xgboost_quantile" in fc else next(iter(fc)))
    return fc[model], model


def _abs_index(ts):
    """Year-long seed-0 series indexed by absolute block (day * steps + step)."""
    ts = ts.sort_values(["day", "step"]).reset_index(drop=True)
    ts.index = ts["day"].to_numpy() * STEPS + ts["step"].to_numpy()
    return ts


def _span(ts_abs, a0, a1):
    """Rows for absolute blocks [a0, a1). Never parses clock strings, so events that end
    at midnight or cross into the next day get their full range."""
    return ts_abs.loc[a0:a1 - 1]


def _clock_min(minutes):
    """Clock string for minutes after the event date's midnight (wraps to the next day;
    exactly midnight at the end of the day is "24:00")."""
    minutes = int(round(minutes))
    if minutes == 1440:
        return "24:00"
    minutes %= 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def phase_currents(phase_kw, battery_kw, v_nom):
    """DT secondary current per phase (A) and neutral current (A).

    ``phase_kw`` is the sum of home draws on each phase (after inverter relays, bands
    and trips); the community battery is a balanced three-phase unit at the DT, so it
    removes battery_kw / 3 from each phase (adds it when charging). Neutral current is
    the phasor sum of the three phase currents at 0, -120 and +120 degrees (same power
    factor on every phase assumed). Imbalance = (max - min) / mean phase current."""
    dt_kw = np.asarray(phase_kw, dtype=float) - battery_kw / 3.0
    amps = np.abs(dt_kw) * 1000.0 / v_nom
    signed = dt_kw * 1000.0 / v_nom
    rot = np.exp(1j * np.deg2rad([0.0, -120.0, 120.0]))
    neutral = float(np.abs((signed * rot).sum()))
    mean = amps.mean()
    imbalance = float((amps.max() - amps.min()) / mean * 100) if mean > 1e-6 else 0.0
    return amps, neutral, imbalance


def event_households(ev, day0, home_states, fleet, num, step_min=15):
    """Per-home outcome of one event, from the per-block home states of the replay run.
    Returns (rows for affected homes only, number of unaffected homes)."""
    a0, a1 = ev["start_block_abs"], ev["end_block_abs"]
    n = fleet.n
    banded = np.zeros(n)
    shed = np.zeros(n)
    locked = np.zeros(n)
    trip = np.zeros(n)
    trips = np.zeros(n, dtype=int)
    reconnect = np.full(n, -1.0)
    for a in range(a0, a1):
        day, step = divmod(a, STEPS)
        hs = home_states.get(day)
        if hs is None:
            continue
        st, tm = hs["state"][step], hs["trip_min"][step]
        start_min = (day - day0) * 1440 + step * step_min
        banded += st == STATE_BANDED
        shed += st == STATE_SHED
        locked += st == STATE_LOCKED
        trip += tm
        if "trips" in hs:
            trips += hs["trips"][step]
        end_min = np.where((st == STATE_BANDED) | (st == STATE_SHED) | (st == STATE_LOCKED), start_min + step_min,
                           np.where(st == STATE_TRIPPED, start_min + tm, -1.0))
        reconnect = np.maximum(reconnect, end_min)
    rows = []
    for i in range(n):
        if not (shed[i] or trip[i] > 0 or banded[i]):
            continue
        state = ("shed" if shed[i] else "tripped" if trip[i] > 0 else "banded")
        rows.append({
            "home_id": f"H-{num}-{i + 1:04d}", "consumer_no": f"SIM-{num}-{i + 1:04d}",
            "household_ref": f"HH-{num}-{i + 1:03d}",
            "phase": "RYB"[int(fleet.phase[i])], "lt_feeder": int(fleet.feeder[i] + 1),
            "segment": str(fleet.segment[i]), "state": state,
            "minutes_banded": int(banded[i] * step_min), "minutes_shed": int(shed[i] * step_min),
            "minutes_tripped": round(float(trip[i]), 1),
            "meter_trips": int(trips[i]), "locked_out": bool(locked[i] > 0),
            "minutes_locked_out": int(locked[i] * step_min),
            "reconnect_time": _clock_min(reconnect[i]) if reconnect[i] >= 0 else None,
            "synthetic": True,
        })
    return rows, n - len(rows)


def regime_comparison(scenario):
    """Regime A (DT-level allocation; the replay data) vs regime B (today's 11 kV feeder
    opening) summary numbers for one scenario, from results.json."""
    with open(os.path.join(RES, "results.json"), encoding="utf-8") as fh:
        res = json.load(fh)
    s = res["annual"]["scenarios"][scenario]
    regs = s.get("regimes", {})
    ec = res.get("economics", {}).get("scenarios", {}).get(scenario, {})
    out = {"replay_regime": "dt_allocation", "note": REGIME_NOTE}
    for key, reg in regs.items():
        out[key] = {"label": reg.get("label"), "feeder_open_share": reg.get("feeder_open_share"),
                    "seeds": reg.get("seeds"), "basis": f"mean_{reg.get('seeds')}_seeds",
                    "policies": reg.get("summary")}
    if ec:
        out["dt_allocation"]["discom_npv"] = ec.get("reliability_only", {}).get("discom_npv")
        out["dt_allocation"]["no_dfpo_npv"] = ec.get("no_dfpo_npv")
        out["dt_allocation"]["primary_npv"] = ec.get("primary_npv")
        rb = ec.get("regime_feeder_opening") or {}
        if "feeder_opening" in out:
            out["feeder_opening"]["discom_npv"] = rb.get("discom_npv")
            out["feeder_opening"]["no_dfpo_npv"] = rb.get("no_dfpo_npv")
            out["feeder_opening"]["primary_npv"] = rb.get("primary_npv")
            out["feeder_opening"]["dfpo_credited"] = rb.get("dfpo_credited", False)
    return out


def export_dt(scenario, meta_dt, econ_rate):
    cfg = load_config()
    sc = Scenario(scenario, 0)
    ts_s = _abs_index(pd.read_csv(os.path.join(RES, "timeseries", f"{scenario}_saanjh.csv")))
    ts_b = _abs_index(pd.read_csv(os.path.join(RES, "timeseries", f"{scenario}_baseline.csv")))
    days, featured, daily = pick_days(ts_s)
    feat_step = featured_candidates(ts_s).get(featured)
    n_days = len(sc.dates)
    # every day is recorded so that every event of the year gets a household list
    r_s = run(sc, "saanjh", record_days=None, record_homes=True)
    r_b = run(sc, "baseline", record_days=days)
    fc, fc_model = forecasts_for(scenario)
    events_raw = [e for e in r_s.log if e.get("kind") == "event"]  # same seed-0 run as annual/*_events.json
    dt_id = meta_dt["id"]
    num = dt_id.split("-")[1]
    out_dir = os.path.join(OUT, f"dt_{dt_id}")
    os.makedirs(out_dir, exist_ok=True)
    for stale in glob.glob(os.path.join(out_dir, "day_*.json")):
        os.remove(stale)  # the picked days change when the results change
    hh_dir = os.path.join(out_dir, "event_households")
    if os.path.isdir(hh_dir):
        shutil.rmtree(hh_dir)
    os.makedirs(hh_dir)

    events = []
    cb_max = cfg["community_battery"]["capacity_kwh"]
    for e in events_raw:
        d = Date.fromisoformat(e["date"])
        day_idx = e["day"]
        a0 = day_idx * STEPS + e["start_step"]
        a1 = a0 + e["blocks"]
        bs, ss = _span(ts_b, a0, a1), _span(ts_s, a0, a1)
        assert len(ss) == e["blocks"], (e["id"], len(ss), e["blocks"])
        h0, m0 = map(int, e["start"].split(":"))
        # outage home-minutes: disconnection (incl. meter lockout) + partial-block trip minutes
        base_outage = float(bs["homes_shed"].sum() * 15 + bs["meter_trip_minutes"].sum())
        saanjh_outage = float(ss["homes_shed"].sum() * 15 + ss["meter_trip_minutes"].sum())
        home_min = max(1, len(ss) * sc.fleet.n) * 15
        gap = ss["gap_kw"].clip(lower=0)
        shortfall = ss["unmanaged_gap_kw"].clip(lower=0)
        events.append({
            "id": f"EV-{num}-{d:%m%d}-{h0:02d}{m0:02d}",
            "dt_id": dt_id, "date": e["date"], "start": e["start"], "end": e["end"],
            "start_block": int(e["start_step"]), "end_block": int(e["start_step"] + e["blocks"]),
            "duration_min": int(e["blocks"] * 15), "status": "planned", "basis": SEED0,
            "feeder_open": bool(e.get("feeder_open", False)),
            "peak_gap_kw": r1(e["peak_gap_kw"]),
            "plan": {"battery_kwh": r1(e["battery_kwh"]), "relay_kwh": r1(e["relay_kwh"]),
                     "appliance_kwh": r1(e["appliance_kwh"]), "lowest_band_w": e.get("lowest_band_w"),
                     "homes_banded_max": e["homes_banded_max"], "homes_shed_max": e["homes_shed_max"],
                     # meter trips and lockouts are disconnections too (most homes off in any one block)
                     "homes_tripped_max": e.get("homes_tripped_max", 0),
                     "homes_locked_out_max": e.get("homes_locked_out_max", 0),
                     # homes_shed already includes locked-out meters; homes_tripped is partial-block trips
                     "homes_disconnected_max": int((ss["homes_shed"] + ss["homes_tripped"]).max()) if len(ss) else 0,
                     "homes_tripped": e.get("homes_tripped", 0), "meter_trips": e.get("meter_trips", 0),
                     "trips_per_tripped_home": r1(e.get("trips_per_tripped_home", 0.0))},
            "mv": {
                "baseline_outage_home_minutes": round(base_outage, 1),
                "saanjh_outage_home_minutes": round(saanjh_outage, 1),
                "outage_minutes_avoided": round(base_outage - saanjh_outage, 1),
                "deficit_kwh": round(float(gap.sum() * 0.25), 3),
                "shortfall_kwh": round(float(shortfall.sum() * 0.25), 3),
                "battery_kwh": r1(e["battery_kwh"]),
                "dfpo_kwh": r1(e["relay_kwh"] + e["appliance_kwh"] + float(ss["band_curtailed_kw"].sum() * 0.25)),
                # meter-caused time off supply: partial-block trips plus lockout blocks
                "meter_trip_home_minutes": round(float(e.get("meter_trip_home_minutes",
                                                             ss["meter_trip_minutes"].sum())), 1),
                "meter_lockout_home_minutes": round(float(e.get("meter_lockout_home_minutes", 0.0)), 1),
                "feeder_open_minutes": int(ss["feeder_open"].astype(bool).sum() * 15),
                # share of home-minutes on supply; trip and lockout minutes count as off supply
                "essential_supply_pct": r1(100 * (1 - saanjh_outage / home_min)),
                "baseline_essential_supply_pct": r1(100 * (1 - base_outage / home_min)),
            },
            "decision_log": [{"time": x["time"] + " IST", "by": "SAANJH gateway", "kind": "automatic",
                              "text": x["text"], "block": x.get("block"),
                              "feeder_open": x.get("feeder_open", False)} for x in e["entries"]],
            "_abs": (a0, a1),
        })
    events.sort(key=lambda x: (x["date"], x["start"]))
    by_block = {}
    for ev in events:
        a0, a1 = ev["_abs"]
        for a in range(a0, a1):
            by_block[divmod(a, STEPS)] = ev["id"]

    v_nom = cfg["electrical"]["voltage_nominal_v"]
    from ai_forecasting.dataset import build_series
    from ai_forecasting.deficit_forecast import deficit_quantiles
    series = build_series(scenario, 0, sc)
    day_list = []
    for di in days:
        s = r_s.timeseries[r_s.timeseries.day == di].reset_index(drop=True)
        b = r_b.timeseries[r_b.timeseries.day == di].reset_index(drop=True)
        pf = run_power_flow(s["net_kw"].clip(lower=0), cfg)
        pfb = run_power_flow(b["net_kw"].clip(lower=0), cfg)
        f = fc.get(str(di))
        dq = None
        if f:
            # same sampler and seed stream as ai_forecasting/evaluate.py (block_p50 / block_p90)
            dq = deficit_quantiles(sc.alloc, np.maximum(np.array(f["demand_q"]), 0),
                                   series["solar"].to_numpy()[di * STEPS:(di + 1) * STEPS],
                                   float(series["cloudiness"].iloc[di * STEPS]), seed=0, day=di,
                                   window=(68, 96))
        blocks = []
        for t in range(len(s)):
            row = s.iloc[t]
            phase_kw = [row["phase_r_kw"], row["phase_y_kw"], row["phase_b_kw"]]
            amps, neutral, imbalance = phase_currents(phase_kw, row["battery_kw"], v_nom)
            is_open = bool(row["feeder_open"])
            blocks.append({
                "t": t, "time": f"{t // 4:02d}:{t % 4 * 15:02d}",
                "demand_kw": r1(row["demand_kw"]), "pv_kw": r1(row["pv_kw"]),
                "allocation_kw": r1(row["allocation_kw"]) if row["cut_fraction"] > 0 else None,
                "cut_pct": r1(row["cut_fraction"] * 100),
                "feeder_open": is_open,
                "net_kw": r1(row["net_kw"]), "baseline_net_kw": r1(b.iloc[t]["net_kw"]),
                "loading_pct": r1(row["loading_pct"]),
                "phase_a": [r1(a) for a in amps],
                "phase_a_gross": [r1(max(0.0, p) * 1000 / v_nom) for p in phase_kw],
                "imbalance_pct": r1(imbalance), "neutral_a": r1(neutral),
                "tail_voltage_v": None if is_open else r1(pf["voltage_v"].iloc[t]),
                "baseline_tail_voltage_v": None if is_open else r1(pfb["voltage_v"].iloc[t]),
                "battery_kw": r1(row["battery_kw"]), "battery_soc_pct": r1(row["battery_soc"] * 100),
                "relay_kw": r1(row["relay_kw"]), "appliance_kw": r1(row["appliance_reduction_kw"]),
                "recharge_kw": r1(row["recharge_kw"]), "rebound_kw": r1(row["rebound_kw"]),
                "band_level_w": None if pd.isna(row["band_level_w"]) else int(row["band_level_w"]),
                "homes_banded": int(row["homes_banded"]), "homes_shed": int(row["homes_shed"]),
                "meter_trips": int(row["meter_trips"]),
                "baseline_homes_shed": int(b.iloc[t]["homes_shed"]),
                "event_id": by_block.get((di, t)),
                "feeder_kw": [r1(row[f"feeder_{k + 1}_kw"]) for k in range(sc.fleet.n_lt_feeders)],
                "feeder_banded": [int(row[f"feeder_{k + 1}_banded"]) for k in range(sc.fleet.n_lt_feeders)],
                "feeder_shed": [int(row[f"feeder_{k + 1}_shed"]) for k in range(sc.fleet.n_lt_feeders)],
                "forecast_p10_kw": r1(f["demand_q"][0][t]) if f else None,
                "forecast_p50_kw": r1(f["demand_q"][1][t]) if f else None,
                "forecast_p90_kw": r1(f["demand_q"][2][t]) if f else None,
                "deficit_p50_kw": r1(f["block_p50"][t]) if f else None,
                "deficit_p90_kw": r1(f["block_p90"][t]) if f else None,
                "deficit_mean_kw": r1(dq["block_mean"][t]) if dq else None,
                "deficit_prob": round(float(dq["block_p_any"][t]), 3) if dq else None,
                "measured_gap_kw": r1(row["unmanaged_gap_kw"]),
            })
        date = str(s["date"].iloc[0])
        info = daily.loc[di]
        forecast = {"model": fc_model, "available": bool(f),
                    "evening_deficit_kwh": {k: r1(v) for k, v in f["window_kwh_q"].items()} if f else None,
                    "plan": plan_text(f, cb_max, cfg) if f else None}
        with open(os.path.join(out_dir, f"day_{date}.json"), "w", encoding="utf-8") as fh:
            json.dump({"dt_id": dt_id, "date": date, "day_type": info["day_type"], "season": info["season"],
                       "homes": sc.fleet.n, "label": LABEL, "blocks": blocks, "forecast": forecast,
                       "notes": {"phase_a": "DT secondary current per phase (A): home draws on the phase "
                                            "minus one third of community-battery output",
                                 "phase_a_gross": "sum of home draws on the phase, before the community battery",
                                 "neutral_a": "phasor sum of the three phase currents (equal power factor)",
                                 "tail_voltage_v": "PyPSA AC power flow, lumped balanced LT feeder; null "
                                                   "while the 11 kV feeder is open"}}, fh)
        day_list.append({"date": date, "day_type": info["day_type"], "season": info["season"],
                         "deficit_kwh": r1(info["deficit_kwh"]), "featured": di == featured,
                         "events": sorted({e for (d_, _), e in by_block.items() if d_ == di}),
                         "featured_event": (by_block.get((di, feat_step)) if di == featured and feat_step is not None
                                            else None)})

    for ev in events:
        a0, a1 = ev.pop("_abs")
        ev_in = {"start_block_abs": a0, "end_block_abs": a1}
        exported = all((a // STEPS) in r_s.home_states for a in (a0, a1 - 1))
        ev["households_exported"] = exported
        if exported:
            rows, unaffected = event_households(ev_in, a0 // STEPS, r_s.home_states, sc.fleet, num)
            with open(os.path.join(hh_dir, f"{ev['id']}.json"), "w", encoding="utf-8") as fh:
                json.dump(rows, fh)
            ev["households"] = {"file": f"event_households/{ev['id']}.json", "affected": len(rows),
                                "unaffected": unaffected, "rows": "affected homes only",
                                "basis": SEED0}

    with open(os.path.join(out_dir, "days.json"), "w", encoding="utf-8") as fh:
        json.dump(day_list, fh, indent=1)
    if cfg["grid"].get("feeder_open_share", 0.0) == 0 and any(ev.get("feeder_open") for ev in events):
        raise AssertionError("regime dt_allocation bundle contains feeder-open events")
    for ev in events:  # the decision log must never claim battery support while the feeder is open
        for x in ev["decision_log"]:
            if x["feeder_open"] and "locked out" not in x["text"]:
                raise AssertionError(f"{ev['id']} {x['time']}: feeder open but log says: {x['text']}")
            if not x["feeder_open"] and "locked out" in x["text"]:
                raise AssertionError(f"{ev['id']} {x['time']}: lockout text outside a feeder-open block")
    with open(os.path.join(out_dir, "events.json"), "w", encoding="utf-8") as fh:
        json.dump(events, fh)

    homes_tables = {}
    for pol in ("baseline", "baseline_per_home", "saanjh"):
        path = os.path.join(RES, "annual", f"{scenario}_{pol}_homes.csv")
        if os.path.exists(path):
            homes_tables[pol] = pd.read_csv(path)
    hs, hb = homes_tables["saanjh"], homes_tables["baseline"]
    fleet = sc.fleet
    band = cfg["essential_band"]
    rows = []
    for i in range(fleet.n):
        flex = "inverter relay" if fleet.relay_enrolled[i] else ("appliance" if fleet.has_actuator[i] else "none")
        rows.append({
            "id": f"HH-{num}-{i + 1:03d}", "segment": SEG[fleet.segment[i]], "lt_feeder": int(fleet.feeder[i] + 1),
            "phase": "RYB"[int(fleet.phase[i])],
            "enrolment": "opted out" if fleet.opted_out[i] else "enrolled",
            "flexibility": flex, "has_inverter": bool(fleet.has_inverter[i]), "has_pv": bool(fleet.has_pv[i]),
            "critical": bool(fleet.critical[i]),
            "band_w": int(band["critical_band_w"] if fleet.critical[i] else band["band_w"]),
            # off supply incl. meter lockout and trip minutes (seed-0 replay year)
            "outage_hours_year": r1(hs.loc[i, "shed_blocks"] * 0.25 + hs.loc[i, "trip_minutes"] / 60),
            "baseline_outage_hours_year": r1(hb.loc[i, "shed_blocks"] * 0.25 + hb.loc[i, "trip_minutes"] / 60),
            "feeder_open_hours_year": r1(hs.loc[i, "open_blocks"] * 0.25),
            "meter_trip_hours_year": r1(hs.loc[i, "trip_minutes"] / 60 + hs.loc[i].get("lockout_blocks", 0) * 0.25),
            "meter_trips_year": int(hs.loc[i].get("trip_count", 0)),
            "banded_hours_year": r1(hs.loc[i, "banded_blocks"] * 0.25),
            "curtailment_minutes_year": int((hs.loc[i, "shed_blocks"] + hs.loc[i, "banded_blocks"]) * 15
                                            + hs.loc[i, "trip_minutes"]),
            "battery_kwh_lent_year": r1(hs.loc[i, "relay_kwh"]),
            "credits_year_rs": r1(hs.loc[i, "relay_kwh"] * econ_rate),
            "consent": {"recorded": not fleet.opted_out[i], "method": "read aloud by local operator, recorded",
                        "language": ["Hindi", "Hindi", "English"][i % 3], "label": "SIMULATED demo record"},
        })
    with open(os.path.join(out_dir, "households.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh)

    _, _, loads, pvk, _ = sc.day_inputs(featured)
    s = r_s.timeseries[r_s.timeseries.day == featured]
    profiles = {"date": str(sc.dates[featured]),
                "band_w_by_block": [None if pd.isna(x) else int(x) for x in s["band_level_w"]],
                "homes": {f"HH-{num}-{i + 1:03d}": [round(float(x) * 1000) for x in loads.total[i]]
                          for i in range(fleet.n)}}
    with open(os.path.join(out_dir, "household_profiles.json"), "w", encoding="utf-8") as fh:
        json.dump(profiles, fh)

    monthly = {pol: pd.read_csv(os.path.join(RES, "annual", f"{scenario}_{pol}_monthly.csv"))
               for pol in ("baseline", "baseline_per_home", "saanjh")
               if os.path.exists(os.path.join(RES, "annual", f"{scenario}_{pol}_monthly.csv"))}
    mb, ms = monthly["baseline"], monthly["saanjh"]
    mph = monthly.get("baseline_per_home")
    ts_s["month"] = pd.to_datetime(ts_s["date"]).dt.month
    flex_m = ts_s.groupby("month").apply(lambda g: float(((g["relay_kw"] + g["appliance_reduction_kw"]
                                                           + g["band_curtailed_kw"]) * 0.25).sum()),
                                         include_groups=False)
    batt_m = ts_s.groupby("month").apply(lambda g: float((g["battery_kw"].clip(lower=0) * 0.25).sum()),
                                         include_groups=False)
    n_homes = sc.fleet.n

    def per_home(row):
        """Outage hours per home in the month, off supply incl. meter lockout (in homes_shed) AND
        partial-block meter-trip minutes, the same definition as SAIDI / 60 and the annual metric.
        The monthly CSV's own outage_hours_per_home leaves the trip minutes out."""
        return (float(row["outage_home_hours"]) + float(row.get("meter_trip_home_hours", 0.0))) / n_homes

    def per_home_shed_only(row):
        return float(row["outage_home_hours"]) / n_homes

    report = []
    totals = {"baseline_outage_hours_per_home": 0.0, "baseline_per_home_outage_hours_per_home": 0.0 if mph is not None else None,
              "saanjh_outage_hours_per_home": 0.0, "saanjh_outage_hours_per_home_shed_only": 0.0,
              "saanjh_meter_trip_hours_per_home": 0.0}
    for _, row in ms.iterrows():
        m = int(row["month"])
        base = mb[mb.month == m].iloc[0]
        ph = mph[mph.month == m].iloc[0] if mph is not None else None
        vals = {"baseline_outage_hours_per_home": per_home(base),
                "baseline_per_home_outage_hours_per_home": per_home(ph) if ph is not None else None,
                "saanjh_outage_hours_per_home": per_home(row),
                "saanjh_outage_hours_per_home_shed_only": per_home_shed_only(row),
                "saanjh_meter_trip_hours_per_home": float(row["meter_trip_home_hours"]) / n_homes}
        for k, v in vals.items():
            if v is not None:
                totals[k] += v
        report.append({"month": m, "deficit_hours": r1(row["deficit_hours"]),
                       "feeder_open_hours": r1(row["feeder_open_hours"]),
                       # two decimals so the twelve months add up to the annual figure
                       **{k: (None if v is None else round(v, 2)) for k, v in vals.items()},
                       "banded_home_hours": r1(row["banded_home_hours"]),
                       "meter_trip_home_hours": r1(row["meter_trip_home_hours"]),
                       "demand_flexibility_kwh": r1(flex_m.get(m, 0.0)),
                       "community_battery_kwh": r1(batt_m.get(m, 0.0))})
    months_total = {k: (None if v is None else round(v, 2)) for k, v in totals.items()}
    rel = {pol: {**reliability_indices(h, basis=SEED0), "case": CASE_NAMES.get(pol, pol)}
           for pol, h in homes_tables.items()}
    with open(os.path.join(RES, "results.json"), encoding="utf-8") as fh:
        annual_all = json.load(fh)["annual"]
    ann = annual_all["scenarios"][scenario]

    def ri_mean(block, case):
        ri = (block or {}).get("reliability_indices") or {}
        out = {k: (v or {}).get("mean") for k, v in ri.items() if isinstance(v, dict)}
        return {**out, "case": case}

    rel_mean = {"basis": MEAN30, "seeds": annual_all.get("seeds"),
                **{pol: ri_mean(ann.get(pol), CASE_NAMES[pol]) for pol in CASE_NAMES if pol in ann}}
    rb = ann.get("regimes", {}).get("feeder_opening") or {}
    rel_b = {"basis": f"mean_{rb.get('seeds')}_seeds", "regime": "feeder_opening",
             "label": rb.get("label"), "feeder_open_share": rb.get("feeder_open_share"),
             **{pol: ri_mean(rb.get(pol), CASE_NAMES[pol].replace("regime A", "regime B"))
                for pol in CASE_NAMES if pol in rb}}
    with open(os.path.join(out_dir, "reports.json"), "w", encoding="utf-8") as fh:
        json.dump({"dt_id": dt_id, "year": cfg["site"]["year"], "label": LABEL, "regime": "dt_allocation",
                   "basis": {"months": SEED0, "reliability_indices": SEED0,
                             "reliability_indices_mean": MEAN30,
                             "reliability_indices_regime_b": rel_b["basis"]},
                   "months": report, "months_total": months_total,
                   "months_note": ("*_outage_hours_per_home = hours off supply per home: DT-level disconnection, "
                                   "meter lockout AND partial-block meter-trip minutes (same definition as "
                                   "reliability_indices SAIDI / 60, fleet.json outage_hours_year and "
                                   "dts.json outage_hours_per_home_seed0). saanjh_outage_hours_per_home_shed_only "
                                   "leaves out the partial-block trip minutes (disconnection + lockout only); "
                                   "saanjh_meter_trip_hours_per_home is those trip minutes. months_total is the "
                                   "unrounded annual sum."),
                   "reliability_indices": rel,
                   "reliability_indices_mean": rel_mean,
                   "reliability_indices_regime_b": rel_b,
                   "reliability_note": ("SAIDI minutes / 60 = outage hours per home in the same block (disconnection, "
                                        "open feeder, meter lockout and trip minutes). One interruption = one "
                                        "contiguous spell off supply per home; rotation runs in 1-hour slots. "
                                        "reliability_indices is the seed-0 replay year (same as the households and "
                                        "months on this page); reliability_indices_mean is the 30-seed mean."),
                   "regime_comparison": regime_comparison(scenario)}, fh, indent=1)

    homes_by_seg = {SEG[k]: int(v) for k, v in pd.Series(fleet.segment).value_counts().items()}
    cb_cfg = {**cfg["community_battery"], **cfg["scenarios"][scenario].get("community_battery", {})}
    tr = cfg["transformer"]
    dt = {**meta_dt, "rating_kva": float(cfg["scenarios"][scenario]["transformer_kva"]), "homes": fleet.n,
          "homes_by_segment": homes_by_seg, "lt_feeders": fleet.n_lt_feeders, "scenario": scenario, "label": LABEL,
          "battery_usable_kwh": round(cb_cfg["capacity_kwh"] * (cb_cfg["soc_max"] - cb_cfg["soc_min"]), 1),
          "battery_power_kw": float(cb_cfg["power_kw"]),
          "battery_capacity_kwh": float(cb_cfg["capacity_kwh"]),
          "dispatch_loading_limit_pct": float(tr["dispatch_target_pct"]),
          "cea_monitor_pct": float(tr.get("cea_monitor_pct", 80)),
          "cea_augment_pct": float(tr.get("cea_augment_pct", 90)),
          "feeder_open_share": float(cfg["grid"].get("feeder_open_share", 0.0)),
          "outage_hours_per_home_seed0": r1(float((hs["shed_blocks"] * 0.25 + hs["trip_minutes"] / 60).mean())),
          "outage_hours_per_home_mean": r1(ann["saanjh"]["outage_hours_per_home"]["mean"]),
          "data_basis": {"days": SEED0, "events": SEED0, "event_households": SEED0, "households": SEED0,
                         "household_profiles": SEED0, "reports.months": SEED0,
                         "reports.reliability_indices": SEED0, "reports.reliability_indices_mean": MEAN30,
                         "outage_hours_per_home_seed0": SEED0, "outage_hours_per_home_mean": MEAN30}}
    return dt, events


def plan_text(f, cb_kwh, cfg):
    q = f["window_kwh_q"]
    usable = (cfg["community_battery"]["soc_max"] - cfg["community_battery"]["soc_min"]) * cb_kwh
    reserve = min(usable, q["0.9"] if "0.9" in q else q[0.9])
    return [
        {"step": "Pre-charge community battery in solar hours", "detail": f"to {cfg['community_battery']['soc_max'] * 100:.0f}% (09:00–16:00)"},
        {"step": "Keep battery reserve for the evening", "detail": f"{reserve:.0f} kWh (P90 of forecast evening deficit)"},
        {"step": "If a shortfall is ordered", "detail": "hold appliance rebound, open inverter relays, then discharge the battery"},
        {"step": "If the gap remains", "detail": "apply the gentlest essential band that closes it (1,000 → 750 → 500 W)"},
        {"step": "Expected disconnections", "detail": "none unless the shortfall exceeds the P90 forecast"},
    ]


def protocol_samples(event):
    """Example payloads SAANJH would exchange with a DISCOM ADMS/DERMS (illustrative)."""
    start = f"{event['date']}T{event['start']}:00+05:30"
    return {
        "label": "Illustrative payloads in the style of OpenADR 2.0b and IEEE 2030.5; not certified implementations.",
        "openadr_event": {
            "eiEvent": {
                "eventDescriptor": {"eventID": event["id"], "modificationNumber": 0, "priority": 1,
                                    "marketContext": "http://demo-discom.example/dfpo",
                                    "eventStatus": "far", "createdDateTime": f"{event['date']}T12:00:00+05:30"},
                "eiActivePeriod": {"properties": {"dtstart": {"date-time": start},
                                                  "duration": {"duration": f"PT{event['duration_min']}M"}}},
                "eiEventSignals": {"eiEventSignal": [{
                    "signalName": "LOAD_DISPATCH", "signalType": "delta", "signalID": "SIG-1",
                    "currentValue": {"payloadFloat": {"value": event["peak_gap_kw"]}},
                    "itemBase": {"itemDescription": "RealPower", "itemUnits": "W", "siScaleCode": "k"}}]},
                "eiTarget": {"resourceID": [event["dt_id"]]},
            }
        },
        "ieee2030_5_dercontrol": {
            "DERControl": {
                "mRID": event["id"].replace("-", ""), "description": f"SAANJH essential band for {event['dt_id']}",
                "interval": {"start": start, "duration": event["duration_min"] * 60},
                "DERControlBase": {"opModMaxLimW": {"value": 500, "multiplier": 0},
                                   "opModConnect": True},
                "randomizeStart": 120, "randomizeDuration": 0,
            }
        },
        "flexibility_report": {
            "dt_id": event["dt_id"], "event_id": event["id"],
            "delivered_kwh": event["mv"]["dfpo_kwh"], "battery_kwh": event["mv"]["battery_kwh"],
            "outage_minutes_avoided": event["mv"]["outage_minutes_avoided"],
        },
    }


FLEET_EXTRA = {"peri_urban_low_income": ["DT-0431", "DT-0452"], "mixed_urban": ["DT-0192", "DT-0205"]}
# Synthetic 11 kV feeder assignment (anonymised demo labels): four DTs, including both
# drillable ones, share FDR-11kV-07 so the SLDC intake can show a multi-DT feeder split.
FEEDER_OF = {"DT-0423": "FDR-11kV-07", "DT-0187": "FDR-11kV-07", "DT-0431": "FDR-11kV-07",
             "DT-0192": "FDR-11kV-07", "DT-0452": "FDR-11kV-12", "DT-0205": "FDR-11kV-12"}
ROLLUP_POLICIES = ("baseline", "saanjh")
# DTs with a SAANJH gateway (the two drillable DTs). The others are not equipped and are counted
# at baseline in the "saanjh" case of the roll-up.
EQUIPPED = {meta["id"] for meta in DTS.values()}
EQUIPPED_NOTE = "SAANJH applies only to equipped DTs; others are counted at baseline."


def _dt_reliability(h, m):
    """Per-DT reliability block for the roll-up (customer-level totals so they can be summed)."""
    ri = reliability_indices(h)
    n = len(h)
    return {"homes": n, "saifi": ri["saifi"], "saidi_min": ri["saidi_min"], "caidi_min": ri["caidi_min"],
            "outage_hours_per_home": ri["outage_hours_per_home"],
            "customer_interruptions": ri["saifi"] * n, "customer_minutes": ri["saidi_min"] * n,
            "energy_not_served_kwh": m["energy_not_served_kwh"],
            "essential_supply_availability": m["essential_supply_availability"],
            "deficit_household_hours": m["deficit_household_hours"],
            "essential_household_hours": m["essential_household_hours"]}


def _sum_blocks(blocks):
    homes = sum(b["homes"] for b in blocks)
    ci = sum(b["customer_interruptions"] for b in blocks)
    cm = sum(b["customer_minutes"] for b in blocks)
    dh = sum(b["deficit_household_hours"] for b in blocks)
    eh = sum(b["essential_household_hours"] for b in blocks)
    return {"homes": homes, "saifi": ci / homes, "saidi_min": cm / homes, "caidi_min": cm / ci if ci else None,
            "outage_hours_per_home": cm / homes / 60, "customer_interruptions": ci, "customer_minutes": cm,
            "energy_not_served_kwh": sum(b["energy_not_served_kwh"] for b in blocks),
            "essential_supply_availability": eh / dh if dh else None}


def export_rollup(dt_rows):
    """11 kV feeder and sub-division roll-up across the DTs of the fleet (regime A)."""
    feeders = {}
    for r in dt_rows:
        feeders.setdefault(r["feeder_11kv"], []).append(r)
    by_feeder = []
    for fdr, rows in sorted(feeders.items()):
        by_feeder.append({"feeder_11kv": fdr, "dt_ids": [r["dt_id"] for r in rows],
                          "equipped_dt_ids": [r["dt_id"] for r in rows if r["equipped"]],
                          "homes": sum(r["homes"] for r in rows),
                          **{pol: _sum_blocks([r[pol] for r in rows]) for pol in ROLLUP_POLICIES}})
    sub = {"name": dt_rows[0]["subdivision"], "dt_ids": [r["dt_id"] for r in dt_rows],
           "equipped_dt_ids": [r["dt_id"] for r in dt_rows if r["equipped"]],
           "feeders": sorted(feeders), "homes": sum(r["homes"] for r in dt_rows),
           **{pol: _sum_blocks([r[pol] for r in dt_rows]) for pol in ROLLUP_POLICIES}}
    out = {"label": LABEL, "regime": "dt_allocation",
           "basis": "single simulated year per DT: the two drillable DTs are the seed-0 replay (seed0_replay); "
                    "each neighbouring DT is a separate seed of the same scenario type (seed1_run, seed2_run)",
           "cases": {pol: CASE_NAMES[pol] for pol in ROLLUP_POLICIES},
           "note": ("Customer-weighted roll-up: SAIFI = customer interruptions / homes, SAIDI = customer minutes "
                    "off supply / homes (= outage hours per home x 60), CAIDI = SAIDI / SAIFI. One interruption = "
                    "one contiguous spell off supply per home (rotation in 1-hour slots; each meter trip is a "
                    "spell). Shortfall outages only; fault outages not modelled. " + EQUIPPED_NOTE + " Feeder "
                    "and sub-division names are anonymised demo labels."),
           "equipped_note": (EQUIPPED_NOTE + " A DT without a SAANJH gateway has equipped=false and identical "
                             "baseline and saanjh blocks; saanjh_if_equipped is a what-if for that DT and is not "
                             "summed into any feeder or sub-division figure."),
           "dts": dt_rows, "by_feeder_11kv": by_feeder, "subdivision": sub}
    with open(os.path.join(OUT, "rollup.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    return out


def export_fleet(featured_date):
    """Transformers in the sub-division ranked by the next day's deficit risk.
    Seed 0 of each scenario is the DT shown in full; seeds 1-2 stand in for neighbouring
    DTs of the same type (forecast only). Forecast: seasonal-naive demand quantiles turned
    into a deficit forecast with the shortfall-risk model."""
    from ai_forecasting.dataset import build_series
    from ai_forecasting.deficit_forecast import deficit_quantiles
    from ai_forecasting.models import SeasonalNaive
    mc = pd.read_csv(os.path.join(RES, "montecarlo.csv"))
    cfg = load_config()
    with open(os.path.join(RES, "results.json"), encoding="utf-8") as fh:
        ann = json.load(fh)["annual"]["scenarios"]
    rows, roll = [], []
    for scenario, meta in DTS.items():
        ids = [meta["id"]] + FLEET_EXTRA[scenario]
        for seed, dt_id in enumerate(ids):
            sc = Scenario(scenario, seed)
            basis = SEED0 if seed == 0 else f"seed{seed}_run"
            rel = {}
            for pol in ROLLUP_POLICIES:
                path = os.path.join(RES, "annual", f"{scenario}_{pol}_homes.csv")
                if seed == 0 and os.path.exists(path):
                    h = pd.read_csv(path)
                    mrow = mc[(mc.scenario == scenario) & (mc.seed == 0) & (mc.policy == pol)].iloc[0]
                    m = {"energy_not_served_kwh": float(mrow["energy_not_served_kwh"]),
                         "essential_supply_availability": float(mrow["essential_supply_availability"]),
                         "deficit_household_hours": float(h["deficit_blocks"].sum() * 0.25),
                         "essential_household_hours": float(h["ess_ok_blocks"].sum() * 0.25)}
                else:
                    r = run(sc, pol, record_days=[])
                    h, m = r.homes, run_metrics(r)
                rel[pol] = _dt_reliability(h, m)
            equipped = dt_id in EQUIPPED
            if not equipped:
                # no SAANJH gateway on this DT: it runs today's practice, so its "saanjh" case is its
                # baseline. The simulated SAANJH figure is kept only as a labelled what-if.
                rel = {"baseline": rel["baseline"], "saanjh": dict(rel["baseline"]),
                       "saanjh_if_equipped": rel["saanjh"]}
            roll.append({"dt_id": dt_id, "feeder_11kv": FEEDER_OF.get(dt_id, meta["feeder_11kv"]),
                         "subdivision": meta["subdivision"], "equipped": equipped,
                         "scenario": scenario, "seed": seed, "basis": basis, "homes": sc.fleet.n, **rel})
            day = next(i for i, d in enumerate(sc.dates) if str(d) == featured_date)
            df = build_series(scenario, seed, sc)
            q = np.maximum(SeasonalNaive().forecast(df, day), 0)
            solar = df["solar"].to_numpy()[day * 96:(day + 1) * 96]
            dq = deficit_quantiles(sc.alloc, q, solar, float(df["cloudiness"].iloc[day * 96]), seed=seed, day=day)
            mix = cfg["scenarios"][scenario]["segment_mix"]
            rows.append({
                "dt_id": dt_id, "name": f"{dt_id}, 100 kVA", "location_label": meta["location_label"],
                "homes": sc.fleet.n, "rating_kva": float(cfg["scenarios"][scenario]["transformer_kva"]),
                "segment_mix": ", ".join(f"{SEG[k]} {int(v * 100)}%" for k, v in mix.items()),
                "risk_p90_kwh": r1(dq["window_kwh_q"][0.9]), "risk_p50_kwh": r1(dq["window_kwh_q"][0.5]),
                "p_any": round(dq["p_any_deficit"], 2), "forecast_p50": [r1(x) for x in q[1][::4]],
                "drillable": seed == 0, "feeder_11kv": FEEDER_OF.get(dt_id, meta["feeder_11kv"]),
                "feeder_synthetic": True, "subdivision": meta["subdivision"],
                "equipped": equipped,
                # outage hours per home (off supply incl. meter lockout and trip minutes) in this DT's own
                # simulated year under the policy it actually runs: SAANJH where equipped, baseline otherwise
                "outage_hours_year": r1(rel["saanjh"]["outage_hours_per_home"]),
                "outage_case": "saanjh" if equipped else "baseline (no SAANJH gateway)",
                "outage_basis": basis,
                "saidi_min_year": r1(rel["saanjh"]["saidi_min"]),
                "outage_hours_year_if_equipped": (None if equipped else
                                                  r1(rel["saanjh_if_equipped"]["outage_hours_per_home"])),
                "outage_hours_year_mean": r1(ann[scenario]["saanjh"]["outage_hours_per_home"]["mean"]),
                "outage_hours_year_mean_basis": MEAN30,
            })
    with open(os.path.join(OUT, "fleet.json"), "w", encoding="utf-8") as fh:
        json.dump({"date": featured_date, "label": LABEL, "regime": "dt_allocation",
                   "basis": {"risk": "seed-specific day-ahead forecast", "outage_hours_year": "outage_basis per row",
                             "outage_hours_year_mean": MEAN30},
                   "note": ("outage_hours_year is the DT's own simulated year under the policy it runs (the drillable, "
                            "equipped DTs: SAANJH in the seed-0 replay, the same year as their Reports page, where "
                            "SAIDI / 60 equals it; DTs without a SAANJH gateway (equipped=false): baseline, with "
                            "outage_hours_year_if_equipped as a what-if); outage_hours_year_mean is the SAANJH "
                            "30-seed mean for that scenario type. " + EQUIPPED_NOTE),
                   "rows": rows}, fh, indent=1)
    export_rollup(roll)


def main():
    os.makedirs(OUT, exist_ok=True)
    e, _ = load_inputs()
    rate = household_compensation(e, load_config())["rate_per_kwh"]
    dts, all_events = [], []
    for scenario, meta_dt in DTS.items():
        dt, events = export_dt(scenario, meta_dt, rate)
        dts.append(dt)
        all_events += events
        print(f"{dt['id']}: {len(events)} events")
    with open(os.path.join(OUT, "dts.json"), "w", encoding="utf-8") as fh:
        json.dump(dts, fh, indent=1)
    with open(os.path.join(OUT, "dt_DT-0423", "days.json"), encoding="utf-8") as fh:
        featured = next(d["date"] for d in json.load(fh) if d["featured"])
    export_fleet(featured)
    sample_ev = max((ev for ev in all_events if ev["dt_id"] == "DT-0423"), key=lambda ev: ev["peak_gap_kw"] or 0)
    with open(os.path.join(OUT, "protocol_samples.json"), "w", encoding="utf-8") as fh:
        json.dump(protocol_samples(sample_ev), fh, indent=1)
    with open(os.path.join(RES, "results.json"), encoding="utf-8") as fh:
        res = json.load(fh)
    econ = res.get("economics", {}).get("scenarios", {})
    e_vals, _ = load_inputs()
    meta = {"label": LABEL, "generated_from": "simulation/results/results.json",
            "regime": "dt_allocation", "regime_note": REGIME_NOTE,
            "basis": {"annual": MEAN30, "economics": MEAN30, "sensitivity": "mean_10_seeds",
                      "regime_comparison.dt_allocation": MEAN30,
                      "regime_comparison.feeder_opening": "mean_10_seeds",
                      "replay (dt_*/ days, events, event_households, households, reports.months, "
                      "reports.reliability_indices)": SEED0, "rollup.json": "single simulated year per DT"},
            "household_compensation_month_rs": {
                d["id"]: (econ.get(sc_name, {}).get("reliability_only", {}).get("household", {})
                          .get("household_compensation_month_rs")) for sc_name, d in zip(DTS, dts)},
            "household_compensation_note": ("mean monthly band and meter-trip compensation per home that was capped or "
                                            "tripped at least once (30-seed mean, base case); [ASSUMPTION] Rs "
                                            f"{e_vals['operations']['band_compensation_per_home_hour']:g} per capped "
                                            f"hour and Rs {e_vals['operations']['meter_trip_compensation_per_trip']:g} "
                                            "per trip"),
            "operator_honorarium_per_enrolment_rs": e_vals["operations"].get("operator_honorarium_per_enrolment"),
            "operator_fee_per_month_rs": e_vals["operations"]["local_operator_fee_per_month"],
            "operator_note": "[ASSUMPTION] config/economics.yaml operations; no benchmark",
            "regime_comparison": {d["id"]: regime_comparison(sc) for sc, d in zip(DTS, dts)},
            "dt_limits": {d["id"]: {k: d[k] for k in ("battery_usable_kwh", "battery_power_kw",
                                                       "dispatch_loading_limit_pct", "cea_monitor_pct",
                                                       "cea_augment_pct")} for d in dts},
            "pypsa_validation": res.get("pypsa_validation"),
            "annual": res.get("annual"), "economics": res.get("economics"),
            "forecast": {k: v for k, v in res.get("forecast", {}).items() if k != "label"},
            "sensitivity": res.get("sensitivity"),
            "compensation_rate_per_kwh": rate}
    with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    if os.path.isdir(os.path.join(ROOT, "ui")):
        if os.path.exists(UI_DATA):
            shutil.rmtree(UI_DATA)
        shutil.copytree(OUT, UI_DATA)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
