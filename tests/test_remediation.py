"""Regression tests for the SAANJH remediation (see remediation/REMEDIATION_PLAN.md).

Every test is tagged with the issue ID it verifies. All of these FAIL on commit
f633251 (the evaluated baseline) and must PASS once the issue is fixed.
Do not weaken, skip or xfail a test to make it pass: fix the code, regenerate the
data, or (only if the plan's acceptance criteria change) update the plan first.
"""
import glob
import json
import os
import re
import signal
import sqlite3
import struct
import subprocess
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def _json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- GW: gateway

from gateway import protocol as P  # noqa: E402


@pytest.mark.parametrize("decoder,msg_type", [
    (P.decode_telemetry, P.TELEMETRY), (P.decode_ack, P.ACK), (P.decode_command, P.COMMAND)])
def test_GW01_short_payload_raises_valueerror(decoder, msg_type):
    """GW-01: a CRC-valid frame with a truncated payload must raise ValueError, never struct.error."""
    raw = P.encode_frame(msg_type, 102, b"\x01\x02")
    frame = P.decode_frame(raw)
    with pytest.raises(ValueError):
        decoder(frame)


def _run_live_with(monkeypatch, tmp_path, frames):
    from gateway import lora_driver, service
    sent = []

    class Fake(lora_driver.RadioDriver):
        def send(self, p):
            sent.append(p)

        def recv(self, timeout_s=1.0):
            return frames.pop(0) if frames else None

        def close(self):
            pass

    monkeypatch.setattr(lora_driver, "from_env", lambda mode: Fake())
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path), raising=False)
    orig = service.Store
    monkeypatch.setattr(service, "Store", lambda *a, **k: orig(out_dir=str(tmp_path), reset=True))
    handlers = {}
    monkeypatch.setattr(signal, "signal", lambda sig, h: handlers.__setitem__(sig, h))
    args = types.SimpleNamespace(transport="serial", duration_min=45, speed=60.0, hours=0.01,
                                 start_hour=19.0, capacity_wh=76.8, max_discharge_w=700.0)
    error = None
    try:
        service.run_live(args)
    except Exception as e:  # noqa: BLE001
        error = e
    return sent, handlers, error, tmp_path


def test_GW02_live_gateway_survives_malformed_frame_and_fails_safe(monkeypatch, tmp_path):
    """GW-02: malformed frame must not crash run_live; shutdown cancels are sent and data is committed."""
    frames = [P.encode_telemetry(P.Telemetry(101, 1, 13250, 300, 85, P.F_RESERVE_OK)),
              P.encode_frame(P.TELEMETRY, 102, b"\x01\x02")]
    sent, handlers, error, tmp = _run_live_with(monkeypatch, tmp_path, frames)
    assert error is None, f"run_live crashed: {type(error).__name__}: {error}"
    cmds = [P.decode_command(P.decode_frame(s)) for s in sent]
    assert any(c.cancel for c in cmds), "no cancel/fail-safe command sent at shutdown"
    db = sqlite3.connect(os.path.join(str(tmp), "gateway.sqlite"))
    assert db.execute("select count(*) from telemetry").fetchone()[0] >= 1, "telemetry not committed"
    events = [r[0] for r in db.execute("select * from events")] if db.execute(
        "select name from sqlite_master where name='events'").fetchone() else []
    assert events is not None


def test_GW02b_live_gateway_handles_sigterm(monkeypatch, tmp_path):
    """GW-02: SIGTERM (systemd stop) must trigger the same safe shutdown as SIGINT."""
    _, handlers, error, _ = _run_live_with(monkeypatch, tmp_path, [])
    assert error is None
    assert signal.SIGTERM in handlers and signal.SIGINT in handlers


def test_GW04_live_commands_carry_unique_nonzero_seq(monkeypatch, tmp_path):
    """GW-04: live commands (incl. cancels) must carry incrementing, non-zero sequence numbers."""
    frames = [P.encode_telemetry(P.Telemetry(101, i, 13250, 300, 85, P.F_RESERVE_OK)) for i in range(1, 4)]
    sent, _, error, _ = _run_live_with(monkeypatch, tmp_path, frames)
    assert error is None
    seqs = [P.decode_command(P.decode_frame(s)).seq for s in sent]
    assert seqs, "no commands sent"
    assert all(s != 0 for s in seqs), f"seq 0 used: {seqs}"
    assert len(set(seqs)) == len(seqs), f"duplicate seqs: {seqs}"


KEY = b"0123456789abcdef0123456789abcdef"


def test_GW03_frames_are_authenticated():
    """GW-03: protocol v2 carries a 4-byte HMAC; tampered or wrong-key frames are rejected."""
    cmd = P.Command(101, 7, 7, 600, 300)
    raw = P.encode_command(cmd, key=KEY)
    assert P.decode_command(P.decode_frame(raw, key=KEY)).command_id == 7
    with pytest.raises(ValueError):
        P.decode_frame(raw, key=b"x" * 32)
    body = bytearray(raw[:-2])
    body[P.HEADER.size + 4] ^= 0xFF  # flip a payload byte, then fix the CRC
    forged = bytes(body) + struct.pack("<H", P.crc16(bytes(body)))
    with pytest.raises(ValueError):
        P.decode_frame(forged, key=KEY)


def test_GW03_unauthenticated_frames_rejected_when_key_configured():
    raw_v1 = P.encode_frame(P.COMMAND, 101, P.COMMAND_PAYLOAD.pack(1, 1, 600, 300, P.C_DISCHARGE))
    with pytest.raises(ValueError):
        P.decode_frame(raw_v1, key=KEY)


def test_GW03_antireplay_is_used_by_gateway():
    """GW-03: AntiReplayFilter must actually be wired into the gateway receive path."""
    src = _read("gateway/service.py") + _read("gateway/registry.py")
    assert "AntiReplayFilter" in src and ("verify_hmac" in src or "key=" in src)


def test_GW05_registry_keeps_last_real_load_when_relay_off():
    """GW-05: firmware reports load_w=0 while relay is off; registry must not collapse sizing to 50 W."""
    from datetime import datetime
    from gateway.registry import NodeRegistry
    r = NodeRegistry()
    now = datetime.now()
    on = P.Telemetry(101, 1, 13250, 320, 85, P.F_RESERVE_OK | P.F_RELAY_ENERGISED)
    off = P.Telemetry(101, 2, 13250, 0, 84, P.F_RESERVE_OK)
    kw = {}
    r.update_from_telemetry(on, now, **kw)
    node = r.update_from_telemetry(off, now, **kw)
    assert node.load_w == pytest.approx(320), f"load_w collapsed to {node.load_w}"
    fresh = r.update_from_telemetry(P.Telemetry(102, 1, 13250, 0, 85, P.F_RESERVE_OK), now, **kw)
    assert fresh.load_w >= 100, "a never-measured node must use a configured nominal backup load (>=100 W)"


def test_GW06_live_capacity_default_matches_firmware():
    """GW-06: gateway's live --capacity-wh default must equal firmware SAANJH_BATTERY_CAPACITY_WH."""
    m = re.search(r"SAANJH_BATTERY_CAPACITY_WH\s+([\d.]+)", _read("firmware/rak4631_node/include/config.h"))
    fw = float(m.group(1))
    src = _read("gateway/service.py")
    m2 = re.search(r'"--capacity-wh",\s*type=float,\s*default=([\d.]+)', src)
    assert m2, "--capacity-wh default not found"
    assert float(m2.group(1)) == pytest.approx(fw)


def test_GW07_replay_node_model_matches_firmware_semantics():
    """GW-07: the Python node model must behave like NodeController (ACK codes, limits, no SoC clamp)."""
    from gateway.nodes import NodeState
    n = NodeState(101, soc=90.0)
    assert n.apply_command(P.Command(101, 1, 1, 0, 300)) == P.ACK_ERROR, "duration 0 must be ERROR"
    assert n.apply_command(P.Command(101, 2, 2, 60, 0)) == P.ACK_ERROR, "power 0 must be ERROR"
    assert n.apply_command(P.Command(101, 3, 3, 60000, 300)) == P.ACK_ACCEPTED
    assert n.command_remaining_s <= 3600, "duration must be capped at 3600 s like firmware"
    assert n.apply_command(P.Command(101, 4, 4, 0, 0, P.C_CANCEL)) == P.ACK_ACCEPTED, "cancel ACK must be ACCEPTED"
    src = _read("gateway/nodes.py")
    assert "max(self.reserve_soc, self.soc - dsoc)" not in src, "reserve clamp makes '0 breaches' true by construction"


def test_GW08_sx1262_packet_params_and_rx_buffer_follow_datasheet():
    """GW-08: SetPacketParams has 6 bytes (preamble MSB/LSB, header, len, CRC, IQ); RX buffer status is (len, start)."""
    from gateway import lora_driver as L
    d = object.__new__(L.SX1262Driver)
    calls = []

    class SPI:
        def xfer2(self, data):
            calls.append(list(data))
            if data[0] == L.GET_RX_BUFFER:
                return [0, 0, 5, 0x10]          # status, NOP-echo, PayloadLengthRx=5, RxStartBufferPointer=0x10
            if data[0] == L.READ_BUFFER:
                return [0, 0, 0] + [0xAA] * 5    # opcode, offset, NOP, then data
            if data[0] == L.GET_IRQ:
                return [0, 0, 0x00, L.IRQ_RX_DONE]
            return [0] * len(data)

    class GPIO:
        LOW, HIGH = 0, 1

        @staticmethod
        def input(pin):
            return 1 if pin == "dio1" else 0

        @staticmethod
        def output(pin, v):
            pass

    d.spi, d.GPIO, d.busy_pin, d.dio1_pin, d.txen_pin = SPI(), GPIO, "busy", "dio1", None
    out = d.recv(timeout_s=0.01)
    pp = [c for c in calls if c[0] == L.SET_PACKET_PARAMS]
    assert pp and len(pp[0]) == 7, f"SetPacketParams must send 6 parameter bytes, got {pp[:1]}"
    assert pp[0][1:3] == [0x00, L.PREAMBLE], "preamble must be MSB, LSB"
    rb = [c for c in calls if c[0] == L.READ_BUFFER][0]
    assert rb[1] == 0x10 and len(rb) == 3 + 5, f"ReadBuffer must use start=0x10, NOP byte, len 5: {rb}"
    assert out == b"\xAA" * 5


# --------------------------------------------------------------------------- EX: export / data

def _events():
    for path in sorted(glob.glob(os.path.join(ROOT, "backend", "data", "dt_*", "events.json"))):
        data = json.load(open(path, encoding="utf-8"))
        for e in data if isinstance(data, list) else data["events"]:
            yield os.path.basename(os.path.dirname(path)), e


def test_EX01_events_ending_at_or_after_midnight_have_outcomes():
    """EX-01: events that end at/after midnight must not be exported with zeroed M&V metrics."""
    bad = [(dt, e["id"]) for dt, e in _events()
           if (e["plan"]["homes_shed_max"] > 0 or e["plan"]["battery_kwh"] > 0) and e["mv"]["deficit_kwh"] == 0]
    assert not bad, f"{len(bad)} events have activity but zero deficit_kwh, e.g. {bad[:3]}"


def test_EX01_export_does_not_parse_end_clock_for_block_ranges():
    src = _read("backend/export.py")
    assert 'e["end"] != "24:00"' not in src and 'ev["end"] != "24:00"' not in src, \
        "block ranges must come from start + blocks (absolute block index), not from the end clock string"


# --------------------------------------------------------------------------- SIM: headline & modelling

def _annual():
    return _json("simulation/results/results.json")["annual"]["scenarios"]


def test_SIM01_per_home_baseline_reported():
    """SIM-01: results must include a baseline that sheds per home (same granularity as SAANJH)."""
    for name, sc in _annual().items():
        assert "baseline_per_home" in sc, f"{name}: missing baseline_per_home"
        assert "essential_supply_availability" in sc["baseline_per_home"]


def test_SIM02_battery_contribution_reported():
    """SIM-02: results must report SAANJH without the community battery alongside the headline."""
    for name, sc in _annual().items():
        assert "saanjh_no_battery" in sc, f"{name}: missing saanjh_no_battery"


def test_SIM03_headline_is_honestly_framed():
    """SIM-01/02/03: README headline names the per-home baseline, the battery share, and shortfall-only scope."""
    head = re.search(r"<!-- results:headline:start -->(.*?)<!-- results:headline:end -->", _read("README.md"), re.S)
    text = head.group(1).lower()
    assert "per-home" in text or "per home rotation" in text
    assert "shortfall" in text and ("fault" in text or "shortfall-related" in text or "shortfall outages" in text)


def test_SIM04_meter_trips_counted():
    """SIM-04: essential band must model meter trip/reconnect; trip time counted as outage."""
    for name, sc in _annual().items():
        assert "meter_trip_hours_per_home" in sc["saanjh"], f"{name}: meter trips not modelled"


def test_SIM05_forecast_uses_real_calendar():
    """SIM-05: forecaster must not hard-code day_of_week/month."""
    src = _read("simulation/forecast.py")
    assert "day_of_week=2" not in src and "month=10" not in src


# --------------------------------------------------------------------------- ECO: economics

def _eco():
    return _json("simulation/results/results.json")["economics"]["scenarios"]


def test_ECO01_energy_sales_net_of_purchase_cost():
    """ECO-01: grid-sourced energy sold at retail tariff must carry its evening purchase cost."""
    for name, sc in _eco().items():
        annual = sc["reliability_only"]["annual"]
        assert "cost_energy_purchase" in annual and annual["cost_energy_purchase"] > 0, name


def test_ECO02_new_vs_second_life_battery_compared():
    for name, sc in _eco().items():
        assert "battery_options" in sc and {"new_lfp", "second_life"} <= set(sc["battery_options"]), name


def test_ECO03_utility_bess_benchmark_current():
    import yaml
    cfg = yaml.safe_load(_read("config/economics.yaml"))
    flat = json.dumps(cfg)
    m = re.search(r'"utility_bess_per_kw": \{"low": \d+, "base": (\d+)', flat)
    assert m and int(m.group(1)) <= 20000, "utility BESS benchmark should reflect current ~Rs 16k/kW (CTUIL)"


# --------------------------------------------------------------------------- DOC: claims & docs

DOCS = ["README.md"] + sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "docs", "*.md")))


def test_DOC01_no_contradictory_payback():
    hits = [d for d in DOCS if re.search(r"11 years'? simple payback", _read(d))]
    assert not hits, f"stale '11 years simple payback' in {hits}"


def test_DOC02_no_hil_label_for_seeded_replay():
    pat = re.compile(r"\bHIL\b|hardware-in-the-loop", re.I)
    hits = [d for d in DOCS + ["gateway/service.py", "gateway/data/replay_summary.json"]
            if pat.search(_read(d).replace("not hardware-in-the-loop", ""))]
    assert not hits, f"'HIL' label used for a seeded software replay in {hits}"


def test_DOC03_cited_commits_exist():
    missing = []
    for d in DOCS:
        for h in set(re.findall(r"(?:commit\s+`?|`)([0-9a-f]{7,40})`", _read(d))):
            r = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", f"{h}^{{commit}}"], capture_output=True)
            if r.returncode != 0:
                missing.append((d, h))
    assert not missing, f"docs cite commits not in history: {missing}"


def test_DOC04_demo_replay_numbers_match_summary():
    s = _json("gateway/data/replay_summary.json")
    demo = _read("docs/DEMO.md")
    assert "34 / 33" not in demo and "154.2" not in demo, "DEMO.md replay numbers are stale"
    assert json.dumps(s)  # summary is the single source of truth


def test_DOC05_hardware_enforced_wording():
    hits = [d for d in DOCS if re.search(r"hardware[- ]enforced", _read(d), re.I)]
    assert not hits, f"'hardware-enforced' 70% floor claim (it is a firmware check on estimated SoC) in {hits}"


def test_DOC06_prior_art_cited():
    rw = _read("docs/RELATED_WORK.md")
    for name in ["Tata Power", "Brookings", "Reguant", "JVVNL"]:
        assert name in rw, f"RELATED_WORK.md missing prior art: {name}"


def test_DOC07_offline_claim_matches_implementation():
    claims = any(re.search(r"offline[- ]first", _read(d), re.I) for d in DOCS)
    ui = "".join(_read(os.path.relpath(p, ROOT)) for p in glob.glob(os.path.join(ROOT, "ui", "src", "**", "*.ts*"), recursive=True))
    has_sw = "serviceWorker" in ui and ("indexedDB" in ui or "idb" in ui)
    assert has_sw or not claims, "docs claim offline-first but UI has no service worker / IndexedDB"


def test_DOC08_misc_doc_facts():
    assert "POSOCO" not in _read("docs/CARBON.md") or "Grid-India" in _read("docs/CARBON.md")
    assert "Chronos" in _read("docs/OPEN_SOURCE_NOTICES.md")
    assert "duty cycle far below" not in _read("docs/HARDWARE.md").lower() + _read("docs/SECURITY.md").lower()


def test_DOC09_ui_error_names_correct_script():
    src = _read("ui/src/console/Overview.tsx") + _read("ui/src/data/fleet.ts")
    assert "Run python backend/export.py" not in src or "sync_ui_data" in src


# --------------------------------------------------------------------------- I18N: household text

def test_I18N01_marathi_grammar_and_terms():
    src = _read("ui/src/i18n.ts") + _read("ui/src/household/Ussd.tsx") + _read("ui/src/household/Messages.tsx")
    for bad in ["फ्रिज चालेल", "देयके", "खाली क्लिक करा", "बसवणी"]:
        assert bad not in src, f"Marathi issue still present: {bad}"


def test_I18N02_stop_in_every_sms_language():
    src = _read("ui/src/household/Messages.tsx")
    notices = [l for l in src.splitlines() if "sms:" in l and "500" in l]
    assert len(notices) >= 3, "expected day-ahead notice SMS in en, hi, mr"
    missing = [l.strip()[:60] for l in notices if "STOP" not in l]
    assert not missing, f"day-ahead SMS without STOP opt-out: {missing}"


def test_I18N03_ussd_unicode_limit():
    src = _read("ui/src/household/Ussd.tsx")
    for bad in ["<=160 अक्षर", "160 अक्षरांच्या"]:
        assert bad not in src, "Devanagari SMS/USSD is UCS-2: 70 chars per segment, not 160"


# --------------------------------------------------------------------------- FW: firmware (static checks; behaviour in Unity tests)

def test_FW01_watchdog_enabled():
    src = _read("firmware/rak4631_node/src/main.cpp")
    assert re.search(r"NRF_WDT|nrf_wdt|Watchdog|wdt_", src), "firmware has no watchdog"


def test_FW02_no_sensor_bypass_not_in_release_envs():
    ini = _read("firmware/rak4631_node/platformio.ini")
    for env in re.findall(r"\[env:(node\d+)\](.*?)(?=\n\[|\Z)", ini, re.S):
        assert "SAANJH_ALLOW_NO_SENSOR=1" not in env[1], f"{env[0]} ships with sensor bypass"


def test_DOC10_replay_figures_in_docs_match_summary():
    """DOC-04/10: every replay figure quoted in docs must equal gateway/data/replay_summary.json."""
    s = _json("gateway/data/replay_summary.json")
    ok_ms = {f"{s['mean_command_latency_ms']:.1f}", f"{s['p95_command_latency_ms']:.1f}"}
    ok_pct = {f"{s['packet_success_pct']:.2f}".rstrip("0").rstrip("."), f"{s['packet_success_pct']:.1f}"}
    ok_kwh = {f"{s['battery_energy_delivered_kwh']:.3f}"}
    bad = []
    for d in DOCS:
        t = _read(d)
        for m in re.finditer(r"([0-9]{2,3}\.[0-9]) ms", t):
            ctx = t[max(0, m.start() - 200):m.end() + 40].lower()
            if ("replay" in ctx or "latency" in ctx) and m.group(1) not in ok_ms:
                bad.append((d, m.group(0)))
        for m in re.finditer(r"([0-9]{2}\.[0-9]{1,2}) ?%`? telemetry", t):
            if m.group(1) not in ok_pct:
                bad.append((d, m.group(0)))
        for m in re.finditer(r"`?([0-9]\.[0-9]{3}) kWh`? delivered", t):
            if m.group(1) not in ok_kwh:
                bad.append((d, m.group(0)))
    assert not bad, f"stale replay figures: {bad}"
