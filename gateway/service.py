"""SAANJH DT gateway service: live LoRa mode and a seeded software replay.

Replay (no radio, no hardware, fully reproducible):

    python -m gateway.service --mode replay

Live (CM4 + SX1262 HAT, or a USB RAK4631 bridge). Needs the network key:

    SAANJH_LORA_KEY=<hex> python -m gateway.service --mode live --transport spi

Both modes use the same protocol-v2 codec (HMAC + anti-replay), node registry,
dispatcher, safety supervisor and logger. Replay writes ``gateway/data/gateway.sqlite``
plus CSVs and ``replay_summary.json``; live writes the same tables with real timestamps.
The 154 kW feeder profile is the "grid" in both modes.

The replay is a SEEDED SOFTWARE REPLAY with no hardware: the gateway and a Python model
of the node firmware (``gateway.nodes.NodeState``) talk through two paired loopback
radios. Frames are encoded, authenticated and decoded, the gateway plans only from the
telemetry it actually received, and the node applies its own reserve, replay and
heartbeat rules. Packet loss and latency are seeded draws in replay and measured from
the radio in live mode; the two are never mixed in a summary.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import signal
import sqlite3
import sys
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gateway import lora_driver, profile
from gateway.airtime import (ACK_AIRTIME_MS, COMMAND_AIRTIME_MS, DUTY_BUDGET_PCT,
                             TELEMETRY_AIRTIME_MS, DutyCycleBudget, keepalive_interval_s)
from gateway.dispatch import GatewayDispatcher
from gateway.nodes import NodeState, default_nodes
from gateway.protocol import (ACK, ACK_ACCEPTED, ACK_DONE, ACK_ERROR, ACK_REFUSED_REPLAY,
                              C_CANCEL,
                              COMMAND, DEV_KEY, TELEMETRY, Ack, AntiReplayFilter, Command,
                              decode_ack, decode_command, decode_frame, decode_telemetry,
                              encode_ack, encode_command, encode_telemetry, parse_key)
from gateway.registry import NodeRegistry
from gateway.safety import SafetySupervisor

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
IST = timezone(timedelta(hours=5, minutes=30))
DB_PATH = os.path.join(DATA_DIR, "gateway.sqlite")
STEP_S = 10.0
# Node telemetry period (firmware SAANJH_TELEMETRY_MS) and the gateway's stale limit.
# 60 s keeps each node inside the 1 % duty cycle of G.S.R. 853(E) Table I.
TELEMETRY_S = 60.0
STALE_AFTER_S = 150.0
DISPATCH_S = 900.0
# Minimum keepalive period. The gateway also stays inside its own 1 % duty budget,
# so with N active nodes the period is max(45 s, N x 185 ms / 0.9 %) (3 nodes: 62 s).
# The node heartbeat timeout is 180 s (firmware SAANJH_GATEWAY_TIMEOUT_MS).
KEEPALIVE_S = 45.0
NODE_TIMEOUT_S = 180.0
COMMIT_EVERY_ROWS = 200
COMMIT_EVERY_S = 5.0
REPLAY_LABEL = ("SEEDED SOFTWARE REPLAY (no hardware): simulated 154 kW feeder, "
                "Python node model, protocol-v2 packet path as in live")
LIVE_KEY_ENV = "SAANJH_LORA_KEY"


class Store:
    """SQLite + CSV evidence log. One row per packet, command and dispatch decision.

    Rows are committed every ``COMMIT_EVERY_ROWS`` rows and, when
    ``commit_interval_s`` is set (live mode), at least every that many seconds, so a
    crash loses at most a few seconds of evidence. With ``deterministic=True`` (replay)
    commits are row-count based only and the database is VACUUMed on close, so the same
    seeded run writes the same bytes with the same SQLite version.
    """

    COMMAND_COLS = ["ts", "node_id", "command_id", "duration_s", "power_w", "delivered",
                    "latency_ms", "reason", "acked", "status"]

    def __init__(self, out_dir=None, reset=True, commit_interval_s=None, deterministic=False):
        out_dir = out_dir or DATA_DIR
        os.makedirs(out_dir, exist_ok=True)
        self.path = os.path.join(out_dir, "gateway.sqlite")
        if reset and os.path.exists(self.path):
            os.remove(self.path)
        self.db = sqlite3.connect(self.path)
        self.commit_interval_s = commit_interval_s
        self.deterministic = deterministic
        self._uncommitted = 0
        self._last_commit = time.monotonic()
        self.closed = False
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS telemetry(
            ts TEXT, node_id INTEGER, seq INTEGER, battery_v REAL, soc_pct REAL,
            load_w REAL, reserve_ok INTEGER, opted_out INTEGER, relay INTEGER, temp_c REAL);
        CREATE TABLE IF NOT EXISTS commands(
            ts TEXT, node_id INTEGER, command_id INTEGER, duration_s INTEGER,
            power_w INTEGER, delivered INTEGER, latency_ms REAL, reason TEXT,
            acked INTEGER, status INTEGER);
        CREATE TABLE IF NOT EXISTS acks(
            ts TEXT, node_id INTEGER, command_id INTEGER, status INTEGER, soc_pct REAL);
        CREATE TABLE IF NOT EXISTS dispatch(
            ts TEXT, grid_load_kw REAL, limit_kw REAL, gap_kw REAL, commanded_kw REAL,
            expected_relief_kw REAL, residual_kw REAL, action TEXT, headline TEXT);
        CREATE TABLE IF NOT EXISTS grid(
            ts TEXT, grid_kw REAL, relief_kw REAL, net_kw REAL);
        CREATE TABLE IF NOT EXISTS events(ts TEXT, kind TEXT, detail TEXT);
        """)
        self.db.commit()
        self.csv = {}
        for name, cols in {
            "telemetry": ["ts", "node_id", "seq", "battery_v", "soc_pct", "load_w",
                          "reserve_ok", "opted_out", "relay", "temp_c"],
            "commands": self.COMMAND_COLS,
            "acks": ["ts", "node_id", "command_id", "status", "soc_pct"],
            "dispatch": ["ts", "grid_load_kw", "limit_kw", "gap_kw", "commanded_kw",
                         "expected_relief_kw", "residual_kw", "action", "headline"],
            "grid": ["ts", "grid_kw", "relief_kw", "net_kw"],
            "events": ["ts", "kind", "detail"],
        }.items():
            f = open(os.path.join(out_dir, f"{name}.csv"), "w", newline="", encoding="utf-8")
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            self.csv[name] = (f, w)

    def _insert(self, table, row):
        cols = list(row)
        self.db.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES "
                        f"({','.join('?' for _ in cols)})", [row[c] for c in cols])
        f, w = self.csv[table]
        w.writerow(row)
        self._uncommitted += 1
        self.maybe_commit()

    def maybe_commit(self):
        due_rows = self._uncommitted >= COMMIT_EVERY_ROWS
        due_time = (self.commit_interval_s is not None and self._uncommitted and
                    time.monotonic() - self._last_commit >= self.commit_interval_s)
        if due_rows or due_time:
            self.commit()

    def commit(self):
        self.db.commit()
        for f, _ in self.csv.values():
            f.flush()
        self._uncommitted = 0
        self._last_commit = time.monotonic()

    def telemetry(self, t, tel):
        self._insert("telemetry", {
            "ts": t.isoformat(), "node_id": tel.node_id, "seq": tel.seq,
            "battery_v": round(tel.battery_mv / 1000.0, 2), "soc_pct": tel.soc_pct,
            "load_w": tel.load_w, "reserve_ok": int(tel.reserve_ok),
            "opted_out": int(tel.opted_out), "relay": int(tel.relay_energised),
            "temp_c": tel.temp_c})

    def command(self, t, cmd, delivered, latency_ms, reason="", acked=0, status=None):
        self._insert("commands", {
            "ts": t.isoformat(), "node_id": cmd.node_id, "command_id": cmd.command_id,
            "duration_s": cmd.duration_s, "power_w": cmd.power_limit_w,
            "delivered": int(delivered), "latency_ms": latency_ms, "reason": reason,
            "acked": int(acked), "status": status})

    def update_command_ack(self, command_id, node_id, latency_ms, status):
        self.db.execute(
            "UPDATE commands SET acked=1, latency_ms=?, status=? "
            "WHERE command_id=? AND node_id=?",
            (latency_ms, status, command_id, node_id))

    def ack(self, t, ack):
        self._insert("acks", {"ts": t.isoformat(), "node_id": ack.node_id,
                              "command_id": ack.command_id, "status": ack.status,
                              "soc_pct": ack.soc_pct})

    def dispatch(self, t, decision, rec):
        self._insert("dispatch", {
            "ts": t.isoformat(), "grid_load_kw": round(decision.grid_load_kw, 2),
            "limit_kw": round(decision.limit_kw, 2), "gap_kw": round(decision.gap_kw, 2),
            "commanded_kw": round(decision.commanded_kw, 2),
            "expected_relief_kw": round(decision.expected_relief_kw, 2),
            "residual_kw": round(decision.residual_kw, 2),
            "action": rec["action"], "headline": rec["headline"]})

    def grid(self, t, grid_kw, relief_kw):
        self._insert("grid", {"ts": t.isoformat(), "grid_kw": round(grid_kw, 3),
                              "relief_kw": round(relief_kw, 3),
                              "net_kw": round(max(0.0, grid_kw - relief_kw), 3)})

    def event(self, t, kind, detail):
        self._insert("events", {"ts": t.isoformat(), "kind": kind, "detail": detail})

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.db.commit()
            if self.deterministic:
                self.db.execute("VACUUM")
        finally:
            for f, _ in self.csv.values():
                f.close()
            self.db.close()


def key_fingerprint(key):
    """Short, non-secret tag of the network key (first 8 hex of SHA-256), or None."""
    if not key:
        return None
    return hashlib.sha256(b"saanjh-key-fp|" + bytes(key)).hexdigest()[:8]


class SeqCounter:
    """Gateway command sequence numbers plus the persisted anti-replay state.

    Command seqs are shared by commands, keepalives and cancels; values run 1..65535
    and never 0. With ``state_path`` the state survives a gateway restart: a high-water
    mark is saved every 256 values and on resume the counter skips 512 ahead, so nodes
    never see a seq they already accepted (their window would refuse it as a replay).

    ``refused(epoch)`` moves the counter forward when a node answers ACK_REFUSED_REPLAY
    to a frame the gateway really sent. It jumps at most once per jump epoch (a refusal
    of a frame sent before the last jump is already covered by it) and at most
    ``MAX_JUMPS`` times per session, so ACKs cannot be used to drive the counter
    around the 16-bit space.

    The same file holds each node's telemetry high-water mark (``telemetry_hwm``) so
    the per-node telemetry filter also survives a restart, and the key fingerprint
    with the number of seqs used since that key was installed. A key change (rotation)
    resets the telemetry windows and the horizon counters; command seqs keep counting
    so nodes that kept their saved floor accept them. See docs/SECURITY.md.
    """

    BLOCK = 256
    MAX_JUMPS = 16
    # A captured frame becomes "fresh" again once the counter has moved half the
    # 16-bit space past it; warn at half of that so the key is rotated in time.
    HORIZON = 0x8000
    ROTATE_WARN = HORIZON // 2

    def __init__(self, state_path=None, start=1, key=None):
        self.state_path = state_path
        self.value = start - 1
        self.next_command_id = None
        self.jumps = 0
        self.telemetry_hwm = {}
        self.telemetry_since_key = {}
        self.seqs_since_key = 0
        self.key_fp = key_fingerprint(key)
        self.key_rotated = False
        self._dirty = False
        if state_path and os.path.exists(state_path):
            try:
                with open(state_path, encoding="utf-8") as f:
                    state = json.load(f)
                self.value = (int(state["seq"]) + 2 * self.BLOCK) % 0xFFFF
                self.next_command_id = int(state.get("next_command_id", 1))
                saved_fp = state.get("key_fp")
                if saved_fp is not None and saved_fp != self.key_fp:
                    # Key rotated: frames under the old key no longer verify, so the
                    # telemetry windows and the replay horizon start again.
                    self.key_rotated = True
                else:
                    self.seqs_since_key = int(state.get("seqs_since_key", 0))
                    self.telemetry_hwm = {int(k): int(v) & 0xFFFF for k, v in
                                          (state.get("telemetry_hwm") or {}).items()}
                    self.telemetry_since_key = {int(k): int(v) for k, v in
                                                (state.get("telemetry_since_key") or {}).items()}
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self.value = start - 1
        self._saved_at = None
        self.save()

    def next(self):
        self.value = (self.value % 0xFFFF) + 1
        self.seqs_since_key += 1
        if self._saved_at is None or (self.value - self._saved_at) % 0x10000 >= self.BLOCK:
            self.save()
        return self.value

    def jump(self, n=2 * BLOCK):
        self.value = (self.value + n) % 0xFFFF
        self.seqs_since_key += n
        self.jumps += 1
        self.save()

    def refused(self, epoch):
        """Jump once for a refused frame sent in jump epoch ``epoch``; True if it jumped."""
        if epoch != self.jumps or self.jumps >= self.MAX_JUMPS:
            return False
        self.jump()
        return True

    def note_telemetry(self, node_id, seq):
        """Record an accepted telemetry seq (high-water mark, saved with the state)."""
        seq &= 0xFFFF
        prev = self.telemetry_hwm.get(node_id)
        if prev is None or 0 < (seq - prev) & 0xFFFF < 0x8000:
            if prev is not None:
                self.telemetry_since_key[node_id] = (self.telemetry_since_key.get(node_id, 0)
                                                     + ((seq - prev) & 0xFFFF))
            self.telemetry_hwm[node_id] = seq
            self._dirty = True

    def horizon_used(self):
        """Largest number of seqs consumed under the current key (commands or any node)."""
        return max([self.seqs_since_key] + list(self.telemetry_since_key.values()))

    def rotation_due(self):
        return self.horizon_used() >= self.ROTATE_WARN

    def save_if_dirty(self):
        if self._dirty:
            self.save()

    def save(self, next_command_id=None):
        if next_command_id is not None:
            self.next_command_id = next_command_id
        self._saved_at = self.value
        self._dirty = False
        if not self.state_path:
            return
        tmp = self.state_path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"seq": self.value, "next_command_id": self.next_command_id or 1,
                           "key_fp": self.key_fp, "seqs_since_key": self.seqs_since_key,
                           "telemetry_hwm": {str(k): v for k, v in
                                             sorted(self.telemetry_hwm.items())},
                           "telemetry_since_key": {str(k): v for k, v in
                                                   sorted(self.telemetry_since_key.items())}},
                          f)
            os.replace(tmp, self.state_path)
        except OSError:
            pass


class SentFrame:
    __slots__ = ("cmd", "kind", "epoch", "sent_at", "expected_w")

    def __init__(self, cmd, kind, epoch, sent_at, expected_w=None):
        self.cmd, self.kind, self.epoch = cmd, kind, epoch
        self.sent_at, self.expected_w = sent_at, expected_w


class SentFrames:
    """Command frames the gateway sent and has not yet seen answered.

    An ACK is acted on only if its ``(node_id, seq, command_id)`` names a frame in
    here; ``take`` removes it, so each frame is answered at most once and a replayed
    ACK (captured earlier, or for a frame never sent) finds nothing. Entries older than
    ``ttl_s`` or beyond ``max_entries`` are dropped and their late ACK is ignored.
    """

    def __init__(self, ttl_s=120.0, max_entries=1024):
        self.ttl_s = ttl_s
        self.max_entries = max_entries
        self._frames = OrderedDict()

    def __len__(self):
        return len(self._frames)

    def add(self, cmd, kind, epoch=0, sent_at=None, expected_w=None):
        sent_at = time.monotonic() if sent_at is None else sent_at
        key = (cmd.node_id, cmd.seq)
        self._frames.pop(key, None)
        self._frames[key] = SentFrame(cmd, kind, epoch, sent_at, expected_w)
        while len(self._frames) > self.max_entries:
            self._frames.popitem(last=False)

    def take(self, ack, now=None):
        now = time.monotonic() if now is None else now
        while self._frames:
            oldest = next(iter(self._frames.values()))
            if now - oldest.sent_at <= self.ttl_s:
                break
            self._frames.popitem(last=False)
        entry = self._frames.get((ack.node_id, ack.seq))
        if entry is None or entry.cmd.command_id != ack.command_id:
            return None
        del self._frames[(ack.node_id, ack.seq)]
        return entry


class Recorder:
    """Delivery/latency statistics used for the evidence summary."""

    def __init__(self, dispatcher=None):
        self.telemetry_sent = 0
        self.telemetry_received = 0
        self.telemetry_lost = 0
        self.commands_sent = 0
        self.commands_delivered = 0
        self.command_losses = 0
        self.commands_accepted = 0
        self.commands_refused = 0
        self.commands_completed = 0
        self.acks = 0
        self.latencies = []
        self.soc_min = 100.0
        self.reserve_breaches = 0
        self.delivered_kwh = 0.0
        self.grid_before = []
        self.grid_after = []
        self.dispatch_events = 0
        self.commanded_kwh = 0.0
        self.accepted_kwh = 0.0
        self.keepalives_sent = 0
        self.keepalives_deferred = 0
        self.keepalive_interval_s = None
        self.gateway_airtime_ms = 0.0
        self.node_airtime_ms = {}
        self.elapsed_s = 0.0
        self.keepalives_lost = 0
        self.cancels_sent = 0
        self.stale_cancels = 0
        self.replay_rejected = 0
        self.auth_failures = 0
        self.bad_frames = 0
        self.acks_ignored = 0
        self.seq_jumps = 0
        self.limit_kw = dispatcher.limit_kw if dispatcher else None
        self.rating_kw = dispatcher.rating_kw if dispatcher else None

    def node_tx(self, node_id, airtime_ms):
        self.node_airtime_ms[node_id] = self.node_airtime_ms.get(node_id, 0.0) + airtime_ms

    def duty_pct(self, airtime_ms):
        """Mean duty cycle over the run (limit 1 %, G.S.R. 853(E) Table I)."""
        if not self.elapsed_s:
            return None
        return round(100.0 * airtime_ms / (self.elapsed_s * 1000.0), 3)

    def packet_success_pct(self):
        return (100.0 * self.telemetry_received / self.telemetry_sent
                if self.telemetry_sent else None)

    def command_success_pct(self):
        return (100.0 * self.commands_delivered / self.commands_sent
                if self.commands_sent else None)

    def command_ack_pct(self):
        return (100.0 * self.acks / self.commands_sent
                if self.commands_sent else None)

    def summary(self):
        lat = sorted(self.latencies)
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else None
        before = max(self.grid_before) if self.grid_before else None
        after = max(self.grid_after) if self.grid_after else None
        rating = self.rating_kw or 95.0
        pkt, cmd, ack = self.packet_success_pct(), self.command_success_pct(), self.command_ack_pct()
        return {
            "telemetry_sent": self.telemetry_sent,
            "telemetry_received": self.telemetry_received,
            "telemetry_lost": self.telemetry_lost,
            "packet_success_pct": round(pkt, 2) if pkt is not None else None,
            "commands_sent": self.commands_sent,
            "commands_delivered": self.commands_delivered,
            "command_losses": self.command_losses,
            "command_success_pct": round(cmd, 2) if cmd is not None else None,
            "commands_accepted": self.commands_accepted,
            "commands_refused": self.commands_refused,
            "commands_completed": self.commands_completed,
            "acks_received": self.acks,
            "command_ack_pct": round(min(100.0, ack), 2) if ack is not None else None,
            "mean_command_latency_ms": round(sum(lat) / len(lat), 1) if lat else None,
            "p95_command_latency_ms": round(p95, 1) if p95 is not None else None,
            "soc_min_pct": round(self.soc_min, 1),
            "reserve_breaches": self.reserve_breaches,
            "battery_energy_delivered_kwh": round(self.delivered_kwh, 3),
            "dispatch_target_kw": round(self.limit_kw, 2) if self.limit_kw is not None else None,
            "transformer_rating_kw": round(rating, 2),
            "grid_peak_before_kw": round(before, 2) if before is not None else None,
            "grid_peak_after_kw": round(after, 2) if after is not None else None,
            "overload_minutes_before": int(sum(1 for x in self.grid_before if x > rating) * STEP_S / 60),
            "overload_minutes_after": int(sum(1 for x in self.grid_after if x > rating) * STEP_S / 60),
            "dispatch_events": self.dispatch_events,
            "commanded_kwh": round(self.commanded_kwh, 3),
            "accepted_kwh": round(self.accepted_kwh, 3),
            "keepalives_sent": self.keepalives_sent,
            "keepalives_deferred": self.keepalives_deferred,
            "keepalive_interval_s": (round(self.keepalive_interval_s, 1)
                                     if self.keepalive_interval_s is not None else None),
            "gateway_duty_cycle_pct": self.duty_pct(self.gateway_airtime_ms),
            "node_duty_cycle_pct_max": (self.duty_pct(max(self.node_airtime_ms.values()))
                                        if self.node_airtime_ms else None),
            "keepalives_lost": self.keepalives_lost,
            "cancels_sent": self.cancels_sent,
            "stale_cancels": self.stale_cancels,
            "replay_rejected": self.replay_rejected,
            "auth_failures": self.auth_failures,
            "bad_frames": self.bad_frames,
            "acks_ignored": self.acks_ignored,
            "seq_jumps": self.seq_jumps,
        }


def _relief_kw(nodes):
    return sum(n.relief_w() for n in nodes if n.online and not n.opted_out) / 1000.0


def _apply_safety(decision, nodes, supervisor, now, store):
    """Remove any command the safety supervisor rejects and re-state the decision."""
    allowed, rejected = supervisor.filter_commands(decision.commands, nodes, now)
    if not rejected:
        return decision
    for item in rejected:
        store.event(now, "command_blocked",
                    f"Node {item['node_id']} blocked by safety supervisor: {item['reason']}")
    decision.commands = allowed
    expected = getattr(decision, "expected_w", {}) or {}
    decision.commanded_kw = sum(expected.get(c.command_id, c.power_limit_w)
                                for c in allowed) / 1000.0
    decision.expected_relief_kw = decision.already_kw + decision.commanded_kw
    decision.residual_kw = max(0.0, decision.gap_kw - decision.expected_relief_kw)
    decision.reason = (f"{decision.reason} Safety supervisor blocked {len(rejected)} "
                       f"command(s).")
    return decision


def _expected_kwh(decision, cmd):
    watts = (getattr(decision, "expected_w", {}) or {}).get(cmd.command_id, cmd.power_limit_w)
    return watts * cmd.duration_s / 3_600_000.0


def _cancel(node_id, dispatcher, seqs=None):
    """A cancel command. Without ``seqs`` the seq is left 0 for the live ``send()``."""
    return Command(node_id, seqs.next() if seqs is not None else 0, dispatcher._new_id(),
                   0, 0, C_CANCEL)


# --------------------------------------------------------------------------- replay

def run_replay(args):
    prof = profile.load_profile()
    key = DEV_KEY      # public dev key: exercises the authenticated v2 path
    nodes = default_nodes(args.nodes, seed=args.seed, require_sync=True)
    if len(nodes) >= 3:
        nodes[2].soc = 72.5
    node_by_id = {n.node_id: n for n in nodes}
    capacity_wh = float(getattr(args, "replay_capacity_wh", None) or nodes[0].capacity_wh)
    dispatcher = GatewayDispatcher(duration_min=args.duration_min)
    supervisor = SafetySupervisor(cfg=dispatcher.cfg)
    registry = NodeRegistry(stale_after_s=STALE_AFTER_S)
    store = Store(reset=True, deterministic=True)
    gw_duty = DutyCycleBudget()
    tel_every = max(1, int(round(TELEMETRY_S / STEP_S)))
    rec = Recorder(dispatcher)
    rng = random.Random(args.seed)
    seqs = SeqCounter()
    gateway_link = lora_driver.LoopbackDriver("gateway")
    node_link = lora_driver.LoopbackDriver("node")
    gateway_link.pair(node_link)
    if args.start:
        start = datetime.fromisoformat(args.start)
        if start.tzinfo is None:
            start = start.replace(tzinfo=IST)
    else:
        start = datetime(2026, 5, 20, int(args.start_hour),
                         int(round((args.start_hour % 1) * 60)), tzinfo=IST)
    total_s = int(args.hours * 3600)
    next_dispatch = 0.0
    next_keepalive = KEEPALIVE_S
    opt_out_done = False
    event_log = []
    active = {}            # node_id -> Command the gateway believes is running

    def node_receives(cmd, t_s=None):
        """Send one command over the loopback link; return (status, latency) or None."""
        gw_duty.record(t_s if t_s is not None else gw_duty.last_s, COMMAND_AIRTIME_MS)
        rec.gateway_airtime_ms += COMMAND_AIRTIME_MS
        if rng.random() < args.packet_loss:
            return None
        gateway_link.send(encode_command(cmd, key=key))
        raw = node_link.recv(timeout_s=0)
        if raw is None:
            return None
        try:
            got = decode_command(decode_frame(raw, key=key))
        except ValueError:
            return None
        node = node_by_id[got.node_id]
        status = node.apply_command(got)
        rec.node_tx(node.node_id, ACK_AIRTIME_MS)
        node_link.send(encode_ack(Ack(node.node_id, got.seq, got.command_id, status,
                                      int(round(node.soc))), key=key))
        latency = rng.uniform(60, 240)
        ack_raw = gateway_link.recv(timeout_s=0)
        got_ack = None
        if ack_raw is not None:
            try:
                got_ack = decode_ack(decode_frame(ack_raw, key=key))
            except ValueError:
                got_ack = None
        return status, latency, got_ack

    for t_s in range(0, total_s, int(STEP_S)):
        now = start + timedelta(seconds=t_s)
        hour = (now.hour + now.minute / 60 + now.second / 3600) % 24
        grid_kw = profile.at(prof, hour)

        if len(nodes) > 1 and not opt_out_done and abs(hour - args.opt_out_hour) < STEP_S / 3600.0:
            node = nodes[1]
            node.opted_out = True
            node._stop()
            opt_out_done = True
            store.event(now, "opt_out",
                        f"Node {node.node_id} pressed the household opt-out button; relay opened.")
            event_log.append({"ts": now.isoformat(), "kind": "opt_out", "node_id": node.node_id})
            print(f"[{now:%H:%M}] node {node.node_id} opted out")

        for node in nodes:
            was_on = node.relay
            node.tick(STEP_S)
            rec.soc_min = min(rec.soc_min, node.soc)
            if node.soc < node.reserve_soc - 0.05:
                rec.reserve_breaches += 1
            if was_on and not node.relay and not node.opted_out:
                # Node-side stop (done, reserve, heartbeat, over-limit): the firmware
                # sends an ACK with the final status.
                cid = node.command_id
                rec.node_tx(node.node_id, ACK_AIRTIME_MS)
                ok = rng.random() >= args.packet_loss
                if ok:
                    ack = Ack(node.node_id, node.last_command_seq, cid, node.last_ack,
                              int(round(node.soc)))
                    node_link.send(encode_ack(ack, key=key))
                    raw = gateway_link.recv(timeout_s=0)
                    if raw is not None:
                        got = decode_ack(decode_frame(raw, key=key))
                        cur = active.get(got.node_id)
                        # Same rule as live _handle_ack: a node-stop ACK must name the
                        # active command and its seq.
                        if (cur is not None and cur.command_id == got.command_id
                                and cur.seq == got.seq):
                            store.ack(now, got)
                            if got.status == ACK_DONE:
                                rec.commands_completed += 1
                            active.pop(got.node_id, None)
                        else:
                            rec.acks_ignored += 1

        step = t_s // int(STEP_S)
        for i, node in enumerate(nodes):
            # Each node reports every TELEMETRY_S, staggered so they do not collide.
            if (step + 2 * i) % tel_every:
                continue
            tel = node.telemetry()
            rec.telemetry_sent += 1
            rec.node_tx(node.node_id, TELEMETRY_AIRTIME_MS)
            if rng.random() < args.packet_loss:
                rec.telemetry_lost += 1
                continue
            node_link.send(encode_telemetry(tel, key=key))
            raw = gateway_link.recv(timeout_s=0)
            if raw is None:
                rec.telemetry_lost += 1
                continue
            try:
                decoded = decode_telemetry(decode_frame(raw, key=key))
            except ValueError:
                rec.telemetry_lost += 1
                rec.auth_failures += 1
                continue
            if not registry.accept_seq(decoded.node_id, decoded.seq):
                rec.replay_rejected += 1
                continue
            rec.telemetry_received += 1
            first_heard = registry.get(decoded.node_id) is None
            registry.update_from_telemetry(decoded, now, capacity_wh=capacity_wh,
                                           max_discharge_w=node_by_id[decoded.node_id].max_discharge_w)
            if not decoded.relay_energised:
                active.pop(decoded.node_id, None)
            store.telemetry(now, decoded)
            if first_heard:
                # Fresh-start handshake, as in live mode: a cancel sets the node's window.
                sync = _cancel(decoded.node_id, dispatcher, seqs)
                rec.cancels_sent += 1
                res = node_receives(sync, t_s)
                store.event(now, "sync",
                            f"Node {decoded.node_id} first heard: sync cancel "
                            f"{'delivered' if res else 'lost'}")

        for stale in registry.mark_stale(now):
            cancel = _cancel(stale.node_id, dispatcher, seqs)
            rec.cancels_sent += 1
            rec.stale_cancels += 1
            res = node_receives(cancel, t_s)
            active.pop(stale.node_id, None)
            store.event(now, "node_stale",
                        f"Node {stale.node_id} missed the {STALE_AFTER_S:.0f} s telemetry "
                        f"window; cancel "
                        f"{'delivered' if res else 'lost'} (node heartbeat timeout is the backstop).")

        if t_s >= next_dispatch:
            next_dispatch += DISPATCH_S
            online = registry.snapshot(online_only=True)
            decision = dispatcher.plan(grid_kw, online, duration_min=args.duration_min)
            decision = _apply_safety(decision, online, supervisor, now, store)
            rec.dispatch_events += 1
            rec.commanded_kwh += sum(_expected_kwh(decision, c) for c in decision.commands)
            for cmd in decision.commands:
                cmd.seq = seqs.next()
                rec.commands_sent += 1
                res = node_receives(cmd, t_s)
                if res is None:
                    rec.command_losses += 1
                    store.command(now, cmd, False, None, reason="command packet lost")
                    continue
                status, latency, got_ack = res
                rec.commands_delivered += 1
                acked = 0
                if got_ack is not None:
                    rec.acks += 1
                    rec.latencies.append(latency)
                    store.ack(now, got_ack)
                    acked = 1
                store.command(now, cmd, True, round(latency, 1), reason="replay",
                              acked=acked, status=status)
                if status == ACK_ACCEPTED:
                    rec.commands_accepted += 1
                    rec.accepted_kwh += _expected_kwh(decision, cmd)
                    active[cmd.node_id] = cmd
                else:
                    rec.commands_refused += 1
                    store.event(
                        now, "command_refused",
                        f"Node {cmd.node_id} refused command {cmd.command_id}: "
                        f"status {status}, SoC {node_by_id[cmd.node_id].soc:.1f}%")
            store.dispatch(now, decision, dispatcher.discom_recommendation(decision))
            if decision.gap_kw > 0:
                store.event(now, "dispatch", decision.reason)
                print(f"[{now:%H:%M}] grid {grid_kw:.1f} kW, gap {decision.gap_kw:.1f} kW, "
                      f"commanded {decision.commanded_kw:.2f} kW, "
                      f"residual {decision.residual_kw:.1f} kW")

        if t_s >= next_keepalive:
            # Keepalive cadence inside the gateway's own duty budget, on the step grid.
            interval = keepalive_interval_s(len(active), KEEPALIVE_S)
            interval = math.ceil(interval / STEP_S) * STEP_S
            rec.keepalive_interval_s = max(rec.keepalive_interval_s or 0.0, interval)
            next_keepalive += interval
            for node_id, cmd in sorted(active.items()):
                if not gw_duty.can_send(t_s, COMMAND_AIRTIME_MS):
                    rec.keepalives_deferred += 1
                    continue
                ka = Command(cmd.node_id, seqs.next(), cmd.command_id, cmd.duration_s,
                             cmd.power_limit_w, cmd.flags)
                rec.keepalives_sent += 1
                res = node_receives(ka, t_s)
                if res is None:
                    rec.keepalives_lost += 1
                elif res[0] != ACK_ACCEPTED:
                    active.pop(node_id, None)

        relief = _relief_kw(nodes)
        rec.grid_before.append(grid_kw)
        rec.grid_after.append(max(0.0, grid_kw - relief))
        store.grid(now, grid_kw, relief)
        rec.delivered_kwh = sum(n.discharged_kwh for n in nodes)
        rec.elapsed_s = t_s + STEP_S

    for node in nodes:
        node._stop()
    summary = rec.summary()
    summary.update({
        "mode": "replay",
        "label": REPLAY_LABEL,
        "profile_peak_kw": max(r["load_kw"] for r in prof),
        "start": start.isoformat(),
        "hours": args.hours,
        "duration_min": args.duration_min,
        "packet_loss": args.packet_loss,
        "seed": args.seed,
        "protocol_version": 2,
        "telemetry_period_s": TELEMETRY_S,
        "duty_cycle_limit_pct": 1.0,
        "duty_cycle_budget_pct": DUTY_BUDGET_PCT,
        "nodes": [n.summary() for n in nodes],
        "reserve_rule": (f"node refuses or stops discharge at or below "
                         f"{supervisor.reserve_soc:.0f}% SoC (model SoC is exact; on "
                         f"hardware it is an estimate)"),
        "events": event_log,
        "note": ("Seeded software replay, no hardware. Latency and packet loss are seeded "
                 "draws from the configured values, not measurements. The gateway plans "
                 "only from telemetry it received; nodes report load only while their "
                 "relay is on, so unmeasured nodes are sized at the nominal backup load. "
                 "SoC never goes below the reserve because the node model stops at it, "
                 "as the firmware does; reserve_breaches counts any model SoC below "
                 "reserve - 0.05 %."),
    })
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "replay_summary.json"), "w", encoding="utf-8",
              newline="\n") as f:
        json.dump(summary, f, indent=1, default=str)
        f.write("\n")
    store.close()
    print(json.dumps(summary, indent=1))
    supervisor.assert_safe_summary(rec.soc_min, rec.reserve_breaches)
    return summary


# --------------------------------------------------------------------------- live

def _deliver_live(driver, cmd, now, store, rec, pending, key=None, expected_w=None,
                  sent=None, epoch=0):
    """Send one command packet. Delivery is recorded now; the ACK arrives later."""
    rec.commands_sent += 1
    try:
        driver.send(encode_command(cmd, key=key))
    except Exception as exc:  # noqa: BLE001 - a radio error must not stop the loop
        rec.command_losses += 1
        store.command(now, cmd, False, None, reason=f"send failed: {exc}")
        store.event(now, "command_error", f"Node {cmd.node_id}: {exc}")
        return False
    rec.commands_delivered += 1
    pending[cmd.command_id] = (time.monotonic(), cmd, expected_w)
    if sent is not None:
        sent.add(cmd, "command", epoch, expected_w=expected_w)
    store.command(now, cmd, True, None, reason="live", acked=0)
    store.event(now, "command",
                f"Sent limit {cmd.power_limit_w} W for {cmd.duration_s} s to node {cmd.node_id}")
    return True


def _handle_ack(ack, now, store, rec, pending, active=None, seqs=None, sent=None):
    """Apply one authenticated ACK, but only if it answers something the gateway sent.

    An ACK is matched against ``sent`` (frames sent and not yet answered) on
    ``(node_id, seq, command_id)`` and consumes that entry. The only other ACK acted on
    is the node's own stop report (DONE/ERROR when a command ends on the node): it
    must name the command that is active for that node, with that command's seq, and
    clears it. Anything else (a replayed capture, a duplicate, an ACK for a frame never
    sent) is logged as ``ack_ignored`` and changes no state: no seq jump, no
    ``active`` change, no statistics. The MAC only proves a node once sent the ACK,
    not that it answers this gateway's current frame.
    """
    entry = sent.take(ack) if sent is not None else None
    cur = active.get(ack.node_id) if active is not None else None
    for_active = cur is not None and cur.command_id == ack.command_id
    node_stop = (entry is None and for_active and cur.seq == ack.seq
                 and ack.status in (ACK_DONE, ACK_ERROR))
    if entry is None and not node_stop:
        rec.acks_ignored += 1
        store.event(now, "ack_ignored",
                    f"ACK from node {ack.node_id} (seq {ack.seq}, command {ack.command_id}, "
                    f"status {ack.status}) answers no outstanding frame; ignored")
        return
    kind = entry.kind if entry is not None else "node_stop"
    store.ack(now, ack)
    if kind == "command":
        rec.acks += 1
        pending.pop(ack.command_id, None)
        latency = (time.monotonic() - entry.sent_at) * 1000.0
        rec.latencies.append(latency)
        store.update_command_ack(ack.command_id, ack.node_id, round(latency, 1), ack.status)
    if ack.status == ACK_ACCEPTED:
        if kind == "command":
            rec.commands_accepted += 1
            cmd = entry.cmd
            watts = entry.expected_w if entry.expected_w is not None else cmd.power_limit_w
            rec.accepted_kwh += watts * cmd.duration_s / 3_600_000.0
            if active is not None and not cmd.cancel:
                active[cmd.node_id] = cmd
        return               # keepalive / cancel / sync answered: nothing else changes
    if ack.status == ACK_DONE:
        if for_active or kind == "command":
            rec.commands_completed += 1
            store.event(now, "command_done",
                        f"Node {ack.node_id} completed command {ack.command_id} "
                        f"at SoC {ack.soc_pct}%")
        if for_active:
            active.pop(ack.node_id, None)
        return
    if kind == "command":
        rec.commands_refused += 1
    if for_active:
        active.pop(ack.node_id, None)
    if ack.status == ACK_REFUSED_REPLAY and seqs is not None and entry is not None:
        if seqs.refused(entry.epoch):
            rec.seq_jumps += 1
            store.event(now, "seq_jump",
                        f"Node {ack.node_id} refused seq {ack.seq} as a replay; command seq "
                        f"moved to {seqs.value} (jump {seqs.jumps}/{seqs.MAX_JUMPS})")
        elif seqs.jumps >= seqs.MAX_JUMPS:
            store.event(now, "seq_jump_capped",
                        f"Node {ack.node_id} refused seq {ack.seq}; seq jump cap "
                        f"{seqs.MAX_JUMPS} reached this session, not jumping")
    store.event(now, "command_refused",
                f"Node {ack.node_id} refused {kind} {ack.command_id}: "
                f"status {ack.status}, SoC {ack.soc_pct}%")


def _write_live_summary(rec, registry, args, start, pending, complete, authenticated=True,
                        seqs=None):
    """Write live evidence atomically; a partial file is still honest evidence.

    During a run the dashboard needs a summary before the process exits, and a
    crashed run should leave the last snapshot rather than nothing. The final
    write marks the session closed.
    """
    summary = rec.summary()
    summary.update({
        "mode": "live",
        "label": ("LIVE LoRa: measured on the gateway radio" if authenticated else
                  "LIVE LoRa (INSECURE DEV: frames not authenticated)"),
        "transport": args.transport,
        "protocol_version": 2 if authenticated else 1,
        "start": start.isoformat(),
        "updated": datetime.now(IST).isoformat(),
        "session_open": not complete,
        "nodes": [n.summary() for n in registry.all()],
        "pending_commands_at_exit": len(pending) if complete else None,
        "seq_horizon_used": seqs.horizon_used() if seqs is not None else None,
        "seq_horizon": SeqCounter.HORIZON,
        "key_rotation_due": seqs.rotation_due() if seqs is not None else None,
        "note": ("Latency and packet success are measured from the radio, not simulated."
                 if complete else
                 "Session in progress: this summary refreshes every 10 s."),
    })
    path = os.path.join(DATA_DIR, "live_summary.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, default=str)
    try:
        os.replace(tmp, path)
    except OSError:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=1, default=str)
    return summary


def _handle_live_frame(raw, now, ctx):
    """Decode and apply one received frame. Raises on malformed input."""
    key, registry, store, rec, args, supervisor = (
        ctx["key"], ctx["registry"], ctx["store"], ctx["rec"], ctx["args"], ctx["supervisor"])
    try:
        frame = decode_frame(raw, key=key)
    except ValueError as exc:
        if "MAC" in str(exc) or "v1" in str(exc):
            rec.auth_failures += 1
            store.event(now, "auth_failed", str(exc))
        else:
            rec.bad_frames += 1
            store.event(now, "bad_frame", str(exc))
        return
    if frame.msg_type == TELEMETRY:
        tel = decode_telemetry(frame)
        if tel.soc_injected and not getattr(args, "insecure_dev", False):
            # bench1 demonstrator image: SoC is typed in, not measured. Never dispatch
            # against it outside --insecure-dev (it also only speaks the DEV_KEY).
            store.event(now, "soc_injected_rejected",
                        f"Node {tel.node_id} reports a bench-injected SoC; ignored")
            return
        if not registry.accept_seq(tel.node_id, tel.seq):
            rec.replay_rejected += 1
            store.event(now, "replay_rejected",
                        f"Telemetry seq {tel.seq} from node {tel.node_id} already seen")
            return
        existing = registry.get(tel.node_id)
        prev_seq = existing.last_seq if existing else None
        ctx["seqs"].note_telemetry(tel.node_id, tel.seq)
        node = registry.update_from_telemetry(
            tel, now, capacity_wh=args.capacity_wh, max_discharge_w=args.max_discharge_w)
        if not tel.relay_energised:
            ctx["active"].pop(tel.node_id, None)
        if prev_seq is not None:
            missed = (tel.seq - prev_seq - 1) % 0x10000
            if 0 < missed < 1000:
                rec.telemetry_lost += missed
                rec.telemetry_sent += missed
        rec.telemetry_sent += 1
        rec.telemetry_received += 1
        rec.soc_min = min(rec.soc_min, node.soc)
        if node.soc < supervisor.reserve_soc - 0.05:
            rec.reserve_breaches += 1
        store.telemetry(now, tel)
        if existing is None and ctx.get("send") is not None:
            # Fresh-start handshake: a node with no saved seq floor (first boot, flash
            # loss) refuses discharge until an authenticated command has set its
            # anti-replay window. A cancel is safe in every state, so send one now.
            try:
                ctx["send"](_cancel(tel.node_id, ctx["dispatcher"]), "sync")
                rec.cancels_sent += 1
                store.event(now, "sync", f"Node {tel.node_id} first heard: sync cancel sent")
            except Exception as exc:  # noqa: BLE001
                store.event(now, "sync_error", f"Node {tel.node_id}: {exc}")
    elif frame.msg_type == ACK:
        ack = decode_ack(frame)
        _handle_ack(ack, now, store, rec, ctx["pending"], ctx["active"], ctx["seqs"],
                    ctx["sent"])
    elif frame.msg_type == COMMAND:
        store.event(now, "unexpected_frame", f"Command frame heard from node id {frame.node_id}")


def run_live(args):
    """Live gateway loop. Fails safe: any exit path sends cancels and commits the log."""
    key = getattr(args, "key", None)
    if args.transport == "spi":
        driver = lora_driver.from_env("spi")
    elif args.transport == "serial":
        driver = lora_driver.from_env("serial")
    else:
        raise SystemExit("live mode needs --transport spi or serial")
    prof = profile.load_profile()
    dispatcher = GatewayDispatcher(duration_min=args.duration_min)
    supervisor = SafetySupervisor(cfg=dispatcher.cfg)
    registry = NodeRegistry(stale_after_s=STALE_AFTER_S)
    store = None
    duty_pct = float(getattr(args, "duty_cycle_pct", None) or DUTY_BUDGET_PCT)
    gw_duty = DutyCycleBudget(pct=duty_pct, now_s=time.monotonic())
    rec = Recorder(dispatcher)
    start = datetime.now(IST)
    pending = {}
    summary = None
    stop = {"now": False, "signal": None}

    def _stop(signum=None, *_):
        stop["now"] = True
        stop["signal"] = signum

    previous = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, _stop)

    seqs = SeqCounter(state_path=os.path.join(DATA_DIR, "live_seq_state.json"), key=key)
    if seqs.next_command_id:
        dispatcher._next_id = max(1, min(65535, seqs.next_command_id))
    for node_id, hwm in seqs.telemetry_hwm.items():
        registry.restore_seq(node_id, hwm)
    sent = SentFrames()
    ctx = {"key": key, "registry": registry, "rec": rec, "args": args,
           "supervisor": supervisor, "pending": pending, "active": {}, "seqs": seqs,
           "sent": sent, "dispatcher": dispatcher}

    def send(cmd, kind):
        """Transmit a command frame. Keepalives are non-urgent: they wait for duty
        credit (returns False); commands and cancels always go out and are counted."""
        now_m = time.monotonic()
        if kind == "keepalive" and not gw_duty.can_send(now_m, COMMAND_AIRTIME_MS):
            rec.keepalives_deferred += 1
            return False
        cmd.seq = seqs.next()
        sent.add(cmd, kind, seqs.jumps)
        gw_duty.record(now_m, COMMAND_AIRTIME_MS)
        rec.gateway_airtime_ms += COMMAND_AIRTIME_MS
        driver.send(encode_command(cmd, key=key))
        return True

    ctx["send"] = send

    try:
        store = Store(reset=True, commit_interval_s=COMMIT_EVERY_S)
        ctx["store"] = store
        if key is None:
            store.event(start, "insecure_dev",
                        "No LoRa key: frames are NOT authenticated (development only).")
        if seqs.key_rotated:
            store.event(start, "key_rotated",
                        "Network key changed since the last run: telemetry replay windows "
                        "and the seq horizon restart; command seqs keep counting.")
        rotation_warned = False
        t0 = time.time()
        next_dispatch = 0.0
        next_sample = 0.0
        next_keepalive = KEEPALIVE_S
        print("Live gateway running. Ctrl+C / SIGTERM stops and cancels every node.")
        while not stop["now"]:
            elapsed = (time.time() - t0) * args.speed
            if elapsed > args.hours * 3600:
                break
            now = datetime.now(IST)
            hour = (args.start_hour + elapsed / 3600.0) % 24
            grid_kw = profile.at(prof, hour)

            raw = driver.recv(timeout_s=0.2)
            if raw is not None:
                try:
                    _handle_live_frame(raw, now, ctx)
                except Exception as exc:  # noqa: BLE001 - malformed input must not kill the loop
                    rec.bad_frames += 1
                    store.event(now, "bad_frame", f"{type(exc).__name__}: {exc}")

            nodes = registry.all()

            if elapsed >= next_dispatch:
                next_dispatch += DISPATCH_S
                online = [n for n in nodes if n.online]
                if online:
                    decision = dispatcher.plan(grid_kw, online, duration_min=args.duration_min)
                    decision = _apply_safety(decision, online, supervisor, now, store)
                    rec.dispatch_events += 1
                    rec.commanded_kwh += sum(_expected_kwh(decision, c) for c in decision.commands)
                    for cmd in decision.commands:
                        cmd.seq = seqs.next()
                        gw_duty.record(time.monotonic(), COMMAND_AIRTIME_MS)
                        rec.gateway_airtime_ms += COMMAND_AIRTIME_MS
                        _deliver_live(driver, cmd, now, store, rec, pending, key=key,
                                      expected_w=decision.expected_w.get(cmd.command_id),
                                      sent=sent, epoch=seqs.jumps)
                    store.dispatch(now, decision, dispatcher.discom_recommendation(decision))

            if elapsed >= next_keepalive:
                interval = keepalive_interval_s(len(ctx["active"]), KEEPALIVE_S, duty_pct)
                if interval > NODE_TIMEOUT_S / 2 and interval != rec.keepalive_interval_s:
                    store.event(now, "keepalive_budget",
                                f"{len(ctx['active'])} active nodes: the duty budget allows a "
                                f"keepalive every {interval:.0f} s; one lost keepalive will "
                                f"trip the {NODE_TIMEOUT_S:.0f} s node heartbeat (fail-safe)")
                rec.keepalive_interval_s = interval
                next_keepalive += interval * args.speed
                for node_id, cmd in sorted(ctx["active"].items()):
                    ka = Command(cmd.node_id, 0, cmd.command_id, cmd.duration_s,
                                 cmd.power_limit_w, cmd.flags)
                    try:
                        if send(ka, "keepalive"):
                            rec.keepalives_sent += 1
                    except Exception as exc:  # noqa: BLE001
                        rec.keepalives_lost += 1
                        store.event(now, "keepalive_error", f"Node {node_id}: {exc}")

            for command_id, cmd in supervisor.expired(pending, time.monotonic()):
                pending.pop(command_id, None)
                if cmd is None:
                    continue
                try:
                    send(_cancel(cmd.node_id, dispatcher), "cancel")
                    rec.cancels_sent += 1
                    detail = f"Command {command_id} timed out without an ACK; cancel sent."
                except Exception as exc:  # noqa: BLE001
                    detail = f"Command {command_id} timed out; cancel send failed: {exc}"
                ctx["active"].pop(cmd.node_id, None)
                store.event(now, "command_expired", detail)

            rec.elapsed_s = time.time() - t0
            if elapsed >= next_sample:
                next_sample += STEP_S
                relief = _relief_kw(nodes)
                rec.grid_before.append(grid_kw)
                rec.grid_after.append(max(0.0, grid_kw - relief))
                store.grid(now, grid_kw, relief)
                rec.delivered_kwh = sum(n.discharged_kwh for n in nodes)
                seqs.save_if_dirty()
                if not rotation_warned and seqs.rotation_due():
                    rotation_warned = True
                    store.event(now, "key_rotation_due",
                                f"{seqs.horizon_used()} seqs used under this key (horizon "
                                f"{seqs.HORIZON}); rotate SAANJH_LORA_KEY, see docs/SECURITY.md")
                _write_live_summary(rec, registry, args, start, pending, complete=False,
                                    authenticated=key is not None, seqs=seqs)

            for n in registry.mark_stale(now):
                ctx["active"].pop(n.node_id, None)
                try:
                    send(_cancel(n.node_id, dispatcher), "cancel")
                    rec.cancels_sent += 1
                    rec.stale_cancels += 1
                    detail = (f"Node {n.node_id} missed the {STALE_AFTER_S:.0f} s telemetry "
                              f"window; cancel sent (node's own heartbeat timeout is the "
                              f"backstop).")
                except Exception as exc:  # noqa: BLE001
                    detail = (f"Node {n.node_id} missed the {STALE_AFTER_S:.0f} s telemetry "
                              f"window; cancel send failed ({exc}); relying on node "
                              f"heartbeat timeout.")
                store.event(now, "node_stale", detail)
            store.maybe_commit()
    finally:
        reason = {signal.SIGTERM: "SIGTERM", signal.SIGINT: "SIGINT"}.get(stop["signal"], "exit")
        for node in registry.all():
            try:
                send(_cancel(node.node_id, dispatcher), "cancel")
                rec.cancels_sent += 1
                if store is not None:
                    store.event(datetime.now(IST), "shutdown",
                                f"Cancel sent to node {node.node_id} ({reason}); relay returns to grid.")
            except Exception as exc:  # noqa: BLE001
                if store is not None:
                    store.event(datetime.now(IST), "shutdown_error",
                                f"Cancel to node {node.node_id} failed: {exc}")
        seqs.save(next_command_id=dispatcher._next_id)
        try:
            summary = _write_live_summary(rec, registry, args, start, pending, complete=True,
                                          authenticated=key is not None, seqs=seqs)
        except Exception as exc:  # noqa: BLE001
            print(f"live summary write failed: {exc}", file=sys.stderr)
        if store is not None:
            store.close()
        try:
            driver.close()
        except Exception:  # noqa: BLE001
            pass
        for sig, handler in previous.items():
            if handler is not None:
                try:
                    signal.signal(sig, handler)
                except (TypeError, ValueError):
                    pass
    print(json.dumps(summary, indent=1))
    return summary


def resolve_live_key(insecure_dev=False, env=None):
    """Return the LoRa key for live mode, or exit if none is configured.

    ``SAANJH_LORA_KEY`` must hold the network key in hex. The public DEV_KEY is refused
    unless ``--insecure-dev``. With ``--insecure-dev`` and no key, frames are sent and
    accepted unauthenticated (v1); real firmware ignores v1 commands, so this only
    works with fake radios and bench sniffing.
    """
    env = os.environ if env is None else env
    key = parse_key(env.get(LIVE_KEY_ENV))
    if key is None and not insecure_dev:
        raise SystemExit(f"live mode needs {LIVE_KEY_ENV}=<hex key> (or --insecure-dev "
                         f"for unauthenticated development use)")
    if key == DEV_KEY and not insecure_dev:
        raise SystemExit("refusing the public development key in live mode; set a real "
                         f"{LIVE_KEY_ENV} or pass --insecure-dev")
    return key


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["replay", "live"], default="replay")
    ap.add_argument("--nodes", type=int, default=3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--duration-min", type=int, default=45)
    ap.add_argument("--packet-loss", type=float, default=0.02)
    ap.add_argument("--start", default=None, help="ISO timestamp for replay")
    ap.add_argument("--start-hour", type=float, default=16.0)
    ap.add_argument("--hours", type=float, default=6.0)
    ap.add_argument("--opt-out-hour", type=float, default=19.0)
    ap.add_argument("--transport", choices=["spi", "serial"], default="spi")
    ap.add_argument("--speed", type=float, default=1.0, help="live clock multiplier")
    # Default = firmware SAANJH_BATTERY_CAPACITY_WH (bench node battery).
    ap.add_argument("--capacity-wh", type=float, default=76.8)
    ap.add_argument("--max-discharge-w", type=float, default=700.0)
    ap.add_argument("--duty-cycle-pct", type=float, default=DUTY_BUDGET_PCT,
                    help="gateway airtime budget in %% (G.S.R. 853(E) Table I limit: 1)")
    ap.add_argument("--insecure-dev", action="store_true",
                    help="live mode without SAANJH_LORA_KEY (unauthenticated, dev only)")
    a = ap.parse_args(argv)
    if a.mode == "replay":
        return run_replay(a)
    a.key = resolve_live_key(a.insecure_dev)
    return run_live(a)


if __name__ == "__main__":
    main()
