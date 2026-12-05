"""Live gateway path with a fake radio: telemetry in, command out, ACK in, evidence out.

The replay test covers the simulated node. This test covers the live loop itself:
the serial/SPI boundary is replaced by a fake driver, so the code that decodes
telemetry, plans a command, sends it, handles the ACK and writes the live summary
runs exactly as it does on the bench.
"""
import json
import pytest
import sqlite3
import time
from types import SimpleNamespace

from gateway import protocol, service


class FakeRadio:
    """Returns one telemetry frame, acknowledges each discharge command once."""

    def __init__(self):
        self.sent = []
        self.acked = set()
        self.closed = False
        self.summary_path = None
        self.saw_summary = False
        self.telemetry = protocol.encode_telemetry(
            protocol.Telemetry(
                node_id=101,
                seq=1,
                battery_mv=13300,
                load_w=300,
                soc_pct=80,
                flags=protocol.F_RESERVE_OK,
                temp_c=29,
            )
        )
        self.first = True

    def recv(self, timeout_s=0.2):
        time.sleep(min(timeout_s, 0.02))
        if self.summary_path is not None and self.summary_path.exists():
            self.saw_summary = True
        if self.first:
            self.first = False
            return self.telemetry
        for raw in self.sent:
            frame = protocol.decode_frame(raw)
            if frame.msg_type != protocol.COMMAND:
                continue
            cmd = protocol.decode_command(frame)
            if cmd.cancel or cmd.command_id in self.acked:
                continue
            self.acked.add(cmd.command_id)
            return protocol.encode_ack(
                protocol.Ack(
                    node_id=cmd.node_id,
                    seq=cmd.seq,          # a real node echoes the command's seq
                    command_id=cmd.command_id,
                    status=protocol.ACK_ACCEPTED,
                    soc_pct=80,
                )
            )
        return None

    def send(self, raw):
        self.sent.append(raw)

    def close(self):
        self.closed = True


def test_live_mode_logs_telemetry_command_and_ack(tmp_path, monkeypatch, capsys):
    radio = FakeRadio()
    radio.summary_path = tmp_path / "live_summary.json"
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(service.lora_driver, "from_env", lambda transport: radio)
    monkeypatch.setattr(service.signal, "signal", lambda *args: None)

    args = SimpleNamespace(
        transport="serial",
        duration_min=45,
        start_hour=19.4,
        hours=0.001,
        speed=1.0,
        capacity_wh=1800.0,
        max_discharge_w=700.0,
    )
    summary = service.run_live(args)
    capsys.readouterr()

    assert summary["mode"] == "live"
    assert summary["transport"] == "serial"
    assert summary["telemetry_received"] == 1
    assert summary["packet_success_pct"] == 100.0
    assert summary["commands_sent"] >= 1
    assert summary["commands_delivered"] == summary["commands_sent"]
    assert summary["acks_received"] >= 1
    assert summary["commands_accepted"] >= 1
    assert summary["soc_min_pct"] == 80.0
    assert summary["reserve_breaches"] == 0
    assert radio.closed
    assert radio.saw_summary

    last = protocol.decode_command(protocol.decode_frame(radio.sent[-1]))
    assert last.node_id == 101 and last.cancel

    written = json.loads((tmp_path / "live_summary.json").read_text(encoding="utf-8"))
    assert written["mode"] == "live"
    assert written["session_open"] is False
    assert written["commands_accepted"] >= 1
    assert written["pending_commands_at_exit"] == 0

    db = sqlite3.connect(tmp_path / "gateway.sqlite")
    assert db.execute("select count(*) from telemetry").fetchone()[0] == 1
    assert db.execute("select count(*) from commands").fetchone()[0] >= 1
    assert db.execute("select count(*) from acks").fetchone()[0] >= 1
    db.close()


KEY = b"0123456789abcdef0123456789abcdef"


class ScriptedRadio:
    """Returns the given frames in order, then nothing; records what is sent."""

    def __init__(self, frames):
        self.frames = list(frames)
        self.sent = []

    def recv(self, timeout_s=0.2):
        time.sleep(0.002)
        return self.frames.pop(0) if self.frames else None

    def send(self, raw):
        self.sent.append(raw)

    def close(self):
        pass


def _live(monkeypatch, tmp_path, radio, **over):
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(service.lora_driver, "from_env", lambda transport: radio)
    monkeypatch.setattr(service.signal, "signal", lambda *args: None)
    args = SimpleNamespace(transport="serial", duration_min=45, start_hour=19.4,
                           hours=0.0005, speed=1.0, capacity_wh=1800.0,
                           max_discharge_w=700.0, key=KEY)
    for k, v in over.items():
        setattr(args, k, v)
    return service.run_live(args)


def test_live_key_is_required_and_dev_key_refused():
    with pytest.raises(SystemExit):
        service.resolve_live_key(False, env={})
    with pytest.raises(SystemExit):
        service.resolve_live_key(False, env={"SAANJH_LORA_KEY": protocol.DEV_KEY.hex()})
    assert service.resolve_live_key(True, env={}) is None
    assert service.resolve_live_key(False, env={"SAANJH_LORA_KEY": KEY.hex()}) == KEY


def test_live_with_key_rejects_unauthenticated_and_replayed(tmp_path, monkeypatch, capsys):
    tel = protocol.Telemetry(101, 5, 13300, 0, 90, protocol.F_RESERVE_OK, 29)
    good = protocol.encode_telemetry(tel, key=KEY)
    frames = [
        protocol.encode_telemetry(tel),                       # v1, no MAC
        protocol.encode_telemetry(tel, key=b"w" * 32),        # wrong key
        good,
        good,                                                 # replayed
    ]
    radio = ScriptedRadio(frames)
    summary = _live(monkeypatch, tmp_path, radio)
    capsys.readouterr()
    assert summary["auth_failures"] == 2
    assert summary["replay_rejected"] == 1
    assert summary["telemetry_received"] == 1
    # Everything the gateway sent is authenticated with the key and has a fresh seq.
    cmds = [protocol.decode_command(protocol.decode_frame(r, key=KEY)) for r in radio.sent]
    assert cmds and cmds[-1].cancel
    seqs = [c.seq for c in cmds]
    assert 0 not in seqs and len(set(seqs)) == len(seqs)


def test_live_never_measured_node_sized_at_nominal_load(tmp_path, monkeypatch, capsys):
    tel = protocol.Telemetry(101, 1, 13300, 0, 95, protocol.F_RESERVE_OK, 29)
    radio = ScriptedRadio([protocol.encode_telemetry(tel, key=KEY)])
    _live(monkeypatch, tmp_path, radio)
    capsys.readouterr()
    cmds = [protocol.decode_command(protocol.decode_frame(r, key=KEY)) for r in radio.sent]
    discharge = [c for c in cmds if c.discharge]
    assert discharge, "a never-measured node should still be dispatched"
    # Unmeasured load: the limit is the inverter rating, not a 50 W placeholder.
    assert discharge[0].power_limit_w == 700


def test_live_stale_node_gets_a_real_cancel(tmp_path, monkeypatch, capsys):
    from gateway.registry import NodeRegistry
    monkeypatch.setattr(service, "NodeRegistry", lambda stale_after_s=30.0: NodeRegistry(0.05))
    tel = protocol.Telemetry(101, 1, 13300, 0, 60, 0, 29)   # below reserve: no dispatch
    radio = ScriptedRadio([protocol.encode_telemetry(tel, key=KEY)])
    _live(monkeypatch, tmp_path, radio, hours=0.0001)
    capsys.readouterr()
    cmds = [protocol.decode_command(protocol.decode_frame(r, key=KEY)) for r in radio.sent]
    assert sum(1 for c in cmds if c.cancel) >= 2, "stale cancel + shutdown cancel expected"
    db = sqlite3.connect(tmp_path / "gateway.sqlite")
    detail = db.execute("select detail from events where kind='node_stale'").fetchone()[0]
    db.close()
    assert "cancel sent" in detail


def test_live_seq_counter_survives_restart(tmp_path):
    path = str(tmp_path / "seq.json")
    a = service.SeqCounter(state_path=path)
    first = [a.next() for _ in range(3)]
    a.save()
    b = service.SeqCounter(state_path=path)
    assert b.next() > max(first) + 256
