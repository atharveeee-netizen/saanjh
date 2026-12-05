"""Household node state and a replay model of the RAK4631 + relay + dummy load.

The replay model follows the firmware ``NodeController`` (firmware/rak4631_node/src/
node_controller.cpp) rule for rule: the same ACK codes, the 3600 s duration cap, the
64-entry anti-replay window, the 70 % reserve stop, the gateway-heartbeat timeout, and
the power-limit overrun stop. It is a model, not hardware: SoC here is exact, while on a
node it is an estimate from coulomb counting and an OCV curve.

The relay moves the WHOLE household load to the battery; it cannot throttle it. So the
relief a node gives is its measured load, and ``power_limit_w`` is a ceiling: if the
measured load stays above ``power_limit_w + margin`` for more than 5 s the node stops.
"""
from dataclasses import dataclass, field
from datetime import datetime
import random

from gateway.protocol import (ACK_ACCEPTED, ACK_DONE, ACK_ERROR, ACK_REFUSED_OPT_OUT,
                              ACK_REFUSED_REPLAY, ACK_REFUSED_RESERVE, AntiReplayFilter,
                              Command, F_FAULT, F_OPTED_OUT, F_RELAY_ENERGISED,
                              F_RESERVE_OK, Telemetry)

RESERVE_SOC = 70.0
MAX_DURATION_S = 3600            # SAANJH_COMMAND_MAX_DURATION_S
GATEWAY_TIMEOUT_S = 120.0        # SAANJH_GATEWAY_TIMEOUT_MS / 1000
OVER_LIMIT_HOLD_S = 5.0          # SAANJH_OVER_LIMIT_HOLD_MS / 1000
OVER_LIMIT_MARGIN_W = 50.0       # SAANJH_OVER_LIMIT_MARGIN_W
OVER_LIMIT_MARGIN_PCT = 20.0     # SAANJH_OVER_LIMIT_MARGIN_PCT
DISCHARGE_EFFICIENCY = 0.9


def power_limit_with_margin(limit_w: float) -> float:
    """Load above which a node stops (firmware ``NodeController::over_limit``)."""
    return limit_w + max(OVER_LIMIT_MARGIN_W, limit_w * OVER_LIMIT_MARGIN_PCT / 100.0)


@dataclass
class NodeState:
    node_id: int
    capacity_wh: float = 1800.0
    max_discharge_w: float = 700.0
    load_w: float = 350.0
    soc: float = 100.0
    reserve_soc: float = RESERVE_SOC
    opted_out: bool = False
    relay: bool = False
    temp_c: float = 31.0
    seq: int = 0
    command_id: int = 0
    last_command_seq: int = 0
    command_remaining_s: float = 0.0
    commanded_w: float = 0.0
    discharged_kwh: float = 0.0
    last_ack: int = ACK_DONE
    online: bool = True
    last_seen: datetime = None
    last_seq: int = None
    # None disables the heartbeat timeout (bench scripts); the replay sets 120 s.
    gateway_timeout_s: float = None
    since_contact_s: float = 0.0
    over_limit_s: float = 0.0
    fault: bool = False
    load_measured: bool = False
    # Fresh-start handshake (firmware NodeController::require_fresh_start): a node with
    # no saved seq floor refuses discharge until one authenticated command has set its
    # anti-replay window. The replay's nodes start like that (first boot).
    require_sync: bool = False
    rng: random.Random = field(default_factory=random.Random, repr=False)
    replay_filter: AntiReplayFilter = field(default_factory=AntiReplayFilter, repr=False)

    def battery_v(self) -> float:
        return 11.8 + 1.8 * max(0.0, min(100.0, self.soc)) / 100.0

    def reserve_ok(self) -> bool:
        """Same comparison as firmware ``reserve_ok``: strictly above the reserve."""
        return self.soc > self.reserve_soc + 1e-4

    def _stop(self):
        self.relay = False
        self.command_remaining_s = 0.0
        self.commanded_w = 0.0
        self.over_limit_s = 0.0

    def note_gateway_contact(self):
        self.since_contact_s = 0.0

    def apply_command(self, cmd: Command) -> int:
        """Firmware ``NodeController::apply_command``, in the same order."""
        if cmd.node_id != self.node_id:
            return ACK_ERROR
        if not self.replay_filter.check_and_update(cmd.seq):
            return ACK_REFUSED_REPLAY
        if self.require_sync:
            self.require_sync = False
            if not cmd.cancel:
                return ACK_REFUSED_REPLAY
        self.note_gateway_contact()
        if cmd.cancel:
            self._stop()
            self.command_id = cmd.command_id
            self.last_command_seq = cmd.seq
            self.last_ack = ACK_ACCEPTED
            return ACK_ACCEPTED
        if not cmd.discharge:
            return ACK_ERROR
        if self.command_id and cmd.command_id == self.command_id:
            # Keepalive / duplicate of the current command: never extends the deadline,
            # and never restarts a command that already stopped.
            return ACK_ACCEPTED if self.relay else ACK_DONE
        if self.opted_out:
            return ACK_REFUSED_OPT_OUT
        if self.fault:
            return ACK_ERROR
        if not self.reserve_ok():
            return ACK_REFUSED_RESERVE
        if cmd.duration_s == 0 or cmd.power_limit_w == 0:
            return ACK_ERROR
        self.relay = True
        self.command_id = cmd.command_id
        self.last_command_seq = cmd.seq
        self.command_remaining_s = float(min(cmd.duration_s, MAX_DURATION_S))
        self.commanded_w = float(cmd.power_limit_w)
        self.over_limit_s = 0.0
        self.last_ack = ACK_ACCEPTED
        return ACK_ACCEPTED

    def relief_w(self) -> float:
        """Grid relief while the relay is in battery mode: the whole measured load."""
        if not self.relay or self.opted_out:
            return 0.0
        return self.load_w

    def tick(self, dt_s: float, grid_available: bool = True):
        """Advance the model by ``dt_s`` seconds.

        The stop checks are the firmware ``tick()`` checks. The firmware runs them every
        loop pass (milliseconds), so a discharge step that would cross the reserve is
        split at the moment SoC reaches it and the relay opens there; SoC is never
        clamped afterwards, so a breach would show up in the replay's breach counter.
        """
        if self.relay:
            if self.gateway_timeout_s is not None:
                self.since_contact_s += dt_s
                if self.since_contact_s >= self.gateway_timeout_s:
                    self._stop()
                    self.last_ack = ACK_DONE
            if self.relay and self.load_w > power_limit_with_margin(self.commanded_w):
                self.over_limit_s += dt_s
                if self.over_limit_s > OVER_LIMIT_HOLD_S:
                    self._stop()
                    self.last_ack = ACK_ERROR
            elif self.relay:
                self.over_limit_s = 0.0
        if self.relay and not self.reserve_ok():
            self._stop()
            self.last_ack = ACK_DONE
        if self.relay:
            run_s = dt_s
            if self.command_remaining_s > 0:
                run_s = min(run_s, self.command_remaining_s)
            power = self.relief_w()
            headroom_wh = (self.soc - self.reserve_soc) / 100.0 * self.capacity_wh * DISCHARGE_EFFICIENCY
            reserve_hit = power > 0 and power * run_s / 3600.0 >= headroom_wh
            if reserve_hit:
                run_s = headroom_wh * 3600.0 / power
            energy_wh = power * run_s / 3600.0
            self.soc -= energy_wh / self.capacity_wh * 100.0 / DISCHARGE_EFFICIENCY
            self.discharged_kwh += energy_wh / 1000.0
            self.command_remaining_s = max(0.0, self.command_remaining_s - run_s)
            if reserve_hit:
                self.soc = self.reserve_soc if abs(self.soc - self.reserve_soc) < 1e-9 else self.soc
                self._stop()
                self.last_ack = ACK_DONE
            elif self.command_remaining_s <= 0:
                self._stop()
                self.last_ack = ACK_DONE
        elif grid_available and self.soc < 100.0:
            energy_wh = 120.0 * dt_s / 3600.0 * 0.9
            self.soc = min(100.0, self.soc + energy_wh / self.capacity_wh * 100.0)
        self.temp_c += (30.5 - self.temp_c) * min(1.0, dt_s / 3600.0) + self.rng.uniform(-0.02, 0.02)

    def telemetry(self) -> Telemetry:
        self.seq = (self.seq + 1) & 0xFFFF
        flags = 0
        if self.reserve_ok() and not self.fault:
            flags |= F_RESERVE_OK
        if self.fault:
            flags |= F_FAULT
        if self.opted_out:
            flags |= F_OPTED_OUT
        if self.relay:
            flags |= F_RELAY_ENERGISED
        # Firmware reports load_w only while the relay is on (the INA226 is on the
        # battery side); in grid mode it reports 0.
        load = int(round(self.load_w)) if self.relay else 0
        return Telemetry(self.node_id, self.seq, int(round(self.battery_v() * 1000)),
                         load, int(round(self.soc)), flags,
                         int(round(self.temp_c)), 0)

    def summary(self):
        return {
            "node_id": self.node_id, "soc_pct": round(self.soc, 1),
            "battery_v": round(self.battery_v(), 2), "load_w": round(self.load_w, 0),
            "relay_energised": self.relay, "relief_w": round(self.relief_w(), 0),
            "opted_out": self.opted_out, "reserve_soc": self.reserve_soc,
            "discharged_kwh": round(self.discharged_kwh, 3),
            "online": self.online, "temp_c": round(self.temp_c, 1),
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
        }


def default_nodes(count=3, seed=7, gateway_timeout_s=GATEWAY_TIMEOUT_S, require_sync=False):
    rng = random.Random(seed)
    nodes = []
    for i in range(count):
        nodes.append(NodeState(node_id=101 + i, load_w=300 + 50 * i,
                               soc=96.0 - 2 * i, temp_c=30 + rng.random(),
                               gateway_timeout_s=gateway_timeout_s,
                               require_sync=require_sync,
                               rng=random.Random(seed * 100 + i)))
    return nodes


def energy_for_command(nodes, duration_s):
    """Battery energy (kWh) the nodes can actually deliver for a command."""
    kwh = 0.0
    for n in nodes:
        usable_pct = max(0.0, n.soc - n.reserve_soc)
        usable_kwh = usable_pct / 100.0 * n.capacity_wh / 1000.0
        kwh += min(n.load_w * duration_s / 3_600_000.0, usable_kwh)
    return kwh
