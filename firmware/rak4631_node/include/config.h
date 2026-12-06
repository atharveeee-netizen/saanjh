#pragma once

#include <stdint.h>

#ifndef SAANJH_NODE_ID
#define SAANJH_NODE_ID 101
#endif

#ifndef SAANJH_RESERVE_PCT
#define SAANJH_RESERVE_PCT 70.0f
#endif

// Telemetry period. 60 s keeps the node inside the 1 % duty cycle of G.S.R. 853(E)
// Table I with keepalive ACKs included: telemetry 205.8 ms / 60 s = 0.34 %, ACKs
// 185.3 ms per gateway keepalive (>= 45 s) = 0.41 %, total 0.76 %. See HARDWARE.md.
#ifndef SAANJH_TELEMETRY_MS
#define SAANJH_TELEMETRY_MS 60000UL
#endif

// Duty-cycle budget the node plans to (legal limit 1 %; 10 % margin) and the token
// bucket's burst cap. Periodic telemetry is deferred while over budget; ACKs and
// state-change telemetry are always sent and counted.
#ifndef SAANJH_DUTY_CYCLE_PCT
#define SAANJH_DUTY_CYCLE_PCT 0.9f
#endif
#define SAANJH_DUTY_CAP_MS 2000.0f
#define SAANJH_TELEMETRY_RETRY_MS 5000UL

#ifndef SAANJH_BATTERY_CAPACITY_WH
#define SAANJH_BATTERY_CAPACITY_WH 76.8f
#endif

#define SAANJH_FW_VERSION "2.0.0"

// Protocol v2 network key (hex, 16..64 bytes = 32..128 hex digits). Deployment images
// (env:node101..103) take it from the build environment:
//   export SAANJH_LORA_KEY_HEX=<hex>      # same value as SAANJH_LORA_KEY on the gateway
//   pio run -e node101
// platformio.ini passes it as -DSAANJH_LORA_KEY_HEX="${sysenv.SAANJH_LORA_KEY_HEX}".
// A build with no key, or an empty or too short one, stops with #error/static_assert:
// there is no silent fallback. Only builds that opt in with -DSAANJH_ALLOW_DEV_KEY=1
// (env:native and env:bench1, never a node env) get the PUBLIC development key below
// (ASCII "SAANJH-DEV-KEY-DO-NOT-DEPLOY-000", also gateway.protocol.DEV_KEY), which the
// live gateway refuses unless started with --insecure-dev.
#ifndef SAANJH_ALLOW_DEV_KEY
#define SAANJH_ALLOW_DEV_KEY 0
#endif
#ifndef SAANJH_LORA_KEY_HEX
#if SAANJH_ALLOW_DEV_KEY
#define SAANJH_LORA_KEY_HEX \
  "5341414e4a482d4445562d4b45592d444f2d4e4f542d4445504c4f592d303030"
#define SAANJH_LORA_KEY_IS_DEV 1
#else
#error "SAANJH_LORA_KEY_HEX is not set: export SAANJH_LORA_KEY_HEX=<hex> before 'pio run -e nodeNNN' (see firmware/rak4631_node/README.md). Only env:native/env:bench1 may use the public dev key (SAANJH_ALLOW_DEV_KEY=1)."
#endif
#else
#define SAANJH_LORA_KEY_IS_DEV 0
// sizeof a string literal counts the NUL: 32..128 hex digits => 33..129. An unset
// ${sysenv.SAANJH_LORA_KEY_HEX} expands to "" and stops the build here.
static_assert(sizeof(SAANJH_LORA_KEY_HEX) >= 33 && sizeof(SAANJH_LORA_KEY_HEX) <= 129,
              "SAANJH_LORA_KEY_HEX must be 32..128 hex digits (16..64 bytes); is the "
              "SAANJH_LORA_KEY_HEX environment variable set?");
#endif

// Anti-replay window for command seq numbers (must be <= 64: one uint64_t bitmap).
#define SAANJH_REPLAY_WINDOW 64

// Gateway heartbeat: with the relay on, stop if no authenticated, fresh frame has
// arrived from the gateway for this long. The gateway re-sends the active command
// (same command_id, new seq) as a keepalive every 45 s, or slower when its own 1 %
// duty budget is shared by several active nodes (3 nodes: ~62 s); 180 s tolerates
// one lost keepalive at up to 90 s spacing (4 active nodes per gateway).
#ifndef SAANJH_GATEWAY_TIMEOUT_MS
#define SAANJH_GATEWAY_TIMEOUT_MS 180000UL
#endif

// power_limit_w: the relay moves the whole load, it cannot throttle. If the measured
// load stays above limit + max(MARGIN_W, MARGIN_PCT % of limit) for longer than
// HOLD_MS, the node stops and reports ACK_ERROR.
#define SAANJH_OVER_LIMIT_MARGIN_W 50.0f
#define SAANJH_OVER_LIMIT_MARGIN_PCT 20.0f
#define SAANJH_OVER_LIMIT_HOLD_MS 5000UL

// Coulomb-counter plausibility: SoC estimate rising by more than this while
// discharging latches a sensor fault (FaultStop) until reboot.
#define SAANJH_SOC_RISE_FAULT_PCT 1.0f

// Battery-temperature discharge interlock (LiFePO4). Discharge is allowed only while
// the battery temperature is inside [MIN_C, MAX_C]. Once outside, discharge stays
// blocked until the reading is back inside [MIN_C + HYST_C, MAX_C - HYST_C], so a
// reading that sits on a limit cannot chatter the relay. The interlock only acts on
// a real reading: a node with no temperature source behaves exactly as before.
// Typical LiFePO4 cell datasheets allow discharge from -20 C to 60 C; these defaults
// keep a margin inside that and inside the enclosure's own rating.
#ifndef SAANJH_BATT_DISCHARGE_MIN_C
#define SAANJH_BATT_DISCHARGE_MIN_C (-10.0f)
#endif
#ifndef SAANJH_BATT_DISCHARGE_MAX_C
#define SAANJH_BATT_DISCHARGE_MAX_C 55.0f
#endif
#ifndef SAANJH_BATT_TEMP_HYST_C
#define SAANJH_BATT_TEMP_HYST_C 3.0f
#endif

// nRF52 hardware watchdog period; loop() feeds it every pass.
#define SAANJH_WDT_TIMEOUT_S 8UL

#define PIN_RADIO_CS 42
#define PIN_RADIO_DIO1 47
#define PIN_RADIO_RESET 38
#define PIN_RADIO_BUSY 46
#define PIN_RADIO_MISO 45
#define PIN_RADIO_SCK 43
#define PIN_RADIO_MOSI 44

#define SAANJH_RADIO_FREQ_MHZ 865.0625f
#define SAANJH_RADIO_BW_KHZ 125.0f
#define SAANJH_RADIO_SF 9
#define SAANJH_RADIO_CR 5
#define SAANJH_RADIO_POWER_DBM 14
#define SAANJH_RADIO_PREAMBLE 8
#define SAANJH_RADIO_TCXO_V 1.8f
#define SAANJH_RADIO_RETRY_MS 5000UL

// Relay driver: GPIO 17 -> 220 ohm -> IRLZ44N gate, with an EXTERNAL 10 kohm
// gate-to-GND pull-down (BOM item 8, docs/HARDWARE.md wiring table). The pull-down
// holds the MOSFET off while the pin floats (reset, watchdog reset, brown-out,
// bootloader), so the relay coil is de-energised and the NC contact keeps the load
// on the grid. Firmware does not (and cannot) provide this; it is a hardware part.
#define PIN_RELAY 17
#define PIN_BUTTON 21
#define PIN_LED_STATUS 35
#define PIN_LED_FAULT 36

#define RELAY_ACTIVE_HIGH 1
#if RELAY_ACTIVE_HIGH
#define RELAY_ACTIVE_LEVEL HIGH
#define RELAY_INACTIVE_LEVEL LOW
#else
#define RELAY_ACTIVE_LEVEL LOW
#define RELAY_INACTIVE_LEVEL HIGH
#endif

#define INA226_ADDRESS 0x40
#define INA226_SHUNT_OHMS 0.05f
#define INA226_CURRENT_LSB_A 0.001f
#define INA226_CALIBRATION 102
#define SAANJH_I2C_CLOCK 400000UL

#define SAANJH_BATTERY_MIN_MV 10500
#define SAANJH_BATTERY_MAX_MV 15000
#define SAANJH_BUTTON_HOLD_MS 1500UL
#define SAANJH_BUTTON_DEBOUNCE_MS 30UL
#define SAANJH_COMMAND_MAX_DURATION_S 3600
#define SAANJH_TEMP_PLACEHOLDER_C 25
#define SAANJH_SERIAL_BAUD 115200UL

#ifndef SAANJH_PERSIST_OPT_OUT
#define SAANJH_PERSIST_OPT_OUT 1
#endif

#ifndef SAANJH_ALLOW_NO_SENSOR
#define SAANJH_ALLOW_NO_SENSOR 0
#endif

// One-board bench demonstrator (env:bench1 only; see BENCH_ONE_BOARD.md). USB serial
// replaces LoRa, SoC is injected from the console, relay state is mirrored on the
// LEDs. It must never be combined with a deployment key or the sensor bypass.
#ifndef SAANJH_BENCH_ONE_BOARD
#define SAANJH_BENCH_ONE_BOARD 0
#endif
#if SAANJH_BENCH_ONE_BOARD
#if !SAANJH_LORA_KEY_IS_DEV
#error "SAANJH_BENCH_ONE_BOARD builds must use the public development key only"
#endif
#if SAANJH_ALLOW_NO_SENSOR
#error "SAANJH_BENCH_ONE_BOARD uses an injected SoC; do not also set SAANJH_ALLOW_NO_SENSOR"
#endif
#endif
