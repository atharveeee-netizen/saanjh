"""Fault-injection tests across LoRa protocol, safety supervisor, replay, and storage."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import struct
from types import SimpleNamespace

import pytest

from gateway import service
from gateway.backup import restore_database, verify_database
from gateway.nodes import NodeState
from gateway.protocol import (
    ACK_REFUSED_OPT_OUT,
    ACK_REFUSED_RESERVE,
    C_DISCHARGE,
    HEADER,
    MAGIC,
    AntiReplayFilter,
    Command,
    crc16,
    decode_frame,
    encode_frame,
)
from gateway.safety import SafetySupervisor

NOW = datetime(2026, 11, 15, 19, 0, tzinfo=timezone.utc)


def test_malformed_protocol_frames_rejected():
    # Short frame
    with pytest.raises(ValueError, match="frame too short"):
        decode_frame(b"SJ\x01")

    # Bad magic
    with pytest.raises(ValueError, match="bad magic"):
        decode_frame(b"XX\x01\x01\x65\x00\x00\x00")

    # Unsupported version
    bad_ver = HEADER.pack(MAGIC, 9, 1, 101) + b"\x00\x00"
    bad_ver += struct.pack("<H", crc16(bad_ver))
    with pytest.raises(ValueError, match="unsupported version"):
        decode_frame(bad_ver)

    # Unknown message type with valid header and CRC
    unknown_type = HEADER.pack(MAGIC, 1, 0x7F, 101) + b"\x00\x00"
    unknown_type += struct.pack("<H", crc16(unknown_type))
    with pytest.raises(ValueError, match="unknown message type"):
        decode_frame(unknown_type)

    # Corrupted CRC on otherwise valid frame
    valid = bytearray(encode_frame(1, 101, b"\x01\x02"))
    valid[-2] ^= 0x01
    with pytest.raises(ValueError, match="bad CRC"):
        decode_frame(bytes(valid))


def test_anti_replay_wraparound_and_stale_window():
    rf = AntiReplayFilter(window_size=16)
    assert rf.check_and_update(65534) is True
    assert rf.check_and_update(65535) is True
    assert rf.check_and_update(0) is True      # 16-bit wraparound accepted
    assert rf.check_and_update(1) is True
    assert rf.check_and_update(65535) is True  # slightly delayed within 16-packet window
    assert rf.check_and_update(65535) is False # duplicate rejected
    assert rf.check_and_update(65500) is False # outside 16-packet window rejected


def test_safety_and_node_fault_modes():
    sup = SafetySupervisor(reserve_soc=70.0, stale_after_s=30.0)
    nodes = [
        NodeState(node_id=101, soc=90.0, online=True, last_seen=NOW - timedelta(seconds=31)),
        NodeState(node_id=102, soc=90.0, online=False, last_seen=NOW),
        NodeState(node_id=103, soc=90.0, opted_out=True, online=True, last_seen=NOW),
        NodeState(node_id=104, soc=70.0, online=True, last_seen=NOW),
    ]
    cmds = [Command(n.node_id, 1, idx, 300, 350, C_DISCHARGE) for idx, n in enumerate(nodes, start=1)]
    cmds.append(Command(999, 1, 99, 300, 350, C_DISCHARGE))

    allowed, rejected = sup.filter_commands(cmds, nodes, NOW)
    assert allowed == []
    assert len(rejected) == 5
    reasons = {r["node_id"]: r["reason"] for r in rejected}
    assert "stale" in reasons[101]
    assert reasons[102] == "offline"
    assert reasons[103] == "opted out"
    assert "reserve" in reasons[104]
    assert reasons[999] == "unknown node"

    # Node-level independent enforcement
    assert nodes[2].apply_command(Command(103, 1, 3, 300, 350, C_DISCHARGE)) == ACK_REFUSED_OPT_OUT
    assert nodes[3].apply_command(Command(104, 1, 4, 300, 350, C_DISCHARGE)) == ACK_REFUSED_RESERVE

    # Node discharging down to reserve must auto-stop at 70.0%
    n = NodeState(node_id=105, capacity_wh=100.0, soc=71.0, load_w=500.0)
    assert n.apply_command(Command(105, 1, 5, 3600, 500, C_DISCHARGE)) == 0
    n.tick(60.0)
    assert n.soc >= 70.0
    assert n.relay is False


def test_full_packet_loss_replay_fails_safe(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path))
    args = SimpleNamespace(
        nodes=3, seed=11, duration_min=45, packet_loss=1.0,
        start=None, start_hour=18.0, hours=0.5, opt_out_hour=18.2,
    )
    summary = service.run_replay(args)
    capsys.readouterr()

    assert summary["telemetry_received"] == 0
    assert summary["telemetry_lost"] == summary["telemetry_sent"]
    assert summary["commands_delivered"] == 0
    assert summary["reserve_breaches"] == 0
    assert summary["soc_min_pct"] >= 70.0


def test_corrupted_sqlite_backup_leaves_live_db_intact(tmp_path: Path):
    live = tmp_path / "gateway.sqlite"
    conn = sqlite3.connect(str(live))
    try:
        conn.execute("CREATE TABLE events(ts TEXT, kind TEXT)")
        conn.execute("INSERT INTO events VALUES ('2026-05-20T18:00:00', 'ok')")
        conn.commit()
    finally:
        conn.close()

    corrupt_bak = tmp_path / "corrupt.sqlite"
    corrupt_bak.write_bytes(b"\x00" * 4096)

    with pytest.raises(ValueError, match="integrity check"):
        restore_database(corrupt_bak, live)

    assert verify_database(live) == (True, "ok")
