"""Tests for OpenAPI schema export and route coverage."""
from __future__ import annotations

import json
from pathlib import Path

from backend.main import app
from scripts import export_openapi

ROOT = Path(__file__).resolve().parent.parent
OPENAPI_PATH = ROOT / "docs" / "openapi.json"


def test_openapi_schema_matches_committed_file():
    assert OPENAPI_PATH.exists(), "Run: python scripts/export_openapi.py"
    assert export_openapi.main(["--check"]) == 0


def test_openapi_covers_all_api_routes():
    schema = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert schema["openapi"].startswith("3.")
    assert schema["info"]["title"] == "SAANJH API"

    app_paths = {
        route.path
        for route in app.routes
        if getattr(route, "path", "").startswith("/api/")
    }
    schema_paths = set(schema["paths"].keys())
    assert app_paths == schema_paths
    assert len(schema_paths) >= 15


def test_openapi_check_detects_drift(tmp_path: Path):
    out = tmp_path / "openapi.json"
    assert export_openapi.main(["--output", str(out), "--check"]) == 1
    assert export_openapi.main(["--output", str(out)]) == 0
    assert export_openapi.main(["--output", str(out), "--check"]) == 0

    out.write_text('{"openapi": "3.1.0", "paths": {}}\n', encoding="utf-8")
    assert export_openapi.main(["--output", str(out), "--check"]) == 1
