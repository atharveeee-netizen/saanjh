"""One-board bench demonstrator (firmware env:bench1 + scripts/bench_demo.py).

The loopback test compiles the firmware's own BenchNode/NodeController/protocol sources
for the host and runs every demo step against it, so the gateway script and the bench
firmware logic are checked together without hardware.
"""
import os
import re
import sqlite3
import subprocess
import sys
import types

import pytest

from gateway import lora_driver
from gateway import protocol as P

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.join(ROOT, "firmware", "rak4631_node")
sys.path.insert(0, ROOT)
from scripts import bench_demo  # noqa: E402


def _read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


@pytest.mark.skipif(bench_demo.find_cxx() is None, reason="needs a C++17 compiler")
@pytest.mark.skipif(os.name != "posix", reason="host loopback uses poll(2)")
def test_bench_demo_loopback_auto_all_steps_pass(tmp_path):
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "bench_demo.py"), "--loopback", "--auto",
         "--build-dir", str(tmp_path)],
        capture_output=True, text=True, timeout=180, cwd=ROOT)
    out = proc.stdout + proc.stderr
    assert proc.returncode == 0, out[-4000:]
    assert "7/7 steps passed" in out
    assert "[FAIL]" not in out
    for step in ("ACK_ACCEPTED", "ACK_REFUSED_REPLAY", "bad MAC", "reserve_stop",
                 "ACK_REFUSED_OPT_OUT", "gateway_timeout"):
        assert step in out, f"missing {step!r} in demo output"
    # every node log line carries the injected-SoC marker
    node_logs = [l for l in out.splitlines() if l.strip().startswith("node| #")]
    assert node_logs and all("SOC(injected)=" in l for l in node_logs)


def test_bench_demo_key_is_the_dev_key_and_refused_live():
    from gateway import service
    assert bench_demo.DEMO_KEY == P.DEV_KEY
    m = re.search(r'#define SAANJH_LORA_KEY_HEX \\\s*"([0-9a-f]+)"', _read(FW, "include", "config.h"))
    assert m and bytes.fromhex(m.group(1)) == bench_demo.DEMO_KEY, "bench key != firmware dev key"
    with pytest.raises(SystemExit):
        service.resolve_live_key(False, env={"SAANJH_LORA_KEY": P.DEV_KEY.hex()})


def test_bench_config_guards():
    cfg = _read(FW, "include", "config.h")
    assert re.search(r"#if SAANJH_BENCH_ONE_BOARD\s*\n#if !SAANJH_LORA_KEY_IS_DEV\s*\n#error", cfg), \
        "bench builds must refuse a deployment key"
    assert "do not also set SAANJH_ALLOW_NO_SENSOR" in cfg


def test_bench_flag_only_in_bench_env():
    ini = _read(FW, "platformio.ini")
    envs = dict(re.findall(r"\[env:(\w+)\](.*?)(?=\n\[|\Z)", ini, re.S))
    assert "bench1" in envs
    for name in ("node101", "node102", "node103"):
        body = re.sub(r";.*", "", envs[name])
        assert "SAANJH_BENCH" not in body, f"{name} must not build the bench path"
        assert "SAANJH_ALLOW_NO_SENSOR=1" not in body
    bench = re.sub(r";.*", "", envs["bench1"])
    assert "-DSAANJH_BENCH_ONE_BOARD=1" in bench
    assert "SAANJH_ALLOW_NO_SENSOR" not in bench, "bench uses its own flag, not the FW-02 bypass"
    assert "SAANJH_LORA_KEY_HEX" not in bench
    assert re.search(r"-DSAANJH_GATEWAY_TIMEOUT_MS=20000", bench)
    # default (production) heartbeat: 180 s, so one keepalive lost at the duty-budgeted
    # keepalive spacing (up to 90 s) does not stop the node
    assert re.search(r"#define SAANJH_GATEWAY_TIMEOUT_MS 180000UL", _read(FW, "include", "config.h"))


def test_bench_sources_compile_out_of_production():
    assert _read(FW, "src", "main_bench.cpp").count("#if defined(SAANJH_BENCH_ONE_BOARD) && "
                                                     "SAANJH_BENCH_ONE_BOARD") == 1
    assert "#if SAANJH_BENCH_ONE_BOARD || defined(SAANJH_NATIVE_TEST)" in _read(
        FW, "src", "bench_node.cpp")
    main = _read(FW, "src", "main.cpp")
    assert "#if !defined(SAANJH_BENCH_ONE_BOARD) || !SAANJH_BENCH_ONE_BOARD" in main


def test_reserved_bits_match_firmware():
    h = _read(FW, "include", "saanjh_protocol.h")
    for name in ("R_TEMP_VALID", "R_SOC_INJECTED"):
        m = re.search(rf"constexpr uint16_t {name} = 1 << (\d+);", h)
        assert m, name
        assert getattr(P, name) == 1 << int(m.group(1))
    t = P.Telemetry(101, 1, 13200, 0, 85, P.F_RESERVE_OK, 24, P.R_SOC_INJECTED | P.R_TEMP_VALID)
    back = P.decode_telemetry(P.decode_frame(P.encode_telemetry(t, key=P.DEV_KEY), key=P.DEV_KEY))
    assert back.soc_injected and back.temp_valid and back.temp_c == 24


class _FakeSerial:
    def __init__(self, lines):
        self.lines = list(lines)
        self.written = b""

    def readline(self):
        return self.lines.pop(0) if self.lines else b""

    def write(self, data):
        self.written += data

    def flush(self):
        pass

    def close(self):
        pass


def test_serial_driver_skips_hash_log_lines():
    frame = P.encode_telemetry(P.Telemetry(101, 7, 13200, 0, 85), key=P.DEV_KEY)
    logs = []
    ser = _FakeSerial([b"# TX seq=7 | SOC(injected)=85.0%\n", b"#\n", b"zz-not-hex\n",
                       frame.hex().encode() + b"\r\n"])
    drv = lora_driver.SerialDriver(ser=ser, on_log=logs.append)
    assert drv.recv(1.0) == frame
    assert logs == ["# TX seq=7 | SOC(injected)=85.0%", "#"]
    drv.send(b"\x01\x02")
    drv.send_line("#SOC 70")
    assert ser.written == b"0102\n#SOC 70\n"
    # without a callback the log lines are still skipped
    ser2 = _FakeSerial([b"# 0102\n", b"0304\n"])
    assert lora_driver.SerialDriver(ser=ser2).recv(1.0) == b"\x03\x04"


def test_live_gateway_drops_bench_injected_soc(monkeypatch, tmp_path):
    """A bench1 node's typed-in SoC must never drive live dispatch (outside --insecure-dev)."""
    import signal
    from gateway import service
    frames = [P.encode_telemetry(P.Telemetry(101, 1, 13200, 0, 85, P.F_RESERVE_OK, 25,
                                             P.R_SOC_INJECTED))]

    class Fake(lora_driver.RadioDriver):
        def send(self, p):
            pass

        def recv(self, timeout_s=1.0):
            return frames.pop(0) if frames else None

    monkeypatch.setattr(lora_driver, "from_env", lambda mode: Fake())
    monkeypatch.setattr(service, "DATA_DIR", str(tmp_path), raising=False)
    orig = service.Store
    monkeypatch.setattr(service, "Store", lambda *a, **k: orig(out_dir=str(tmp_path), reset=True))
    monkeypatch.setattr(signal, "signal", lambda *a: None)
    args = types.SimpleNamespace(transport="serial", duration_min=45, speed=60.0, hours=0.01,
                                 start_hour=19.0, capacity_wh=76.8, max_discharge_w=700.0)
    service.run_live(args)
    db = sqlite3.connect(os.path.join(str(tmp_path), "gateway.sqlite"))
    assert db.execute("select count(*) from telemetry").fetchone()[0] == 0
    kinds = [r[0] for r in db.execute("select kind from events")]
    assert "soc_injected_rejected" in kinds
