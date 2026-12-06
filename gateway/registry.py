"""Consistent process image for gateway telemetry.

The registry is the only place that turns decoded packets into the node state the
dispatcher sees. A cycle takes one snapshot, so a decision cannot be made from a
half-updated mixture of old and new packets.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from gateway.nodes import NodeState
from gateway.protocol import AntiReplayFilter, Telemetry

# Backup load assumed for a node whose load has never been measured. Firmware reports
# load_w only while the relay is on (the INA226 sits on the battery side), so until a
# node's first discharge the gateway has no measurement. config/saanjh.yaml has no key
# for this, so it is defined here. 300 W is a fan + lights + TV evening backup load.
NOMINAL_BACKUP_LOAD_W = 300.0


class NodeRegistry:
    # 2.5 x the 60 s node telemetry period (firmware SAANJH_TELEMETRY_MS): one lost
    # frame does not mark a node stale, two do.
    DEFAULT_STALE_AFTER_S = 150.0

    def __init__(self, stale_after_s: float = DEFAULT_STALE_AFTER_S):
        self.stale_after_s = stale_after_s
        self._nodes: dict[int, NodeState] = {}
        self._replay: dict[int, AntiReplayFilter] = {}

    def __len__(self):
        return len(self._nodes)

    def get(self, node_id: int) -> Optional[NodeState]:
        return self._nodes.get(node_id)

    def all(self) -> list[NodeState]:
        return list(self._nodes.values())

    def update_from_telemetry(self, tel: Telemetry, now: datetime,
                              capacity_wh: float = 1800.0,
                              max_discharge_w: float = 700.0) -> NodeState:
        """Apply one telemetry packet to the process image.

        ``load_w`` keeps the last load measured while the relay was on; a 0 W report
        with the relay off means "not measured", not "no load". A node never measured
        uses :data:`NOMINAL_BACKUP_LOAD_W` and ``load_measured`` stays False.
        """
        node = self._nodes.get(tel.node_id)
        if node is None:
            node = NodeState(
                node_id=tel.node_id,
                capacity_wh=capacity_wh,
                max_discharge_w=max_discharge_w,
                load_w=NOMINAL_BACKUP_LOAD_W,
                soc=tel.soc_pct,
                opted_out=tel.opted_out,
                relay=tel.relay_energised,
            )
            self._nodes[tel.node_id] = node
        node.soc = float(tel.soc_pct)
        if tel.relay_energised:
            node.load_w = float(tel.load_w)
            node.load_measured = True
        node.opted_out = tel.opted_out
        node.relay = tel.relay_energised
        node.fault = bool(getattr(tel, "fault", False))
        node.commanded_w = float(tel.load_w) if tel.relay_energised else 0.0
        node.temp_c = float(tel.temp_c)
        node.online = True
        node.last_seen = now
        node.last_seq = tel.seq
        return node

    def accept_seq(self, node_id: int, seq: int) -> bool:
        """Per-node anti-replay check for authenticated telemetry (64-entry window)."""
        flt = self._replay.setdefault(node_id, AntiReplayFilter(window_size=64))
        return flt.check_and_update(seq)

    def restore_seq(self, node_id: int, hwm: int) -> None:
        """Restore a node's telemetry window after a gateway restart.

        Every seq at or before ``hwm`` (the persisted high-water mark) counts as seen,
        so telemetry captured before the restart cannot be replayed into the new
        session. The node resumes above it (its own telemetry floor is persisted too).
        """
        flt = AntiReplayFilter(window_size=64)
        flt.last_seq = hwm & 0xFFFF
        flt.bitmap = (1 << flt.window_size) - 1
        self._replay[node_id] = flt

    def mark_stale(self, now: datetime) -> list[NodeState]:
        """Mark nodes stale and return those that just crossed the threshold.

        This only updates the gateway's view (the node is no longer counted as relief).
        It does not move any relay: the caller must send a cancel (``run_live`` does),
        and the node's own gateway-heartbeat timeout opens the relay if the cancel is
        lost too.
        """
        newly_stale = []
        for node in self._nodes.values():
            if node.last_seen is None:
                continue
            if node.online and (now - node.last_seen).total_seconds() > self.stale_after_s:
                node.online = False
                node._stop()
                newly_stale.append(node)
        return newly_stale

    def snapshot(self, online_only: bool = False) -> list[NodeState]:
        nodes = list(self._nodes.values())
        return [n for n in nodes if n.online] if online_only else nodes

    def relief_kw(self) -> float:
        return sum(n.relief_w() for n in self._nodes.values()
                   if n.online and not n.opted_out) / 1000.0
