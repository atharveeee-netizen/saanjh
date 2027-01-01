"""Tests for SQLite backup, integrity verification, and atomic restore (gateway/backup.py)."""
from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import pytest

from gateway.backup import backup_database, main as backup_main, restore_database, verify_database


def _make_sample_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript("""
            CREATE TABLE telemetry(ts TEXT, node_id INTEGER, soc_pct REAL);
            INSERT INTO telemetry VALUES ('2026-05-20T18:00:00+05:30', 101, 82.0);
            INSERT INTO telemetry VALUES ('2026-05-20T18:00:10+05:30', 102, 90.0);
        """)
        conn.commit()
    finally:
        conn.close()


def test_backup_verify_and_restore_roundtrip(tmp_path: Path):
    src = tmp_path / "gateway.sqlite"
    bak = tmp_path / "backups" / "gateway.bak.sqlite"
    dst = tmp_path / "restored.sqlite"
    _make_sample_db(src)

    assert verify_database(src) == (True, "ok")
    out = backup_database(src, bak)
    assert out == bak
    assert verify_database(bak) == (True, "ok")

    conn = sqlite3.connect(str(src))
    try:
        conn.execute("DELETE FROM telemetry")
        conn.commit()
    finally:
        conn.close()

    restore_database(bak, dst)
    rconn = sqlite3.connect(str(dst))
    try:
        rows = rconn.execute("SELECT node_id, soc_pct FROM telemetry ORDER BY node_id").fetchall()
    finally:
        rconn.close()
    assert rows == [(101, 82.0), (102, 90.0)]


def test_corrupt_and_missing_files_rejected(tmp_path: Path):
    missing = tmp_path / "missing.sqlite"
    ok, msg = verify_database(missing)
    assert not ok and "does not exist" in msg

    with pytest.raises(FileNotFoundError):
        backup_database(missing, tmp_path / "out.sqlite")

    with pytest.raises(FileNotFoundError):
        restore_database(missing, tmp_path / "dst.sqlite")

    corrupt = tmp_path / "corrupt.sqlite"
    corrupt.write_bytes(b"not a valid sqlite database payload at all" * 50)
    ok_corrupt, _ = verify_database(corrupt)
    assert not ok_corrupt

    with pytest.raises(ValueError, match="integrity check"):
        backup_database(corrupt, tmp_path / "out.sqlite")

    with pytest.raises(ValueError, match="integrity check"):
        restore_database(corrupt, tmp_path / "dst.sqlite")


def test_backup_cli(tmp_path: Path):
    src = tmp_path / "gw.sqlite"
    bak = tmp_path / "gw.bak.sqlite"
    dst = tmp_path / "gw.restored.sqlite"
    _make_sample_db(src)

    assert backup_main(["backup", "--src", str(src), "--dst", str(bak)]) == 0
    assert backup_main(["verify", "--path", str(bak)]) == 0
    assert backup_main(["restore", "--backup", str(bak), "--dst", str(dst)]) == 0
    assert backup_main(["verify", "--path", str(tmp_path / "nope.sqlite")]) == 1


def test_paths_with_uri_special_characters(tmp_path: Path):
    """A '?', '#' or '%' in the path must not be parsed as URI syntax."""
    q = "" if os.name == "nt" else "?"  # Windows does not allow '?' in file names
    odd = tmp_path / f"dir {q}#%20 x"
    odd.mkdir()
    src = odd / f"gate#way{q}.sqlite"
    _make_sample_db(src)
    assert verify_database(src) == (True, "ok")
    bak = backup_database(src, odd / "bak%41.sqlite")
    assert verify_database(bak) == (True, "ok")
