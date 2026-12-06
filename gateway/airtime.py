"""LoRa time-on-air and the duty-cycle budget (India SRD rules, G.S.R. 853(E)).

India's 2021 short-range-device exemption (G.S.R. 853(E), 10 Dec 2021, 865-868 MHz)
limits a general telemetry/telecommand device (Table I: 25 mW e.r.p.) to a 1 % duty
cycle. SAANJH nodes and the gateway both run at 14 dBm without adaptive power control,
so both are budgeted under Table I. See docs/HARDWARE.md (regulatory section).

``lora_airtime_ms`` is the Semtech formula (SX1261/2 datasheet 6.1.4, AN1200.13). The
firmware has the same function (``lora_airtime_us`` in saanjh_protocol.cpp) and the
golden values in tests/test_gateway_airtime.py are asserted on both sides.

``DutyCycleBudget`` is a token bucket: airtime credit accrues at ``pct`` % of elapsed
time up to ``cap_ms``. Non-urgent frames (periodic telemetry on the node, keepalives
on the gateway) are sent only when the credit covers them; urgent frames (ACKs,
cancels, state changes) are always sent and may take the credit negative, which then
defers later non-urgent frames. Over any window T the airtime is at most
``cap_ms + pct/100 * T`` plus urgent frames, so a 0.9 % rate and a 2 s cap stay
under 1 % over an hour.
"""
import math

from gateway.lora_driver import PREAMBLE, SF

BW_HZ = 125_000
CR_DENOM_OFFSET = 1       # coding rate 4/5 -> CR = 1 in the formula
DUTY_LIMIT_PCT = 1.0      # G.S.R. 853(E) Table I
DUTY_BUDGET_PCT = 0.9     # what SAANJH plans to (10 % margin)
DUTY_CAP_MS = 2000.0

# Frame lengths on air (protocol v2: header 6 + payload + MAC 4 + CRC 2).
TELEMETRY_LEN = 6 + 11 + 4 + 2
COMMAND_LEN = 6 + 9 + 4 + 2
ACK_LEN = 6 + 6 + 4 + 2


def lora_airtime_ms(payload_len, sf=SF, bw_hz=BW_HZ, cr=CR_DENOM_OFFSET, preamble=PREAMBLE,
                    explicit_header=True, crc=True, low_data_rate=None):
    """Time on air of one LoRa packet in milliseconds (Semtech formula)."""
    t_sym = (2 ** sf) / bw_hz * 1000.0
    if low_data_rate is None:
        low_data_rate = t_sym > 16.0          # LDRO is mandated above 16 ms symbols
    de = 1 if low_data_rate else 0
    ih = 0 if explicit_header else 1
    num = 8 * payload_len - 4 * sf + 28 + 16 * (1 if crc else 0) - 20 * ih
    n_payload = 8 + max(math.ceil(num / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preamble + 4.25) * t_sym + n_payload * t_sym


TELEMETRY_AIRTIME_MS = lora_airtime_ms(TELEMETRY_LEN)
COMMAND_AIRTIME_MS = lora_airtime_ms(COMMAND_LEN)
ACK_AIRTIME_MS = lora_airtime_ms(ACK_LEN)


def duty_pct(airtime_ms, period_s):
    return 100.0 * airtime_ms / (period_s * 1000.0)


def keepalive_interval_s(active_nodes, minimum_s, budget_pct=DUTY_BUDGET_PCT,
                         airtime_ms=COMMAND_AIRTIME_MS):
    """Gateway keepalive period that keeps ``active_nodes`` keepalives inside the budget."""
    if active_nodes <= 0:
        return minimum_s
    needed = active_nodes * airtime_ms / (budget_pct / 100.0) / 1000.0
    return max(minimum_s, needed)


class DutyCycleBudget:
    """Token-bucket airtime limiter (same rule as firmware ``DutyCycle``)."""

    def __init__(self, pct=DUTY_BUDGET_PCT, cap_ms=DUTY_CAP_MS, now_s=0.0):
        self.rate = pct / 100.0
        self.cap_ms = cap_ms
        self.credit_ms = cap_ms
        self.last_s = now_s
        self.used_ms = 0.0
        self.deferred = 0

    def _refill(self, now_s):
        if now_s > self.last_s:
            self.credit_ms = min(self.cap_ms,
                                 self.credit_ms + (now_s - self.last_s) * 1000.0 * self.rate)
            self.last_s = now_s

    def can_send(self, now_s, airtime_ms):
        self._refill(now_s)
        return self.credit_ms >= airtime_ms

    def record(self, now_s, airtime_ms):
        self._refill(now_s)
        self.credit_ms -= airtime_ms
        self.used_ms += airtime_ms

    def try_send(self, now_s, airtime_ms):
        """Non-urgent send: record and return True if the credit covers it."""
        if self.can_send(now_s, airtime_ms):
            self.record(now_s, airtime_ms)
            return True
        self.deferred += 1
        return False
