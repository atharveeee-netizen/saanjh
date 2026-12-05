"""Simplified tail-end voltage model used by the year-long engine.

Linear voltage-drop approximation for the lumped, balanced three-phase LT feeder in
config/saanjh.yaml (electrical.lt_feeder):

    dV_phase = (P * R + Q * X) / (3 * V_phase),   Q = P * tan(acos(pf))

with P the DT net load (negative = export, voltage rise). It is checked against a full
AC power flow (PyPSA) on the exported replay days by simulation/validators/pypsa_validator.py.
"""
import numpy as np


def linear_tail_voltage(net_kw, cfg):
    elec = cfg["electrical"]
    v = elec["voltage_nominal_v"]
    line = elec["lt_feeder"]
    p_w = np.asarray(net_kw, dtype=float) * 1000.0
    q_var = p_w * np.tan(np.arccos(elec["power_factor"]))
    return v - (p_w * line["r_ohm"] + q_var * line["x_ohm"]) / (3 * v)
