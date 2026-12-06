// Production node firmware (env:node101..103). The one-board bench image
// (env:bench1, -DSAANJH_BENCH_ONE_BOARD=1) uses src/main_bench.cpp instead.
#if !defined(SAANJH_BENCH_ONE_BOARD) || !SAANJH_BENCH_ONE_BOARD
#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <math.h>
#include <stddef.h>
#include <string.h>

#include <RadioLib.h>

#include "config.h"

#if SAANJH_PERSIST_OPT_OUT
#include <Adafruit_LittleFS.h>
#include <InternalFileSystem.h>
using namespace Adafruit_LittleFS_Namespace;
#endif

#include "battery.h"
#include "ina226.h"
#include "node_controller.h"
#include "saanjh_protocol.h"

using namespace saanjh;

static SPIClass radioSPI(NRF_SPIM1, PIN_RADIO_MISO, PIN_RADIO_SCK, PIN_RADIO_MOSI);
static Module radioModule(PIN_RADIO_CS, PIN_RADIO_DIO1, PIN_RADIO_RESET,
                          PIN_RADIO_BUSY, radioSPI);
static SX1262 radio(&radioModule);

static INA226 ina;
static BatteryModel battery(SAANJH_BATTERY_CAPACITY_WH,
                            SAANJH_BATTERY_MIN_MV, SAANJH_BATTERY_MAX_MV);
static NodeController controller(SAANJH_NODE_ID, SAANJH_RESERVE_PCT,
                                 SAANJH_BATTERY_CAPACITY_WH);

static uint16_t g_mv = 0;
static float g_current_a = 0.0f;
static float g_power_w = 0.0f;
static float g_soc_pct = 0.0f;
static bool g_sensor_ok = false;
static bool g_ina_ok = false;
static bool g_radio_ok = false;
static bool g_rx_armed = false;
static uint16_t g_telemetry_seq = 1;
static uint16_t g_tel_seq_floor = 0;   // persisted: telemetry seqs below it were used
static uint16_t g_cmd_seq_floor = 0;   // persisted: command seqs at/below it refused
static bool g_cmd_floor_valid = false;
static uint32_t g_next_telemetry_ms = 0;
static uint32_t g_last_radio_retry_ms = 0;
static uint32_t g_tx_ok = 0;
static uint32_t g_rx_ok = 0;
static uint32_t g_rx_bad = 0;

// Duty-cycle limiter (G.S.R. 853(E) Table I: 1 %). Airtimes from the Semtech formula
// for the configured SF/BW/CR; CR 4/5 is RadioLib cr=5, formula offset 1.
static DutyCycle g_duty(SAANJH_DUTY_CYCLE_PCT, SAANJH_DUTY_CAP_MS);
static const float g_tel_air_ms =
    lora_airtime_us(TELEMETRY_FRAME_LEN, SAANJH_RADIO_SF, SAANJH_RADIO_BW_KHZ,
                    SAANJH_RADIO_CR - 4, SAANJH_RADIO_PREAMBLE) / 1000.0f;
static const float g_ack_air_ms =
    lora_airtime_us(ACK_FRAME_LEN, SAANJH_RADIO_SF, SAANJH_RADIO_BW_KHZ,
                    SAANJH_RADIO_CR - 4, SAANJH_RADIO_PREAMBLE) / 1000.0f;

#if SAANJH_PERSIST_OPT_OUT
namespace {
constexpr const char* CFG_PATH = "/saanjh.cfg";
constexpr uint32_t CFG_MAGIC = 0x534A4346UL;
constexpr uint16_t CFG_VERSION = 2;
constexpr uint16_t SEQ_BLOCK = 256;

// v1 layout (fw 1.x): opt-out only. Still read so an upgrade keeps consent.
struct __attribute__((packed)) PersistConfigV1 {
  uint32_t magic;
  uint16_t version;
  uint8_t opted_out;
  uint8_t reserved;
  uint16_t crc;
};

// v2 adds the anti-replay floors so a reboot cannot be used to replay old frames.
struct __attribute__((packed)) PersistConfig {
  uint32_t magic;
  uint16_t version;
  uint8_t opted_out;
  uint8_t cmd_floor_valid;
  uint16_t cmd_seq_floor;
  uint16_t tel_seq_floor;
  uint16_t crc;
};
}
#endif

static void apply_relay() {
  static bool last_on = false;
  const bool on = controller.relay_on();
  digitalWrite(PIN_RELAY, on ? RELAY_ACTIVE_LEVEL : RELAY_INACTIVE_LEVEL);
  if (on != last_on) {
    last_on = on;
    Serial.printf("RELAY %s\n", on ? "battery" : "grid");
  }
}

static const char* event_name(ControllerEvent ev) {
  switch (ev) {
    case ControllerEvent::Completed: return "completed";
    case ControllerEvent::ReserveStop: return "reserve_stop";
    case ControllerEvent::FaultStop: return "fault_stop";
    case ControllerEvent::GatewayTimeout: return "gateway_timeout";
    case ControllerEvent::OverLimitStop: return "over_limit_stop";
    case ControllerEvent::TempStop: return "temp_stop";
    default: return "none";
  }
}

#if SAANJH_PERSIST_OPT_OUT
// Returns the opted-out state; fills the anti-replay floors when stored.
static bool load_config() {
  if (!InternalFS.begin()) {
    Serial.println("CFG littlefs begin failed; consent not persisted");
    return false;
  }
  if (!InternalFS.exists(CFG_PATH)) {
    return false;
  }
  File f = InternalFS.open(CFG_PATH, FILE_O_READ);
  if (!f) {
    Serial.println("CFG open failed; defaulting to opted-out");
    return true;
  }
  PersistConfig cfg{};
  const int n = f.read(&cfg, sizeof(cfg));
  f.close();
  if (n == static_cast<int>(sizeof(PersistConfigV1))) {
    PersistConfigV1 v1{};
    memcpy(&v1, &cfg, sizeof(v1));
    if (v1.magic == CFG_MAGIC && v1.version == 1 &&
        v1.crc == crc16(reinterpret_cast<const uint8_t*>(&v1),
                        offsetof(PersistConfigV1, crc))) {
      return v1.opted_out != 0;
    }
  }
  if (n != static_cast<int>(sizeof(cfg)) || cfg.magic != CFG_MAGIC ||
      cfg.version != CFG_VERSION ||
      cfg.crc != crc16(reinterpret_cast<const uint8_t*>(&cfg),
                       offsetof(PersistConfig, crc))) {
    Serial.println("CFG invalid; defaulting to opted-out");
    return true;
  }
  g_cmd_floor_valid = cfg.cmd_floor_valid != 0;
  g_cmd_seq_floor = cfg.cmd_seq_floor;
  g_tel_seq_floor = cfg.tel_seq_floor;
  return cfg.opted_out != 0;
}

static bool save_config() {
  if (!InternalFS.begin()) {
    return false;
  }
  InternalFS.remove(CFG_PATH);
  File f = InternalFS.open(CFG_PATH, FILE_O_WRITE);
  if (!f) {
    return false;
  }
  PersistConfig cfg{};
  cfg.magic = CFG_MAGIC;
  cfg.version = CFG_VERSION;
  cfg.opted_out = controller.opted_out() ? 1 : 0;
  cfg.cmd_floor_valid = g_cmd_floor_valid ? 1 : 0;
  cfg.cmd_seq_floor = g_cmd_seq_floor;
  cfg.tel_seq_floor = g_tel_seq_floor;
  cfg.crc = crc16(reinterpret_cast<const uint8_t*>(&cfg),
                  offsetof(PersistConfig, crc));
  const size_t n = f.write(reinterpret_cast<const uint8_t*>(&cfg), sizeof(cfg));
  f.close();
  return n == sizeof(cfg);
}
#else
static bool load_config() { return false; }
static bool save_config() { return false; }
#endif

// Persist anti-replay high-water marks in blocks of SEQ_BLOCK so flash is written
// once per 256 frames, not per frame. After a reboot the node refuses any command
// seq at or before the stored floor (the gateway skips ahead on ACK_REFUSED_REPLAY)
// and resumes its telemetry seq at the floor, past every value it may have sent.
static void persist_seq_floors() {
  bool dirty = false;
  if (static_cast<uint16_t>(g_telemetry_seq - g_tel_seq_floor) < 0x8000) {
    g_tel_seq_floor = static_cast<uint16_t>(g_telemetry_seq + SEQ_BLOCK);
    dirty = true;
  }
  if (controller.has_seq()) {
    const uint16_t seen = controller.highest_seq();
    if (!g_cmd_floor_valid ||
        (seen != g_cmd_seq_floor &&
         static_cast<uint16_t>(seen - g_cmd_seq_floor) < 0x8000)) {
      g_cmd_seq_floor = static_cast<uint16_t>(seen + SEQ_BLOCK);
      g_cmd_floor_valid = true;
      dirty = true;
    }
  }
  if (dirty) {
    save_config();
  }
}

// nRF52 hardware watchdog (FW-01). Once started it cannot be stopped; a missed feed
// resets the MCU, the relay pin floats and the external gate pull-down drops the
// relay to the grid contact.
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

static bool radio_init() {
  const int state = radio.begin(
      SAANJH_RADIO_FREQ_MHZ, SAANJH_RADIO_BW_KHZ, SAANJH_RADIO_SF,
      SAANJH_RADIO_CR, RADIOLIB_SX126X_SYNC_WORD_PRIVATE,
      SAANJH_RADIO_POWER_DBM, SAANJH_RADIO_PREAMBLE, SAANJH_RADIO_TCXO_V,
      false );
  if (state != RADIOLIB_ERR_NONE) {
    Serial.printf("RADIO begin failed: %d\n", state);
    return false;
  }
  const int rf = radio.setDio2AsRfSwitch(true);
  if (rf != RADIOLIB_ERR_NONE) {
    Serial.printf("RADIO DIO2 RF switch failed: %d\n", rf);
    return false;
  }
  radio.setCurrentLimit(90.0);
  radio.setOutputPower(SAANJH_RADIO_POWER_DBM);
  Serial.printf("RADIO ok %.4f MHz SF%u BW%.0f CR4/%u\n",
                SAANJH_RADIO_FREQ_MHZ, SAANJH_RADIO_SF, SAANJH_RADIO_BW_KHZ,
                SAANJH_RADIO_CR);
  return true;
}

static void arm_receive() {
  if (!g_radio_ok) {
    g_rx_armed = false;
    return;
  }
  g_rx_armed = radio.startReceive() == RADIOLIB_ERR_NONE;
}

static void send_telemetry() {
  Telemetry t{};
  t.node_id = SAANJH_NODE_ID;
  t.seq = g_telemetry_seq++;
  t.battery_mv = g_mv;
  t.load_w = controller.relay_on()
                 ? static_cast<uint16_t>(constrain(lroundf(g_power_w), 0L, 65535L))
                 : 0;
  t.soc_pct = static_cast<uint8_t>(constrain(lroundf(g_soc_pct), 0L, 100L));
  t.flags = 0;
  if (g_sensor_ok && !controller.sensor_fault() && controller.reserve_ok(g_soc_pct))
    t.flags |= F_RESERVE_OK;
  if (controller.opted_out()) t.flags |= F_OPTED_OUT;
  if (controller.relay_on()) t.flags |= F_RELAY_ENERGISED;
  if (!g_sensor_ok || controller.sensor_fault()) t.flags |= F_FAULT;
  // No battery-temperature source in the node build yet, so temp_c is a placeholder
  // (R_TEMP_VALID clear) and controller.set_battery_temp() is never called: the
  // temperature interlock stays inactive and behaviour is unchanged.
  t.temp_c = SAANJH_TEMP_PLACEHOLDER_C;
  t.reserved = 0;

  uint8_t frame[MAX_FRAME];
  const size_t n = encode_telemetry(t, frame, sizeof(frame));
  if (n == 0) {
    Serial.println("TX encode failed (no key?)");
    return;
  }

  if (g_radio_ok) {
    const int state = radio.transmit(frame, n);
    g_duty.record(millis(), g_tel_air_ms);
    if (state == RADIOLIB_ERR_NONE) {
      ++g_tx_ok;
    } else {
      Serial.printf("TX failed: %d\n", state);
    }
    arm_receive();
  }
  Serial.printf("TX seq=%u soc=%.1f mv=%u w=%u a=%.2f flags=0x%02X\n", t.seq,
                g_soc_pct, g_mv, t.load_w, g_current_a, t.flags);
  if (static_cast<uint16_t>(g_telemetry_seq - g_tel_seq_floor) < 0x8000) {
    persist_seq_floors();
  }
  g_next_telemetry_ms = millis() + SAANJH_TELEMETRY_MS;
}

static void send_ack(uint16_t seq, uint16_t command_id, uint8_t status) {
  Ack a{};
  a.node_id = SAANJH_NODE_ID;
  a.seq = seq;
  a.command_id = command_id;
  a.status = status;
  a.soc_pct = static_cast<uint8_t>(constrain(lroundf(g_soc_pct), 0L, 100L));

  uint8_t frame[MAX_FRAME];
  const size_t n = encode_ack(a, frame, sizeof(frame));
  if (n == 0) return;
  if (g_radio_ok) {
    const int state = radio.transmit(frame, n);
    g_duty.record(millis(), g_ack_air_ms);   // ACKs are urgent: always sent, counted
    if (state != RADIOLIB_ERR_NONE) {
      Serial.printf("ACK TX failed: %d\n", state);
    }
    arm_receive();
  }
  Serial.printf("ACK id=%u status=%s soc=%u\n", command_id,
                status_name(status), a.soc_pct);
}

static void read_sensors() {
  uint16_t mv = 0;
  float current_a = 0.0f;
  float power_w = 0.0f;

  if (ina.present()) {
    const float volts = ina.bus_voltage();
    current_a = ina.current();
    power_w = ina.power();
    g_ina_ok = !ina.fault();
    if (g_ina_ok) {
      mv = static_cast<uint16_t>(
          constrain(lroundf(volts * 1000.0f), 0L, 65535L));
    }
  } else {
    g_ina_ok = false;
  }

#if SAANJH_ALLOW_NO_SENSOR
  if (!g_ina_ok) {
    g_mv = 13200;
    g_current_a = 0.0f;
    g_power_w = 0.0f;
    g_soc_pct = 85.0f;
    g_sensor_ok = true;
    return;
  }
#endif

  battery.update(mv, current_a, millis(), controller.relay_on());
  g_mv = mv;
  g_current_a = current_a;
  g_power_w = power_w;
  g_soc_pct = battery.soc_pct();
  g_sensor_ok = g_ina_ok && battery.plausible();
}

static void handle_frame(const uint8_t* raw, size_t len) {
  Command cmd;
  const char* error = nullptr;
  if (!decode_command(raw, len, cmd, &error)) {
    ++g_rx_bad;
    Serial.printf("RX bad: %s\n", error ? error : "?");
    return;
  }
  if (cmd.node_id != SAANJH_NODE_ID) {
    return;
  }
  ++g_rx_ok;
  // MAC verified by decode_command(); apply_command() runs the anti-replay window
  // and, if the seq is fresh, records gateway contact for the heartbeat timeout.
  Serial.printf("RX cmd id=%u dur=%us limit=%uW flags=0x%02X\n", cmd.command_id,
                cmd.duration_s, cmd.power_limit_w, cmd.flags);

  const bool relay_before = controller.relay_on();
  const uint8_t status =
      controller.apply_command(cmd, millis(), g_soc_pct, g_sensor_ok);
  apply_relay();
  if (status == ACK_REFUSED_REPLAY) {
    Serial.printf("RX replay refused seq=%u\n", cmd.seq);
  }
  // Writes only when the window moved past the saved floor, so a replayed frame
  // costs no flash write; a fresh-start refusal still saves the new window.
  persist_seq_floors();
  send_ack(cmd.seq, cmd.command_id, status);
  // The ACK already carries status and SoC. Follow it with telemetry only when the
  // relay changed; a keepalive costs one ACK of airtime, not ACK + telemetry.
  if (controller.relay_on() != relay_before) {
    send_telemetry();
  }
}

static void button_tick() {
  static bool last_reading = HIGH;
  static bool pressed = false;
  static bool fired = false;
  static uint32_t changed_at = 0;
  static uint32_t pressed_at = 0;

  const uint32_t now = millis();
  const bool reading = digitalRead(PIN_BUTTON);
  if (reading != last_reading) {
    changed_at = now;
    last_reading = reading;
  }
  if (now - changed_at < SAANJH_BUTTON_DEBOUNCE_MS) {
    return;
  }

  if (reading == LOW) {
    if (!pressed) {
      pressed = true;
      pressed_at = now;
      fired = false;
    }
    if (!fired && now - pressed_at >= SAANJH_BUTTON_HOLD_MS) {
      fired = true;
      const bool opted_out = controller.toggle_opt_out(now);
      apply_relay();
      const bool saved = save_config();
      Serial.printf("OPT_OUT=%d persisted=%d\n", opted_out, saved);
      send_telemetry();
    }
  } else {
    pressed = false;
    fired = false;
  }
}

static void led_tick() {
  const uint32_t now = millis();
  const bool fault = !g_radio_ok || !g_sensor_ok || controller.sensor_fault();
  if (fault) {
    digitalWrite(PIN_LED_STATUS, LOW);
    digitalWrite(PIN_LED_FAULT, ((now / 100) % 2) ? HIGH : LOW);
  } else if (controller.opted_out()) {
    digitalWrite(PIN_LED_STATUS, LOW);
    digitalWrite(PIN_LED_FAULT, ((now / 1000) % 2) ? HIGH : LOW);
  } else if (controller.relay_on()) {
    digitalWrite(PIN_LED_FAULT, LOW);
    digitalWrite(PIN_LED_STATUS, (now % 2000) < 100 ? HIGH : LOW);
  } else {
    digitalWrite(PIN_LED_FAULT, LOW);
    digitalWrite(PIN_LED_STATUS, HIGH);
  }
}

void setup() {
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, RELAY_INACTIVE_LEVEL);
  pinMode(PIN_LED_STATUS, OUTPUT);
  pinMode(PIN_LED_FAULT, OUTPUT);
  digitalWrite(PIN_LED_STATUS, LOW);
  digitalWrite(PIN_LED_FAULT, LOW);
  pinMode(PIN_BUTTON, INPUT_PULLUP);

  Serial.begin(SAANJH_SERIAL_BAUD);
  delay(100);
  Serial.printf("\nSAANJH node %u fw %s\n", SAANJH_NODE_ID, SAANJH_FW_VERSION);

  Wire.begin();
  Wire.setClock(SAANJH_I2C_CLOCK);
  g_ina_ok = ina.begin(Wire, INA226_ADDRESS);
  if (g_ina_ok) {
    delay(5);
    g_mv = static_cast<uint16_t>(
        constrain(lroundf(ina.bus_voltage() * 1000.0f), 0L, 65535L));
  }
  battery.begin(g_mv, millis());
  g_soc_pct = battery.soc_pct();
  g_sensor_ok = g_ina_ok && battery.plausible();
  Serial.printf("INA226=%s mv=%u soc=%.1f%%\n", g_ina_ok ? "ok" : "MISSING",
                g_mv, g_soc_pct);

  if (!set_key_hex(SAANJH_LORA_KEY_HEX)) {
    Serial.println("KEY invalid: no frame can be sent or accepted");
  } else if (key_is_dev_key() && !SAANJH_ALLOW_DEV_KEY) {
    // Someone exported the public dev key as SAANJH_LORA_KEY_HEX: refuse to run the
    // radio protocol with it (every encode/decode fails "no key").
    clear_key();
    Serial.println("KEY is the public development key: refused in a deployment image");
  } else if (SAANJH_LORA_KEY_IS_DEV) {
    Serial.println("KEY public development key: NOT for deployment");
  }

  const bool opted_out = load_config();
  controller.begin(millis(), g_soc_pct, opted_out);
  if (g_cmd_floor_valid) {
    controller.restore_seq_floor(g_cmd_seq_floor);
  } else {
    // No saved floor (first boot, LittleFS failure): fresh-start handshake.
    controller.require_fresh_start();
    Serial.println("SEQ no saved floor: discharge refused until the gateway syncs");
  }
  g_telemetry_seq = g_tel_seq_floor == 0 ? 1 : g_tel_seq_floor;
  persist_seq_floors();
  apply_relay();

  g_radio_ok = radio_init();
  arm_receive();
  g_last_radio_retry_ms = millis();
  g_next_telemetry_ms = millis() + 1000;
  g_duty.begin(millis());
  Serial.printf("DUTY budget %.2f%% airtime tel=%.1fms ack=%.1fms period=%lus\n",
                SAANJH_DUTY_CYCLE_PCT, g_tel_air_ms, g_ack_air_ms,
                static_cast<unsigned long>(SAANJH_TELEMETRY_MS / 1000UL));
  Serial.printf("CONSENT opted_out=%d relay=%s\n", controller.opted_out(),
                controller.relay_on() ? "battery" : "grid");
  watchdog_start();
}

void loop() {
  watchdog_feed();
  button_tick();
  read_sensors();

  const float load_w = controller.relay_on() ? g_power_w : -1.0f;
  const ControllerEvent ev =
      controller.tick(millis(), g_soc_pct, g_sensor_ok, load_w);
  if (ev != ControllerEvent::None) {
    apply_relay();
    Serial.printf("COMMAND %s\n", event_name(ev));
    const uint8_t status = (ev == ControllerEvent::FaultStop ||
                            ev == ControllerEvent::OverLimitStop)
                               ? ACK_ERROR
                               : ACK_DONE;
    send_ack(controller.last_command_seq(), controller.last_command_id(),
             status);
    send_telemetry();
  }

  if (g_radio_ok) {
    if (!g_rx_armed) {
      arm_receive();
    }
    if (g_rx_armed && digitalRead(PIN_RADIO_DIO1) == HIGH) {
      uint8_t buffer[MAX_FRAME];
      size_t n = radio.getPacketLength();
      if (n > sizeof(buffer)) n = sizeof(buffer);
      const int state =
          (n > 0) ? radio.readData(buffer, n) : RADIOLIB_ERR_NONE;
      g_rx_armed = false;
      if (state == RADIOLIB_ERR_NONE && n > 0) {
        Serial.printf("RX rssi=%.1f snr=%.1f\n", radio.getRSSI(), radio.getSNR());
        handle_frame(buffer, n);
      } else if (state == RADIOLIB_ERR_CRC_MISMATCH) {
        ++g_rx_bad;
      } else if (state != RADIOLIB_ERR_NONE) {
        Serial.printf("RX error: %d\n", state);
        if (state == RADIOLIB_ERR_CHIP_NOT_FOUND ||
            state == RADIOLIB_ERR_SPI_CMD_TIMEOUT) {
          g_radio_ok = false;
          g_last_radio_retry_ms = millis();
        }
      }
      arm_receive();
    }
  } else if (millis() - g_last_radio_retry_ms >= SAANJH_RADIO_RETRY_MS) {
    g_last_radio_retry_ms = millis();
    g_radio_ok = radio_init();
    arm_receive();
  }

  if (static_cast<int32_t>(millis() - g_next_telemetry_ms) >= 0) {
    // Periodic telemetry is the non-urgent traffic: defer it while over budget.
    if (!g_radio_ok || g_duty.can_send(millis(), g_tel_air_ms)) {
      send_telemetry();
    } else {
      g_duty.note_deferred();
      g_next_telemetry_ms = millis() + SAANJH_TELEMETRY_RETRY_MS;
    }
  }

  led_tick();
}

#endif  // !SAANJH_BENCH_ONE_BOARD
