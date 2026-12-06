"""The illustrative City Grid model (dashboard/city_sim.py).

Smoke test, the invariants the model must keep, and parity with the golden file that the
TypeScript copy (ui/src/console/citySim.ts) is checked against in ui/e2e/unit.spec.ts.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dashboard.city_sim import CITY_DTS, MODES, SCENARIOS, golden, simulate_city

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "ui" / "e2e" / "fixtures" / "city_sim_golden.json"
KEYS = ["t", "dt_id"]
OUTCOME = ["net_kw", "loading_pct", "tail_voltage_v", "homes_ok", "homes_banded", "homes_shed", "status"]


def _run(scenario, mode):
    return simulate_city(scenario, mode).sort_values(KEYS).reset_index(drop=True)


def test_smoke_every_scenario_and_mode():
    for s in SCENARIOS:
        for m in MODES:
            df = simulate_city(s, m)
            assert len(df) == 96 * len(CITY_DTS)
            assert (df["homes_ok"] + df["homes_banded"] + df["homes_shed"] == df["homes"]).all()
            assert (df[["homes_ok", "homes_banded", "homes_shed", "net_kw"]] >= 0).all().all()
            assert df["bess_soc_pct"].between(0, 100).all()
    with pytest.raises(ValueError):
        simulate_city("deficit", "magic")


def test_deterministic():
    assert simulate_city("heatwave", "saanjh").equals(simulate_city("heatwave", "saanjh"))


@pytest.mark.parametrize("scenario", [s for s in SCENARIOS if not SCENARIOS[s][3]])
def test_saanjh_never_worse_than_baseline(scenario):
    s, b = _run(scenario, "saanjh"), _run(scenario, "baseline")
    assert (s["homes_shed"] <= b["homes_shed"]).all()
    if scenario != "normal":
        assert s["homes_shed"].sum() < b["homes_shed"].sum()


def test_feeder_open_gives_saanjh_equal_to_baseline():
    s, b = _run("feeder_open", "saanjh"), _run("feeder_open", "baseline")
    assert s[OUTCOME].equals(b[OUTCOME])
    short = s[s["in_deficit"]]
    assert len(short) and (short["homes_shed"] == short["homes"]).all()
    assert (short["bess_kw"] == 0).all() and (short["lora_kw"] == 0).all()


def test_loading_varies_with_homes_not_just_rating():
    snap = _run("deficit", "saanjh").query("t == 78")
    assert snap["loading_pct"].round(0).nunique() >= 4
    assert snap["net_kw"].round(1).nunique() == len(CITY_DTS)


def test_no_frequency_or_physics_claims():
    src = (ROOT / "dashboard" / "city_sim.py").read_text(encoding="utf-8")
    ui = (ROOT / "ui" / "src" / "console" / "CityGrid.tsx").read_text(encoding="utf-8")
    for text in (src, ui):
        assert "Hz" not in text
        assert "physics-grounded" not in text.lower()
    assert "Illustrative model" in ui


def test_golden_file_matches_the_python_model():
    """Regenerate with: python -m dashboard.city_sim --golden ui/e2e/fixtures/city_sim_golden.json"""
    assert json.loads(GOLDEN.read_text(encoding="utf-8")) == json.loads(json.dumps(golden()))
