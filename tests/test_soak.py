"""Bounded multi-hour gateway replay soak test verifying long-run invariants."""
from __future__ import annotations

from pathlib import Path
import time
from types import SimpleNamespace

from gateway import service
from gateway.backup import verify_database


def test_12_hour_replay_soak_invariants(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path))
    args = SimpleNamespace(
        nodes=5,
        seed=23,
        duration_min=45,
        packet_loss=0.10,
        start=None,
        start_hour=14.0,
        hours=12.0,
        opt_out_hour=18.5,
    )
    started = time.monotonic()
    summary = service.run_replay(args)
    elapsed_s = time.monotonic() - started
    capsys.readouterr()

    # Bounded runtime (well under 30 s budget)
    assert elapsed_s < 30.0

    # Hard safety invariants
    assert summary["reserve_breaches"] == 0
    assert summary["soc_min_pct"] >= 70.0

    # Accounting conservation invariants
    assert summary["telemetry_sent"] > 0
    assert summary["telemetry_sent"] == summary["telemetry_received"] + summary["telemetry_lost"]
    assert summary["commands_sent"] == summary["commands_delivered"] + summary["command_losses"]
    assert summary["commands_delivered"] >= summary["commands_accepted"]
    assert summary["battery_energy_delivered_kwh"] >= 0.0

    # Opt-out event logged and database passes integrity check
    assert any(ev["kind"] == "opt_out" for ev in summary["events"])
    assert verify_database(tmp_path / "gateway.sqlite") == (True, "ok")
