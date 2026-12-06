# Hardware guide — RAK4631 node and CM4 gateway

This document describes the physical prototype: what connects to what, which
pins are used, how the radio is configured and how the bench is validated. It
intentionally contains no mains wiring.

> **Scope.** ≤12 V DC bench prototype. The relay transfers a 12 V dummy load
> between a 12 V "grid" adapter and a 12 V LiFePO4 pack. A production system
> needs a certified inverter/ESS and a licensed electrician.

## System shape

```text
   12 V "grid" adapter ──NC──┐
                             ├── relay COM ── 12 V dummy load ── common GND
   12.8 V LiFePO4 ──fuse──INA226──NO──┘
        │
        └── RAK4631 + RAK5005-O ── LoRa 865.0625 MHz ── CM4 + SX1262 HAT
                                                          │
                                                    CSV + SQLite + Streamlit
```

The relay's **normally-closed contact is the grid path**. De-energised,
unpowered, reset or crashed all mean "load on grid". The node can only move the
load onto the battery by deliberately energising the coil, and it drops the coil
the moment the reserve, consent or sensor checks fail.

## Node pin map (RAK4631 + RAK5005-O)

| Signal | Pin | Direction | Notes |
|---|---|---|---|
| Relay drive | WB_IO1 / GPIO 17 | out | 220 Ω → IRLZ44N gate, 10 kΩ gate–GND |
| Push button | WB_IO3 / GPIO 21 | in | to GND, internal pull-up, 1.5 s hold |
| Status LED | GPIO 35 | out | green, heartbeat |
| Fault/opt-out LED | GPIO 36 | out | blue, slow blink = opted out, fast = fault |
| I²C SDA | GPIO 13 | bidir | INA226 SDA |
| I²C SCL | GPIO 14 | out | INA226 SCL, 400 kHz |
| INA226 supply | 3V3 / GND | — | **not** the 12 V rail |

### Internal SX1262 (RAK4630)

These are the radio's own SPI1 pins on the module, not the WisBlock IO-slot SPI
pins. Firmware sets them in `include/config.h`; do not rewire them.

| Signal | GPIO |
|---|---:|
| CS | 42 |
| SCK | 43 |
| MOSI | 44 |
| MISO | 45 |
| BUSY | 46 |
| DIO1 | 47 |
| RESET | 38 |

DIO2 drives the antenna switch and DIO3 feeds the 1.8 V TCXO. The firmware
configures both through RadioLib; there is no MCU pin to toggle.

## Node wiring

| From | To |
|---|---|
| Battery + | 2 A fuse → INA226 IN+ |
| INA226 IN− | relay NO |
| Relay COM | load + |
| Relay NC | 12 V grid adapter + |
| Load − | battery − and adapter − (common ground) |
| Relay coil + | battery + (fused) |
| Relay coil − | MOSFET drain |
| MOSFET source | battery − |
| MOSFET gate | GPIO 17 through 220 Ω; 10 kΩ gate–GND |
| 1N4007 | cathode to coil +, anode to coil − (flyback) |
| Button | GPIO 21 to GND |
| RAK4631 GND | common ground |

Use a common ground between the 12 V adapter, the battery and the RAK4631. Do
**not** connect the 12 V pack to the RAK4631 3V3 pin. Fuse the battery positive
close to the pack.

## Wired bench sensor kit (`env:bench1`)

The team's bench board is a RAK4631 on a USB-C WisBlock base (likely RAK19007) with
a wired I²C kit. Only the TMP117 has a role in SAANJH; the rest is listed so the
wiring can be checked, in line with [`BOM.md`](BOM.md#planned-add-on-battery-enclosure-safety-monitor-wired-not-yet-integrated),
which keeps CO₂, the microphone and the accelerometer out of the node.

| Part | Bus / address | What the firmware does with it |
|---|---|---|
| TMP117 | I²C 0x48, ID 0x0117 | `temp_c` in telemetry (`R_TEMP_VALID`) and the reading for the battery-temperature interlock (below) |
| BME680/688 | I²C 0x77 / 0x76, chip ID 0x61 | boot inventory only (planned: off-gas early warning) |
| LIS3DH | I²C 0x18 / 0x19, WHO_AM_I 0x33 | boot inventory only (possible later use: enclosure tamper/tilt alert) |
| SCD41 | I²C 0x62, CRC-checked status word | boot inventory only |
| INA226 | I²C 0x40, manufacturer ID 0x5449 | node images: battery V/I for SoC; expected absent on the bench |
| INMP441 mic (I²S), DS18B20 probes (1-Wire) | — | not read; a DS18B20 on the pack is the intended long-term interlock source |

At boot `bench1` prints one `#` line per part (`ok`, `absent` or `unexpected-id`)
and `#SENSORS` reprints them. The lines start with `#`, so
`gateway/lora_driver.SerialDriver` skips them; no frame changes.

**3V3_S rail.** On RAK19007/RAK19003 bases the WisBlock sensor slots are powered
from the switched 3V3_S rail, enabled by **WB_IO2 (GPIO 34)**. `bench1` drives
WB_IO2 high at boot and waits 50 ms before the I²C scan (the SCD41 needs about
30 ms after power-up). Breakouts wired to the always-on 3V3 pin work either way.
If a sensor on 3V3_S shows `absent`, check WB_IO2 first.

**Battery-temperature interlock.** LiFePO4 must not be discharged outside its
temperature band. `NodeController` refuses a discharge (`ACK_REFUSED_RESERVE`) and
stops a running one (`ACK_DONE`) while the battery reading is outside
−10…55 °C, and allows discharge again only inside −7…52 °C (3 °C hysteresis;
`SAANJH_BATT_DISCHARGE_MIN_C`, `SAANJH_BATT_DISCHARGE_MAX_C`,
`SAANJH_BATT_TEMP_HYST_C` in `config.h`). With no reading it has no effect. The
node images have no temperature source yet, so there it is inactive; on the bench
the board-mounted TMP117 stands in and reads air, not cells. Existing ACK codes are
reused on purpose (see [`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md#battery-temperature-interlock)).

## Radio configuration

Both ends must match exactly. The firmware and `gateway/lora_driver.py` share
these constants.

| Parameter | Value |
|---|---|
| Band | 865–867 MHz, licence-exempt in India (see below) |
| Frequency | 865.0625 MHz |
| Spreading factor | SF9 |
| Bandwidth | 125 kHz |
| Coding rate | 4/5 |
| Sync word | 0x1424 (private) |
| TX power | 14 dBm (~25 mW) |
| Preamble | 8 symbols |
| TCXO | 1.8 V |
| Regulator | DC-DC |
| Frame header | `53 4A` magic, version 2, type, node id (6 B) |

Protocol v2 frames are header | payload | 4-byte MAC | CRC-16: 23 B telemetry,
21 B command, 18 B ACK. The MAC is HMAC-SHA256 over header and payload,
truncated to 4 bytes; the CRC-16/CCITT-FALSE covers everything before it.
Commands carry a sequence number checked against a 64-entry anti-replay window
on the node (see `docs/SECURITY.md`). The three golden frames in
`tests/test_gateway_protocol.py` and
`firmware/rak4631_node/test/test_native/test_protocol.cpp` are byte-identical
across Python and C++, MAC included (public development key).

**Network key.** Build each node with the deployment key and give the gateway
the same key:

```bash
export SAANJH_LORA_KEY_HEX=<64 hex chars>
pio run -e node101 -t upload        # platformio.ini: ${sysenv.SAANJH_LORA_KEY_HEX}
SAANJH_LORA_KEY=$SAANJH_LORA_KEY_HEX python -m gateway.service --mode live --transport spi
```

A node image does **not** build without `SAANJH_LORA_KEY_HEX` (`#error` /
`static_assert` in `config.h`, also for an empty or short key), and refuses the
public development key at boot if it is passed in explicitly. Only `env:native`
and `env:bench1` opt in to the dev key (`-DSAANJH_ALLOW_DEV_KEY=1`). The live
gateway refuses the dev key (and refuses to start without a key) unless
`--insecure-dev` is passed. Rotate the key before the 16-bit sequence horizon is
used up (`docs/SECURITY.md`, key rotation).

### Regulatory note (India, 865–868 MHz): duty-cycle budget

The band is licence-exempt under the Department of Telecommunications'
short-range-device exemption rules, **G.S.R. 853(E) of 10 December 2021**
(865–868 MHz). Those rules set a power limit **and a duty cycle** per device class:

* **Table I** (general telemetry / telecommand): 25 mW e.r.p., duty cycle ≤ 1 %.
* **Table II** (electricity sensors and actuators): 500 mW e.r.p. *with adaptive
  power control*, duty cycle ≤ 2.5 % (10 % for network access points).

The node and the gateway transmit at 14 dBm (about 25 mW) with no adaptive power
control, so SAANJH budgets **both** under Table I: at most 1 % airtime, planned
to 0.9 % for margin. Airtime comes from the Semtech formula (SX1261/2 datasheet
6.1.4) at SF9, 125 kHz, CR 4/5, 8-symbol preamble, explicit header, CRC on
(`gateway/airtime.py`, firmware `lora_airtime_us()`, same golden values in both
test suites):

| Frame | Bytes | Time on air |
|---|---|---|
| Telemetry | 23 | 205.8 ms |
| Command / keepalive / cancel | 21 | 185.3 ms |
| ACK | 18 | 185.3 ms |

**Node.** Telemetry every 60 s (`SAANJH_TELEMETRY_MS`): 205.8 ms / 60 s =
0.34 %. While discharging, each gateway keepalive costs the node one ACK (no
extra telemetry): 185.3 ms / 45 s = 0.41 % at the fastest keepalive. Worst case
0.76 % < 0.9 % budget < 1 % limit. A token-bucket limiter in the firmware
(`DutyCycle`, 0.9 % rate, 2 s burst) defers periodic telemetry while over budget;
ACKs and state-change telemetry (relay change, opt-out, stop) are always sent and
counted. The previous 10 s period was 2.06 % on telemetry alone, over the limit.

**Gateway.** Every frame the gateway sends counts against its own 1 % (it has no
adaptive power control, so it is not a Table II access point). Keepalives are the
recurring traffic: the period is `max(45 s, N_active × 185.3 ms / 0.9 %)`, i.e.
45 s for one or two active nodes, 62 s for three, 82 s for four. Keepalives
wait for duty credit (`--duty-cycle-pct`); commands and cancels always go out.
The node heartbeat timeout is 180 s, so one lost keepalive is tolerated up to a
90 s spacing: **four simultaneously discharging nodes per gateway** at 1 %. More
needs a faster data rate (SF7 is about 3.3× shorter), more channels/gateways, or
Table II operation with adaptive power control.

The seeded replay follows these rules and reports `node_duty_cycle_pct_max`
(0.489 %) and `gateway_duty_cycle_pct` (0.293 %). Check the current notification
(and any later amendment) before a field deployment.

## Gateway pin map (CM4 + Waveshare SX1262 HAT)

Defaults in `gateway/lora_driver.py`; every value can be overridden with an
environment variable.

| Signal | BCM GPIO | Env override |
|---|---:|---|
| SPI bus / device | 0 / 0 | `SAANJH_SPI_BUS`, `SAANJH_SPI_DEVICE` |
| RESET | 18 | `SAANJH_RESET_GPIO` |
| BUSY | 20 | `SAANJH_BUSY_GPIO` |
| DIO1 | 16 | `SAANJH_DIO1_GPIO` |
| TXEN | 6 | `SAANJH_TXEN_GPIO` |
| RXEN | driven by DIO2 | — |
| TCXO | optional | `SAANJH_TCXO` |

Gate the SPI backend with `SAANJH_RADIO_BACKEND`:

* `lorarf` — require LoRaRF-Python (preferred);
* `custom` — require the in-tree SX1262 register driver;
* `auto` — try LoRaRF, fall back to the in-tree driver (default).

On a Windows bench, a RAK4631 can act as a USB radio bridge:
`SAANJH_SERIAL=COM5 python -m gateway.service --mode live --transport serial`.

## Build and flash

```bash
cd firmware/rak4631_node
export SAANJH_LORA_KEY_HEX=<64 hex>   # required; a keyless node build stops by design
pio run -e node101 -t upload
pio run -e node102 -t upload
pio run -e node103 -t upload
pio device monitor -b 115200
```

Latest verified build (PlatformIO, release):

| Environment | RAM | Flash |
|---|---:|---:|
| node101 | 14,440 B / 248,832 B (5.8%) | 126,220 B / 815,104 B (15.5%) |
| node102 | 14,440 B / 248,832 B (5.8%) | 126,220 B / 815,104 B (15.5%) |
| node103 | 14,440 B / 248,832 B (5.8%) | 126,220 B / 815,104 B (15.5%) |

Expected boot output:

```text
SAANJH node 101 fw 2.0.0
INA226=ok mv=13320 soc=82.0%
RADIO ok 865.0625 MHz SF9 BW125 CR4/5
DUTY budget 0.90% airtime tel=205.8ms ack=185.3ms period=60s
CONSENT opted_out=0 relay=grid
TX seq=1 soc=82.0 mv=13320 w=0 a=0.00 flags=0x01
```

## Safety behaviour

| Condition | Relay | Telemetry flag |
|---|---|---|
| Reset / no power | grid (de-energised) | — |
| No valid command | grid | `F_RESERVE_OK` if applicable |
| Discharge accepted, SoC > 70% | battery | `F_RESERVE_OK \| F_RELAY_ENERGISED` |
| SoC at or below 70.0% | grid, command refused | no `F_RESERVE_OK` |
| Battery reading outside −10…55 °C (only when a temperature source exists) | grid; new command `ACK_REFUSED_RESERVE`, running one `ACK_DONE`; clears inside −7…52 °C | unchanged |
| Push-button opt-out | grid immediately | `F_OPTED_OUT` |
| INA226 missing / implausible battery | grid, discharge refused | `F_FAULT` |
| Command duration expires | grid, `ACK_DONE` | relay bit cleared |
| No authenticated gateway frame for 180 s while on battery | grid, `ACK_DONE` (gateway timeout) | relay bit cleared |
| Radio or gateway dies | grid within 180 s (heartbeat), at most 3600 s (duration cap) | none (link is down) |
| First boot / no saved seq floor | grid; first discharge refused (`ACK_REFUSED_REPLAY`) until a command sets the anti-replay window | — |
| Replayed / forged / v1 command | ignored (`ACK_REFUSED_REPLAY` for a replayed seq; bad MAC or v1 dropped) | — |
| Measured load above `power_limit_w` + max(50 W, 20 %) for > 5 s | grid, `ACK_ERROR` | relay bit cleared |
| SoC estimate rises > 1 % while discharging | grid, `ACK_ERROR`, latched until reboot | `F_FAULT` |
| Firmware hang | MCU reset by the 8 s hardware watchdog; gate pull-down keeps the coil off | — |

The gateway independently enforces the same reserve and opt-out rules in
`gateway/safety.py`; a command that violates either is dropped before it is
transmitted. The node is the second, independent layer. The 70% floor is a
firmware check on an *estimated* SoC (OCV curve plus coulomb counting), not a
hardware cut-off; the pack's own BMS remains the last line of defence.

**`power_limit_w`.** The relay moves the whole household load to the battery;
it cannot throttle it. The gateway therefore sizes each command from the
load the node last measured while its relay was on (a never-measured node is
assumed to draw a nominal 300 W and gets the inverter rating as its limit),
and the node treats `power_limit_w` as a ceiling: if the measured load stays
above the limit plus max(50 W, 20 %) for more than 5 s it stops and reports
`ACK_ERROR`, rather than draining the battery faster than planned.

## Bench validation checklist

Record the pass/fail and the measured values in the evidence table below.

1. **No battery:** boot the node. Relay stays on grid, blue LED fast-blinks,
   telemetry carries `F_FAULT`, and discharge commands are refused.
2. **Charged pack:** connect >13.2 V. `soc` reads above 70% and
   `F_RESERVE_OK` is set.
3. **Discharge:** send a command from the gateway. Relay clicks to battery, ACK
   is `0` (accepted), and the load current appears in telemetry.
4. **Opt-out:** hold the button 1.5 s. Relay opens within one loop, telemetry
   shows `F_OPTED_OUT`, and the state survives a power cycle.
5. **Gateway loss:** opt back in and command discharge, then switch the gateway
   off. The node opens the relay within 180 s (heartbeat timeout) and sends an
   `ACK_DONE`.
6. **Reserve:** run the pack down to 70.0%. The next command is refused with
   `ACK_REFUSED_RESERVE` and the relay stays on grid.
7. **Range:** log RSSI/SNR at the gateway over the demo distance.
8. **Replay:** capture a command frame with a second radio and re-transmit it
   after the command ends. The node answers `ACK_REFUSED_REPLAY` (5) and the
   relay stays on grid. Repeat after power-cycling the node.

### Evidence log (simulated model completed; physical hardware `BENCH: control path in progress`)

> **Simulated vs physical boundary:** The repository currently contains **no live physical hardware measurements** (`gateway/data/live_summary.json` is absent). Every value in the **Simulated / Model Result** column is generated by SAANJH's Python gateway/node models (`scripts/simulate_bench.py` → `gateway/data/simulated_bench_report.json`), seeded software replay (`gateway/data/replay_summary.json`, no hardware involved), native C++ Unity firmware tests (`pio test -e native`), and analytical RF path-loss physics — **not measured on physical hardware**.

| Check | Simulated / Model Result (NOT Hardware Data) | Physical Bench Status |
|---|---|---|
| 1. No battery fails safe | `SIMULATED` + `TESTED`: `9,000 mV` (< `10,500 mV` floor) / sensor absent → `gateway_guard_allowed=False`, `node_ack=1`, `relay=grid (NC)` (`test_refuses_without_sensor`, `test_fault_stop_during_tick`, `test_low_voltage_is_implausible`) | `BENCH: control path in progress` |
| 2. SoC > 70% accepted | `SIMULATED` + `TESTED`: `90.0%` OCV (`13.42 V`), `21 B` v2 frame (MAC + CRC-16) decoded, `ACK_ACCEPTED (0)`, `F_RESERVE_OK=True`; seeded software replay `18/19` commands accepted (1 refused: node 102 had just opted out) | `BENCH: control path in progress` |
| 3. Relay transfers to battery | `SIMULATED` + `SEEDED REPLAY`: `76.8 Wh` pack @ `36 W` dummy load (`1,200 s`) → SoC `90.0% → 72.64%` (`13.42 V → 13.11 V`), `12.0 Wh` delivered; seeded software replay `1.660 kWh` delivered across 3 nodes | `BENCH: control path in progress` |
| 4. Opt-out stops & blocks re-dispatch | `SIMULATED` + `TESTED`: `opted_out=True` drops relay immediately (`True → False`), sets `F_OPTED_OUT`, blocks new `100%` SoC command (`ACK_REFUSED_OPT_OUT=2`); replay node `102` event recorded (`18:59:50+05:30`) | `BENCH: control path in progress` (LittleFS flash across power cycle) |
| 5. Command expiry opens relay | `SIMULATED` + `TESTED`: `60 s` command holds relay ON at `t=50 s`, auto-opens at `t=60 s` (`ACK_DONE=3`); `7,200 s` request clamps to `3,600 s` (`test_expiry_stops_and_reports_completed`) | `BENCH: control path in progress` |
| 6. 70.0% boundary refused | `SIMULATED` + `TESTED`: sweep `70.1% → ACK 0 (relay ON)`, `70.0% → ACK 1 (relay OFF)`, `69.9% → ACK 1 (relay OFF)`; seeded replay `soc_min_pct=70.0%`, `0` reserve breaches (the node model stops at the reserve; SoC is no longer clamped, so a breach would be counted) | `BENCH: control path in progress` |
| 7. Link budget / RSSI at range | `SIMULATED RF MODEL`: `865.0625 MHz, +14 dBm, SF9, BW 125 kHz` (`−117.03 dBm` noise floor, `−129.53 dBm` sens.): `−42.19 dBm` (`10 m`, `n=2.5`) to `−103.56 dBm` (`500 m`, `n=3.2`, `+25.98 dB` margin); seeded replay `97.5%` telemetry (`150.6 ms` mean latency is a seeded draw, not a measurement, @ `2%` PER) | `BENCH: control path in progress` (physical RSSI/SNR) |

All committed gateway summaries remain simulated/replayed rather than field/bench hardware measurements until the physical bench columns above are recorded on connected hardware.

## Native tests without hardware

The protocol, controller and battery model are portable C++ with Unity tests:

```bash
cd firmware/rak4631_node
pio test -e native
```

All 95 tests build as one native binary in `test/test_native/`, because
PlatformIO compiles every file under `test/` into the same program. The
coverage is the CRC check value and v2 golden frames, SHA-256 (FIPS 180-4) and
HMAC-SHA256 (RFC 4231) known-answer tests, rejection of bad magic / CRC / MAC /
v1 / short frames and of a missing key, the anti-replay window (including
wrap, the post-reboot floor, old seqs after a gateway seq jump and the
fresh-start handshake), LoRa airtime and the duty-cycle limiter, dev-key
detection, the gateway heartbeat timeout, the
power-limit overrun stop, the coulomb-counter plausibility fault, the exact
70.0% boundary, opt-out refusal, command expiry and keepalive/duplicate
handling, coulomb counting, OCV interpolation and implausible battery
handling, the battery-temperature interlock (band, hysteresis, mid-discharge
stop, no-sensor no-op) and the bench I²C inventory decoders. The watchdog lives in `main.cpp` and is compiled only for the nRF52
targets.

On the Python side, `tests/test_gateway_live.py` replaces the radio with a fake
driver and exercises the live loop end to end: telemetry decode, dispatch,
command send, ACK handling, SQLite/CSV logging and `live_summary.json`. It also
guards the startup ordering that makes the first dispatch use the telemetry just
received rather than an empty registry, rejects unauthenticated and replayed
frames when a key is set, and checks that stale nodes and shutdown both send
real cancels with fresh sequence numbers.

## Known hardware limits

* SoC is estimated from OCV plus coulomb counting, not a certified BMS. The
  pack's own protection board remains the last line of defence.
* The node images have no temperature sensor; their telemetry carries a
  placeholder 25 °C, leaves `R_TEMP_VALID` clear, and the temperature interlock
  is inactive. Only `bench1` reads a TMP117.
* One relay, one load. This demonstrates the control and safety path, not a
  whole-home transfer switch.
* LoRa P2P is deliberate for three nodes. A larger deployment needs an SX130x
  concentrator and a network server.
* The radio is not frequency-hopping; it uses one 25 kHz channel inside the
  Indian 865–867 MHz band.
* The 12 V "grid" adapter is not a grid. Loss-of-supply behaviour is modelled
  in the annual simulation, not measured here.
