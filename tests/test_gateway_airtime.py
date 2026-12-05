"""LoRa airtime and the 1 % duty cycle of G.S.R. 853(E) Table I (fix round FR-A, item 7).

Golden airtimes are the same as firmware test/test_native/test_airtime.cpp.
"""
import re
from pathlib import Path

import pytest

from gateway import airtime as A
from gateway import protocol as P
from gateway import service

FW = Path(__file__).resolve().parents[1] / "firmware" / "rak4631_node"


def test_semtech_reference_values():
    assert A.lora_airtime_ms(10, sf=7) == pytest.approx(41.216)
    assert A.lora_airtime_ms(51, sf=12) == pytest.approx(2465.792)   # LDRO on


def test_frame_lengths_and_airtimes_match_the_codec():
    k = P.DEV_KEY
    assert len(P.encode_telemetry(P.Telemetry(101, 1, 1, 1, 1, 1, 1), key=k)) == A.TELEMETRY_LEN == 23
    assert len(P.encode_command(P.Command(101, 1, 1, 1, 1), key=k)) == A.COMMAND_LEN == 21
    assert len(P.encode_ack(P.Ack(101, 1, 1, 0, 1), key=k)) == A.ACK_LEN == 18
    assert A.TELEMETRY_AIRTIME_MS == pytest.approx(205.824)
    assert A.COMMAND_AIRTIME_MS == pytest.approx(185.344)
    assert A.ACK_AIRTIME_MS == pytest.approx(185.344)


def test_node_budget_with_keepalive_acks_is_under_one_percent():
    cfg = (FW / "include" / "config.h").read_text()
    period_ms = int(re.search(r"#define SAANJH_TELEMETRY_MS (\d+)UL", cfg).group(1))
    assert period_ms / 1000 == service.TELEMETRY_S == 60
    worst = (A.duty_pct(A.TELEMETRY_AIRTIME_MS, service.TELEMETRY_S)
             + A.duty_pct(A.ACK_AIRTIME_MS, service.KEEPALIVE_S))
    assert worst < A.DUTY_BUDGET_PCT < A.DUTY_LIMIT_PCT == 1.0
    # The old 10 s period was ~2 % on its own.
    assert A.duty_pct(A.TELEMETRY_AIRTIME_MS, 10) > 2.0


def test_gateway_keepalive_cadence_respects_its_budget():
    for n in range(1, 6):
        interval = A.keepalive_interval_s(n, service.KEEPALIVE_S)
        assert interval >= service.KEEPALIVE_S
        assert n * A.duty_pct(A.COMMAND_AIRTIME_MS, interval) <= A.DUTY_BUDGET_PCT + 1e-9
    # Up to 4 active nodes keep one lost keepalive inside the 180 s node heartbeat.
    assert A.keepalive_interval_s(4, service.KEEPALIVE_S) <= service.NODE_TIMEOUT_S / 2
    assert A.keepalive_interval_s(5, service.KEEPALIVE_S) > service.NODE_TIMEOUT_S / 2


def test_duty_budget_defers_non_urgent_frames():
    d = A.DutyCycleBudget(pct=1.0, cap_ms=500.0, now_s=0.0)
    assert d.try_send(0.0, 200.0) and d.try_send(0.0, 200.0)
    assert not d.try_send(0.0, 200.0) and d.deferred == 1
    assert d.can_send(10.0, 200.0)                      # +100 ms of credit after 10 s
    for _ in range(3):
        d.record(10.0, 200.0)                            # urgent frames go into debt
    assert not d.can_send(20.0, 200.0) and d.can_send(70.0, 200.0)


def test_duty_budget_hour_stays_under_limit():
    d = A.DutyCycleBudget(now_s=0.0)
    used, next_tel, next_ack = 0.0, 0.0, 0.0
    t = 0.0
    while t < 3600.0:
        if t >= next_ack:                                # urgent ACK every 45 s
            d.record(t, A.ACK_AIRTIME_MS)
            used += A.ACK_AIRTIME_MS
            next_ack += 45.0
        if t >= next_tel:
            if d.try_send(t, A.TELEMETRY_AIRTIME_MS):
                used += A.TELEMETRY_AIRTIME_MS
                next_tel = t + 60.0
            else:
                next_tel = t + 5.0
        t += 0.1
    assert used < 36_000.0


def test_committed_replay_stays_inside_the_duty_cycle():
    import json
    s = json.loads((Path(service.DATA_DIR) / "replay_summary.json").read_text())
    assert s["telemetry_period_s"] == 60.0
    assert s["node_duty_cycle_pct_max"] < 1.0
    assert s["gateway_duty_cycle_pct"] < 1.0
