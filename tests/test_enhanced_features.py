"""Tests for cryptographic authentication, conformal calibration, and 3-phase unbalance."""
import numpy as np
import pytest

from ai_forecasting.models import ConformalQuantileCalibrator
from gateway.protocol import AntiReplayFilter, compute_hmac, verify_hmac
from simulation.phase_unbalance import ThreePhaseUnbalanceAnalyzer


def test_hmac_authentication_and_verification():
    secret_key = b"SAANJH_SCHNEIDER_SECRET_KEY_2026"
    data = b"NODE_101_DISCHARGE_CMD_2700S_350W"

    token = compute_hmac(data, secret_key)
    assert len(token) == 4
    assert verify_hmac(data, secret_key, token) is True

    tampered_data = b"NODE_101_DISCHARGE_CMD_9999S_350W"
    assert verify_hmac(tampered_data, secret_key, token) is False

    wrong_key = b"WRONG_KEY"
    assert verify_hmac(data, wrong_key, token) is False


def test_anti_replay_filter():
    rf = AntiReplayFilter(window_size=32)

    assert rf.check_and_update(1) is True

    assert rf.check_and_update(1) is False

    assert rf.check_and_update(2) is True
    assert rf.check_and_update(3) is True

    assert rf.check_and_update(5) is True
    assert rf.check_and_update(4) is True
    assert rf.check_and_update(4) is False


def test_conformal_quantile_calibrator():
    calibrator = ConformalQuantileCalibrator(target_coverage=0.80)

    np.random.seed(42)
    y_true = np.random.uniform(5.0, 25.0, size=100)
    q_hist = np.zeros((3, 100))
    q_hist[0] = 10.0
    q_hist[1] = 15.0
    q_hist[2] = 20.0

    base_coverage = np.mean((y_true >= q_hist[0]) & (y_true <= q_hist[2]))
    assert base_coverage < 0.60

    q_score = calibrator.compute_adjustment(y_true, q_hist)
    assert q_score > 0.0

    test_q = np.array([10.0, 15.0, 20.0])
    adj_q = calibrator.adjust(test_q, q_score)
    assert adj_q[0] < test_q[0]
    assert adj_q[2] > test_q[2]
    assert adj_q[0] <= adj_q[1] <= adj_q[2]


def test_three_phase_unbalance_analysis():
    analyzer = ThreePhaseUnbalanceAnalyzer(dt_kva=100.0, pf=0.95)
    assert analyzer.phase_kw_rated == pytest.approx(31.6667, rel=1e-3)

    phase_loads = {
        "R": (95, 38.0),
        "Y": (80, 26.0),
        "B": (75, 25.0),
    }
    agg_kw = 38.0 + 26.0 + 25.0

    res_base = analyzer.run_case(phase_loads, policy="baseline")
    assert res_base.tripped is True
    assert res_base.blackout_homes == 250
    assert res_base.unserved_kwh_1h == pytest.approx(89.0)

    res_saanjh = analyzer.run_case(phase_loads, policy="saanjh", band_cap_w=300.0)
    assert res_saanjh.tripped is False
    assert res_saanjh.blackout_homes == 0
    assert res_saanjh.phase_states["R"].load_kw <= analyzer.phase_kw_rated
    assert res_saanjh.phase_states["Y"].load_kw == 26.0
    assert res_saanjh.phase_states["B"].load_kw == 25.0
    assert res_saanjh.unserved_kwh_1h < 15.0
