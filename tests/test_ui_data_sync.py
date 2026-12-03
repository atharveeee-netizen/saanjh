"""Tests for scripts/sync_ui_data.py."""
from __future__ import annotations

from pathlib import Path

from scripts import sync_ui_data


def test_sync_and_check_roundtrip(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    (src / "dt_DT-0423").mkdir(parents=True)
    (src / "meta.json").write_text('{"ok": true}\n', encoding="utf-8")
    (src / "dt_DT-0423" / "days.json").write_text('[{"date": "2023-05-01"}]\n', encoding="utf-8")

    # Missing dst fails check
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst), "--check"]) == 1

    # Sync succeeds and passes check
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst)]) == 0
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst), "--check"]) == 0

    # Extra stale file in dst is flagged by check and cleaned on re-sync
    extra = dst / "stale.json"
    extra.write_text("stale", encoding="utf-8")
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst), "--check"]) == 1

    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst)]) == 0
    assert not extra.exists()
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst), "--check"]) == 0


def test_sync_detects_content_drift(tmp_path: Path):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    src.mkdir()
    (src / "fleet.json").write_text('{"v": 1}', encoding="utf-8")

    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst)]) == 0
    (dst / "fleet.json").write_text('{"v": 2}', encoding="utf-8")
    assert sync_ui_data.main(["--source", str(src), "--dest", str(dst), "--check"]) == 1


def test_repo_backend_data_sync_check():
    assert sync_ui_data.main([]) == 0
    assert sync_ui_data.main(["--check"]) == 0
