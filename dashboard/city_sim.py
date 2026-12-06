"""Physics-grounded 24-hour City Grid Distribution Simulation for SAANJH.

Models a 33/11 kV Grid Substation (GSS-04) feeding 3 x 11 kV primary feeders
and 6 distribution transformers (DTs) across peri-urban, mixed urban, and
clinic/commercial wards over 96 x 15-minute blocks.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go


@dataclass(frozen=True)
class CityDT:
    dt_id: str
    feeder: str
    ward: str
    segment: str
    rating_kva: int
    homes: int
    bess_kwh: int
    bess_kw: int
    pv_kwp: int
    lora_nodes: int
    x: float
    y: float
    r_ohm: float = 0.28


CITY_DTS: tuple[CityDT, ...] = (
    CityDT("DT-0423", "F1 · Peri-Urban North", "Ward 14 · Jankipuram Ext", "Peri-urban low-income", 100, 250, 100, 40, 12, 22, 1.8, 4.2, 0.34),
    CityDT("DT-0192", "F1 · Peri-Urban North", "Ward 15 · Bhitauli", "Peri-urban (no BESS)", 63, 140, 0, 0, 4, 8, 1.8, 1.6, 0.42),
    CityDT("DT-0817", "F2 · Mixed Urban Central", "Ward 07 · Gomti Nagar", "Mixed urban residential", 100, 200, 100, 40, 45, 36, 5.0, 4.2, 0.24),
    CityDT("DT-0511", "F2 · Mixed Urban Central", "Ward 09 · Indira Nagar", "Middle-income residential", 100, 210, 50, 25, 20, 24, 5.0, 1.6, 0.26),
    CityDT("DT-0634", "F3 · Clinic & Commercial", "Ward 03 · Mahanagar PHC", "Clinic + apartments", 250, 380, 150, 60, 65, 40, 8.2, 4.2, 0.16),
    CityDT("DT-0709", "F3 · Clinic & Commercial", "Ward 04 · Aliganj Market", "Mixed commercial + homes", 100, 180, 100, 40, 18, 20, 8.2, 1.6, 0.25),
)

SCENARIOS = {
    "normal": ("Normal Clear Day", 1.00, 1.00, False),
    "deficit": ("Evening 11 kV Deficit (-28% allocation, 18:00–22:00)", 1.04, 0.72, True),
    "heatwave": ("Peak Summer Heatwave (44 °C, +22% load & deficit)", 1.22, 0.70, True),
}


def _block_label(t: int) -> str:
    mins = t * 15
    return f"{mins // 60:02d}:{mins % 60:02d}"


def _diurnal_factor(t: int, segment: str) -> float:
    h = t / 4.0
    morning = 0.26 * math.exp(-((h - 8.2) / 1.9) ** 2)
    evening = 0.52 * math.exp(-((h - 20.3) / 2.2) ** 2)
    afternoon = 0.16 * math.exp(-((h - 14.5) / 2.6) ** 2)
    base = 0.34 if "Clinic" in segment else 0.26
    return base + morning + evening + afternoon


def _pv_factor(t: int) -> float:
    h = t / 4.0
    if h < 6.0 or h > 18.25:
        return 0.0
    return math.sin(math.pi * (h - 6.0) / 12.25) ** 1.35


def simulate_city(scenario_key: str, mode: str) -> pd.DataFrame:
    """Return 96-block x 6-DT engineering simulation dataframe."""
    _, load_mult, alloc_ratio, has_deficit = SCENARIOS[scenario_key]
    rows: list[dict] = []

    for dt in CITY_DTS:
        soc = 88.0 if dt.bess_kwh > 0 else 0.0
        inv_pool_kwh = dt.lora_nodes * 0.43  # 1.8 kWh * 30% above 70% floor * 80% RTE
        rating_kw = dt.rating_kva * 0.95

        for t in range(96):
            in_deficit = has_deficit and (72 <= t < 88)  # 18:00–22:00 IST
            if scenario_key == "heatwave" and has_deficit:
                in_deficit = 72 <= t < 90  # 18:00–22:30 IST

            raw_demand = rating_kw * 1.08 * _diurnal_factor(t, dt.segment) * load_mult
            pv_kw = dt.pv_kwp * 0.82 * _pv_factor(t)
            net_before_ctrl = max(4.0, raw_demand - pv_kw)

            # Midday solar charging for community BESS
            bess_kw = 0.0
            if dt.bess_kwh > 0 and not in_deficit and 36 <= t < 62 and soc < 92.0:
                chg = min(dt.bess_kw * 0.55, (92.0 - soc) / 100.0 * dt.bess_kwh * 4.0)
                bess_kw = -chg
                soc = min(92.0, soc + (chg * 0.25 / dt.bess_kwh) * 100.0)

            alloc_kw = rating_kw * alloc_ratio if in_deficit else rating_kw * 1.35
            gap_kw = max(0.0, net_before_ctrl - alloc_kw)

            homes_banded = 0
            homes_shed = 0
            lora_kw = 0.0
            band_w = 0

            if mode == "baseline":
                # Rotational feeder/DT shedding: whole blocks dropped when gap > 0
                if gap_kw > 0.5:
                    shed_frac = min(1.0, gap_kw / max(net_before_ctrl, 1.0) * 1.15)
                    homes_shed = int(round(dt.homes * shed_frac))
                    served_kw = max(0.0, net_before_ctrl * (1.0 - shed_frac))
                else:
                    served_kw = net_before_ctrl
                status = "SHED" if homes_shed > 0 else ("HIGH" if served_kw > rating_kw * 0.9 else "OK")
            else:
                # SAANJH: BESS + LoRa P2P (>70% SoC) + Smart Meter Essential Bands (1000->750->500 W)
                rem_gap = gap_kw
                if rem_gap > 0.2 and dt.bess_kwh > 0 and soc > 12.0:
                    max_dis = min(float(dt.bess_kw), (soc - 12.0) / 100.0 * dt.bess_kwh * 4.0)
                    bess_kw = min(rem_gap, max_dis)
                    soc = max(12.0, soc - (bess_kw * 0.25 / dt.bess_kwh) * 100.0)
                    rem_gap -= bess_kw

                if rem_gap > 0.2 and inv_pool_kwh > 0.05:
                    lora_kw = min(rem_gap * 0.45, dt.lora_nodes * 0.35, inv_pool_kwh * 4.0)
                    inv_pool_kwh = max(0.0, inv_pool_kwh - lora_kw * 0.25)
                    rem_gap -= lora_kw

                if rem_gap > 0.2:
                    # Apply essential bands across non-critical homes
                    band_w = 500 if rem_gap > rating_kw * 0.16 else (750 if rem_gap > rating_kw * 0.08 else 1000)
                    band_curtail_kw = min(rem_gap, dt.homes * (0.24 if band_w == 500 else 0.16))
                    homes_banded = min(dt.homes, int(round(dt.homes * min(1.0, band_curtail_kw / max(1.0, dt.homes * 0.22)))))
                    rem_gap = max(0.0, rem_gap - band_curtail_kw)

                if rem_gap > 1.5:
                    homes_shed = min(dt.homes - homes_banded, int(round(rem_gap / 0.45)))
                served_kw = max(0.0, net_before_ctrl - bess_kw - lora_kw - (gap_kw - rem_gap - bess_kw - lora_kw))
                if in_deficit:
                    served_kw = min(alloc_kw, net_before_ctrl - bess_kw - lora_kw)

                status = "SHED" if homes_shed > 0 else ("BANDED" if homes_banded > 0 else ("HIGH" if served_kw > rating_kw * 0.9 else "OK"))

            loading_pct = (served_kw / rating_kw) * 100.0
            v_drop = (served_kw / max(rating_kw, 1.0)) * dt.r_ohm * 22.0
            tail_v = 232.0 - v_drop if homes_shed < dt.homes else 0.0
            homes_ok = max(0, dt.homes - homes_banded - homes_shed)

            rows.append({
                "t": t,
                "time": _block_label(t),
                "dt_id": dt.dt_id,
                "feeder": dt.feeder,
                "ward": dt.ward,
                "segment": dt.segment,
                "rating_kva": dt.rating_kva,
                "homes": dt.homes,
                "x": dt.x,
                "y": dt.y,
                "demand_kw": round(raw_demand, 2),
                "pv_kw": round(pv_kw, 2),
                "net_kw": round(served_kw, 2),
                "alloc_kw": round(alloc_kw, 2) if in_deficit else None,
                "bess_kw": round(bess_kw, 2),
                "bess_soc_pct": round(soc, 1),
                "lora_kw": round(lora_kw, 2),
                "loading_pct": round(loading_pct, 1),
                "tail_voltage_v": round(tail_v, 1),
                "homes_ok": homes_ok,
                "homes_banded": homes_banded,
                "homes_shed": homes_shed,
                "band_w": band_w,
                "status": status,
                "in_deficit": in_deficit,
            })

    return pd.DataFrame(rows)


def build_city_map(snapshot: pd.DataFrame, selected_dt: str) -> go.Figure:
    """Render an engineering-grade SCADA/GIS city feeder schematic."""
    fig = go.Figure()

    # Subtle architectural ward grid (cadastre lines)
    for gx in [0.6, 3.4, 6.6, 9.6]:
        fig.add_shape(type="line", x0=gx, y0=0.4, x1=gx, y1=5.4,
                      line=dict(color="rgba(148,163,184,0.14)", width=1, dash="dot"))
    for gy in [0.4, 2.9, 5.4]:
        fig.add_shape(type="line", x0=0.6, y0=gy, x1=9.6, y1=gy,
                      line=dict(color="rgba(148,163,184,0.14)", width=1, dash="dot"))

    # 33/11 kV Substation Busbar at top
    sub_x, sub_y = 5.0, 6.0
    fig.add_shape(type="line", x0=1.8, y0=5.35, x1=8.2, y1=5.35,
                  line=dict(color="#94A3B8", width=4))
    fig.add_shape(type="line", x0=sub_x, y0=sub_y, x1=sub_x, y1=5.35,
                  line=dict(color="#E2E8F0", width=2.5))

    # 11 kV Feeder trunks from busbar to DTs
    status_color = {"OK": "#3DCD58", "HIGH": "#F2A900", "BANDED": "#F2A900", "SHED": "#D64545"}
    for feeder_x in (1.8, 5.0, 8.2):
        fig.add_shape(type="line", x0=feeder_x, y0=5.35, x1=feeder_x, y1=1.6,
                      line=dict(color="#64748B", width=2))

    # Substation marker
    total_kw = snapshot["net_kw"].sum()
    fig.add_trace(go.Scatter(
        x=[sub_x], y=[sub_y],
        mode="markers+text",
        marker=dict(symbol="square", size=22, color="#1E293B", line=dict(color="#E2E8F0", width=2)),
        text=[f"GSS-04 · 33/11 kV ({total_kw:.0f} kW)"],
        textposition="top center",
        textfont=dict(size=12, color="#E2E8F0"),
        hoverinfo="skip",
        showlegend=False,
    ))

    # Feeder labels
    for fx, flabel in ((1.8, "F1 · Peri-Urban"), (5.0, "F2 · Mixed Urban"), (8.2, "F3 · Clinic & Comm.")):
        fig.add_annotation(x=fx, y=5.55, text=flabel, showarrow=False,
                           font=dict(size=11, color="#94A3B8"))

    # DT nodes
    colors = [status_color.get(s, "#3DCD58") for s in snapshot["status"]]
    sizes = [28 if dt_id == selected_dt else 22 for dt_id in snapshot["dt_id"]]
    line_widths = [3 if dt_id == selected_dt else 1.5 for dt_id in snapshot["dt_id"]]

    labels = [
        f"<b>{r.dt_id}</b> ({r.rating_kva} kVA)<br>"
        f"{r.loading_pct:.0f}% · {r.tail_voltage_v:.0f} V<br>"
        f"Band: {r.homes_banded} | Off: {r.homes_shed}"
        for r in snapshot.itertuples()
    ]
    hovers = [
        f"<b>{r.dt_id} — {r.ward}</b><br>"
        f"Status: {r.status}<br>"
        f"Net load: {r.net_kw:.1f} kW ({r.loading_pct:.1f}%)<br>"
        f"Tail voltage: {r.tail_voltage_v:.1f} V<br>"
        f"BESS: {r.bess_soc_pct:.0f}% ({r.bess_kw:+.1f} kW)<br>"
        f"LoRa P2P: {r.lora_kw:.1f} kW<br>"
        f"Homes OK / Banded / Off: {r.homes_ok} / {r.homes_banded} / {r.homes_shed}"
        for r in snapshot.itertuples()
    ]

    fig.add_trace(go.Scatter(
        x=snapshot["x"], y=snapshot["y"],
        mode="markers+text",
        marker=dict(symbol="hexagon", size=sizes, color=colors,
                    line=dict(color="#F8FAFC", width=line_widths)),
        text=labels,
        textposition="middle right",
        textfont=dict(size=11, color="#E2E8F0"),
        hovertext=hovers,
        hoverinfo="text",
        showlegend=False,
    ))

    fig.update_layout(
        template="plotly_dark",
        height=440,
        margin=dict(l=10, r=10, t=24, b=10),
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(range=[0.4, 10.6], showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(range=[0.5, 6.7], showgrid=False, zeroline=False, showticklabels=False),
        title="Sub-division 4 — 33/11 kV Feeder & DT Topology (hover any DT for telemetry)",
    )
    return fig
