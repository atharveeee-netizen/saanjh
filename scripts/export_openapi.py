"""Export or verify the FastAPI OpenAPI schema for the SAANJH replay API.

    python scripts/export_openapi.py           # write docs/openapi.json
    python scripts/export_openapi.py --check   # verify docs/openapi.json is up to date
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.main import app  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "openapi.json"


def render_schema() -> str:
    schema = app.openapi()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT,
                        help="path to openapi.json (default: docs/openapi.json)")
    parser.add_argument("--check", action="store_true",
                        help="exit non-zero if docs/openapi.json is missing or stale")
    args = parser.parse_args(argv)

    expected = render_schema()
    if args.check:
        if not args.output.exists():
            print(f"OpenAPI check FAILED: missing {args.output}", file=sys.stderr)
            return 1
        actual = args.output.read_text(encoding="utf-8")
        if actual != expected:
            print(f"OpenAPI check FAILED: {args.output} differs from backend/main.py; "
                  f"run python scripts/export_openapi.py", file=sys.stderr)
            return 1
        print(f"OpenAPI schema in sync ({args.output})")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(expected, encoding="utf-8")
    print(f"Wrote OpenAPI schema to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
