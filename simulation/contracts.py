"""Versioned contracts for SAANJH result bundles and gateway evidence.

The simulation writes several JSON files. Dashboards, docs and tests read them.
This module is the single contract layer: it validates the files we commit and
exports JSON Schema so a renamed or missing key is caught before it reaches the
write-up.

Usage::

    python -m simulation.contracts                 # validate all committed bundles
    python -m simulation.contracts --write-schemas # regenerate schemas/
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(BASE_DIR, "simulation", "results")
SCHEMA_DIR = os.path.join(BASE_DIR, "schemas")


class ContractModel(BaseModel):
    """Allow extra fields so a result bundle can grow without breaking old readers."""

    model_config = ConfigDict(extra="allow")


class TelemetryV1(ContractModel):
    __doc__ = 'Decoded TELEMETRY payload. On air it travels in a protocol-v2 frame: header(6, version=2) | payload | HMAC-SHA256 truncated to 4 bytes | CRC-16 (gateway/protocol.py). load_w is measured only while the relay is on and is 0 otherwise.'

    node_id: int = Field(ge=1, le=65535)
    seq: int = Field(ge=0, le=65535)
    battery_mv: int = Field(ge=0)
    load_w: int = Field(ge=0)
    soc_pct: int = Field(ge=0, le=100)
    flags: int = Field(default=0, ge=0, le=255)
    temp_c: int = Field(default=25, ge=-128, le=127)
    reserved: int = Field(default=0, ge=0, le=65535)


class CommandV1(ContractModel):
    __doc__ = "Decoded COMMAND payload. On air it travels in a protocol-v2 frame: header(6, version=2) | payload | HMAC-SHA256 truncated to 4 bytes | CRC-16 (gateway/protocol.py). seq must be fresh for the node's 64-entry anti-replay window; the gateway never sends seq 0. power_limit_w is the load the gateway budgeted (the relay cannot throttle): the node stops if measured load exceeds it by max(50 W, 20 %) for more than 5 s."

    node_id: int = Field(ge=1, le=65535)
    seq: int = Field(ge=0, le=65535)
    command_id: int = Field(ge=0, le=65535)
    duration_s: int = Field(ge=0, le=65535)
    power_limit_w: int = Field(ge=0, le=65535)
    flags: int = Field(default=1, ge=0, le=255)


class AckV1(ContractModel):
    __doc__ = 'Decoded ACK payload. On air it travels in a protocol-v2 frame: header(6, version=2) | payload | HMAC-SHA256 truncated to 4 bytes | CRC-16 (gateway/protocol.py). status: 0 accepted, 1 refused (reserve), 2 refused (opt-out), 3 done, 4 error, 5 refused (replayed seq).'

    node_id: int = Field(ge=1, le=65535)
    seq: int = Field(ge=0, le=65535)
    command_id: int = Field(ge=0, le=65535)
    status: int = Field(ge=0, le=5)  # 5 = ACK_REFUSED_REPLAY (protocol v2)
    soc_pct: int = Field(ge=0, le=100)


class DispatchDecisionV1(ContractModel):
    grid_load_kw: float = Field(ge=0)
    limit_kw: float = Field(ge=0)
    gap_kw: float = Field(ge=0)
    already_kw: float = Field(default=0, ge=0)
    commanded_kw: float = Field(ge=0)
    expected_relief_kw: float = Field(ge=0)
    residual_kw: float = Field(ge=0)
    action: str
    reason: str = ""
    commands: list[dict[str, Any]] = Field(default_factory=list)


class ReliabilityBundle(ContractModel):
    label: str
    seeds: int = Field(ge=1)
    window: str
    scenarios: dict[str, Any]


class EnergyReconciliation(ContractModel):
    target_kwh: float = Field(ge=0)
    battery_kwh: float = Field(ge=0)
    deferred_kwh: float = Field(ge=0)
    delivered_kwh: float = Field(ge=0)
    unmet_kwh: float = Field(ge=0)
    delivered_pct_of_claim: float = Field(ge=0)
    battery_share_pct: float = Field(ge=0)
    deferred_share_pct: float = Field(ge=0)
    unmet_share_pct: float = Field(ge=0)
    identity: str
    adds_up: bool

    @model_validator(mode="after")
    def _identity_holds(self):
        if abs((self.battery_kwh + self.deferred_kwh) - self.delivered_kwh) > 2e-3:
            raise ValueError("battery_kwh + deferred_kwh must equal delivered_kwh")
        if abs((self.delivered_kwh + self.unmet_kwh) - self.target_kwh) > 2e-3:
            raise ValueError("delivered_kwh + unmet_kwh must equal target_kwh")
        if not self.adds_up:
            raise ValueError("energy balance is marked as not adding up")
        return self


class EnergyBalanceBundle(ContractModel):
    label: str
    scenario: str
    seed: int = Field(ge=0)
    legacy_claim: dict[str, Any]
    simulated_event: dict[str, Any]
    best_45_min: dict[str, Any]
    reconciliation: EnergyReconciliation
    fleet_requirement: dict[str, Any]
    notes: list[str] = Field(default_factory=list)


class LowIncomeBundle(ContractModel):
    label: str
    scenario: str
    seeds: int = Field(ge=1)
    adoption_levels: list[float]
    groups: dict[str, Any]
    inputs: dict[str, Any]
    notes: list[str] = Field(default_factory=list)
    best_case: Optional[dict[str, Any]] = None


class OverloadBundle(ContractModel):
    label: str
    scenario: str
    seeds: int = Field(ge=1)
    stress_transformer_kva: float = Field(gt=0)
    stress_transformer_rating_kw: float = Field(gt=0)
    dispatch_target_pct: float = Field(gt=0, le=100)
    legacy_audit: dict[str, Any]
    baseline: dict[str, Any]
    adoption_sweep: list[dict[str, Any]]
    storage_sweep_at_60pct_adoption: list[dict[str, Any]]
    minimum: dict[str, Any]
    service_ladder: list[dict[str, Any]]
    limits: list[str] = Field(default_factory=list)


class RobustnessBundle(ContractModel):
    label: str
    scenario: str
    seeds: int = Field(ge=1)
    baseline: dict[str, Any]
    cases: list[dict[str, Any]]
    limits: list[str] = Field(default_factory=list)


class CalibrationBundle(ContractModel):
    label: str
    site: dict[str, Any]
    weather_label: str
    annual: dict[str, Any]
    calibration_targets: dict[str, Any]
    evening_profile_clear_summer: dict[str, Any]
    cases: dict[str, Any]
    forecast: dict[str, Any]
    honest_read: list[str] = Field(default_factory=list)


class Stat(ContractModel):
    """Monte Carlo summary of one metric."""

    mean: float
    p10: float
    p90: float


class PolicyMetrics(ContractModel):
    """One policy's annual metric block (all four policies share it)."""

    label: Optional[str] = None
    essential_supply_availability: Stat
    outage_hours_per_home: Stat
    feeder_open_hours_per_home: Stat
    outage_hours_dt_level_per_home: Stat
    meter_trip_hours_per_home: Stat
    meter_trips_per_affected_home_event: Optional[Stat] = None
    banded_hours_per_home: Stat
    energy_not_served_kwh: Stat
    dt_peak_loading_pct: Stat
    reliability_indices: dict[str, Any]
    by_segment: dict[str, Any]


class SaanjhMetrics(PolicyMetrics):
    flexibility: dict[str, Any]


class FeederTripModel(ContractModel):
    label: str
    feeder_open_share: float = Field(ge=0, le=1)
    description: str
    counting: str
    effect_by_share: list[dict[str, Any]]


class RegimeA(ContractModel):
    label: str
    feeder_open_share: float = Field(ge=0, le=1)
    seeds: int = Field(ge=1)
    same_as_top_level: bool
    summary: dict[str, dict[str, float]]


class RegimeB(ContractModel):
    label: str
    feeder_open_share: float = Field(ge=0, le=1)
    seeds: int = Field(ge=1)
    summary: dict[str, dict[str, float]]
    baseline: PolicyMetrics
    baseline_per_home: PolicyMetrics
    saanjh_no_battery: SaanjhMetrics
    saanjh: SaanjhMetrics


class Regimes(ContractModel):
    """dt_allocation: the DISCOM trims supply per transformer (headline, equal to the
    top-level policy blocks). feeder_opening: today's 11 kV feeder opening."""
    dt_allocation: RegimeA
    feeder_opening: RegimeB


class RightSized(ContractModel):
    """SAANJH with the right-sized battery (economics base case), rerun on every headline
    seed under regime dt_allocation."""
    capacity_kwh: float = Field(gt=0)
    power_kw: float = Field(gt=0)
    seeds: int = Field(ge=1)
    rule: str
    saanjh: SaanjhMetrics
    essential_household_hours_preserved: Stat


class AnnualScenario(ContractModel):
    calibration: dict[str, Any]
    regimes: Regimes
    right_sized: Optional[RightSized] = None
    baseline: PolicyMetrics
    baseline_per_home: PolicyMetrics
    saanjh_no_battery: SaanjhMetrics
    saanjh: SaanjhMetrics
    feeder_trip_model: FeederTripModel
    essential_household_hours_preserved: Stat


class AnnualSection(ContractModel):
    label: str
    seeds: int = Field(ge=1)
    days: int = Field(ge=1)
    site: dict[str, Any]
    scope: str
    scenarios: dict[str, AnnualScenario]


class EconomicsAnnual(ContractModel):
    benefits_total: float
    opex_total: float
    cost_battery_charging: float
    cost_energy_purchase: float = Field(ge=0)
    cost_band_compensation: float = Field(ge=0)
    benefit_dfpo: float


class Societal(ContractModel):
    unserved_kwh_avoided_per_year: float
    voll_breakeven_per_kwh: Optional[float] = None
    blended_voll_per_kwh: Optional[float] = None
    note: str


class EconomicsMode(ContractModel):
    """``primary_npv`` excludes the DFPO credit (Uttar Pradesh has no DFPO); ``discom_npv``
    includes it (secondary)."""
    battery_option: str
    annual: EconomicsAnnual
    capex: dict[str, float]
    discom_npv: float
    no_dfpo_npv: float
    primary_npv: float
    primary_payback_years: Optional[float] = None
    discom_margin: dict[str, Any]
    societal: Societal
    payback_years: Optional[float] = None
    simple_payback_years: Optional[float] = None
    payback_note: str


class BatteryOption(ContractModel):
    capacity_kwh: float
    power_kw: float
    capex: float
    npv: float
    no_dfpo_npv: float
    payback: Optional[float] = None


class BatteryOptions(ContractModel):
    new_lfp: BatteryOption
    second_life: BatteryOption
    right_sized_new_lfp: dict[str, Any]


class EconomicsScenario(ContractModel):
    """Base case (reliability_only): right-sized new LFP pack."""
    reliability_only: EconomicsMode
    with_peak_shaving: EconomicsMode
    base_case: str
    primary_npv: float
    primary_payback_years: Optional[float] = None
    no_dfpo_npv: float
    societal: Societal
    battery_options: BatteryOptions
    regime: str
    regime_feeder_opening: dict[str, Any]


class EconomicsSection(ContractModel):
    label: str
    base_case: str
    primary_basis: str
    scenarios: dict[str, EconomicsScenario]


class ResultsBundle(ContractModel):
    """The canonical annual bundle. Sections are validated by their own modules."""

    evening_peak_case: dict[str, Any]
    load_calibration: dict[str, Any]
    annual: AnnualSection
    sensitivity: dict[str, Any]
    figures: dict[str, Any]
    forecast: dict[str, Any]
    economics: EconomicsSection
    pypsa_validation: Optional[dict[str, Any]] = None


class GatewaySummaryV1(ContractModel):
    mode: Optional[Literal["replay", "live"]] = None
    label: Optional[str] = None
    telemetry_sent: Optional[int] = Field(default=None, ge=0)
    telemetry_received: Optional[int] = Field(default=None, ge=0)
    telemetry_lost: Optional[int] = Field(default=None, ge=0)
    packet_success_pct: Optional[float] = Field(default=None, ge=0, le=100)
    commands_sent: Optional[int] = Field(default=None, ge=0)
    commands_delivered: Optional[int] = Field(default=None, ge=0)
    command_losses: Optional[int] = Field(default=None, ge=0)
    command_success_pct: Optional[float] = Field(default=None, ge=0, le=100)
    commands_accepted: Optional[int] = Field(default=None, ge=0)
    commands_refused: Optional[int] = Field(default=None, ge=0)
    commands_completed: Optional[int] = Field(default=None, ge=0)
    acks_received: Optional[int] = Field(default=None, ge=0)
    command_ack_pct: Optional[float] = Field(default=None, ge=0, le=100)
    mean_command_latency_ms: Optional[float] = Field(default=None, ge=0)
    p95_command_latency_ms: Optional[float] = Field(default=None, ge=0)
    soc_min_pct: Optional[float] = Field(default=None, ge=0, le=100)
    reserve_breaches: Optional[int] = Field(default=None, ge=0)
    battery_energy_delivered_kwh: Optional[float] = Field(default=None, ge=0)
    dispatch_target_kw: Optional[float] = Field(default=None, ge=0)
    transformer_rating_kw: Optional[float] = Field(default=None, ge=0)
    grid_peak_before_kw: Optional[float] = Field(default=None, ge=0)
    grid_peak_after_kw: Optional[float] = Field(default=None, ge=0)
    overload_minutes_before: Optional[int] = Field(default=None, ge=0)
    overload_minutes_after: Optional[int] = Field(default=None, ge=0)
    dispatch_events: Optional[int] = Field(default=None, ge=0)
    commanded_kwh: Optional[float] = Field(default=None, ge=0)
    accepted_kwh: Optional[float] = Field(default=None, ge=0)
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    notes: Optional[str] = None
    note: Optional[str] = None


class RollupPolicy(ContractModel):
    homes: int = Field(ge=1)
    saifi: float = Field(ge=0)
    saidi_min: float = Field(ge=0)
    caidi_min: Optional[float] = None
    outage_hours_per_home: float = Field(ge=0)
    customer_interruptions: float = Field(ge=0)
    customer_minutes: float = Field(ge=0)
    energy_not_served_kwh: float = Field(ge=0)
    essential_supply_availability: Optional[float] = Field(default=None, ge=0, le=1)


class RollupGroup(ContractModel):
    dt_ids: list[str]
    homes: int = Field(ge=1)
    baseline: RollupPolicy
    saanjh: RollupPolicy


class RollupFeeder(RollupGroup):
    feeder_11kv: str


class RollupSubdivision(RollupGroup):
    name: str
    feeders: list[str]


class RollupDT(ContractModel):
    """One DT in the roll-up. ``equipped`` is False for a DT without a SAANJH gateway; its
    ``saanjh`` block is then its baseline (SAANJH applies only to equipped DTs)."""
    dt_id: str
    feeder_11kv: str
    homes: int = Field(ge=1)
    equipped: bool
    baseline: RollupPolicy
    saanjh: RollupPolicy
    saanjh_if_equipped: Optional[RollupPolicy] = None

    @model_validator(mode="after")
    def _unequipped_is_baseline(self):
        if not self.equipped and self.saanjh.model_dump() != self.baseline.model_dump():
            raise ValueError(f"{self.dt_id} has no SAANJH gateway: its saanjh block must equal its baseline")
        return self


class RollupBundle(ContractModel):
    """backend/data/rollup.json: 11 kV feeder and sub-division roll-up across DTs (regime A).
    SAANJH applies only to equipped DTs; others are counted at baseline."""
    label: str
    regime: str
    basis: str
    note: str
    equipped_note: str
    cases: dict[str, str]
    dts: list[RollupDT]
    by_feeder_11kv: list[RollupFeeder]
    subdivision: RollupSubdivision


CONTRACTS: dict[str, type[ContractModel]] = {
    "results.json": ResultsBundle,
    "reliability.json": ReliabilityBundle,
    "energy_balance.json": EnergyBalanceBundle,
    "low_income.json": LowIncomeBundle,
    "overload.json": OverloadBundle,
    "robustness.json": RobustnessBundle,
    "calibration.json": CalibrationBundle,
}

GATEWAY_CONTRACTS: dict[str, type[ContractModel]] = {
    "replay_summary.json": GatewaySummaryV1,
    "live_summary.json": GatewaySummaryV1,
}

SCHEMA_MODELS: dict[str, type[ContractModel]] = {
    "telemetry_v1": TelemetryV1,
    "command_v1": CommandV1,
    "ack_v1": AckV1,
    "dispatch_decision_v1": DispatchDecisionV1,
    "results_bundle_v1": ResultsBundle,
    "reliability_v1": ReliabilityBundle,
    "energy_balance_v1": EnergyBalanceBundle,
    "low_income_v1": LowIncomeBundle,
    "overload_v1": OverloadBundle,
    "robustness_v1": RobustnessBundle,
    "calibration_v1": CalibrationBundle,
    "gateway_summary_v1": GatewaySummaryV1,
    "rollup_v1": RollupBundle,
}


def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_payload(model: type[ContractModel], payload: Any):
    return model.model_validate(payload)


def validate_file(path: str, model: type[ContractModel]):
    return validate_payload(model, load_json(path))


def validate_all(results_dir: str = RESULTS_DIR, gateway_dir: Optional[str] = None) -> list[str]:
    errors: list[str] = []
    for name, model in CONTRACTS.items():
        path = os.path.join(results_dir, name)
        if not os.path.exists(path):
            errors.append(f"{name}: missing")
            continue
        try:
            validate_file(path, model)
        except (ValidationError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
    rollup = os.path.join(BASE_DIR, "backend", "data", "rollup.json")
    if os.path.exists(rollup):
        try:
            validate_file(rollup, RollupBundle)
        except (ValidationError, ValueError) as exc:
            errors.append(f"backend/data/rollup.json: {exc}")
    gateway_dir = gateway_dir or os.path.join(BASE_DIR, "gateway", "data")
    for name, model in GATEWAY_CONTRACTS.items():
        path = os.path.join(gateway_dir, name)
        if os.path.exists(path):
            try:
                validate_file(path, model)
            except (ValidationError, ValueError) as exc:
                errors.append(f"gateway/{name}: {exc}")
    return errors


def write_schemas(schema_dir: str = SCHEMA_DIR) -> list[str]:
    os.makedirs(schema_dir, exist_ok=True)
    written = []
    for name, model in SCHEMA_MODELS.items():
        path = os.path.join(schema_dir, f"{name}.schema.json")
        schema = model.model_json_schema(mode="validation")
        schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
        schema.setdefault("title", name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(schema, f, indent=2, sort_keys=True)
            f.write("\n")
        written.append(path)
    return written


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate SAANJH result contracts")
    ap.add_argument("--write-schemas", action="store_true", help="regenerate schemas/")
    ap.add_argument("--results-dir", default=RESULTS_DIR)
    ap.add_argument("--gateway-dir", default=os.path.join(BASE_DIR, "gateway", "data"))
    args = ap.parse_args(argv)

    if args.write_schemas:
        for path in write_schemas():
            print(f"wrote {os.path.relpath(path, BASE_DIR)}")

    errors = validate_all(args.results_dir, args.gateway_dir)
    if errors:
        for error in errors:
            print(f"FAIL {error}", file=sys.stderr)
        return 1
    print(f"validated {len(CONTRACTS)} result bundles and gateway summaries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
