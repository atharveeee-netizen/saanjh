"""One-board bench demonstrator: drive a RAK4631 running env:bench1 from the gateway side.

    python scripts/bench_demo.py --port /dev/ttyACM0        # real board, pauses between steps
    python scripts/bench_demo.py --port COM5 --auto         # real board, unattended
    python scripts/bench_demo.py --loopback --auto          # no hardware (CI)

The script is the gateway half of the demo. It uses the real protocol v2 encoder
(``gateway.protocol``: HMAC-SHA256 MAC + CRC, 16-bit seq anti-replay) and the real
``gateway.lora_driver.SerialDriver`` (hex frame per line; ``#`` lines are node logs).

``--loopback`` compiles ``firmware/rak4631_node/host/bench_host.cpp`` together with the
firmware's own ``bench_node.cpp``, ``node_controller.cpp``, ``saanjh_protocol.cpp`` and
``saanjh_hmac.cpp`` using the ``[env:bench1]`` -D flags from ``platformio.ini``, and runs
it as a subprocess with a sped-up clock. It needs a C++17 compiler (g++/clang++) and a
POSIX host. It proves the script and the firmware logic agree; it is not the MCU.

Steps (see firmware/rak4631_node/BENCH_ONE_BOARD.md for the filming shot list):
  1 boot + telemetry   2 signed discharge -> ACCEPTED, blue LED   3 replay -> REFUSED_REPLAY
  4 wrong-key frame -> rejected   5 SoC to 70% -> reserve stop, green LED
  6 opt-out -> REFUSED_OPT_OUT   7 gateway silent -> heartbeat fallback to grid
"""
import argparse
import configparser
import hashlib
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from gateway import protocol as P  # noqa: E402
from gateway.lora_driver import SerialDriver  # noqa: E402

FW_DIR = os.path.join(ROOT, "firmware", "rak4631_node")

# DEV-ONLY demo key. It is gateway.protocol.DEV_KEY, the same public bytes the bench1
# image is built with (config.h default; bench builds refuse any other key). The live
# gateway refuses it (gateway.service.resolve_live_key) unless --insecure-dev, and it
# drops R_SOC_INJECTED telemetry. Never use it outside this bench demo.
DEMO_KEY = P.DEV_KEY
WRONG_KEY = b"ATTACKER-KEY-NOT-THE-NETWORK-KEY"

NODE_ID = 101
KEEPALIVE_S = 5.0          # bench time; firmware heartbeat timeout is 20 s on bench1
DEFAULT_HEARTBEAT_S = 20.0
RESERVE_PCT = 70.0
STATUS_NAMES = {P.ACK_ACCEPTED: "ACK_ACCEPTED", P.ACK_REFUSED_RESERVE: "ACK_REFUSED_RESERVE",
                P.ACK_REFUSED_OPT_OUT: "ACK_REFUSED_OPT_OUT", P.ACK_DONE: "ACK_DONE",
                P.ACK_ERROR: "ACK_ERROR", P.ACK_REFUSED_REPLAY: "ACK_REFUSED_REPLAY"}

BENCH_HOST_SOURCES = ["host/bench_host.cpp", "src/bench_node.cpp", "src/node_controller.cpp",
                      "src/saanjh_protocol.cpp", "src/saanjh_hmac.cpp", "src/sensor_scan.cpp"]


# --------------------------------------------------------------------------- loopback

def bench1_defines(ini_path=os.path.join(FW_DIR, "platformio.ini")):
    """The -D flags of [env] + [env:bench1], so the host build matches the bench image."""
    cp = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(";",))
    cp.read(ini_path)
    flags = []
    for section in ("env", "env:bench1"):
        for tok in cp.get(section, "build_flags", fallback="").split():
            if tok.startswith("-D") and tok not in flags:
                flags.append(tok)
    if "-DSAANJH_BENCH_ONE_BOARD=1" not in flags:
        raise RuntimeError("[env:bench1] in platformio.ini lacks -DSAANJH_BENCH_ONE_BOARD=1")
    return flags


def find_cxx():
    for cand in (os.environ.get("CXX"), "g++", "c++", "clang++"):
        if cand and shutil.which(cand):
            return shutil.which(cand)
    return None


def build_bench_host(build_dir=None):
    """Compile the host loopback node; cached by a hash of sources and flags."""
    cxx = find_cxx()
    if cxx is None:
        raise RuntimeError("--loopback needs a C++17 compiler (g++ or clang++) on PATH")
    flags = bench1_defines() + ["-DSAANJH_NATIVE_TEST=1"]
    srcs = [os.path.join(FW_DIR, s) for s in BENCH_HOST_SOURCES]
    h = hashlib.sha256(" ".join([cxx] + flags).encode())
    for path in srcs + [os.path.join(FW_DIR, "include", n)
                        for n in sorted(os.listdir(os.path.join(FW_DIR, "include")))]:
        with open(path, "rb") as f:
            h.update(f.read())
    build_dir = build_dir or os.path.join(tempfile.gettempdir(), "saanjh_bench_host")
    os.makedirs(build_dir, exist_ok=True)
    exe = os.path.join(build_dir, f"bench_host_{h.hexdigest()[:12]}")
    if not os.path.exists(exe):
        cmd = [cxx, "-std=gnu++17", "-O1", "-Wall", "-I", os.path.join(FW_DIR, "include"),
               *flags, *srcs, "-o", exe + ".tmp"]
        subprocess.run(cmd, check=True)
        os.replace(exe + ".tmp", exe)
    return exe


class PipeSerial:
    """pyserial-like wrapper around a subprocess's stdin/stdout (readline with timeout)."""

    def __init__(self, argv, timeout=0.05):
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     bufsize=0)
        self.timeout = timeout
        self.lines = queue.Queue()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in iter(self.proc.stdout.readline, b""):
            self.lines.put(line)

    def readline(self):
        try:
            return self.lines.get(timeout=self.timeout)
        except queue.Empty:
            return b""

    def write(self, data):
        self.proc.stdin.write(data)

    def flush(self):
        self.proc.stdin.flush()

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill()


# --------------------------------------------------------------------------- demo

class StepFailed(Exception):
    pass


class BenchDemo:
    def __init__(self, driver_factory, speed=1.0, auto=False, quiet=False, out=print, loopback=False):
        self.loopback = loopback  # no hardware: no filming cues or hardware caption
        self.speed = speed
        self.auto = auto
        self.quiet = quiet
        self.out = out
        self.logs = []
        self.led = None
        self.heartbeat_s = DEFAULT_HEARTBEAT_S
        self.driver = driver_factory(self._on_log)
        self.seq = random.randint(0x100, 0x4000)
        self.cid = random.randint(1, 0x7000)
        self.telemetry = None
        self.acks = []
        self.keepalive = None            # Command being kept alive, or None
        self.next_keepalive = 0.0
        self.results = []

    # ---- time (bench seconds; loopback runs the node clock `speed` x faster)
    def real(self, bench_s, floor=0.3):
        return max(bench_s / self.speed, floor if self.speed > 1 else 0.0)

    def now(self):
        return time.monotonic() * self.speed

    # ---- link
    def _on_log(self, line):
        self.logs.append(line)
        m = re.search(r"LED (.+?) \|", line)
        if m:
            self.led = m.group(1)
        m = re.search(r"HEARTBEAT timeout (\d+) ms", line) or re.search(r"hb_timeout=(\d+)ms", line)
        if m:
            self.heartbeat_s = int(m.group(1)) / 1000.0
        if not self.quiet:
            self.out(f"    node| {line}")

    def next_seq(self):
        self.seq = (self.seq + 1) & 0xFFFF or 1
        return self.seq

    def next_cid(self):
        self.cid = self.cid % 0xFFFE + 1
        return self.cid

    def send_command(self, cid, flags=P.C_DISCHARGE, duration_s=600, limit_w=50, key=DEMO_KEY):
        cmd = P.Command(NODE_ID, self.next_seq(), cid, duration_s, limit_w, flags)
        raw = P.encode_command(cmd, key=key)
        self.driver.send(raw)
        self.out(f"  gw  > COMMAND id={cid} seq={cmd.seq} flags=0x{flags:02x} "
                 f"{'(WRONG KEY)' if key != DEMO_KEY else '(signed, DEV-ONLY key)'}")
        return cmd, raw

    def console(self, text):
        self.out(f"  gw  > {text}")
        self.driver.send_line(text)

    def pump(self, bench_s, until=None, floor=0.3):
        """Receive for up to bench_s (bench time); keepalives continue. Returns match."""
        deadline = time.monotonic() + self.real(bench_s, floor)
        while time.monotonic() < deadline:
            if self.keepalive is not None and self.now() >= self.next_keepalive:
                self.keepalive.seq = self.next_seq()
                self.driver.send(P.encode_command(self.keepalive, key=DEMO_KEY))
                self.next_keepalive = self.now() + KEEPALIVE_S
            raw = self.driver.recv(timeout_s=min(0.1, max(0.01, deadline - time.monotonic())))
            if raw is None:
                continue
            try:
                frame = P.decode_frame(raw, key=DEMO_KEY)
            except ValueError as exc:
                self.out(f"  gw  < undecodable frame: {exc}")
                continue
            item = None
            if frame.msg_type == P.TELEMETRY:
                item = self.telemetry = P.decode_telemetry(frame)
                t = item
                self.out(f"  gw  < TELEMETRY seq={t.seq} SOC(injected)={t.soc_pct}% "
                         f"relay={'battery' if t.relay_energised else 'grid'} "
                         f"opted_out={int(t.opted_out)} reserve_ok={int(t.reserve_ok)} "
                         f"temp={self.temp_text(t)}")
            elif frame.msg_type == P.ACK:
                item = P.decode_ack(frame)
                self.acks.append(item)
                if not (self.keepalive is not None and item.command_id == self.keepalive.command_id
                        and item.status == P.ACK_ACCEPTED and item.seq != self.keepalive_first_seq):
                    self.out(f"  gw  < ACK id={item.command_id} seq={item.seq} "
                             f"{STATUS_NAMES.get(item.status, item.status)} soc={item.soc_pct}")
            if until is not None and item is not None and until(item):
                return item
        return None

    def wait_ack(self, cmd, bench_s=5.0):
        return self.pump(bench_s, lambda x: isinstance(x, P.Ack) and x.seq == cmd.seq
                         and x.command_id == cmd.command_id)

    def wait_telemetry(self, pred=lambda t: True, bench_s=12.0):
        return self.pump(bench_s, lambda x: isinstance(x, P.Telemetry) and pred(x))

    def start_keepalive(self, cmd):
        self.keepalive = P.Command(cmd.node_id, cmd.seq, cmd.command_id, cmd.duration_s,
                                   cmd.power_limit_w, cmd.flags)
        self.keepalive_first_seq = cmd.seq
        self.next_keepalive = self.now() + KEEPALIVE_S

    def stop_keepalive(self):
        self.keepalive = None

    @staticmethod
    def temp_text(t):
        return f"{t.temp_c} C (TMP117)" if t.temp_valid else "n/a (no TMP117, placeholder)"

    # ---- presentation
    def banner(self, n, title, film):
        self.out("")
        self.out("=" * 72)
        self.out(f" STEP {n}/7  {title}")
        if not self.loopback:
            self.out(f" FILM: {film}")
        self.out("=" * 72)
        if not self.auto:
            try:
                input(" Press Enter to run this step... ")
            except EOFError:
                self.auto = True

    def check(self, cond, msg):
        if not cond:
            raise StepFailed(msg)
        self.out(f"   ok  {msg}")

    def led_is(self, text):
        return self.led is not None and text in self.led

    # ---- steps
    def reset_node(self):
        """Known state: cancel any discharge, opted in, SoC 85%, 6 %/min drain."""
        self.out("  (preparing node: cancel, opt in, SoC 85%)")
        for _ in range(3):
            cmd, _ = self.send_command(self.next_cid(), flags=P.C_CANCEL, duration_s=0, limit_w=0)
            ack = self.wait_ack(cmd, 5.0)
            if ack is not None and ack.status == P.ACK_REFUSED_REPLAY:
                self.seq = (self.seq + 1024) & 0xFFFF   # node floor ahead (earlier run)
                continue
            break
        self.console("#OPTOUT 0")
        self.console("#DRAIN 6")
        self.console("#SOC 85")
        self.console("#STATUS")
        self.pump(1.0)

    def step1_boot(self):
        self.banner(1, "Boot + signed telemetry received",
                    "board on USB, GREEN LED steady; terminal shows TELEMETRY with "
                    "SOC(injected)=85% and the TMP117 temperature")
        self.reset_node()
        t = self.wait_telemetry(lambda t: t.soc_pct >= 84, 12.0)
        self.check(t is not None, "telemetry frame received and MAC verified with the demo key")
        self.check(t.soc_injected, "telemetry flags SoC as injected (reserved bit R_SOC_INJECTED)")
        self.check(not t.relay_energised and not t.opted_out, "relay on grid, household opted in")
        self.out(f"   ..  temperature: {self.temp_text(t)}")
        self.check(self.led_is("green=ON"), f"firmware reports LED: {self.led}")

    def step2_discharge(self):
        self.banner(2, "Signed discharge command -> ACK_ACCEPTED, BLUE LED",
                    "camera on the board: green goes off, BLUE comes on; terminal shows "
                    "ACK_ACCEPTED")
        cmd, raw = self.send_command(self.next_cid(), duration_s=600, limit_w=50)
        self.captured = raw
        ack = self.wait_ack(cmd)
        self.check(ack is not None and ack.status == P.ACK_ACCEPTED,
                   f"node answered {STATUS_NAMES.get(getattr(ack, 'status', None), ack)}")
        self.start_keepalive(cmd)
        t = self.wait_telemetry(lambda t: t.relay_energised, 3.0)
        self.check(t is not None, "telemetry shows relay energised (battery)")
        self.check(self.led_is("blue=ON"), f"firmware reports LED: {self.led}")

    def step3_replay(self):
        self.banner(3, "Replay the captured frame -> ACK_REFUSED_REPLAY",
                    "terminal: the SAME bytes re-sent, node answers ACK_REFUSED_REPLAY; "
                    "BLUE stays on")
        self.out(f"  gw  > REPLAY captured frame {self.captured.hex()}")
        self.driver.send(self.captured)
        seq = P.decode_command(P.decode_frame(self.captured, key=DEMO_KEY)).seq
        ack = self.pump(5.0, lambda x: isinstance(x, P.Ack) and x.seq == seq
                        and x.status != P.ACK_ACCEPTED)
        self.check(ack is not None and ack.status == P.ACK_REFUSED_REPLAY,
                   f"node answered {STATUS_NAMES.get(getattr(ack, 'status', None), ack)}")
        self.check(self.led_is("blue=ON"), f"discharge unaffected, LED: {self.led}")

    def step4_forged(self):
        self.banner(4, "Forged frame (wrong key) -> rejected, no ACK",
                    "terminal: node logs 'RX bad: bad MAC'; BLUE stays on (a forged CANCEL "
                    "did nothing)")
        n_logs = len(self.logs)
        cmd, _ = self.send_command(self.next_cid(), flags=P.C_CANCEL, duration_s=0, limit_w=0,
                                   key=WRONG_KEY)
        ack = self.pump(3.0, lambda x: isinstance(x, P.Ack) and x.seq == cmd.seq, floor=0.5)
        self.check(ack is None, "no ACK for the forged frame")
        self.check(any("bad MAC" in l for l in self.logs[n_logs:]),
                   "node logged 'RX bad: bad MAC'")
        self.check(self.led_is("blue=ON"), f"forged cancel ignored, LED: {self.led}")

    def step5_reserve(self):
        self.banner(5, "SoC drains to 70% -> reserve stop, GREEN LED",
                    "terminal: SOC(injected) counts down 71 -> 70, COMMAND reserve_stop, "
                    "ACK_DONE; board: BLUE off, GREEN on")
        cid = self.keepalive.command_id
        n_logs = len(self.logs)
        self.console("#SOC 71")
        ack = self.pump(30.0, lambda x: isinstance(x, P.Ack) and x.command_id == cid
                        and x.status == P.ACK_DONE)
        self.stop_keepalive()
        self.check(ack is not None, "node stopped the discharge on its own (ACK_DONE)")
        self.check(any("reserve_stop" in l for l in self.logs[n_logs:]), "node logged COMMAND reserve_stop")
        self.check(ack.soc_pct <= RESERVE_PCT, f"stopped at SoC {ack.soc_pct}% (<= 70%)")
        self.check(self.led_is("green=ON"), f"firmware reports LED: {self.led}")
        cmd, _ = self.send_command(self.next_cid())
        ack = self.wait_ack(cmd)
        self.check(ack is not None and ack.status == P.ACK_REFUSED_RESERVE,
                   "new discharge at 70% refused: "
                   f"{STATUS_NAMES.get(getattr(ack, 'status', None), ack)}")

    def step6_optout(self):
        self.banner(6, "Household opts out -> ACK_REFUSED_OPT_OUT",
                    "terminal: #OPTOUT 1, then a valid signed command is refused; board: "
                    "GREEN slow-blinks")
        self.console("#SOC 85")
        self.console("#OPTOUT 1")
        t = self.wait_telemetry(lambda t: t.opted_out, 5.0)
        self.check(t is not None, "telemetry shows opted_out=1")
        cmd, _ = self.send_command(self.next_cid())
        ack = self.wait_ack(cmd)
        self.check(ack is not None and ack.status == P.ACK_REFUSED_OPT_OUT,
                   f"node answered {STATUS_NAMES.get(getattr(ack, 'status', None), ack)}")
        self.check(self.led_is("SLOW-BLINK"), f"firmware reports LED: {self.led}")
        self.console("#OPTOUT 0")
        self.pump(0.5)

    def step7_heartbeat(self):
        hb = self.heartbeat_s
        self.banner(7, f"Gateway goes silent -> heartbeat fallback to grid (~{hb:.0f} s)",
                    f"start a discharge (BLUE), then the gateway stops talking; after ~{hb:.0f} s "
                    "BLUE goes off and GREEN comes on by itself")
        cmd, _ = self.send_command(self.next_cid(), duration_s=600, limit_w=50)
        ack = self.wait_ack(cmd)
        self.check(ack is not None and ack.status == P.ACK_ACCEPTED, "discharge accepted")
        self.check(self.led_is("blue=ON"), f"firmware reports LED: {self.led}")
        self.out(f"  gw  ... silent (no keepalive); waiting up to {hb + 10:.0f} s")
        t0 = self.now()
        n_logs = len(self.logs)
        ack = self.pump(hb + 10.0, lambda x: isinstance(x, P.Ack) and x.command_id == cmd.command_id
                        and x.status == P.ACK_DONE)
        waited = self.now() - t0
        self.check(ack is not None, f"node fell back to grid on its own after ~{waited:.0f} s")
        self.check(any("gateway_timeout" in l for l in self.logs[n_logs:]), "node logged COMMAND gateway_timeout")
        self.check(waited >= hb * 0.8, f"not before the {hb:.0f} s heartbeat timeout")
        self.check(self.led_is("green=ON"), f"firmware reports LED: {self.led}")

    def run(self):
        self.out("SAANJH one-board bench demo (gateway side)")
        self.out("  key: gateway.protocol.DEV_KEY -- PUBLIC DEV-ONLY KEY, refused by the live gateway")
        if self.loopback:
            self.out("  mode: LOOPBACK (no hardware) -- firmware logic compiled for the host")
        else:
            self.out("  caption: Single-board bench: real SAANJH firmware on RAK4631, commands over "
                     "USB; radio link, battery and relay in progress")
        self.pump(1.5)  # boot banner
        steps = [("1 boot + telemetry", self.step1_boot),
                 ("2 signed discharge -> ACCEPTED", self.step2_discharge),
                 ("3 replay -> REFUSED_REPLAY", self.step3_replay),
                 ("4 forged frame -> rejected", self.step4_forged),
                 ("5 SoC 70% -> reserve stop", self.step5_reserve),
                 ("6 opt-out -> REFUSED_OPT_OUT", self.step6_optout),
                 ("7 silent gateway -> heartbeat fallback", self.step7_heartbeat)]
        for name, fn in steps:
            try:
                fn()
                self.results.append((name, True, ""))
            except StepFailed as exc:
                self.out(f"  FAIL  {exc}")
                self.results.append((name, False, str(exc)))
                self.stop_keepalive()
        try:  # leave the board on grid
            self.send_command(self.next_cid(), flags=P.C_CANCEL, duration_s=0, limit_w=0)
            self.pump(0.5)
        except Exception:  # noqa: BLE001
            pass
        passed = sum(ok for _, ok, _ in self.results)
        self.out("")
        self.out("=" * 72)
        self.out(" SUMMARY")
        for name, ok, why in self.results:
            self.out(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {why}" if why else ""))
        self.out(f" {passed}/{len(self.results)} steps passed")
        self.out("=" * 72)
        return passed == len(self.results)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="USB serial port of the bench1 board (COMx, /dev/ttyACM0)")
    src.add_argument("--loopback", action="store_true",
                     help="run against the host build of the bench node (no hardware)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--auto", action="store_true", help="do not pause between steps")
    ap.add_argument("--speed", type=float, default=10.0,
                    help="loopback only: node clock speed-up (default 10)")
    ap.add_argument("--temp", default="24.5",
                    help="loopback only: simulated TMP117 reading in C, or 'none'")
    ap.add_argument("--quiet", action="store_true", help="do not echo node '#' log lines")
    ap.add_argument("--build-dir", help="loopback only: where to cache the host binary")
    a = ap.parse_args(argv)

    if a.loopback:
        exe = build_bench_host(a.build_dir)
        pipe = PipeSerial([exe, "--speed", str(a.speed), "--temp", a.temp])
        factory = lambda on_log: SerialDriver(ser=pipe, on_log=on_log)  # noqa: E731
        speed = a.speed
    else:
        factory = lambda on_log: SerialDriver(a.port, a.baud, timeout=0.05, on_log=on_log)  # noqa: E731
        speed = 1.0
    demo = BenchDemo(factory, speed=speed, auto=a.auto, quiet=a.quiet, loopback=a.loopback)
    try:
        ok = demo.run()
    finally:
        demo.driver.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
