"""Gateway dispatch policy.

This is the same policy as ``simulation/dispatcher.py`` reduced to the information a
gateway actually has: the DT loading, the node telemetry, and the reserve rule. The
physical safety rules are enforced at the node as well, so a gateway bug cannot take a
household below its 70 % reserve.

Decision order:
    1. count relief already being delivered by energised relays;
    2. command idle nodes with SoC above the reserve, least-used first;
    3. the relay moves the home's WHOLE load to the battery, so the relief a node gives
       is its measured load (or the nominal backup load if it was never measured); a
       node whose load exceeds the inverter rating is skipped;
    4. the command duration is cut to what the battery above its reserve can carry at
       that load; nodes that cannot carry it for MIN_COMMAND_S are skipped;
    5. report the residual gap honestly for the DISCOM recommendation.

``power_limit_w`` semantics: it is the load the gateway budgeted for, not a throttle.
The firmware stops the discharge (ACK_ERROR) if the measured load stays above
``power_limit_w + max(50 W, 20 %)`` for more than 5 s. For a node with a measured load
the limit is that load; for a never-measured node it is the inverter rating.
"""
from dataclasses import dataclass, field

from gateway.protocol import Command, C_CANCEL, C_DISCHARGE
from simulation.config import load_config

MIN_COMMAND_S = 300       # do not send a command the battery can carry for < 5 min
MIN_LOAD_W = 50


@dataclass
class DispatchDecision:
    grid_load_kw: float
    limit_kw: float
    gap_kw: float
    already_kw: float
    commanded_kw: float
    expected_relief_kw: float
    residual_kw: float
    commands: list = field(default_factory=list)
    reason: str = ""
    expected_w: dict = field(default_factory=dict)   # command_id -> expected relief (W)

    def summary(self):
        return {
            "grid_load_kw": round(self.grid_load_kw, 2),
            "limit_kw": round(self.limit_kw, 2),
            "gap_kw": round(self.gap_kw, 2),
            "already_relief_kw": round(self.already_kw, 2),
            "commanded_kw": round(self.commanded_kw, 2),
            "expected_relief_kw": round(self.expected_relief_kw, 2),
            "residual_overload_kw": round(self.residual_kw, 2),
            "n_commands": len(self.commands),
            "reason": self.reason,
        }


class GatewayDispatcher:
    def __init__(self, cfg=None, duration_min=45):
        self.cfg = cfg or load_config()
        inv = self.cfg["inverter_battery"]
        tr = self.cfg["transformer"]
        self.rating_kw = tr["rating_kva"] * self.cfg["electrical"]["power_factor"]
        self.target_pct = tr["dispatch_target_pct"]
        self.limit_kw = self.rating_kw * self.target_pct / 100.0
        raw_reserve = float(inv["reserve_soc"])
        self.reserve_soc = raw_reserve * 100.0 if raw_reserve <= 1.0 else raw_reserve
        self.inverter_kw = inv["inverter_kw"]
        self.duration_s = int(duration_min * 60)
        self.duration_min = duration_min
        self._next_id = 1

    def _new_id(self):
        cid = self._next_id
        self._next_id = (self._next_id % 65535) + 1
        return cid

    def plan(self, grid_load_kw, nodes, duration_min=None):
        duration_s = int((duration_min or self.duration_min) * 60)
        gap = max(0.0, float(grid_load_kw) - self.limit_kw)
        already = sum(n.load_w for n in nodes if n.relay and n.online and not n.opted_out) / 1000.0
        remaining = max(0.0, gap - already)
        commands = []
        expected = {}
        if remaining > 1e-6:
            candidates = sorted(
                [n for n in nodes if n.online and not n.opted_out and not n.relay
                 and not getattr(n, "fault", False)
                 and n.soc > self.reserve_soc + 0.1],
                key=lambda n: (n.discharged_kwh, -n.soc))
            for n in candidates:
                if remaining <= 1e-6:
                    break
                load_w = float(n.load_w)
                if load_w < MIN_LOAD_W or load_w > n.max_discharge_w:
                    continue
                usable_wh = max(0.0, n.soc - self.reserve_soc) / 100.0 * n.capacity_wh * 0.9
                run_s = min(duration_s, int(usable_wh * 3600.0 / load_w))
                if run_s < min(MIN_COMMAND_S, duration_s):
                    continue
                measured = getattr(n, "load_measured", False)
                limit_w = int(round(load_w if measured else n.max_discharge_w))
                cmd = Command(n.node_id, 0, self._new_id(), run_s, limit_w, C_DISCHARGE)
                commands.append(cmd)
                expected[cmd.command_id] = load_w
                remaining -= load_w / 1000.0
        commanded = sum(expected.values()) / 1000.0
        relief = already + commanded
        dur_min = int(round(duration_s / 60))
        decision = DispatchDecision(
            grid_load_kw=float(grid_load_kw), limit_kw=self.limit_kw, gap_kw=gap,
            already_kw=already, commanded_kw=commanded, expected_relief_kw=relief,
            residual_kw=max(0.0, gap - relief), commands=commands, expected_w=expected,
            reason=(f"Dispatch {commanded:.2f} kW for up to {dur_min} min across "
                    f"{len(commands)} nodes; {relief:.2f} kW expected relief, "
                    f"{max(0.0, gap - relief):.2f} kW residual."),
        )
        return decision

    def cancel_commands(self, nodes):
        return [Command(n.node_id, 0, self._new_id(), 0, 0, C_CANCEL)
                for n in nodes if n.relay]

    def discom_recommendation(self, decision):
        if decision.gap_kw <= 1e-6:
            return {
                "action": "HOLD",
                "headline": "No dispatch needed",
                "detail": f"DT loading {decision.grid_load_kw:.1f} kW is below the "
                          f"{decision.limit_kw:.1f} kW target.",
                "dispatch_kw": 0.0, "duration_min": 0, "residual_kw": 0.0,
            }
        if decision.residual_kw <= 1e-6:
            return {
                "action": "DISPATCH",
                "headline": f"Dispatch {decision.commanded_kw:.1f} kW for {self.duration_min} min",
                "detail": f"Across {len(decision.commands)} nodes, keeping every battery at or "
                          f"above {self.reserve_soc:.0f}% reserve. Expected DT loading "
                          f"{decision.grid_load_kw - decision.expected_relief_kw:.1f} kW.",
                "dispatch_kw": round(decision.commanded_kw, 1),
                "duration_min": self.duration_min,
                "residual_kw": 0.0,
            }
        return {
            "action": "PARTIAL + ESCALATE",
            "headline": f"Dispatch {decision.commanded_kw:.1f} kW; {decision.residual_kw:.1f} kW still short",
            "detail": f"The enrolled nodes cannot close the gap. Keep the community battery "
                      f"for essential supply, curtail non-essential feeders, or call the "
                      f"contracted load-shedding block. Do not lower the {self.reserve_soc:.0f}% household reserve.",
            "dispatch_kw": round(decision.commanded_kw, 1),
            "duration_min": self.duration_min,
            "residual_kw": round(decision.residual_kw, 1),
        }
