// One-board bench demonstrator firmware (env:bench1 only). See BENCH_ONE_BOARD.md.
//
// Same protocol v2 frames, same decode_command() HMAC/CRC check and the same
// NodeController (anti-replay, 70% reserve, opt-out, heartbeat) as the production
// image, but:
//   * frames arrive/leave as hex lines on USB serial instead of LoRa (the SX1262 is
//     never initialised, so nothing is transmitted without an antenna);
//   * SoC is injected from the console (#SOC <pct>) and drains while the relay is on;
//     every telemetry frame carries R_SOC_INJECTED;
//   * relay state is mirrored on the onboard LEDs (green = grid, blue = battery,
//     both fast-blinking = fault); the relay pin is still driven;
//   * a TMP117 on I2C (0x48), if present, supplies temp_c (R_TEMP_VALID).
// Human-readable lines start with '#', so gateway/lora_driver.SerialDriver skips them.
#if defined(SAANJH_BENCH_ONE_BOARD) && SAANJH_BENCH_ONE_BOARD

#include <Arduino.h>
#include <Wire.h>

#include "bench_node.h"
#include "config.h"
#include "saanjh_protocol.h"

using namespace saanjh;
using namespace saanjh::bench;

// RAK4631 onboard LEDs (active high): green on P1.03 (35), blue on P1.04 (36).
#define PIN_BENCH_LED_GREEN PIN_LED_STATUS
#define PIN_BENCH_LED_BLUE PIN_LED_FAULT
// WB_IO2 switches the 3V3_S rail that powers WisBlock sensor slots on RAK19007 /
// RAK19003 bases. Harmless if the TMP117 is on the always-on 3V3 pin instead.
#define PIN_BENCH_3V3S_EN 34
#define SAANJH_BENCH_TEMP_PERIOD_MS 1000UL

static void emit_line(void*, const char* line) {
  Serial.print(line);
  Serial.print('\n');
}

static BenchNode bench_node(SAANJH_NODE_ID, SAANJH_RESERVE_PCT,
                            SAANJH_BATTERY_CAPACITY_WH, SAANJH_TELEMETRY_MS,
                            emit_line, nullptr);

static bool g_tmp117_ok = false;
static uint32_t g_next_temp_ms = 0;

// --------------------------------------------------------------- TMP117 (raw I2C)

static bool tmp117_read_reg(uint8_t reg, uint16_t& out) {
  Wire.beginTransmission(TMP117_ADDRESS);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(static_cast<uint8_t>(TMP117_ADDRESS), static_cast<uint8_t>(2)) != 2) {
    return false;
  }
  const uint8_t hi = Wire.read();
  const uint8_t lo = Wire.read();
  out = static_cast<uint16_t>((hi << 8) | lo);
  return true;
}

static bool tmp117_probe() {
  uint16_t id = 0;
  if (!tmp117_read_reg(TMP117_REG_DEVICE_ID, id)) return false;
  return (id & 0x0FFF) == TMP117_DEVICE_ID;
}

static void temp_tick(uint32_t now) {
  if (static_cast<int32_t>(now - g_next_temp_ms) < 0) return;
  g_next_temp_ms = now + SAANJH_BENCH_TEMP_PERIOD_MS;
  if (!g_tmp117_ok) {
    bench_node.set_temperature(false, 0.0f);
    return;
  }
  uint16_t raw = 0;
  // 0x8000 is the TMP117 power-on value before the first conversion completes.
  if (tmp117_read_reg(TMP117_REG_TEMP, raw) && raw != 0x8000) {
    bench_node.set_temperature(true, tmp117_raw_to_c(static_cast<int16_t>(raw)));
  } else {
    bench_node.set_temperature(false, 0.0f);
  }
}

// --------------------------------------------------------------- pins

static void drive_outputs(uint32_t now) {
  digitalWrite(PIN_RELAY,
               bench_node.relay_on() ? RELAY_ACTIVE_LEVEL : RELAY_INACTIVE_LEVEL);
  const LedPins leds = led_pins(bench_node.led(), now);
  digitalWrite(PIN_BENCH_LED_GREEN, leds.green ? HIGH : LOW);
  digitalWrite(PIN_BENCH_LED_BLUE, leds.blue ? HIGH : LOW);
}

// Same debounce/hold rule as production (1.5 s hold toggles opt-out). With no button
// wired the internal pull-up keeps the pin HIGH and nothing happens.
static void button_tick(uint32_t now) {
  static bool last_reading = HIGH;
  static bool pressed = false;
  static bool fired = false;
  static uint32_t changed_at = 0;
  static uint32_t pressed_at = 0;

  const bool reading = digitalRead(PIN_BUTTON);
  if (reading != last_reading) {
    changed_at = now;
    last_reading = reading;
  }
  if (now - changed_at < SAANJH_BUTTON_DEBOUNCE_MS) return;
  if (reading == LOW) {
    if (!pressed) {
      pressed = true;
      pressed_at = now;
      fired = false;
    }
    if (!fired && now - pressed_at >= SAANJH_BUTTON_HOLD_MS) {
      fired = true;
      bench_node.toggle_opt_out(now, "button");
    }
  } else {
    pressed = false;
    fired = false;
  }
}

#if defined(NRF_WDT)
static void watchdog_start() {
  NRF_WDT->CONFIG = (WDT_CONFIG_HALT_Pause << WDT_CONFIG_HALT_Pos) |
                    (WDT_CONFIG_SLEEP_Run << WDT_CONFIG_SLEEP_Pos);
  NRF_WDT->CRV = SAANJH_WDT_TIMEOUT_S * 32768UL - 1UL;
  NRF_WDT->RREN = WDT_RREN_RR0_Enabled << WDT_RREN_RR0_Pos;
  NRF_WDT->TASKS_START = 1;
}
static void watchdog_feed() { NRF_WDT->RR[0] = WDT_RR_RR_Reload; }
#else
static void watchdog_start() {}
static void watchdog_feed() {}
#endif

void setup() {
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, RELAY_INACTIVE_LEVEL);
  pinMode(PIN_BENCH_LED_GREEN, OUTPUT);
  pinMode(PIN_BENCH_LED_BLUE, OUTPUT);
  digitalWrite(PIN_BENCH_LED_GREEN, LOW);
  digitalWrite(PIN_BENCH_LED_BLUE, LOW);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BENCH_3V3S_EN, OUTPUT);
  digitalWrite(PIN_BENCH_3V3S_EN, HIGH);

  Serial.begin(SAANJH_SERIAL_BAUD);
  // Give the USB host up to 3 s to open the port so the boot banner is visible.
  const uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) {
    delay(10);
  }

  Wire.begin();
  Wire.setClock(SAANJH_I2C_CLOCK);
  delay(5);
  g_tmp117_ok = tmp117_probe();

  const bool key_ok = set_key_hex(SAANJH_LORA_KEY_HEX);
  bench_node.begin(millis(), /*opted_out=*/false);
  bench_node.log("SAANJH node %u fw %s BENCH-ONE-BOARD (USB link, injected SoC, no RF)",
                 SAANJH_NODE_ID, SAANJH_FW_VERSION);
  bench_node.log("KEY %s", key_ok ? "public development key: NOT for deployment"
                                  : "invalid: no frame can be sent or accepted");
  bench_node.log("TMP117 %s at 0x%02X", g_tmp117_ok ? "ok" : "MISSING (temp_c placeholder)",
                 TMP117_ADDRESS);
  bench_node.log("HEARTBEAT timeout %lu ms, telemetry every %lu ms, drain %.2f%%/min",
                 static_cast<unsigned long>(SAANJH_GATEWAY_TIMEOUT_MS),
                 static_cast<unsigned long>(SAANJH_TELEMETRY_MS),
                 bench_node.soc().drain_pct_per_min());
  bench_node.log("commands: #SOC <pct> | #OPTOUT 1|0 | #DRAIN <pct/min> | #STATUS | #HELP");
  drive_outputs(millis());
  watchdog_start();
}

void loop() {
  watchdog_feed();
  const uint32_t now = millis();
  button_tick(now);
  int budget = 256;  // bounded so the watchdog is always fed
  while (Serial.available() > 0 && budget-- > 0) {
    bench_node.feed_char(static_cast<char>(Serial.read()), millis());
  }
  temp_tick(now);
  bench_node.tick(millis());
  drive_outputs(millis());
}

#endif  // SAANJH_BENCH_ONE_BOARD
