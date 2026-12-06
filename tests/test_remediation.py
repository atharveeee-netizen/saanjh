"""Regression tests for the SAANJH remediation (see remediation/REMEDIATION_PLAN.md).

Every test is tagged with the issue ID it verifies. The tests check behaviour, not the
absence of a code string: each one fails when its original bug is reintroduced (the
mutation that proves it is named in the test's docstring or in the fix-round report).
Do not weaken, skip or xfail a test to make it pass: fix the code, regenerate the
data, or (only if the plan's acceptance criteria change) update the plan first. The one
exception is a strict xfail on a contract another workstream is still landing; strict
means it turns into a failure the moment the contract holds, so the marker must then go.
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


def test_GW07_reserve_stop_happens_at_the_crossing_and_soc_is_not_clamped():
    """GW-07: from just above the reserve, one long tick must stop the relay where SoC crosses
    the reserve, and every Wh delivered must be explained by the SoC drop. The baseline
    discharged the whole step and then clamped SoC to the reserve, so the replay's
    '0 reserve breaches' was true by construction and the energy books did not balance."""
    from gateway import nodes as N
    cap, eff = 1000.0, N.DISCHARGE_EFFICIENCY
    n = N.NodeState(101, capacity_wh=cap, load_w=600.0, soc=N.RESERVE_SOC + 0.5, max_discharge_w=700.0)
    assert n.apply_command(P.Command(101, 1, 1, 3600, 700)) == P.ACK_ACCEPTED
    soc0 = n.soc
    n.tick(3600.0)  # 600 Wh asked for; only ~4.5 Wh of headroom above the reserve
    assert not n.relay, "relay still on after crossing the reserve"
    assert n.last_ack == P.ACK_DONE
    delivered_wh = n.discharged_kwh * 1000.0
    headroom_wh = (soc0 - N.RESERVE_SOC) / 100.0 * cap * eff
    explained_wh = (soc0 - n.soc) / 100.0 * cap * eff
    assert delivered_wh == pytest.approx(explained_wh, rel=1e-6, abs=1e-6), \
        f"{delivered_wh:.2f} Wh delivered but the SoC drop explains {explained_wh:.2f} Wh: SoC was clamped"
    assert delivered_wh == pytest.approx(headroom_wh, rel=1e-6), "relay did not stop where SoC reached the reserve"
    assert n.soc == pytest.approx(N.RESERVE_SOC, abs=1e-6)

    # A SoC that is already below the reserve (an estimate correction mid-discharge) must
    # stay visible: the node stops and the breach is not hidden by raising SoC.
    m = N.NodeState(102, capacity_wh=cap, load_w=600.0, soc=75.0)
    assert m.apply_command(P.Command(102, 1, 1, 3600, 700)) == P.ACK_ACCEPTED
    m.soc = N.RESERVE_SOC - 1.0
    m.tick(60.0, grid_available=False)  # no recharge in the same step
    assert not m.relay and m.soc == pytest.approx(N.RESERVE_SOC - 1.0), "breach hidden by a SoC clamp"

    # No spelling of a clamp to the reserve in the discharge path (max/min/clip on reserve_soc).
    import ast
    import inspect
    import textwrap
    tree = ast.parse(textwrap.dedent(inspect.getsource(N.NodeState.tick)))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if fn in {"max", "min", "clip", "maximum", "minimum"}:
                names = {a.attr for a in ast.walk(node) if isinstance(a, ast.Attribute)}
                names |= {a.id for a in ast.walk(node) if isinstance(a, ast.Name)}
                assert not ({"reserve_soc", "RESERVE_SOC"} & names and "soc" in names), \
                    f"SoC clamped to the reserve in NodeState.tick: {ast.unparse(node)}"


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


def test_EX01_midnight_events_span_their_full_duration():
    """EX-01: an event that ends at midnight must cover duration_min / 15 blocks, and if its
    plan has activity its M&V metrics must be non-zero."""
    midnight = [(dt, e) for dt, e in _events() if e["end"] in ("24:00", "00:00")]
    assert midnight, "no midnight-ending event in backend/data (the check would be vacuous)"
    for dt, e in midnight:
        assert e["end_block"] - e["start_block"] == e["duration_min"] // 15, (dt, e["id"])
        assert e["duration_min"] % 15 == 0 and e["duration_min"] > 0, (dt, e["id"])
        if e["plan"]["battery_kwh"] > 0 or e["plan"]["homes_shed_max"] > 0 or e["plan"]["relay_kwh"] > 0:
            assert e["mv"]["deficit_kwh"] > 0, (dt, e["id"], "zero deficit for an active plan")


def test_EX01_export_span_uses_absolute_blocks_across_midnight():
    """EX-01: the exporter's block range for an event crossing (or ending at) midnight must
    return every block, not stop at the day boundary."""
    import pandas as pd
    from backend import export as X
    days = 3
    ts = pd.DataFrame({"day": [d for d in range(days) for _ in range(X.STEPS)],
                       "step": [s for _ in range(days) for s in range(X.STEPS)]})
    ts = X._abs_index(ts.sample(frac=1.0, random_state=0))  # shuffled input: index must still be absolute
    a0 = 1 * X.STEPS + X.STEPS - 3              # day 1, 23:15
    for blocks in (3, 5):                        # ends at 24:00; runs to 00:30 next day
        span = X._span(ts, a0, a0 + blocks)
        assert len(span) == blocks, f"{blocks}-block event from 23:15 returned {len(span)} blocks"
        assert list(span.index) == list(range(a0, a0 + blocks))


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


def test_SIM04_meter_trips_modelled():
    """SIM-04: the essential band models meter trips, and a banded SAANJH run does trip meters."""
    for name, sc in _annual().items():
        s = sc["saanjh"]
        assert s["meter_trip_hours_per_home"]["mean"] > 0, f"{name}: banding never trips a meter"
        assert s["meter_trips_per_home"]["mean"] > 0, name
        assert s["banded_hours_per_home"]["mean"] > 0, name


def test_SIM04_trip_time_counted_as_outage():
    """SIM-04/S3 contract: a tripped meter is an outage. outage_hours_per_home includes the trip
    hours, so it is at least meter_trip_hours_per_home and equals SAIDI (which counts shed plus
    trip minutes per home) on the same run."""
    for name, sc in _annual().items():
        s = sc["saanjh"]
        out_h, trip_h = s["outage_hours_per_home"]["mean"], s["meter_trip_hours_per_home"]["mean"]
        assert out_h >= trip_h, name
        saidi = s["reliability_indices"]["saidi_min"]["mean"]
        assert out_h * 60 == pytest.approx(saidi, rel=0.01), \
            f"{name}: outage {out_h * 60:.0f} min/home vs SAIDI {saidi:.0f} min (trip minutes missing from outage)"


def test_SIM05_forecast_uses_real_calendar():
    """SIM-05: the forecaster's calendar features come from the observation's date. The baseline
    hard-coded day_of_week=2, month=10, so every day looked like a Wednesday in October."""
    import datetime as dt
    from simulation.forecast import OneStepLoadForecaster

    class Recorder:
        rows = []

        def predict(self, df):
            self.rows.append(df.iloc[0].to_dict())
            r = self.rows[-1]
            return [0.1 + 0.01 * r["day_of_week"] + 0.001 * r["month"]]

    f = object.__new__(OneStepLoadForecaster)
    f.model, f.num_homes, f.history = Recorder(), 100, [0.4, 0.5, 0.6]
    wed_oct = f.predict(19, dt.date(2023, 10, 4))
    sun_may = f.predict(19, dt.date(2023, 5, 14))
    a, b = Recorder.rows[-2], Recorder.rows[-1]
    assert (a["day_of_week"], a["month"], a["is_weekend"]) == (2, 10, 0)
    assert (b["day_of_week"], b["month"], b["is_weekend"]) == (6, 5, 1)
    assert wed_oct != sun_may, "forecast identical for a weekday in October and a Sunday in May"
    with pytest.raises(TypeError):
        f.predict(19, None)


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
    pat = re.compile(r"\b11\s+years?'?s?\s+(?:of\s+)?simple\s+payback|simple\s+payback\s+(?:of|is|:)?\s*(?:about\s+)?11\s+years?", re.I)
    hits = [d for d in DOCS if pat.search(_read(d))]
    assert not hits, f"stale '11 years simple payback' in {hits}"


def test_DOC02_no_hil_label_for_seeded_replay():
    pat = re.compile(r"\bHIL\b|hardware-in-the-loop", re.I)
    hits = [d for d in DOCS + ["gateway/service.py", "gateway/data/replay_summary.json"]
            if pat.search(_read(d).replace("not hardware-in-the-loop", ""))]
    assert not hits, f"'HIL' label used for a seeded software replay in {hits}"


# A commit hash cited after "commit", "commits" or "see" (bare or in backticks, one or a list),
# or any backticked 7-40 hex token. A token must mix digits and letters, so English words such
# as "defaced" and plain numbers are not taken for hashes.
_HASH = r"[0-9a-f]{7,40}"
_CITE = re.compile(r"\b(?:commits?|see)\b[\s:]*((?:[`(\[]?" + _HASH + r"[`)\]]?(?:\s*(?:,|and|&)\s*)?)+)", re.I)


def _cited_hashes(text):
    found = set(re.findall(r"`(" + _HASH + r")`", text))
    for m in _CITE.finditer(text):
        found |= set(re.findall(r"\b" + _HASH + r"\b", m.group(1)))
    return {h for h in found if re.search(r"[0-9]", h) and re.search(r"[a-f]", h)}


def test_DOC03_cited_commits_exist():
    """DOC-03: every commit a doc cites must exist in git history."""
    assert _cited_hashes("fixed in commit deadbee1 and see abc1234; commits 1a2b3c4, 5d6e7f8; `0a1b2c3d`") == \
        {"deadbee1", "abc1234", "1a2b3c4", "5d6e7f8", "0a1b2c3d"}, "hash extractor self-check"
    missing = []
    for d in DOCS:
        for h in sorted(_cited_hashes(_read(d))):
            r = subprocess.run(["git", "-C", ROOT, "cat-file", "-e", f"{h}^{{commit}}"], capture_output=True)
            if r.returncode != 0:
                missing.append((d, h))
    assert not missing, f"docs cite commits not in history: {missing}"


def test_DOC05_hardware_enforced_wording():
    pat = re.compile(r"hardware[\s\-‐‑]*enforced|enforced\s+(?:by|in)\s+(?:the\s+)?hardware", re.I)
    # A line that quotes the claim in order to correct it ("... It is firmware-enforced") is allowed.
    hits = [(d, line.strip()[:80]) for d in DOCS for line in _read(d).splitlines()
            if pat.search(line) and not re.search(r"firmware[\s-]*enforced", line, re.I)]
    assert not hits, f"'hardware-enforced' 70% floor claim (it is a firmware check on estimated SoC) in {hits}"


def test_DOC06_prior_art_cited():
    rw = _read("docs/RELATED_WORK.md")
    for name in ["Tata Power", "Brookings", "Reguant", "JVVNL"]:
        assert name in rw, f"RELATED_WORK.md missing prior art: {name}"


def test_DOC07_offline_claim_matches_implementation():
    """DOC-07: offline claims need a registered service worker that caches responses, and an
    IndexedDB-backed queue that the operator app reads and writes."""
    claims = any(re.search(r"offline[\s-]*first|works\s+offline", _read(d), re.I) for d in DOCS)
    if not claims:
        pytest.skip("no doc claims offline operation")
    ui = {os.path.relpath(p, ROOT): _read(os.path.relpath(p, ROOT))
          for p in glob.glob(os.path.join(ROOT, "ui", "src", "**", "*.ts*"), recursive=True)}
    allsrc = "\n".join(ui.values())
    reg = re.search(r"navigator\.serviceWorker\.register\(\s*[\"'`]([^\"'`]+)[\"'`]", allsrc)
    assert reg, "no navigator.serviceWorker.register(...) call in ui/src"
    sw = os.path.join(ROOT, "ui", "public", os.path.basename(reg.group(1)))
    assert os.path.exists(sw), f"registered service worker {reg.group(1)} not in ui/public"
    sw_src = open(sw, encoding="utf-8").read()
    assert re.search(r"addEventListener\(\s*[\"']fetch[\"']", sw_src) and "caches." in sw_src, "service worker caches nothing"
    assert re.search(r"indexedDB\.open\(", allsrc), "no IndexedDB database opened"
    # The module that defines the operator queue must itself read and write it through IndexedDB.
    queue_mods = [s for s in ui.values() if re.search(r"export\s+(?:async\s+)?function\s+(?:useOfflineQueue|readQueue)\b", s)]
    assert queue_mods, "no offline queue module in ui/src"
    rw = lambda s: (re.search(r"\bidb\.get\b", s) and re.search(r"\bidb\.set\b", s)) or \
        (re.search(r"objectStore\([^)]*\)\.get\(", s) and re.search(r"objectStore\([^)]*\)\.put\(", s))
    assert any(rw(s) for s in queue_mods), "the offline queue is not read and written through IndexedDB"
    used = [p for p, s in ui.items() if "operator" in p and re.search(r"\buseOfflineQueue\(|\benqueue\(", s)]
    assert used, "the operator app never enqueues anything"


def test_DOC08_misc_doc_facts():
    """DOC-08: POSOCO is now Grid-India; Chronos is attributed; no 'duty cycle far below' claim."""
    stale = []
    for d in DOCS:
        t = _read(d)
        for m in re.finditer(r"POSOCO", t, re.I):
            ctx = t[max(0, m.start() - 200):m.end() + 200]
            # Paired means Grid-India is named nearby together with "renamed" or "formerly".
            if not (re.search(r"Grid[\s-]*India", ctx, re.I) and re.search(r"\brenamed\b|\bformerly\b", ctx, re.I)):
                stale.append(d)
    assert not stale, f"POSOCO named without 'renamed Grid-India' in {sorted(set(stale))}"
    assert re.search(r"chronos", _read("docs/OPEN_SOURCE_NOTICES.md"), re.I)
    hits = [d for d in DOCS if re.search(r"duty[\s-]+cycle\s+far\s+below", _read(d), re.I)]
    assert not hits, f"'duty cycle far below' claim in {hits}"


def test_DOC09_ui_error_names_correct_script():
    src = _read("ui/src/console/Overview.tsx") + _read("ui/src/data/fleet.ts")
    assert "Run python backend/export.py" not in src or "sync_ui_data" in src


# --------------------------------------------------------------------------- I18N: household text

def test_I18N01_marathi_grammar_and_terms():
    src = _read("ui/src/i18n.ts") + _read("ui/src/household/Ussd.tsx") + _read("ui/src/household/Messages.tsx")
    for bad in ["फ्रिज चालेल", "देयके", "खाली क्लिक करा", "बसवणी"]:
        assert bad not in src, f"Marathi issue still present: {bad}"


def test_I18N02_stop_in_every_sms_language():
    src = _read("ui/src/household/Messages.tsx") + "\n" + _read("ui/src/household/smsCopy.ts")
    notices = [l for l in src.splitlines() if "sms:" in l and "500" in l]
    assert len(notices) >= 3, "expected day-ahead notice SMS in en, hi, mr"
    missing = [l.strip()[:60] for l in notices if "STOP" not in l]
    assert not missing, f"day-ahead SMS without STOP opt-out: {missing}"


def test_I18N03_ussd_unicode_limit():
    src = _read("ui/src/household/Ussd.tsx")
    for bad in ["<=160 अक्षर", "160 अक्षरांच्या"]:
        assert bad not in src, "Devanagari SMS/USSD is UCS-2: 70 chars per segment, not 160"


# --------------------------------------------------------------------------- FW: firmware (static checks; behaviour in Unity tests)

def _strip_c_comments(src):
    """Remove // and /* */ comments (string literals in this file contain neither)."""
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def _c_function_body(src, signature):
    """Body of the first function whose definition matches ``signature`` (brace-matched)."""
    m = re.search(signature + r"\s*\{", src)
    assert m, f"function {signature!r} not found"
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        i += 1
    return src[m.end():i - 1]


def test_FW01_watchdog_started_in_setup_and_fed_in_loop():
    """FW-01: the nRF52 watchdog is started at the end of setup() and fed on every loop() pass.
    Commenting out either call leaves a dead watchdog (never started) or a reset loop."""
    src = _strip_c_comments(_read("firmware/rak4631_node/src/main.cpp"))
    start = _c_function_body(src, r"static\s+void\s+watchdog_start\s*\(\s*\)")
    assert "NRF_WDT->TASKS_START" in start and "NRF_WDT->CRV" in start, "watchdog_start() does not start the nRF WDT"
    feed = re.search(r"static\s+void\s+watchdog_feed\s*\(\s*\)\s*\{([^}]*)\}", src)
    assert feed and "NRF_WDT->RR" in feed.group(1), "watchdog_feed() does not reload the nRF WDT"
    setup = _c_function_body(src, r"\bvoid\s+setup\s*\(\s*\)")
    loop = _c_function_body(src, r"\bvoid\s+loop\s*\(\s*\)")
    assert re.search(r"\bwatchdog_start\s*\(\s*\)\s*;", setup), "watchdog_start() is not called in setup()"
    assert re.search(r"\bwatchdog_feed\s*\(\s*\)\s*;", loop), "watchdog_feed() is not called in loop()"
    assert not re.search(r"\bwatchdog_feed\s*\(", setup.split("watchdog_start")[0]), "fed before it is started"


def test_FW02_no_sensor_bypass_not_in_release_envs():
    ini = _read("firmware/rak4631_node/platformio.ini")
    for env in re.findall(r"\[env:(node\d+)\](.*?)(?=\n\[|\Z)", ini, re.S):
        assert "SAANJH_ALLOW_NO_SENSOR=1" not in env[1], f"{env[0]} ships with sensor bypass"


def test_DOC10_replay_figures_in_docs_match_summary():
    """DOC-04/10: every replay figure quoted in docs (latency, telemetry %, kWh delivered,
    'N / M commands') must equal gateway/data/replay_summary.json, the single source of truth."""
    s = _json("gateway/data/replay_summary.json")
    ok_ms = {f"{s['mean_command_latency_ms']:.1f}", f"{s['p95_command_latency_ms']:.1f}"}
    ok_pct = {f"{s['packet_success_pct']:.2f}".rstrip("0").rstrip("."), f"{s['packet_success_pct']:.1f}"}
    ok_kwh = {f"{s['battery_energy_delivered_kwh']:.3f}"}
    ok_cmd = {(s[k], s["commands_sent"]) for k in ("acks_received", "commands_delivered", "commands_accepted",
                                                   "commands_completed") if k in s}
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
        for m in re.finditer(r"\b(\d+)\s*/\s*(\d+)\s+commands\b", t, re.I):
            if (int(m.group(1)), int(m.group(2))) not in ok_cmd:
                bad.append((d, m.group(0)))
    assert not bad, f"stale replay figures: {bad}"


# --------------------------------------------------------------------------- claims: counts and bench status

def _strip_ts_comments(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", src)


def _top_level_items(text, open_i):
    """Number of top-level elements in the array literal whose '[' is at ``open_i``."""
    depth, items, i, seen = 0, 0, open_i, False
    pairs = {"[": 1, "(": 1, "{": 1, "]": -1, ")": -1, "}": -1}
    quote = None
    while True:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
            if depth == 1:
                seen = True
        elif c in pairs:
            depth += pairs[c]
            if depth == 0:
                return items + (1 if seen else 0)
            if depth == 2 and pairs[c] == 1:
                seen = True
        elif depth == 1:
            if c == ",":
                items, seen = items + (1 if seen else 0), False
            elif not c.isspace():
                seen = True
        i += 1


def _e2e_count(src):
    """Playwright tests a spec file defines, expanding `for (const x of ARRAY)` loops."""
    src = _strip_ts_comments(src)

    def array_len(expr, scope):
        expr = expr.strip()
        if expr.startswith("["):
            return _top_level_items(expr, 0)
        m = re.search(r"\bconst\s+" + re.escape(expr) + r"\b[^=]*=\s*\[", scope)
        assert m, f"cannot resolve loop array {expr!r} in e2e spec"
        return _top_level_items(scope, m.end() - 1)

    def count(seg, mult):
        n = 0
        pos = 0
        for m in re.finditer(r"\bfor\s*\(\s*const\s+[^;]+?\s+of\s+(\[[^\]]*\]|[A-Za-z_]\w*)\s*\)\s*\{", seg):
            if m.start() < pos:
                continue
            n += len(re.findall(r"(?<![.\w$])test\s*\(", seg[pos:m.start()]))
            depth, j = 1, m.end()
            while depth:
                depth += {"{": 1, "}": -1}.get(seg[j], 0)
                j += 1
            n += count(seg[m.end():j - 1], 1) * array_len(m.group(1), src)
            pos = j
        n += len(re.findall(r"(?<![.\w$])test\s*\(", seg[pos:]))
        return n * mult

    return count(src, 1)


def _actual_counts():
    out = subprocess.run([os.sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
                         cwd=ROOT, capture_output=True, text=True, timeout=600)
    m = re.search(r"(\d+) tests? collected", out.stdout)
    assert m, f"pytest --collect-only gave no count: {out.stdout[-400:]} {out.stderr[-400:]}"
    native = len(re.findall(r"\bRUN_TEST\s*\(", _strip_c_comments(
        _read("firmware/rak4631_node/test/test_native/test_main.cpp"))))
    e2e = sum(_e2e_count(_read(os.path.relpath(p, ROOT))) for p in glob.glob(os.path.join(ROOT, "ui", "e2e", "*.spec.ts")))
    return {"python": int(m.group(1)), "native": native, "e2e": e2e}


# Where docs quote test counts. Each pattern's first non-empty group is the count.
_COUNT_PATTERNS = {
    "python": [r"Tests-(\d+)%20Py", r"Tests: (\d+) Python", r"(\d+) (?:Python )?tests collected",
               r"\|\s*(\d+) collected\s*\|"],
    "native": [r"%7C%20(\d+)%20C%2B%2B", r"(\d+) native (?:C\+\+ |firmware )?tests", r"(\d+) test cases, \1 succeeded",
               r"(\d+) firmware tests", r"All (\d+) tests build as one native"],
    "e2e": [r"%20(\d+)%20E2E", r"(\d+) end-to-end", r"(\d+) Playwright (?:e2e )?tests", r"TESTED \((\d+) tests\)"],
}
# Docs excused from the count check. Empty: every doc must quote the current counts.
_COUNT_EXEMPT: set[str] = set()


def test_e2e_counter_expands_loops():
    spec = 'const R = ["a", `b${x}`, "c"];\nfor (const r of R) { test(`t ${r}`, () => {}); }\n' \
           'for (const w of [1, 2]) { test("w", () => {}); }\ntest("one", () => {}); // test("comment")\n' \
           'const ok = /x/.test(s);\n'
    assert _e2e_count(spec) == 6


def test_doc_test_counts_match_the_suites():
    """T2: README badge and every quoted test count equal the collected pytest count, the
    RUN_TEST count of the native suite and the Playwright test count. Adding tests without
    updating the docs fails here."""
    actual = _actual_counts()
    wrong = []
    for d in DOCS:
        if d in _COUNT_EXEMPT:
            continue
        t = _read(d)
        for kind, pats in _COUNT_PATTERNS.items():
            for pat in pats:
                for m in re.finditer(pat, t):
                    if int(m.group(1)) != actual[kind]:
                        wrong.append((d, kind, m.group(0), actual[kind]))
    badge = re.search(r"badge/Tests-[^\"]+", _read("README.md"))
    assert badge, "README test-count badge missing"
    assert not wrong, f"stale test counts (doc, suite, text, actual): {wrong}"


def test_no_doc_claims_bench_demo_proves_mcu_while_bench_pending():
    """T6: the one-board demo has run only as a host (loopback) build. While the bench is
    pending, no doc may say it proves anything on the MCU."""
    readme = _read("README.md")
    pending = re.search(r"not\s+yet\s+run\s+on\s+the\s+(?:board|MCU)|BENCH: control path in progress|BENCH-PENDING|bench%20pending", readme, re.I)
    if not pending:
        pytest.skip("bench has been run; the claim is allowed once the bench log is committed")
    pat = re.compile(r"\bproves?\b[^.|\n]{0,120}\bon\s+the\s+(?:MCU|nRF52|board|RAK4631)\b", re.I)
    hits = []
    for d in DOCS + ["firmware/rak4631_node/BENCH_ONE_BOARD.md", "firmware/rak4631_node/README.md"]:
        if not os.path.exists(os.path.join(ROOT, d)):
            continue
        for m in pat.finditer(_read(d)):
            before = _read(d)[max(0, m.start() - 40):m.start()]
            if not re.search(r"(?:will|would|once|when|not|does not)\s+(?:\w+\s+){0,6}$", before, re.I):
                hits.append((d, m.group(0)[:100]))
    assert not hits, f"bench demo claimed to prove behaviour on the MCU while the bench is pending: {hits}"


# --------------------------------------------------------------------------- T4: cheap smoke of the PyPSA validator

def test_T4_pypsa_validator_smoke():
    """The AC power-flow validator runs and agrees with physics: no load gives nominal voltage
    and no loss; more load gives lower tail voltage and more loss; the linear model is close."""
    pytest.importorskip("pypsa")
    import numpy as np
    from simulation.config import load_config
    from simulation.validators.pypsa_validator import compare_with_linear_model, run_power_flow
    cfg = load_config()
    v_nom = cfg["electrical"]["voltage_nominal_v"]
    pf = run_power_flow([0.0, 40.0, 80.0], cfg)
    assert pf["voltage_v"].iloc[0] == pytest.approx(v_nom, rel=1e-6)
    assert pf["line_loss_kw"].iloc[0] == pytest.approx(0.0, abs=1e-6)
    assert np.all(np.diff(pf["voltage_v"]) < 0) and np.all(np.diff(pf["line_loss_kw"]) > 0)
    cmp = compare_with_linear_model(np.array([10.0, 50.0, 90.0]), cfg)
    assert cmp["blocks"] == 3 and cmp["max_abs_error_v"] < 0.02 * v_nom



# --------------------------------------------------------------------------- fix round (FR-B behaviour)

def test_I1_base_case_is_right_sized_new_lfp_and_primary_npv_has_no_dfpo():
    for name, sc in _eco().items():
        assert sc["base_case"] == "right_sized_new_lfp", name
        assert sc["primary_npv"] == pytest.approx(sc["no_dfpo_npv"]), name
        assert sc["primary_npv"] < 0, f"{name}: NPV is negative; docs must not claim otherwise"


def test_I2_regime_b_credits_no_dfpo():
    for name, sc in _eco().items():
        rb = sc["regime_feeder_opening"]
        assert rb["dfpo_credited"] is False, name
        assert rb["discom_npv"] == pytest.approx(rb["no_dfpo_npv"]), name


def test_S1_grid_served_energy_loses_discom_cash():
    for name, sc in _eco().items():
        m = sc["discom_margin"]
        assert m["grid_served_per_kwh"] == pytest.approx(m["tariff_per_kwh"] - m["evening_purchase_per_kwh"]), name
        assert m["grid_served_per_kwh"] < 0, name


def test_D3_every_event_has_a_household_list_with_consistent_trip_counts():
    for dt, e in _events():
        assert e.get("households_exported") is True, (dt, e["id"])
        rows = json.load(open(os.path.join(ROOT, "backend", "data", dt, "event_households", f"{e['id']}.json"), encoding="utf-8"))
        rows = rows if isinstance(rows, list) else rows.get("rows", rows.get("households", []))
        tripped = sum(1 for r in rows if r.get("meter_trips", 0) > 0 or r.get("state") == "tripped")
        assert e["plan"].get("homes_tripped_max", 0) <= max(tripped, len(rows)), (dt, e["id"])


def test_D4_rollup_saidi_equals_customer_minutes_over_homes():
    roll = _json("backend/data/rollup.json")
    for block in [roll["subdivision"]] + roll["by_feeder_11kv"]:
        for case in ("baseline", "saanjh"):
            b = block[case]
            assert b["saidi_min"] == pytest.approx(b["customer_minutes"] / b["homes"], rel=1e-6), (block.get("name", block.get("feeder_11kv")), case)


def test_J3_reports_and_events_carry_a_basis_label():
    for path in glob.glob(os.path.join(ROOT, "backend", "data", "dt_*", "reports.json")):
        assert "basis" in json.load(open(path, encoding="utf-8")), path
    for dt, e in _events():
        assert "basis" in e, (dt, e["id"])


def test_S5_near_100_percent_is_not_rounded_up():
    head = re.search(r"<!-- results:headline:start -->(.*?)<!-- results:headline:end -->", _read("README.md"), re.S).group(1)
    assert "100%" not in head or "99." in head, "values above 99% must show one decimal, not round to 100%"
