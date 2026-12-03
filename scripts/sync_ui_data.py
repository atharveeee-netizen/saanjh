"""Sync static replay bundles from backend/data/ into ui/public/data/.

    python scripts/sync_ui_data.py           # copy backend/data -> ui/public/data
    python scripts/sync_ui_data.py --check   # verify identical file set and SHA-256 hashes
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC = ROOT / "backend" / "data"
DEFAULT_DST = ROOT / "ui" / "public" / "data"


def _file_hashes(base: Path) -> dict[str, str]:
    if not base.exists():
        return {}
    out: dict[str, str] = {}
    for p in sorted(base.rglob("*")):
        if p.is_file():
            rel = p.relative_to(base).as_posix()
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def check_sync(src: Path, dst: Path) -> tuple[bool, list[str]]:
    """Return (ok, messages) comparing source and destination trees."""
    if not src.exists():
        return False, [f"Source directory missing: {src}"]
    if not dst.exists():
        return False, [f"Destination directory missing: {dst}"]
    src_hashes = _file_hashes(src)
    dst_hashes = _file_hashes(dst)
    if not src_hashes:
        return False, [f"Source directory is empty: {src}"]

    diffs: list[str] = []
    for rel in sorted(set(src_hashes) - set(dst_hashes)):
        diffs.append(f"missing in destination: {rel}")
    for rel in sorted(set(dst_hashes) - set(src_hashes)):
        diffs.append(f"extra in destination: {rel}")
    for rel in sorted(set(src_hashes) & set(dst_hashes)):
        if src_hashes[rel] != dst_hashes[rel]:
            diffs.append(f"hash mismatch: {rel}")
    return len(diffs) == 0, diffs


def sync_trees(src: Path, dst: Path) -> int:
    """Copy src to dst cleanly, replacing stale destination files."""
    if not src.exists():
        raise FileNotFoundError(f"Source directory missing: {src}")
    src_hashes = _file_hashes(src)
    if not src_hashes:
        raise ValueError(f"Source directory contains no files: {src}")

    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return len(src_hashes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SRC,
                        help="source data directory (default: backend/data)")
    parser.add_argument("--dest", type=Path, default=DEFAULT_DST,
                        help="destination data directory (default: ui/public/data)")
    parser.add_argument("--check", action="store_true",
                        help="check that dest matches source without modifying files")
    args = parser.parse_args(argv)

    if args.check:
        ok, diffs = check_sync(args.source, args.dest)
        if not ok:
            print("UI data sync check FAILED:", file=sys.stderr)
            for d in diffs[:20]:
                print(f"  {d}", file=sys.stderr)
            if len(diffs) > 20:
                print(f"  ... and {len(diffs) - 20} more", file=sys.stderr)
            return 1
        print(f"UI data in sync ({len(_file_hashes(args.source))} files)")
        return 0

    count = sync_trees(args.source, args.dest)
    print(f"Synced {count} files: {args.source} -> {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
