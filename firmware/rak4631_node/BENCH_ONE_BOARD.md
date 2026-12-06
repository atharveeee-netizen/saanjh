# One-board bench demonstrator (`env:bench1`)

A build of the SAANJH node firmware for the hardware the team actually has on the
bench: **one RAK4631 WisBlock core on a USB-C WisBlock base** (RAK19007 / RAK19003)
and a wired I²C sensor kit, of which only the **TMP117** has a role in SAANJH (see
[Wired sensor kit](#wired-sensor-kit)). There is no second radio, no battery, no
INA226, no relay hardware and no extra LED.

The laptop runs `scripts/bench_demo.py`, which plays the gateway. It sends real
protocol-v2 frames (HMAC-SHA256 MAC, CRC-16, 16-bit anti-replay seq) to the board as
hex lines over USB serial instead of LoRa. The board pushes them through the **same**
`decode_command()` and `NodeController` code as the production image.

> **On-screen caption (use exactly this text):**
>
> **Single-board bench: real SAANJH firmware on RAK4631, commands over USB; radio link, battery and relay in progress**

## What this proves, and what it does not

| Proven on the bench | **Not** proven by this bench |
|---|---|
| The production protocol v2 decoder runs on the real nRF52840: MAC check, CRC, node-id filter | **No RF hop.** The SX1262 is never initialised. Frames travel over USB, so there is no range, RSSI, airtime or packet-loss evidence |
| Anti-replay window: a captured frame re-sent is refused (`ACK_REFUSED_REPLAY`) | **No power switching.** No relay, battery or load is connected. The relay GPIO (WB_IO1) is driven, but it switches nothing |
| Forged / wrong-key frames are rejected with no ACK | **SoC is injected**, not measured. It is typed in (`#SOC`) and drained by a timer. It is not an INA226, coulomb-counter or OCV reading |
| 70% reserve: the node stops by itself and refuses new commands at or below 70% | The INA226 path, battery plausibility checks and over-limit stop are not exercised (no sensor) |
| Consent: an opted-out node refuses a valid signed command (`ACK_REFUSED_OPT_OUT`) | Opt-out persistence across power cycles. The bench build sets `SAANJH_PERSIST_OPT_OUT=0` |
| Heartbeat (FW-03): with the gateway silent, the node falls back to grid by itself (20 s on the bench, 180 s in production) | The real gateway service loop (`gateway/service.py --mode live`). It refuses the dev key and drops injected-SoC telemetry |
| A real I²C sensor (TMP117) read on the MCU and carried in signed telemetry | Watchdog reset behaviour and the external gate pull-down (no relay driver fitted) |
| Battery-temperature interlock logic, fed by the TMP117 (stand-in for a probe on the pack) | That the interlock protects a real pack: there is no pack, and a board-mounted TMP117 reads air, not cells |

How the bench differs from production, and how that is marked:

* Telemetry from `bench1` always sets **`R_SOC_INJECTED`** (bit 1 of the telemetry
  `reserved` field; `R_TEMP_VALID` is bit 0). This is defined in
  `include/saanjh_protocol.h` and `gateway/protocol.py`. The live gateway drops such
  telemetry unless `--insecure-dev` is given.
* Every human-readable console line starts with `#` and ends with
  `| SOC(injected)=NN.N%`. `gateway/lora_driver.SerialDriver` skips `#` lines.
* `bench1` only builds with the **public development key**. `config.h` stops with
  `#error` if `SAANJH_LORA_KEY_HEX` is set together with `SAANJH_BENCH_ONE_BOARD`.
  The live gateway refuses that key (`resolve_live_key`), so a bench board cannot
  join a production network.
* The bench uses its own flag, `SAANJH_BENCH_ONE_BOARD=1`. It never uses the FW-02
  sensor bypass `SAANJH_ALLOW_NO_SENSOR` (`config.h` refuses that combination).
  `tests/test_bench_demo.py` checks that `node101..103` contain neither flag.
* `node101..103` are unaffected. `src/main.cpp` is wrapped in
  `#if !SAANJH_BENCH_ONE_BOARD`, and `src/main_bench.cpp` / `src/bench_node.cpp`
  compile to empty units without the flag. When the bench env was added, the three
  production `firmware.hex` files were byte-identical to the previous build.

## Hardware set-up

| Item | Connection |
|---|---|
| RAK4631 core | on the WisBlock base, CPU slot |
| Base board | USB-C to the laptop (power + serial). No battery needed |
| LoRa antenna | optional; the radio is never switched on in `bench1` |
| TMP117 breakout | VCC → 3V3, GND → GND, SDA → I²C SDA (GPIO 13), SCL → I²C SCL (GPIO 14); address 0x48 (ADD0 to GND, the usual default) |
| BME680/688, LIS3DH, SCD41 (wired kit) | optional, same I²C bus; listed by the boot inventory only (see below) |
| INMP441 I²S mic, DS18B20 probes | not used by this firmware |

Find the SDA/SCL/3V3/GND pins on your base's silkscreen or datasheet. On RAK19007
the WisBlock sensor slots are powered from the switched **3V3_S** rail. The bench
firmware drives **WB_IO2 (GPIO 34) high** at boot to turn that rail on, so a TMP117
on 3V3_S or on plain 3V3 both work. If the TMP117 is missing or not answering,
the node logs `TMP117 MISSING`, sends the 25 °C placeholder and leaves
`R_TEMP_VALID` clear, and the temperature interlock stays inactive. Everything else
still runs.

## Wired sensor kit

At boot, after switching 3V3_S on and waiting 50 ms, `bench1` runs an I²C inventory
(`include/sensor_scan.h`, `src/sensor_scan.cpp`). It prints one `#` line with every
address that ACKs a 1-byte read in 0x08..0x77, then one `#` line per known part:
`ok`, `absent`, or `unexpected-id` (something answers at that address but the ID does
not match). `#SENSORS` reprints the same lines. Nothing is added to any frame:
protocol v2 is unchanged, and `gateway/lora_driver.SerialDriver` skips `#` lines.

| Part | Address | How it is identified | Role in SAANJH |
|---|---|---|---|
| TMP117 | 0x48 | device ID 0x0117 (reg 0x0F, low 12 bits) | `temp_c` in telemetry (`R_TEMP_VALID`) and the source for the **battery-temperature interlock** |
| BME680 / BME688 | 0x77, then 0x76 | chip ID 0x61 (reg 0xD0); a BME280 (0x60) shows as `unexpected-id` | inventory only; not used in control (planned: off-gas early warning, [BOM](../../docs/BOM.md)) |
| LIS3DH | 0x18, then 0x19 | WHO_AM_I 0x33 (reg 0x0F) | inventory only. A possible later use is enclosure tamper/tilt detection; nothing reads it today |
| SCD41 | 0x62 | `get_data_ready_status` (0xE4B8, 1 ms), reply word CRC-8 checked; no measurement is started | inventory only. CO₂ is not a SAANJH node measurement ([BOM](../../docs/BOM.md)) |
| INA226 | 0x40 | manufacturer ID 0x5449 (reg 0xFE) | battery V/I for SoC in the node images; expected `absent` on the bench |

The INMP441 microphone (I²S) and the waterproof temperature probes (likely DS18B20,
1-Wire) are not read by any image. A DS18B20 taped to the pack is the right
long-term source for the interlock; the interlock takes any reading
(`NodeController::set_battery_temp`), but no 1-Wire driver is included yet.

### Battery-temperature interlock

LiFePO4 must not be discharged outside its temperature band. `config.h` sets the
defaults: discharge allowed from **−10 °C to 55 °C**, with **3 °C hysteresis**
(`SAANJH_BATT_DISCHARGE_MIN_C`, `SAANJH_BATT_DISCHARGE_MAX_C`,
`SAANJH_BATT_TEMP_HYST_C`). The logic is in `NodeController` (pure C++, native tests
in `test/test_native/test_temp_interlock.cpp`):

* reading outside the band: a new discharge is refused with `ACK_REFUSED_RESERVE`, and
  a running one stops (`COMMAND temp_stop`, `ACK_DONE`), the same path as the 70%
  reserve;
* the block clears only once the reading is back inside −7…52 °C;
* no reading ever (no sensor): no effect at all, exactly as before;
* the reading drops out after one was seen: the last state is held, so a probe that
  fails while the pack is hot does not re-enable discharge.

No new ACK code was added. The gateway already reads `ACK_REFUSED_RESERVE` and a
node-side `ACK_DONE` as "battery not available now, nothing broken", which is what a
hot or cold pack means; a new code would have to change `gateway/protocol.py`,
the gateway's ACK handling, the contracts and their tests together. The cause is in
the node's `# TEMP INTERLOCK …` console line and in `#STATUS`
(`TEMP 24.50C interlock=ok`). The node images have no temperature source yet, so in
`node101..103` the interlock is inactive.

On the bench the TMP117 sits on the base board, so it measures air, not a battery.
A finger will not reach 55 °C; to see the interlock trip without hardware, run the
host loopback with `--temp 60` (see below).

LEDs (the RAK4631 green and blue LEDs, GPIO 35 and 36), driven from the relay state:

| Node state | Green (35) | Blue (36) |
|---|---|---|
| Relay de-energised: **grid** | steady on | off |
| Relay energised: **battery** (discharging) | off | steady on |
| Opted out (relay on grid) | slow blink, 1 Hz | off |
| **Fault** (plausibility fault latched, or no valid key) | fast blink, 5 Hz | fast blink, 5 Hz, together with green |

The relay output **WB_IO1 (GPIO 17)** is still driven: high while the blue LED is on.
A multimeter on that pin shows ~3.3 V during a discharge.

## Flash

```bash
cd firmware/rak4631_node
pio run -e bench1 -t upload
```

If the upload does not start, double-tap the reset button to enter the bootloader
(the board shows up as a USB drive or DFU port) and run the command again. The build
prints a `#warning` about the public development key. That is expected for `bench1`.
`bench1` needs no key: like `native`, it always builds with the public dev key and does
not read `SAANJH_LORA_KEY_HEX`. Only the node images (`node101`..`node103`) need
`export SAANJH_LORA_KEY_HEX=<64 hex>`; without it they stop at build time by design.

Optional sanity check with a terminal (close it before running the demo script,
because only one program can hold the port):

```bash
pio device monitor -b 115200
#STATUS
```

Console commands (one per line; case-insensitive):

| Command | Effect |
|---|---|
| `<hex frame>` | a protocol-v2 frame, handled exactly like a LoRa packet |
| `#SOC <0-100>` | set the injected SoC (refused if it would *raise* SoC during a discharge, because that would latch the real coulomb-counter plausibility fault until reboot) |
| `#OPTOUT 1` / `#OPTOUT 0` | opt out / back in (the button on WB_IO3, held 1.5 s, also toggles opt-out if one is wired) |
| `#DRAIN <pct/min>` | simulated drain while the relay is on (default 6 %/min, i.e. 1 % per 10 s) |
| `#STATUS`, `#HELP` | print state (incl. temperature and interlock) / help |
| `#SENSORS` | reprint the boot-time I²C inventory |

Build flags in `[env:bench1]`: `SAANJH_GATEWAY_TIMEOUT_MS=20000UL` (heartbeat),
`SAANJH_BENCH_INITIAL_SOC_PCT`, `SAANJH_BENCH_DRAIN_PCT_PER_MIN` and
`SAANJH_PERSIST_OPT_OUT=0`.

## Run the demo

```bash
pip install -r requirements.txt            # pyserial
python scripts/bench_demo.py --port /dev/ttyACM0     # Linux
python scripts/bench_demo.py --port COM5             # Windows
python scripts/bench_demo.py --port /dev/cu.usbmodem1101   # macOS
```

The script pauses before every step (press Enter). Add `--auto` to run without
pausing and `--quiet` to hide the node's `#` lines. At the end it prints a
PASS/FAIL summary and returns exit code 0 only if all 7 steps passed. Each run starts
by cancelling any discharge, opting in and setting SoC to 85%. If the board still
holds sequence numbers from an earlier run, the script skips ahead, as the gateway
does after `ACK_REFUSED_REPLAY`.

Without hardware (CI, rehearsal):

```bash
python scripts/bench_demo.py --loopback --auto
```

This compiles `host/bench_host.cpp` with the firmware's own `bench_node.cpp`,
`node_controller.cpp`, `saanjh_protocol.cpp`, `saanjh_hmac.cpp` and `sensor_scan.cpp`,
using the
`[env:bench1]` flags, and runs it on a 10x clock with a simulated TMP117. It needs a
C++17 compiler and Linux or macOS. It checks that the script and the firmware logic
agree. It is not the MCU. `pytest tests/test_bench_demo.py` runs it.

| Step | Script sends | Board / terminal must show |
|---|---|---|
| 1 boot + telemetry | cancel, `#OPTOUT 0`, `#SOC 85`, `#STATUS` | TELEMETRY `SOC(injected)=85%`, TMP117 temp, `R_SOC_INJECTED`; **green** |
| 2 discharge | signed command (600 s, 50 W) | `ACK_ACCEPTED`; **blue** on |
| 3 replay | the exact bytes from step 2 | `ACK_REFUSED_REPLAY`; blue stays on |
| 4 forged | cancel signed with a wrong key | `RX bad: bad MAC`, no ACK; blue stays on |
| 5 reserve | `#SOC 71`, keepalives every 5 s | SoC drains 71 → 70, `COMMAND reserve_stop`, `ACK_DONE`; **green**; then a new command → `ACK_REFUSED_RESERVE` |
| 6 opt-out | `#SOC 85`, `#OPTOUT 1`, signed command | `ACK_REFUSED_OPT_OUT`; green **slow blink**; then `#OPTOUT 0` |
| 7 heartbeat | signed command, then silence | blue, then after ~20 s `COMMAND gateway_timeout`, `ACK_DONE`; **green** |

## Recording shot list (~2 min, phone + screen capture)

Set-up: a phone on a stand framing the board close enough that both LEDs and the
TMP117 are visible, and the laptop screen recorded with the terminal font at 18 pt
or more. Put the two side by side in the edit (board left, terminal right). Keep the
**caption** on screen for the whole clip. Do not speed up any section; where you
cut, write "cut: N s real time" on screen.

| Time | Phone (board) | Screen (terminal) | Voice-over / lower third |
|---|---|---|---|
| 0:00–0:10 | wide: laptop, USB-C cable, board, TMP117 on jumper wires; no antenna link, no battery, no relay | title card + caption | "One RAK4631, real SAANJH firmware. Commands come over USB, not radio." |
| 0:10–0:25 | close-up: **green** steady | `python scripts/bench_demo.py --port …`; boot lines, `KEY public development key` | "Public dev key, bench only. The production gateway refuses it." |
| 0:25–0:40 | finger on the TMP117 for ~10 s | step 1: `TELEMETRY … SOC(injected)=85% … temp=NN C (TMP117)`; next frame's temperature rises | "Temperature is a real sensor. SoC is typed in, and the frame says so." |
| 0:40–0:55 | green off, **blue on** | step 2: `ACK_ACCEPTED` | "Signed discharge command accepted. Blue means the relay output is on." |
| 0:55–1:05 | blue stays on | step 3: `REPLAY captured frame …` → `ACK_REFUSED_REPLAY` | "Same bytes again are refused as a replay." |
| 1:05–1:15 | blue stays on | step 4: `(WRONG KEY)` → node `RX bad: bad MAC`, no ACK | "A forged stop command does nothing." |
| 1:15–1:35 | blue → **green** when SoC hits 70 | step 5: `#SOC 71`, `SOC(injected)` counts 71.0 → 70.0, `COMMAND reserve_stop`, `ACK_DONE`, then `ACK_REFUSED_RESERVE` | "At the 70% reserve the node stops by itself and refuses more." |
| 1:35–1:45 | green **slow blink** | step 6: `#OPTOUT 1` → `ACK_REFUSED_OPT_OUT` | "Household opted out: valid command, still refused." |
| 1:45–2:05 | **blue** on, then ~20 s later green | step 7: `silent (no keepalive)` … `COMMAND gateway_timeout`, `ACK_DONE` (cut the wait and label it "cut: 20 s real time") | "Gateway goes quiet: the node falls back to grid on its own." |
| 2:05–2:15 | board, green steady | `SUMMARY … 7/7 steps passed` | caption again; "Next: second radio, battery, relay, INA226." |

Do not describe this clip as a field test, a radio test or a power-switching test.
The LEDs show the relay *command* state; nothing is switched.

## Only checkable on real hardware

These cannot be checked in CI. The firmware was built here but **never flashed**. The
sensor inventory and the temperature interlock compile and are unit-tested; their
first run on the board is pending.

* the `bench1` image boots on the RAK4631 and enumerates as USB CDC; the boot
  banner and `#STATUS` appear;
* the green/blue LEDs follow the table above (pins 35/36 on your base);
* the TMP117 answers at 0x48 (device ID 0x0117), the temperature is plausible and
  rises when touched; the WB_IO2 / 3V3_S power-up is right for your base;
* WB_IO1 (GPIO 17) goes high while blue is on;
* timing on the MCU: SoC drain rate, the 20 s heartbeat, and the 8 s watchdog never
  firing during normal USB traffic;
* `scripts/bench_demo.py --port …` passes 7/7 against the board;
* the boot inventory lists the parts actually wired (`#SENSORS`), with no hang on a bus
  that has a missing pull-up or an unpowered breakout; the 50 ms wait after 3V3_S is
  long enough for the SCD41;
* the interlock trips above 55 °C on a real reading (e.g. a heat gun on the TMP117,
  carefully) and clears at 52 °C.
