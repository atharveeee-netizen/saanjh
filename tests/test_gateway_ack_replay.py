"""Replayed ACKs and gateway anti-replay state (fix round FR-A, items 1, 2 and 6).

An ACK's MAC proves that a node sent it once, not that it answers the frame the gateway
sent just now. These tests replay captured, authentic ACKs into the live loop and check
that they change nothing: no seq jump, no dropped keepalives, no statistics. They also
cover the persisted telemetry window, key rotation and the fresh-start sync cancel.
Adapted from the independent verifier's attack scripts (attack_live.py, attack2.py).
"""
import sqlite3
import time
from datetime import datetime, timezone
from types import SimpleNamespace

from gateway import protocol as P
from gateway import service
from gateway.nodes import NodeState

KEY = b"0123456789abcdef0123456789abcdef"
NOW = datetime(2026, 5, 20, 19, 0, tzinfo=timezone.utc)


class Radio:
    def __init__(self, frames=(), react=None):
        self.frames = list(frames)
        self.sent = []
        self.react = react

    def recv(self, timeout_s=0.2):
        time.sleep(0.002)
        if self.react is not None:
            out = self.react(self)
            if out is not None:
                return out
        return self.frames.pop(0) if self.frames else None

    def send(self, raw):
        self.sent.append(raw)

    def close(self):
        pass


def _live(monkeypatch, tmp_path, radio, hours=0.0005, capacity_wh=76.8, key=KEY,
          duty_cycle_pct=None):
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(service.lora_driver, "from_env", lambda transport: radio)
    monkeypatch.setattr(service.signal, "signal", lambda *a: None)
    args = SimpleNamespace(transport="serial", duration_min=45, start_hour=19.4, hours=hours,
                           speed=1.0, capacity_wh=capacity_wh, max_discharge_w=700.0,
                           key=key, insecure_dev=False, duty_cycle_pct=duty_cycle_pct)
    return service.run_live(args)


def _cmds(radio):
    return [P.decode_command(P.decode_frame(r, key=KEY)) for r in radio.sent]


def _events(tmp_path, kind):
    db = sqlite3.connect(tmp_path / "gateway.sqlite")
    rows = db.execute("select detail from events where kind=?", (kind,)).fetchall()
    db.close()
    return [r[0] for r in rows]


TEL = P.encode_telemetry(P.Telemetry(101, 1, 13300, 0, 90, P.F_RESERVE_OK, 29), key=KEY)


def test_replayed_refused_replay_acks_do_not_move_the_seq(tmp_path, monkeypatch, capsys):
    """70 captured ACK_REFUSED_REPLAY frames: the command seq must not jump."""
    captured = P.encode_ack(P.Ack(101, 1234, 77, P.ACK_REFUSED_REPLAY, 80), key=KEY)
    radio = Radio([TEL] + [captured] * 70)
    summary = _live(monkeypatch, tmp_path, radio, hours=0.001, capacity_wh=1800.0)
    capsys.readouterr()
    cmds = _cmds(radio)
    assert any(c.discharge for c in cmds), "a discharge must be outstanding during the attack"
    seqs = [c.seq for c in cmds]
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs))), f"seq jumped: {seqs}"
    assert summary["seq_jumps"] == 0
    assert summary["acks_ignored"] == 70
    assert summary["acks_received"] == 0 and summary["commands_refused"] == 0
    assert len(_events(tmp_path, "ack_ignored")) == 70


def test_genuine_refusal_jumps_once_even_if_its_ack_is_replayed(tmp_path, monkeypatch, capsys):
    """A real refusal of a frame the gateway sent jumps once; replays of it do nothing."""
    state = {"ack": None, "n": 0}

    def react(radio):
        if state["ack"] is None:
            for c in _cmds(radio):
                if c.discharge:
                    state["ack"] = P.encode_ack(
                        P.Ack(101, c.seq, c.command_id, P.ACK_REFUSED_REPLAY, 90), key=KEY)
                    break
        if state["ack"] is not None and state["n"] < 40:
            state["n"] += 1
            return state["ack"]
        return None

    radio = Radio([TEL], react=react)
    summary = _live(monkeypatch, tmp_path, radio, hours=0.001, capacity_wh=1800.0)
    capsys.readouterr()
    assert summary["seq_jumps"] == 1
    assert summary["acks_ignored"] == 39
    seqs = [c.seq for c in _cmds(radio)]
    gaps = [b - a for a, b in zip(seqs, seqs[1:])]
    assert sum(1 for g in gaps if g > 1) == 1 and max(gaps) == 2 * service.SeqCounter.BLOCK + 1


def _accepting_node(replay_done):
    """Fake node: accepts the first discharge; optionally injects a replayed old DONE."""
    state = {"phase": 0, "n": 0}

    def react(radio):
        if state["phase"] == 0:
            for c in _cmds(radio):
                if c.discharge:
                    state.update(phase=1, cid=c.command_id, seq=c.seq)
                    return P.encode_ack(P.Ack(101, c.seq, c.command_id, P.ACK_ACCEPTED, 90),
                                        key=KEY)
        if state["phase"] == 1:
            state["phase"] = 2
            if replay_done:
                # Authentic DONE captured from an earlier command run (old seq).
                return P.encode_ack(P.Ack(101, 5, state["cid"], P.ACK_DONE, 90), key=KEY)
        state["n"] += 1
        if state["n"] % 20 == 0:     # keep telemetry fresh so the node does not go stale
            return P.encode_telemetry(P.Telemetry(
                101, 1 + state["n"], 13300, 300, 90,
                P.F_RESERVE_OK | P.F_RELAY_ENERGISED, 29), key=KEY)
        return None

    return state, react


def test_replayed_done_ack_does_not_stop_keepalives(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(service, "KEEPALIVE_S", 0.2)
    counts = {}
    for replay in (False, True):
        out = tmp_path / str(replay)
        out.mkdir()
        state, react = _accepting_node(replay)
        radio = Radio([TEL], react=react)
        # Seconds-long run: lift the airtime budget so keepalives follow KEEPALIVE_S.
        summary = _live(monkeypatch, out, radio, hours=0.0006, capacity_wh=1800.0,
                        duty_cycle_pct=100.0)
        capsys.readouterr()
        ka = [c for c in _cmds(radio) if c.discharge and c.command_id == state["cid"]
              and c.seq != state["seq"]]
        counts[replay] = len(ka)
        assert summary["keepalives_sent"] == len(ka)
        assert summary["commands_completed"] == 0
    assert counts[False] >= 3
    assert counts[True] >= counts[False] - 1, counts


def _handle(ack, active, sent, seqs=None):
    rec, store = service.Recorder(), _Store()
    service._handle_ack(ack, NOW, store, rec, {}, active, seqs, sent)
    return rec, store


class _Store:
    def __init__(self):
        self.acks, self.events = [], []

    def ack(self, now, ack):
        self.acks.append(ack)

    def update_command_ack(self, *args):
        pass

    def event(self, now, kind, detail):
        self.events.append((kind, detail))


def test_ack_must_match_an_outstanding_frame_and_is_consumed_once():
    sent = service.SentFrames()
    cmd = P.Command(101, 40, 9, 600, 300)
    sent.add(cmd, "command")
    active = {}
    ack = P.Ack(101, 40, 9, P.ACK_ACCEPTED, 90)
    rec, _ = _handle(P.Ack(101, 40, 8, P.ACK_ACCEPTED, 90), active, sent)  # wrong command_id
    assert rec.acks_ignored == 1 and not active
    rec, _ = _handle(ack, active, sent)
    assert rec.commands_accepted == 1 and active[101] is cmd
    rec, _ = _handle(ack, active, sent)                                      # replayed
    assert rec.acks_ignored == 1 and rec.commands_accepted == 0


def test_node_stop_ack_must_name_the_active_command_and_its_seq():
    cmd = P.Command(101, 40, 9, 600, 300)
    sent = service.SentFrames()
    active = {101: cmd}
    for bad in (P.Ack(101, 5, 9, P.ACK_DONE, 75),        # old seq
                P.Ack(101, 40, 8, P.ACK_DONE, 75),       # other command
                P.Ack(101, 40, 9, P.ACK_REFUSED_REPLAY, 75)):
        rec, _ = _handle(bad, active, sent)
        assert rec.acks_ignored == 1 and active == {101: cmd}, bad
    rec, store = _handle(P.Ack(101, 40, 9, P.ACK_DONE, 71), active, sent)
    assert rec.commands_completed == 1 and active == {}
    assert store.events[0][0] == "command_done"
    rec, _ = _handle(P.Ack(101, 40, 9, P.ACK_DONE, 71), active, sent)        # replayed
    assert rec.acks_ignored == 1 and rec.commands_completed == 0


def test_refusal_for_a_non_active_command_never_pops_the_active_one():
    cmd = P.Command(101, 40, 9, 600, 300)
    other = P.Command(101, 41, 10, 0, 0, P.C_CANCEL)
    sent = service.SentFrames()
    sent.add(other, "cancel")
    active = {101: cmd}
    _handle(P.Ack(101, 41, 10, P.ACK_ERROR, 70), active, sent)
    assert active == {101: cmd}


def test_seq_jump_is_once_per_epoch_and_capped():
    seqs = service.SeqCounter()
    for _ in range(5):
        seqs.next()
    assert seqs.refused(0) is True
    after = seqs.value
    assert seqs.refused(0) is False and seqs.value == after, "frame sent before the jump"
    for _ in range(service.SeqCounter.MAX_JUMPS + 5):
        seqs.refused(seqs.jumps)
    assert seqs.jumps == service.SeqCounter.MAX_JUMPS


def test_telemetry_window_survives_gateway_restart(tmp_path, monkeypatch, capsys):
    frames = [P.encode_telemetry(P.Telemetry(101, s, 13300, 0, 60, 0, 29), key=KEY)
              for s in (500, 501)]
    _live(monkeypatch, tmp_path, Radio(frames), hours=0.0002)
    capsys.readouterr()
    newer = P.encode_telemetry(P.Telemetry(101, 502, 13300, 0, 60, 0, 29), key=KEY)
    summary = _live(monkeypatch, tmp_path, Radio([frames[0], frames[1], newer]), hours=0.0002)
    capsys.readouterr()
    assert summary["replay_rejected"] == 2, "telemetry from before the restart replayed"
    assert summary["telemetry_received"] == 1


def test_key_rotation_resets_telemetry_window_and_horizon(tmp_path):
    path = str(tmp_path / "seq.json")
    a = service.SeqCounter(state_path=path, key=KEY)
    for _ in range(300):
        a.next()
    a.note_telemetry(101, 900)
    a.note_telemetry(101, 950)
    a.save()
    b = service.SeqCounter(state_path=path, key=KEY)
    assert not b.key_rotated and b.telemetry_hwm == {101: 950}
    assert b.seqs_since_key >= 300 and b.telemetry_since_key == {101: 50}
    c = service.SeqCounter(state_path=path, key=b"k" * 32)
    assert c.key_rotated and c.telemetry_hwm == {} and c.seqs_since_key == 0
    assert c.next() > 300, "command seqs keep counting across a rotation"


def test_rotation_due_when_half_the_horizon_is_used():
    s = service.SeqCounter(key=KEY)
    s.note_telemetry(101, 1)
    s.note_telemetry(101, service.SeqCounter.ROTATE_WARN)
    assert not s.rotation_due()
    s.note_telemetry(101, service.SeqCounter.ROTATE_WARN + 1)
    assert s.rotation_due()


def test_first_telemetry_triggers_a_sync_cancel(tmp_path, monkeypatch, capsys):
    tel = P.encode_telemetry(P.Telemetry(101, 1, 13300, 0, 60, 0, 29), key=KEY)
    radio = Radio([tel, tel])
    _live(monkeypatch, tmp_path, radio, hours=0.0002)
    capsys.readouterr()
    cmds = _cmds(radio)
    assert cmds[0].cancel and cmds[0].node_id == 101
    assert len(_events(tmp_path, "sync")) == 1


def test_node_model_fresh_start_refuses_discharge_until_synced():
    n = NodeState(node_id=101, soc=95.0, require_sync=True)
    assert n.apply_command(P.Command(101, 10, 1, 600, 300)) == P.ACK_REFUSED_REPLAY
    assert not n.relay
    assert n.apply_command(P.Command(101, 11, 2, 600, 300)) == P.ACK_ACCEPTED
    m = NodeState(node_id=101, soc=95.0, require_sync=True)
    assert m.apply_command(P.Command(101, 10, 1, 0, 0, P.C_CANCEL)) == P.ACK_ACCEPTED
    assert m.apply_command(P.Command(101, 11, 2, 600, 300)) == P.ACK_ACCEPTED
