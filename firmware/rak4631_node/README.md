# SAANJH RAK4631 node firmware

Firmware for the bench prototype (not yet run on hardware): one RAK4631 WisBlock node per
household, a 12 V DC dummy load, a 12 V battery and a fail-safe relay. The node
sends telemetry every 60 s (1 % duty-cycle budget, see `docs/HARDWARE.md`) over LoRa P2P at 865.0625 MHz, accepts discharge
commands from the CM4 gateway, acknowledges them, and refuses to discharge at or
below **70% SoC** or when the household has opted out.

> **Only one board?** [`BENCH_ONE_BOARD.md`](BENCH_ONE_BOARD.md) describes `env:bench1`.
> It runs on one RAK4631 on a USB base, with USB serial instead of LoRa, an injected
> SoC and the relay state shown on the LEDs. It runs the same protocol and safety
> code, driven by `scripts/bench_demo.py`, and covers flashing, the demo and a
> filming shot list.

> **This is a ≤12 V DC bench prototype.** It does not switch mains. The relay
> transfers a 12 V dummy load between a 12 V "grid" supply and a 12 V battery.
> A production system needs a certified inverter/ESS and a licensed electrician.

## Safety behaviour

| Condition | Relay | Telemetry flag |
|---|---|---|
| Reset / no power | grid (de-energised) | — |
| No valid command | grid | `F_RESERVE_OK` if applicable |
| Discharge accepted, SoC > 70% | battery | `F_RESERVE_OK \| F_RELAY_ENERGISED` |
| SoC at or below 70% | grid, discharge refused | no `F_RESERVE_OK` |
| Push-button opt-out | grid immediately | `F_OPTED_OUT` |
| INA226 missing / battery implausible | grid, discharge refused | `F_FAULT` |
| Command duration expires | grid, `ACK_DONE` sent | relay bit cleared |
| Radio dies | grid (after last command expires) | none (link is down) |

The gateway enforces the same rules in `gateway/safety.py`; the node is the
second, independent layer. The relay's **NC contact is the grid path**, so a
brown-out, reset or unplugged GPIO returns the load to grid.

## Bill of materials (one node)

| Item | Example part | Qty | Notes |
|---|---|---|---|
| WisBlock core | RAK4631 (nRF52840 + SX1262) | 1 | 865 MHz variant |
| Base board | RAK5005-O | 1 | IO slot for relay/button |
| Current/voltage sense | INA226 breakout, 0.05 Ω shunt | 1 | I2C address 0x40 |
| Relay | SRD-12VDC-SL-C, 10 A, SPDT | 1 | 12 V coil; NC = grid |
| Relay driver | IRLZ44N logic-level MOSFET | 1 | 3.3 V gate compatible |
| Flyback diode | 1N4007 | 1 | across coil |
| Gate resistor | 220 Ω | 1 | series with gate |
| Gate pulldown | 10 kΩ | 1 | relay off if MCU floats |
| Push button | momentary, panel mount | 1 | to GND on WB_IO3 |
| Battery | 12.8 V 6 Ah LiFePO4 with BMS | 1 | ~77 Wh |
| Grid supply | 12 V 2 A DC adapter | 1 | **DC only, no mains** |
| Dummy load | 12 V 10 W lamp or power resistor | 1 | ≤0.9 A |
| Enclosure, fuses | ABS box, 2 A blade fuse | 1 | fuse battery positive |

The INA226 shunt is in the **battery positive** lead. At 0.9 A the shunt drops
45 mV and dissipates 40 mW; the 0.05 Ω value keeps the INA226 shunt-voltage
register inside its ±81.92 mV range up to 1.6 A.

## Wiring

| Signal | RAK4631 pin | Connects to |
|---|---|---|
| Relay drive | WB_IO1 (GPIO 17) | 220 Ω → IRLZ44N gate; 10 kΩ gate–GND |
| Button | WB_IO3 (GPIO 21) | button to GND; internal pull-up |
| I2C SDA | 13 | INA226 SDA |
| I2C SCL | 14 | INA226 SCL |
| I2C 3V3/GND | 3V3 / GND | INA226 VCC/GND |
| Battery + | — | 2 A fuse → INA226 IN+ |
| INA226 IN− | — | relay NO |
| Relay COM | — | load + |
| Relay NC | — | 12 V grid adapter + |
| Load − | — | battery − / adapter − (common ground) |
| Relay coil + | — | battery + (fused) |
| Relay coil − | — | MOSFET drain; source to battery −; diode across coil |

Use a common ground between the 12 V supply, battery and RAK4631 GND. Do **not**
connect the 12 V battery to the RAK4631 3V3 pin.

## Build and upload

PlatformIO is pinned in `platformio.ini`. One image per node. The node images
take the network key from the environment and **do not build without it** (see
[Network key](#network-key-and-protocol-v2)):

```bash
cd firmware/rak4631_node
export SAANJH_LORA_KEY_HEX=<64 hex>   # same value as SAANJH_LORA_KEY on the gateway
pio run -e node101 -t upload
pio run -e node102 -t upload
pio run -e node103 -t upload
```

One-board bench demonstrator (no second radio, battery or relay; see
[`BENCH_ONE_BOARD.md`](BENCH_ONE_BOARD.md)):

```bash
pio run -e bench1 -t upload
python ../../scripts/bench_demo.py --port /dev/ttyACM0
```

The RAK4631 bootloader exposes a USB CDC port. If upload fails, double-tap the
reset button to enter DFU mode and retry.

Override the defaults with build flags if needed:

```bash
pio run -e node101 --project-option "build_flags=-DSAANJH_NODE_ID=104 ..."
```

## Serial console

```bash
pio device monitor -b 115200
```

Expected boot output (a node image built with a deployment key prints no `KEY` line;
`KEY is the public development key: refused in a deployment image` means the dev key was
exported as `SAANJH_LORA_KEY_HEX`, and the node then sends and accepts nothing):

```
SAANJH node 101 fw 2.0.0
INA226=ok mv=13320 soc=82.0%
RADIO ok 865.0625 MHz SF9 BW125 CR4/5
CONSENT opted_out=0 relay=grid
TX seq=1 soc=82.0 mv=13320 w=0 a=0.00 flags=0x01
```

A command and ACK look like:

```
RX cmd id=42 dur=2700s limit=350W flags=0x01
RELAY battery
ACK id=42 status=accepted soc=82
TX seq=2 soc=81.9 mv=13180 w=348 a=0.35 flags=0x05
```

## Push-button consent

Hold the button for **1.5 s** to toggle opt-out. The blue LED blinks slowly
while opted out; the relay opens immediately and the state is written to
`/saanjh.cfg` in the internal littlefs. A corrupt or unreadable config defaults
to **opted out** (conservative). Hold again to opt back in.

## Test without hardware

The protocol, controller and battery model are portable C++ and have native
unit tests. PlatformIO compiles every file under `test/` into one binary, so
the three domains share `test/test_native/test_main.cpp`:

```bash
pio test -e native
```

The tests cover:

* CRC-16/CCITT-FALSE check value and the three protocol-v2 golden frames
  shared with `gateway/protocol.py` (MAC included);
* SHA-256 (FIPS 180-4) and HMAC-SHA256 (RFC 4231 cases 1, 2, 6) known answers;
* rejection of bad magic, bad CRC, bad MAC, wrong key, v1 frames, a missing
  key, short frames and wrong message types;
* the anti-replay window (`ACK_REFUSED_REPLAY`), wrap-around, the
  post-reboot floor, old seqs after a gateway seq jump and the fresh-start
  handshake; dev-key detection;
* LoRa time on air (Semtech formula) and the duty-cycle limiter;
* the 180 s gateway heartbeat, keepalives that neither extend nor restart a
  command, the power-limit overrun stop and the coulomb-counter fault;
* the exact 70.0% reserve boundary;
* opt-out refusal and immediate relay opening;
* command expiry, duplicate-command handling and duration clamping;
* coulomb counting, OCV interpolation and implausible-battery handling;
* the `bench1` glue (`BenchNode`): injected-SoC drain, LED mapping, hex/`#`
  line parser, TMP117 conversion and the reserve/replay/opt-out/heartbeat steps
  over text lines;
* the battery-temperature interlock (`BatteryTempInterlock` in
  `node_controller.h`): in band, hot and cold refusal (`ACK_REFUSED_RESERVE`),
  3 °C hysteresis, a stop mid-discharge (`temp_stop`, `ACK_DONE`), no effect
  without a reading, and a lost reading holding the block;
* the `bench1` I²C inventory (`sensor_scan.h`): TMP117 / BME68x / LIS3DH /
  INA226 ID decoding, the Sensirion CRC-8 for the SCD41, and `#SENSORS`.

The interlock and the inventory compile and are unit-tested; their first run on
the board is pending. The node images have no temperature source yet, so the
interlock is inactive there (see
[`BENCH_ONE_BOARD.md`](BENCH_ONE_BOARD.md#battery-temperature-interlock)).

## Network key and protocol v2

Frames are `header | payload | 4-byte HMAC-SHA256 | CRC-16`. Build each node with
the deployment key (hex, 16–64 bytes) and give the gateway the same value in
`SAANJH_LORA_KEY`:

```bash
export SAANJH_LORA_KEY_HEX=$(python -c "import secrets; print(secrets.token_hex(32))")
pio run -e node101 -t upload      # node102, node103 with the same key
```

`platformio.ini` passes it to the compiler as
`'-DSAANJH_LORA_KEY_HEX="${sysenv.SAANJH_LORA_KEY_HEX}"'`. If the variable is unset,
empty or not 32–128 hex digits, the build stops at a `static_assert` in
`include/config.h`; a build with no `SAANJH_LORA_KEY_HEX` define at all stops at
an `#error`. There is no silent fallback. Only `env:native` and `env:bench1` set
`-DSAANJH_ALLOW_DEV_KEY=1` and get the public development key; a node image that is
given the dev key explicitly refuses it at boot (`KEY is the public development
key`) and sends or accepts nothing. CI builds the node images with a throwaway key.

Rotate the key before the 16-bit sequence numbers wrap, see the key-rotation
procedure in [`docs/SECURITY.md`](../../docs/SECURITY.md).

**Anti-replay state.** The node saves its command and telemetry seq floors to
LittleFS (every 256 seqs). After a reboot it refuses every command seq at or below
the saved floor. With **no** saved floor (first boot, LittleFS failure) it runs a
fresh-start handshake: the first fresh authenticated command only sets the window,
and if that command is a discharge it is refused with `ACK_REFUSED_REPLAY`. The
gateway sends a cancel when it first hears a node, so this costs nothing in normal
operation. The serial log shows `SEQ no saved floor`. `env:bench1` keeps no floor
and does not run the handshake (it only speaks the public dev key).

The SHA-256/HMAC code in `src/saanjh_hmac.cpp` is self-contained; see the NOTICE in
`include/saanjh_hmac.h`.

The nRF52 hardware watchdog (8 s) is started at the end of `setup()` and fed
every loop pass. The relay gate has an external 10 kΩ pull-down, so a reset
leaves the coil off and the load on the grid contact.

## Bench validation checklist

1. With no battery connected, boot the node: relay must stay on **grid**, blue
   LED fast-blinks, and telemetry must carry `F_FAULT`.
2. Connect a charged pack (>13.2 V). Confirm `soc` is above 70% and
   `F_RESERVE_OK` is set.
3. From the gateway, send a discharge command. Confirm the relay clicks to
   **battery**, the ACK is `accepted`, and the load current appears in telemetry.
4. Hold the button 1.5 s. Confirm the relay opens within one loop, telemetry
   shows `F_OPTED_OUT`, and the state survives a power cycle.
5. Opt back in, command discharge, then switch the gateway off. Confirm the
   node opens the relay within 180 s (gateway heartbeat timeout).
6. Run the pack down to 70.0% (or bench-test with the OCV table) and confirm the
   next command is refused with `ACK_REFUSED_RESERVE` and the relay stays on
   grid.
7. Log RSSI/SNR at the gateway over the demo distance and record it in
   `docs/HARDWARE.md`.

## Limitations

* SoC is estimated from OCV + coulomb counting, not a certified BMS; the pack
  BMS remains the last line of defence.
* No temperature sensor is fitted. Telemetry carries a placeholder 25 °C and
  leaves the `R_TEMP_VALID` reserved bit clear.
* One relay, one load. The prototype demonstrates the control path, not a
  whole-home transfer switch.
* LoRa P2P is deliberate for three nodes. A larger deployment needs an SX130x
  concentrator and a LoRaWAN network server; the P2P frame format here is not
  LoRaWAN.
* The radio is not frequency-hopping; 865.0625 MHz is a single 25 kHz channel
  inside the Indian 865–867 MHz ISM band.
