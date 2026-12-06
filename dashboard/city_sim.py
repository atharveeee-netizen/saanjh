"""Illustrative 24-hour City Grid model for SAANJH (not the validated engine).

A sub-division with one 33/11 kV substation, three 11 kV feeders and six
distribution transformers (DTs), stepped over 96 fifteen-minute blocks. The
layout is synthetic: the ward names are real Lucknow localities used as
placeholders, and every transformer, home and load is invented. The validated
results come from ``simulation/`` (see ``results.json``); this model only
shows the mechanism at city scale.

Parameters live in ``config/city_grid.json``, which the TypeScript copy of the
model (``ui/src/console/citySim.ts``) reads too. ``tests/test_city_sim.py``
checks both copies against the golden file written by ``--golden``:

    python -m dashboard.city_sim --golden ui/e2e/fixtures/city_sim_golden.json

Model, per DT and block:
- demand = homes x kW per home x a diurnal shape (scales with the number of
  homes, not only the rating), less rooftop PV;
- shortfall scenarios with the 11 kV feeder kept on (regime A) cut each DT's
  supply by a share of its own demand;
- baseline: whole LT feeders are switched off in rotation until the cut is met;
- SAANJH: community battery, then spare inverter energy above the 70% reserve,
  then the essential band, then per-home disconnection for what is left;
- "11 kV feeder opened" (regime B, today's practice): the DT is dead, the
  battery must not island, so SAANJH and the baseline are identical.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

PARAMS_PATH = Path(__file__).resolve().parent.parent / "config" / "city_grid.json"
PARAMS = json.loads(PARAMS_PATH.read_text(encoding="utf-8"))

ILLUSTRATIVE_NOTE = "Illustrative model, synthetic layout: not the validated simulation engine."


@dataclass(frozen=True)
class CityDT:
    dt_id: str
    feeder: str
    ward: str
    segment: str
    rating_kva: float
    homes: int
    kw_per_home: float
    lt_feeders: int
    bess_kwh: float
    bess_kw: float
    pv_kwp: float
    lora_nodes: int
    r_ohm: float
    commercial: bool
    x: float
    y: float


CITY_DTS: tuple[CityDT, ...] = tuple(
    CityDT(d["id"], d["feeder"], d["ward"], d["segment"], d["rating_kva"], d["homes"], d["kw_per_home"],
           d["lt_feeders"], d["bess_kwh"], d["bess_kw"], d["pv_kwp"], d["lora_nodes"], d["r_ohm"],
           d["commercial"], d["map_x"], d["map_y"])
    for d in PARAMS["dts"]
)

# key -> (label, load multiplier, cut share, feeder opened)
SCENARIOS = {k: (v["label"], v["load_mult"], v["cut"], v["feeder_open"]) for k, v in PARAMS["scenarios"].items()}
MODES = ("saanjh", "baseline")
STEPS = int(PARAMS["steps_per_day"])
RESERVE_SOC_PCT = 12.0  # community battery floor in the model
BAND_SHARE = {500: 0.55, 750: 0.4, 1000: 0.25}  # share of a banded home's load the band removes


def _block_label(t: int) -> str:
    mins = t * 15
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _diurnal_factor(t: int, commercial: bool) -> float:
    h = t / 4.0
    morning = 0.26 * math.exp(-(((h - 8.2) / 1.9) ** 2))
    evening = 0.52 * math.exp(-(((h - 20.3) / 2.2) ** 2))
    afternoon = 0.16 * math.exp(-(((h - 14.5) / 2.6) ** 2))
    base = 0.34 if commercial else 0.26
    return base + morning + evening + afternoon


def _pv_factor(t: int) -> float:
    h = t / 4.0
    if h < 6.0 or h > 18.25:
        return 0.0
    return math.sin(math.pi * (h - 6.0) / 12.25) ** 1.35


def _lt_sizes(homes: int, lt: int) -> list[int]:
    """Homes per LT feeder, largest first."""
    base, extra = divmod(homes, lt)
    return [base + (1 if i < extra else 0) for i in range(lt)]


def _simulate_dt(d: dict, scenario: dict, mode: str) -> list[dict]:
    """One DT over the day. ``d`` and ``scenario`` are entries of config/city_grid.json."""
    pf, peak = float(PARAMS["rating_pf"]), float(PARAMS["peak_diurnal"])
    rating_kw = d["rating_kva"] * pf
    saanjh = mode == "saanjh"
    has_bess = saanjh and d["bess_kwh"] > 0
    soc = 88.0 if has_bess else 0.0
    pool_kwh = d["lora_nodes"] * 0.43 if saanjh else 0.0  # spare inverter energy above the 70% reserve
    lt_sizes = _lt_sizes(d["homes"], d["lt_feeders"])
    out = []
    for t in range(STEPS):
        in_short = scenario["from"] <= t < scenario["to"]
        demand = d["homes"] * d["kw_per_home"] * _diurnal_factor(t, d["commercial"]) / peak * scenario["load_mult"]
        pv = d["pv_kwp"] * 0.82 * _pv_factor(t)
        net = max(4.0, demand - pv)
        bess = lora = curtail = 0.0
        banded = shed = band_w = 0
        alloc = None

        if has_bess and not in_short and 36 <= t < 62 and soc < 92.0:
            chg = min(d["bess_kw"] * 0.55, (92.0 - soc) / 100.0 * d["bess_kwh"] * 4.0)
            bess = -chg
            soc = min(92.0, soc + chg * 0.25 / d["bess_kwh"] * 100.0)

        if in_short and scenario["feeder_open"]:
            # Regime B: the 11 kV feeder is open, the DT is dead, the battery is locked out (no islanding).
            shed, served, status = d["homes"], 0.0, "FEEDER OPEN"
        else:
            gap = 0.0
            if in_short:
                alloc = net * (1.0 - scenario["cut"])
                gap = net - alloc
            home_kw = net / d["homes"]
            if not saanjh:
                n = 0
                if gap > 1e-9:
                    n = min(d["lt_feeders"], math.ceil(gap / (net / d["lt_feeders"]) - 1e-9))
                shed = sum(lt_sizes[:n])
                served = net * (1.0 - n / d["lt_feeders"])
            else:
                rem = gap
                if rem > 0.2 and has_bess and soc > RESERVE_SOC_PCT:
                    bess = min(rem, d["bess_kw"], (soc - RESERVE_SOC_PCT) / 100.0 * d["bess_kwh"] * 4.0)
                    soc = max(RESERVE_SOC_PCT, soc - bess * 0.25 / d["bess_kwh"] * 100.0)
                    rem -= bess
                if rem > 0.2 and pool_kwh > 0.05:
                    lora = min(rem * 0.45, d["lora_nodes"] * 0.35, pool_kwh * 4.0)
                    pool_kwh = max(0.0, pool_kwh - lora * 0.25)
                    rem -= lora
                if rem > 0.2:
                    band_w = 500 if rem > rating_kw * 0.16 else (750 if rem > rating_kw * 0.08 else 1000)
                    per_home = home_kw * BAND_SHARE[band_w]
                    banded = min(d["homes"], math.ceil(rem / per_home - 1e-9))
                    curtail = min(rem, banded * per_home)
                    rem -= curtail
                if rem > 0.2:
                    shed = min(d["homes"] - banded, math.ceil(rem / home_kw - 1e-9))
                served = max(0.0, net - max(bess, 0.0) - lora - curtail - shed * home_kw)
            status = ("SHED" if shed > 0 else "BANDED" if banded > 0
                      else "HIGH" if served > rating_kw * 0.9 else "OK")

        out.append({
            "t": t, "demand_kw": demand, "pv_kw": pv, "net_kw": served, "alloc_kw": alloc,
            "bess_kw": bess, "bess_soc_pct": soc, "lora_kw": lora,
            "loading_pct": served / rating_kw * 100.0,
            "tail_voltage_v": 0.0 if shed >= d["homes"] else 232.0 - served / rating_kw * d["r_ohm"] * 22.0,
            "homes_ok": d["homes"] - banded - shed, "homes_banded": banded, "homes_shed": shed,
            "band_w": band_w, "status": status, "in_deficit": in_short,
        })
    return out


def simulate_city(scenario_key: str, mode: str) -> pd.DataFrame:
    """96 blocks x 6 DTs for one scenario and mode ("saanjh" or "baseline")."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    scenario = PARAMS["scenarios"][scenario_key]
    rows: list[dict] = []
    for d, dt in zip(PARAMS["dts"], CITY_DTS):
        for r in _simulate_dt(d, scenario, mode):
            rows.append({
                "t": r["t"], "time": _block_label(r["t"]), "dt_id": dt.dt_id, "feeder": dt.feeder,
                "ward": dt.ward, "segment": dt.segment, "rating_kva": dt.rating_kva, "homes": dt.homes,
                "x": dt.x, "y": dt.y,
                "demand_kw": round(r["demand_kw"], 2), "pv_kw": round(r["pv_kw"], 2),
                "net_kw": round(r["net_kw"], 2),
                "alloc_kw": None if r["alloc_kw"] is None else round(r["alloc_kw"], 2),
                "bess_kw": round(r["bess_kw"], 2), "bess_soc_pct": round(r["bess_soc_pct"], 1),
                "lora_kw": round(r["lora_kw"], 2), "loading_pct": round(r["loading_pct"], 1),
                "tail_voltage_v": round(r["tail_voltage_v"], 1),
                "homes_ok": r["homes_ok"], "homes_banded": r["homes_banded"], "homes_shed": r["homes_shed"],
                "band_w": r["band_w"], "status": r["status"], "in_deficit": r["in_deficit"],
            })
    return pd.DataFrame(rows)


GOLDEN_FIELDS = ("net_kw", "bess_soc_pct", "homes_ok", "homes_banded", "homes_shed", "status")
GOLDEN_STEP = 3


def golden() -> dict:
    """Every scenario x mode x DT, every third block: the parity fixture for the TypeScript copy."""
    out: dict = {"step": GOLDEN_STEP, "fields": list(GOLDEN_FIELDS), "runs": {}}
    for s in PARAMS["scenarios"]:
        for m in MODES:
            for d in PARAMS["dts"]:
                rows = _simulate_dt(d, PARAMS["scenarios"][s], m)[::GOLDEN_STEP]
                out["runs"][f"{s}/{m}/{d['id']}"] = {
                    f: [round(r[f], 3) if isinstance(r[f], float) else r[f] for r in rows] for f in GOLDEN_FIELDS
                }
    return out


def build_city_map(snapshot: pd.DataFrame, selected_dt: str) -> go.Figure:
    """Schematic of the illustrative feeder and DT layout (synthetic)."""
    fig = go.Figure()

    for gx in [0.6, 3.4, 6.6, 9.6]:
        fig.add_shape(type="line", x0=gx, y0=0.4, x1=gx, y1=5.4,
                      line=dict(color="rgba(148,163,184,0.14)", width=1, dash="dot"))
    for gy in [0.4, 2.9, 5.4]:
        fig.add_shape(type="line", x0=0.6, y0=gy, x1=9.6, y1=gy,
                      line=dict(color="rgba(148,163,184,0.14)", width=1, dash="dot"))

    sub_x, sub_y = 5.0, 6.0
    fig.add_shape(type="line", x0=1.8, y0=5.35, x1=8.2, y1=5.35, line=dict(color="#94A3B8", width=4))
    fig.add_shape(type="line", x0=sub_x, y0=sub_y, x1=sub_x, y1=5.35, line=dict(color="#E2E8F0", width=2.5))

    status_color = {"OK": "#3DCD58", "HIGH": "#F2A900", "BANDED": "#F2A900", "SHED": "#D64545",
                    "FEEDER OPEN": "#D64545"}
    for feeder_x in (1.8, 5.0, 8.2):
        fig.add_shape(type="line", x0=feeder_x, y0=5.35, x1=feeder_x, y1=1.6, line=dict(color="#64748B", width=2))

    total_kw = snapshot["net_kw"].sum()
    fig.add_trace(go.Scatter(
        x=[sub_x], y=[sub_y], mode="markers+text",
        marker=dict(symbol="square", size=22, color="#1E293B", line=dict(color="#E2E8F0", width=2)),
        text=[f"33/11 kV substation ({total_kw:.0f} kW)"], textposition="top center",
        textfont=dict(size=12, color="#E2E8F0"), hoverinfo="skip", showlegend=False,
    ))

    for fx, flabel in ((1.8, "F1 · Peri-urban"), (5.0, "F2 · Mixed urban"), (8.2, "F3 · Clinic and shops")):
        fig.add_annotation(x=fx, y=5.55, text=flabel, showarrow=False, font=dict(size=11, color="#94A3B8"))

    colors = [status_color.get(s, "#3DCD58") for s in snapshot["status"]]
    sizes = [28 if dt_id == selected_dt else 22 for dt_id in snapshot["dt_id"]]
    line_widths = [3 if dt_id == selected_dt else 1.5 for dt_id in snapshot["dt_id"]]
    labels = [
        f"<b>{r.dt_id}</b> ({r.rating_kva:.0f} kVA)<br>{r.loading_pct:.0f}% · {r.tail_voltage_v:.0f} V<br>"
        f"Band: {r.homes_banded} | Off: {r.homes_shed}"
        for r in snapshot.itertuples()
    ]
    hovers = [
        f"<b>{r.dt_id} — {r.ward}</b><br>Status: {r.status}<br>Net load: {r.net_kw:.1f} kW ({r.loading_pct:.1f}%)<br>"
        f"Tail voltage (illustrative): {r.tail_voltage_v:.1f} V<br>Battery: {r.bess_soc_pct:.0f}% ({r.bess_kw:+.1f} kW)<br>"
        f"Inverter sharing: {r.lora_kw:.1f} kW<br>Homes full / band / off: {r.homes_ok} / {r.homes_banded} / {r.homes_shed}"
        for r in snapshot.itertuples()
    ]
    fig.add_trace(go.Scatter(
        x=snapshot["x"], y=snapshot["y"], mode="markers+text",
        marker=dict(symbol="hexagon", size=sizes, color=colors, line=dict(color="#F8FAFC", width=line_widths)),
        text=labels, textposition="middle right", textfont=dict(size=11, color="#E2E8F0"),
        hovertext=hovers, hoverinfo="text", showlegend=False,
    ))
    fig.update_layout(
        template="plotly_dark", height=440, margin=dict(l=10, r=10, t=24, b=10),
        plot_bgcolor="rgba(15, 23, 42, 0.55)", paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(range=[0.4, 10.6], showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(range=[0.5, 6.7], showgrid=False, zeroline=False, showticklabels=False),
        title="Illustrative model, synthetic layout: 3 feeders, 6 transformers (hover a DT)",
    )
    return fig


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "--golden":
        Path(argv[1]).write_text(json.dumps(golden(), separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"wrote {argv[1]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
