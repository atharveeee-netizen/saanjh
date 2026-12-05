"""SQLite backup, integrity verification, and atomic restore for the DT gateway.

Uses SQLite's online backup API (`Connection.backup`) and writes through a
staging file before `os.replace()`, so partial copies never overwrite good
backups or live databases. Connections are closed deterministically for Windows
compatibility.

    python -m gateway.backup backup  --src gateway/data/gateway.sqlite --dst gateway/data/backups/gateway.bak.sqlite
    python -m gateway.backup verify  --path gateway/data/backups/gateway.bak.sqlite
    python -m gateway.backup restore --backup gateway/data/backups/gateway.bak.sqlite --dst gateway/data/gateway.sqlite
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sqlite3
import sys


def _ro_uri(path: Path) -> str:
    """Read-only SQLite URI for ``path`` with the path percent-escaped.

    A raw f-string breaks on paths containing ``?``, ``#`` or ``%`` (SQLite would
    treat the rest as URI parameters), so build it with ``Path.as_uri()``.
    """
    return f"{Path(path).resolve().as_uri()}?mode=ro"


def verify_database(path: str | Path) -> tuple[bool, str]:
    """Run PRAGMA integrity_check on a SQLite database file."""
    db_path = Path(path)
    if not db_path.exists():
        return False, f"database file does not exist: {db_path}"
    if not db_path.is_file() or db_path.stat().st_size == 0:
        return False, f"database file is empty or not a regular file: {db_path}"

    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(_ro_uri(db_path), uri=True)
        rows = conn.execute("PRAGMA integrity_check").fetchall()
        messages = [r[0] for r in rows]
        if messages == ["ok"]:
            return True, "ok"
        return False, "; ".join(messages)
    except sqlite3.DatabaseError as exc:
        return False, f"sqlite error: {exc}"
    finally:
        if conn is not None:
            conn.close()


def backup_database(src: str | Path, dst: str | Path) -> Path:
    """Create a verified online SQLite backup from src to dst atomically."""
    src_path = Path(src)
    dst_path = Path(dst)
    if not src_path.exists():
        raise FileNotFoundError(f"source database missing: {src_path}")

    ok, detail = verify_database(src_path)
    if not ok:
        raise ValueError(f"source database failed integrity check: {detail}")

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dst_path.with_name(f".{dst_path.name}.tmp.{os.getpid()}")
    if tmp_path.exists():
        tmp_path.unlink()

    src_conn: sqlite3.Connection | None = None
    dst_conn: sqlite3.Connection | None = None
    try:
        src_conn = sqlite3.connect(_ro_uri(src_path), uri=True)
        dst_conn = sqlite3.connect(str(tmp_path))
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        if dst_conn is not None:
            dst_conn.close()
        if src_conn is not None:
            src_conn.close()

    ok_bak, detail_bak = verify_database(tmp_path)
    if not ok_bak:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"backup failed verification: {detail_bak}")

    os.replace(tmp_path, dst_path)
    return dst_path


def restore_database(backup: str | Path, dst: str | Path) -> Path:
    """Verify backup and restore it atomically to dst."""
    backup_path = Path(backup)
    dst_path = Path(dst)
    if not backup_path.exists():
        raise FileNotFoundError(f"backup database missing: {backup_path}")

    ok, detail = verify_database(backup_path)
    if not ok:
        raise ValueError(f"backup failed integrity check: {detail}")

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dst_path.with_name(f".{dst_path.name}.restore.{os.getpid()}")
    if tmp_path.exists():
        tmp_path.unlink()

    bak_conn: sqlite3.Connection | None = None
    tmp_conn: sqlite3.Connection | None = None
    try:
        bak_conn = sqlite3.connect(_ro_uri(backup_path), uri=True)
        tmp_conn = sqlite3.connect(str(tmp_path))
        bak_conn.backup(tmp_conn)
        tmp_conn.commit()
    finally:
        if tmp_conn is not None:
            tmp_conn.close()
        if bak_conn is not None:
            bak_conn.close()

    ok_stage, detail_stage = verify_database(tmp_path)
    if not ok_stage:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"staged restore failed verification: {detail_stage}")

    os.replace(tmp_path, dst_path)
    return dst_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_bak = sub.add_parser("backup", help="create a verified SQLite backup")
    p_bak.add_argument("--src", required=True, type=Path)
    p_bak.add_argument("--dst", required=True, type=Path)

    p_ver = sub.add_parser("verify", help="verify SQLite PRAGMA integrity_check")
    p_ver.add_argument("--path", required=True, type=Path)

    p_res = sub.add_parser("restore", help="restore a verified backup atomically")
    p_res.add_argument("--backup", required=True, type=Path)
    p_res.add_argument("--dst", required=True, type=Path)

    args = parser.parse_args(argv)

    try:
        if args.cmd == "backup":
            out = backup_database(args.src, args.dst)
            print(f"Backup verified and written: {out}")
            return 0
        if args.cmd == "verify":
            ok, msg = verify_database(args.path)
            print(f"{'OK' if ok else 'FAIL'}: {msg}")
            return 0 if ok else 1
        if args.cmd == "restore":
            out = restore_database(args.backup, args.dst)
            print(f"Restored verified database: {out}")
            return 0
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
