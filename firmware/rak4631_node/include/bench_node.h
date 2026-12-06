#pragma once

// One-board bench demonstrator (env:bench1, -DSAANJH_BENCH_ONE_BOARD=1).
//
// Everything here is compiled ONLY into the bench1 image, the native test runner and
// the host loopback binary (host/bench_host.cpp). Production node envs never define
// SAANJH_BENCH_ONE_BOARD, so src/bench_node.cpp and src/main_bench.cpp compile to
// empty translation units there (see BENCH_ONE_BOARD.md).
//
// The bench replaces three things the team does not have on the bench:
//   * the LoRa hop   -> hex frames, one per line, over USB serial (same frames, same
//                       decode_command() MAC check, same NodeController);
//   * battery+INA226 -> an injected SoC (#SOC <pct>) that drains while the relay is on;
//   * relay/LED kit  -> relay state mirrored on the RAK4631 green/blue LEDs.
// Telemetry from a bench image always carries R_SOC_INJECTED in `reserved`.

#include <stddef.h>
#include <stdint.h>

#include "config.h"
#include "node_controller.h"
#include "saanjh_protocol.h"
#include "sensor_scan.h"

#if SAANJH_BENCH_ONE_BOARD || defined(SAANJH_NATIVE_TEST)

#ifndef SAANJH_BENCH_INITIAL_SOC_PCT
#define SAANJH_BENCH_INITIAL_SOC_PCT 85.0f
#endif

// Simulated discharge while the relay is energised, in SoC percentage points per
// minute. 6 %/min = 0.1 %/s, so 71% -> 70% (reserve stop) takes ~10 s on camera.
#ifndef SAANJH_BENCH_DRAIN_PCT_PER_MIN
#define SAANJH_BENCH_DRAIN_PCT_PER_MIN 6.0f
#endif

// Nominal bench pack voltage reported in telemetry (there is no battery; the value
// is a constant placeholder and R_SOC_INJECTED tells the gateway so).
#ifndef SAANJH_BENCH_NOMINAL_MV
#define SAANJH_BENCH_NOMINAL_MV 13200
#endif

// Nominal load reported while the relay is on (no INA226, no real load).
#ifndef SAANJH_BENCH_NOMINAL_LOAD_W
#define SAANJH_BENCH_NOMINAL_LOAD_W 0
#endif

// TMP117 (TI) on I2C: default address 0x48 (ADD0 to GND).
#define TMP117_ADDRESS 0x48
#define TMP117_REG_TEMP 0x00
#define TMP117_REG_DEVICE_ID 0x0F
#define TMP117_DEVICE_ID 0x0117   // low 12 bits of the device-ID register

namespace saanjh {
namespace bench {

// ---------------------------------------------------------------- injected SoC

// Bench SoC source: a value set from the console, drained linearly while the relay
// is energised. Pure, so the 70% stop can be unit-tested and shown live.
class InjectedSoc {
 public:
  explicit InjectedSoc(float initial_pct = SAANJH_BENCH_INITIAL_SOC_PCT,
                       float drain_pct_per_min = SAANJH_BENCH_DRAIN_PCT_PER_MIN);

  void begin(uint32_t now_ms);
  // Clamps to 0..100. Returns the stored value.
  float set(float pct);
  // Negative rates are refused (returns false).
  bool set_drain_rate(float pct_per_min);
  // Integrates the drain since the previous call while `relay_on` is true.
  float update(uint32_t now_ms, bool relay_on);

  float soc_pct() const { return soc_; }
  float drain_pct_per_min() const { return rate_; }

 private:
  float soc_;
  float rate_;
  uint32_t last_ms_ = 0;
  bool started_ = false;
};

// ---------------------------------------------------------------- LED mapping

enum class LedMode : uint8_t {
  Grid = 0,       // relay de-energised: green steady
  Battery,        // relay energised: blue steady
  GridOptedOut,   // opted out (relay de-energised): green slow blink (1 Hz)
  Fault,          // fault: green + blue fast blink together (5 Hz), relay on grid
};

struct LedPins {
  bool green;
  bool blue;
};

LedMode led_mode(bool relay_on, bool opted_out, bool fault);
LedPins led_pins(LedMode mode, uint32_t now_ms);
const char* led_mode_name(LedMode mode);

// ---------------------------------------------------------------- line parser

enum class LineKind : uint8_t {
  Empty = 0,
  Frame,       // hex frame (even number of hex digits, <= MAX_FRAME bytes)
  SetSoc,      // #SOC <pct>
  OptOut,      // #OPTOUT 1|0
  Drain,       // #DRAIN <pct_per_min>
  Status,      // #STATUS
  Sensors,     // #SENSORS (reprint the boot-time I2C inventory)
  Help,        // #HELP
  Comment,     // any other line starting with '#': ignored (logs echoed back)
  Invalid,     // malformed hex, bad argument, unknown bare text
};

struct ParsedLine {
  LineKind kind = LineKind::Empty;
  uint8_t frame[MAX_FRAME] = {};
  size_t frame_len = 0;
  float value = 0.0f;      // SetSoc / Drain
  bool flag = false;       // OptOut
};

// Parses one complete line (no terminator). Leading/trailing whitespace ignored,
// hex digits and command words are case-insensitive.
ParsedLine parse_line(const char* line);

// Accumulates characters from the serial port into lines. '\r' and '\n' both end a
// line; over-long lines are discarded whole (returns false for that line).
class LineAssembler {
 public:
  static constexpr size_t CAPACITY = 128;
  // Returns true when `ch` completed a non-overflowed line, now in line().
  bool push(char ch);
  const char* line() const { return buf_; }

 private:
  char buf_[CAPACITY + 1] = {};
  size_t len_ = 0;
  bool overflow_ = false;
};

// TMP117 temperature register -> degrees C (7.8125 m°C per LSB, two's complement).
float tmp117_raw_to_c(int16_t raw);

// Hex-encode `len` bytes into `out` (2*len+1 chars incl. NUL). Lower case.
void hex_encode(const uint8_t* data, size_t len, char* out);

// ---------------------------------------------------------------- bench node

// The bench node glue: what main.cpp does around NodeController, with the radio
// replaced by text lines. Used verbatim by the bench1 firmware and by the host
// loopback (host/bench_host.cpp), so the loopback demo exercises this exact code.
class BenchNode {
 public:
  using EmitFn = void (*)(void* ctx, const char* line);

  BenchNode(uint16_t node_id, float reserve_pct, float capacity_wh,
            uint32_t telemetry_ms, EmitFn emit, void* ctx);

  void begin(uint32_t now_ms, bool opted_out);

  // Feed one received character; complete lines are handled immediately.
  void feed_char(char ch, uint32_t now_ms);
  void handle_line(const char* line, uint32_t now_ms);
  // Same path as a radio frame in main.cpp: decode_command() (CRC + MAC), node-id
  // filter, NodeController::apply_command() (anti-replay, reserve, consent), ACK.
  void handle_frame(const uint8_t* raw, size_t len, uint32_t now_ms);
  // Drain, controller tick (reserve / heartbeat / expiry), telemetry schedule.
  void tick(uint32_t now_ms);

  // Opt-out from the console or the button.
  void set_opted_out(bool value, uint32_t now_ms, const char* source);
  void toggle_opt_out(uint32_t now_ms, const char* source);

  // Bench battery-temperature source (the TMP117 stands in for a probe on the pack):
  // fills temp_c in telemetry and feeds NodeController's discharge interlock. Logs
  // each interlock transition.
  void set_temperature(bool valid, float temp_c);

  // Boot-time I2C inventory to reprint on #SENSORS (nullptr: "not scanned").
  void set_inventory(const sensors::Inventory* inv) { inventory_ = inv; }
  void print_sensors();

  // "# <msg> | SOC(injected)=xx.x%" ; every human-readable line goes through here.
  void log(const char* fmt, ...)
#if defined(__GNUC__)
      __attribute__((format(printf, 2, 3)))
#endif
      ;

  void send_telemetry(uint32_t now_ms);
  Telemetry build_telemetry();

  bool fault() const;
  LedMode led() const { return led_mode(controller_.relay_on(), controller_.opted_out(), fault()); }
  bool relay_on() const { return controller_.relay_on(); }
  float soc_pct() const { return soc_.soc_pct(); }
  const NodeController& controller() const { return controller_; }
  InjectedSoc& soc() { return soc_; }
  uint32_t rx_ok() const { return rx_ok_; }
  uint32_t rx_bad() const { return rx_bad_; }

 private:
  void emit_frame(const uint8_t* frame, size_t n);
  void send_ack(uint16_t seq, uint16_t command_id, uint8_t status);
  void after_state_change();
  void status();

  uint16_t node_id_;
  uint32_t telemetry_ms_;
  EmitFn emit_;
  void* ctx_;
  NodeController controller_;
  InjectedSoc soc_;
  LineAssembler assembler_;
  uint16_t telemetry_seq_ = 1;
  uint32_t next_telemetry_ms_ = 0;
  bool temp_valid_ = false;
  float temp_c_ = 0.0f;
  bool relay_logged_ = false;
  bool relay_logged_valid_ = false;
  LedMode led_logged_ = LedMode::Grid;
  bool led_logged_valid_ = false;
  uint32_t rx_ok_ = 0;
  uint32_t rx_bad_ = 0;
  const sensors::Inventory* inventory_ = nullptr;
};

}  // namespace bench
}  // namespace saanjh

#endif  // SAANJH_BENCH_ONE_BOARD || SAANJH_NATIVE_TEST
