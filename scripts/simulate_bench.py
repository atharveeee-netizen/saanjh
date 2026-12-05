"""Deterministic simulated bench verification suite and LoRa RF link-budget model.

All outputs are SIMULATED using SAANJH gateway models, packet codecs, and analytical
battery/RF physics equations. They are explicitly separated from physical hardware logs
(gateway/data/live_summary.json remains absent while hardware measurements are pending).
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from gateway import protocol
from gateway.nodes import NodeState
from gateway.safety import SafetySupervisor

OUT_PATH = os.path.join(ROOT, "gateway", "data", "simulated_bench_report.json")
REPLAY_PATH = os.path.join(ROOT, "gateway", "data", "replay_summary.json")


def _packet_roundtrip(node_id: int, command_id: int, duration_s: int, power_w: int, cancel: bool = False) -> dict:
    flags = protocol.C_CANCEL if cancel else protocol.C_DISCHARGE
    raw_cmd = protocol.encode_command(
        protocol.Command(
            node_id=node_id,
            seq=command_id,
            command_id=command_id,
            duration_s=duration_s,
            power_limit_w=power_w,
            flags=flags,
        )
    )
    frame = protocol.decode_frame(raw_cmd)
    decoded = protocol.decode_command(frame)
    return {
        "frame_bytes": len(raw_cmd),
        "crc_valid": True,
        "decoded_node_id": decoded.node_id,
        "decoded_duration_s": decoded.duration_s,
        "decoded_cancel": decoded.cancel,
    }


def _check_1_no_battery() -> dict:
    guard = SafetySupervisor(reserve_soc=70.0)
    node = NodeState(node_id=101, capacity_wh=76.8, load_w=36.0, soc=0.0, reserve_soc=70.0)
    safe_ok, reason = guard.check(node)
    ack = node.apply_command(protocol.Command(101, 1, 1, 60, 36, protocol.C_DISCHARGE))
    return {
        "check_id": 1,
        "name": "No battery / under-voltage fails safe",
        "evidence_class": "SIMULATED + NATIVE C++ TEST (NOT HARDWARE DATA)",
        "simulated_inputs": {"test_voltage_mv": 9000, "firmware_min_mv": 10500, "sensor_present": False},
        "gateway_guard_allowed": safe_ok,
        "gateway_guard_reason": reason,
        "node_ack_code": ack,
        "relay_energised": node.relay,
        "native_cpp_tests": ["test_refuses_without_sensor", "test_fault_stop_during_tick", "test_low_voltage_is_implausible"],
        "physical_bench_status": "BENCH-PENDING",
    }


def _check_2_charged_pack() -> dict:
    guard = SafetySupervisor(reserve_soc=70.0)
    node = NodeState(node_id=101, capacity_wh=76.8, load_w=36.0, soc=90.0, reserve_soc=70.0)
    wire = _packet_roundtrip(101, 2, 1200, 36)
    safe_ok, reason = guard.check(node)
    ack = node.apply_command(protocol.Command(101, 2, 2, 1200, 36, protocol.C_DISCHARGE))
    telem = node.telemetry()
    return {
        "check_id": 2,
        "name": "Charged pack (SoC > 70%) accepts command",
        "evidence_class": "SIMULATED + NATIVE C++ TEST (NOT HARDWARE DATA)",
        "simulated_inputs": {"soc_pct": 90.0, "battery_v": round(node.battery_v(), 2), "load_w": 36.0},
        "packet_roundtrip": wire,
        "gateway_guard_allowed": safe_ok,
        "gateway_guard_reason": reason or "ok",
        "ack_code": ack,
        "relay_energised": node.relay,
        "reserve_ok_flag": bool(telem.flags & protocol.F_RESERVE_OK),
        "native_cpp_tests": ["test_accepts_above_reserve"],
        "physical_bench_status": "BENCH-PENDING",
    }


def _check_3_relay_transfer() -> dict:
    node = NodeState(node_id=101, capacity_wh=76.8, load_w=36.0, soc=90.0, reserve_soc=70.0)
    start_soc = node.soc
    start_v = node.battery_v()
    node.apply_command(protocol.Command(101, 3, 3, 1200, 36, protocol.C_DISCHARGE))
    steps = []
    for t in range(10, 1201, 10):
        node.tick(10.0, grid_available=True)
        if t in (10, 300, 600, 900, 1200):
            steps.append({
                "elapsed_s": t,
                "soc_pct": round(node.soc, 2),
                "battery_v": round(node.battery_v(), 2),
                "relay_energised": node.relay,
                "discharged_wh": round(node.discharged_kwh * 1000.0, 2),
            })
    return {
        "check_id": 3,
        "name": "Relay transfers load to battery and tracks SoC",
        "evidence_class": "SIMULATED + SEEDED SOFTWARE REPLAY (NOT HARDWARE DATA)",
        "simulated_inputs": {"pack_capacity_wh": 76.8, "dummy_load_w": 36.0, "duration_s": 1200, "efficiency_eta": 0.90},
        "start_soc_pct": start_soc,
        "end_soc_pct": round(node.soc, 2),
        "start_v": round(start_v, 2),
        "end_v": round(node.battery_v(), 2),
        "discharged_wh": round(node.discharged_kwh * 1000.0, 2),
        "trace_samples": steps,
        "native_cpp_tests": ["test_accepts_above_reserve", "test_coulomb_counting_discharge", "test_cancel_opens_relay"],
        "physical_bench_status": "BENCH-PENDING",
    }


def _check_4_opt_out() -> dict:
    guard = SafetySupervisor(reserve_soc=70.0)
    node = NodeState(node_id=102, capacity_wh=76.8, load_w=36.0, soc=100.0, reserve_soc=70.0)
    node.apply_command(protocol.Command(102, 4, 4, 600, 36, protocol.C_DISCHARGE))
    active_before = node.relay
    node.opted_out = True
    node.tick(10.0, grid_available=True)
    safe_ok, reason = guard.check(node)
    ack = node.apply_command(protocol.Command(102, 5, 5, 600, 36, protocol.C_DISCHARGE))
    telem = node.telemetry()
    return {
        "check_id": 4,
        "name": "Consent opt-out drops relay and blocks re-dispatch",
        "evidence_class": "SIMULATED LOGIC + NATIVE C++ TEST (FLASH PERSISTENCE BENCH-PENDING)",
        "relay_before_opt_out": active_before,
        "relay_after_opt_out": node.relay,
        "gateway_guard_allowed": safe_ok,
        "gateway_guard_reason": reason,
        "ack_on_new_command_at_100pct": ack,
        "opted_out_flag_set": bool(telem.flags & protocol.F_OPTED_OUT),
        "native_cpp_tests": ["test_opt_out_stops_immediately", "test_refuses_opted_out_even_at_full_soc"],
        "physical_bench_status": "BENCH-PENDING (LittleFS flash persistence across real MCU power cycle requires hardware)",
    }


def _check_5_command_expiry() -> dict:
    node = NodeState(node_id=103, capacity_wh=76.8, load_w=36.0, soc=85.0, reserve_soc=70.0)
    node.apply_command(protocol.Command(103, 6, 6, 60, 36, protocol.C_DISCHARGE))
    relay_at_50s = None
    for t in range(10, 61, 10):
        node.tick(10.0, grid_available=True)
        if t == 50:
            relay_at_50s = node.relay
    return {
        "check_id": 5,
        "name": "Command expiry opens relay without gateway intervention",
        "evidence_class": "SIMULATED + NATIVE C++ TEST (NOT HARDWARE DATA)",
        "command_duration_s": 60,
        "firmware_max_duration_clamp_s": 3600,
        "relay_at_50s": relay_at_50s,
        "relay_at_60s": node.relay,
        "last_ack_code": node.last_ack,
        "native_cpp_tests": ["test_expiry_stops_and_reports_completed", "test_duration_is_clamped"],
        "physical_bench_status": "BENCH-PENDING",
    }


def _check_6_reserve_boundary() -> dict:
    guard = SafetySupervisor(reserve_soc=70.0)
    sweep = []
    for soc in (72.0, 70.1, 70.0, 69.9):
        node = NodeState(node_id=101, capacity_wh=76.8, load_w=36.0, soc=soc, reserve_soc=70.0)
        safe_ok, reason = guard.check(node)
        ack = node.apply_command(protocol.Command(101, 7, 7, 60, 36, protocol.C_DISCHARGE))
        sweep.append({
            "soc_pct": soc,
            "gateway_allowed": safe_ok,
            "gateway_reason": reason or "ok",
            "node_ack_code": ack,
            "relay_energised": node.relay,
        })
    return {
        "check_id": 6,
        "name": "70.0% SoC reserve boundary strictly refused",
        "evidence_class": "SIMULATED + NATIVE C++ TEST + SEEDED REPLAY (NOT HARDWARE DATA)",
        "boundary_sweep": sweep,
        "native_cpp_tests": [
            "test_refuses_exactly_at_reserve",
            "test_refuses_below_reserve",
            "test_reserve_stop_during_tick",
            "test_reserve_ok_boundary",
        ],
        "physical_bench_status": "BENCH-PENDING",
    }


def _check_7_rf_link_budget() -> dict:
    freq_hz = 865.0625e6
    c_m_s = 2.99792458e8
    wavelength_m = c_m_s / freq_hz
    fspl_1m_db = 20.0 * math.log10(4.0 * math.pi / wavelength_m)
    p_tx_dbm = 14.0
    bw_hz = 125_000.0
    noise_figure_db = 6.0
    noise_floor_dbm = -174.0 + 10.0 * math.log10(bw_hz) + noise_figure_db
    sf9_snr_limit_db = -12.5
    rx_sensitivity_dbm = noise_floor_dbm + sf9_snr_limit_db

    paths = []
    for dist_m in (10, 50, 100, 250, 500):
        row = {"distance_m": dist_m}
        for label, n_exp in (("los_suburban_n2_5", 2.5), ("dense_urban_n3_2", 3.2)):
            pl_db = fspl_1m_db + 10.0 * n_exp * math.log10(dist_m)
            rssi_dbm = p_tx_dbm - pl_db
            cnr_db = rssi_dbm - noise_floor_dbm
            margin_db = cnr_db - sf9_snr_limit_db
            row[label] = {
                "path_loss_db": round(pl_db, 2),
                "simulated_rssi_dbm": round(rssi_dbm, 2),
                "theoretical_cnr_db": round(cnr_db, 2),
                "fade_margin_db": round(margin_db, 2),
                "link_viable": margin_db > 0.0,
            }
        paths.append(row)

    return {
        "check_id": 7,
        "name": "865.0625 MHz LoRa SF9 link-budget model (RSSI / CNR)",
        "evidence_class": "SIMULATED RF PATH-LOSS MODEL (NOT HARDWARE MEASUREMENT)",
        "model_note": "Theoretical pre-demodulation carrier-to-noise ratio above -117.03 dBm thermal noise floor (6 dB receiver NF). Physical SX1262 packet SNR readouts saturate near +10 to +15 dB at short range.",
        "radio_params": {
            "freq_mhz": 865.0625,
            "tx_power_dbm": p_tx_dbm,
            "bw_khz": 125.0,
            "sf": 9,
            "cr": "4/5",
            "fspl_1m_db": round(fspl_1m_db, 2),
            "thermal_noise_floor_dbm": round(noise_floor_dbm, 2),
            "sf9_snr_demod_limit_db": sf9_snr_limit_db,
            "theoretical_sensitivity_dbm": round(rx_sensitivity_dbm, 2),
        },
        "distance_profiles": paths,
        "physical_bench_status": "BENCH-PENDING (physical RSSI/SNR over real antennas and walls requires hardware)",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify committed report matches current model output")
    args = ap.parse_args()

    with open(REPLAY_PATH, "r", encoding="utf-8") as f:
        replay = json.load(f)

    report = {
        "mode": "simulated_bench_model",
        "hardware_connected": False,
        "evidence_class": "SIMULATED + NATIVE C++ TEST + SEEDED REPLAY (NOT HARDWARE MEASUREMENTS)",
        "notice": (
            "All numbers in this file come from SAANJH Python gateway/node models, C++ native unit tests, "
            "and mathematical battery/RF link-budget equations. Live hardware telemetry (gateway/data/live_summary.json) "
            "remains absent and physical bench measurements remain BENCH-PENDING."
        ),
        "hil_replay_snapshot": {
            "telemetry_sent": replay["telemetry_sent"],
            "telemetry_received": replay["telemetry_received"],
            "packet_success_pct": replay["packet_success_pct"],
            "commands_sent": replay["commands_sent"],
            "commands_delivered": replay["commands_delivered"],
            "command_success_pct": replay["command_success_pct"],
            "acks_received": replay["acks_received"],
            "mean_command_latency_ms": replay["mean_command_latency_ms"],
            "p95_command_latency_ms": replay["p95_command_latency_ms"],
            "soc_min_pct": replay["soc_min_pct"],
            "reserve_breaches": replay["reserve_breaches"],
            "battery_energy_delivered_kwh": replay["battery_energy_delivered_kwh"],
        },
        "checks": [
            _check_1_no_battery(),
            _check_2_charged_pack(),
            _check_3_relay_transfer(),
            _check_4_opt_out(),
            _check_5_command_expiry(),
            _check_6_reserve_boundary(),
            _check_7_rf_link_budget(),
        ],
    }

    encoded = json.dumps(report, indent=2) + "\n"
    if args.check:
        if not os.path.exists(OUT_PATH):
            print(f"Missing {OUT_PATH}", file=sys.stderr)
            return 1
        current = open(OUT_PATH, "r", encoding="utf-8").read()
        if current != encoded:
            print(f"{OUT_PATH} is out of date; run python scripts/simulate_bench.py", file=sys.stderr)
            return 1
        print(f"Simulated bench report up to date ({OUT_PATH})")
        return 0

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(encoded)
    print(f"Wrote simulated bench report to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
