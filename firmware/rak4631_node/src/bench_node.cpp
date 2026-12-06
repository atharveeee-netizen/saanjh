// One-board bench demonstrator glue. Compiled only when SAANJH_BENCH_ONE_BOARD=1
// (env:bench1, host loopback) or for the native unit tests; an empty translation
// unit in every production node env.
#include "bench_node.h"

#if SAANJH_BENCH_ONE_BOARD || defined(SAANJH_NATIVE_TEST)

#include <ctype.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace saanjh {
namespace bench {

// ---------------------------------------------------------------- injected SoC

InjectedSoc::InjectedSoc(float initial_pct, float drain_pct_per_min)
    : soc_(initial_pct), rate_(drain_pct_per_min < 0.0f ? 0.0f : drain_pct_per_min) {
  set(initial_pct);
}

void InjectedSoc::begin(uint32_t now_ms) {
  last_ms_ = now_ms;
  started_ = true;
}

float InjectedSoc::set(float pct) {
  if (!(pct == pct)) pct = 0.0f;  // NaN
  if (pct < 0.0f) pct = 0.0f;
  if (pct > 100.0f) pct = 100.0f;
  soc_ = pct;
  return soc_;
}

bool InjectedSoc::set_drain_rate(float pct_per_min) {
  if (!(pct_per_min >= 0.0f) || pct_per_min > 600.0f) return false;
  rate_ = pct_per_min;
  return true;
}

float InjectedSoc::update(uint32_t now_ms, bool relay_on) {
  if (!started_) {
    begin(now_ms);
    return soc_;
  }
  const uint32_t dt = now_ms - last_ms_;
  last_ms_ = now_ms;
  if (relay_on && dt > 0) {
    set(soc_ - rate_ * static_cast<float>(dt) / 60000.0f);
  }
  return soc_;
}

// ---------------------------------------------------------------- LEDs

LedMode led_mode(bool relay_on, bool opted_out, bool fault) {
  if (fault) return LedMode::Fault;
  if (relay_on) return LedMode::Battery;
  if (opted_out) return LedMode::GridOptedOut;
  return LedMode::Grid;
}

LedPins led_pins(LedMode mode, uint32_t now_ms) {
  switch (mode) {
    case LedMode::Battery:
      return {false, true};
    case LedMode::GridOptedOut:
      return {(now_ms % 1000) < 500, false};
    case LedMode::Fault: {
      const bool on = (now_ms % 200) < 100;
      return {on, on};
    }
    case LedMode::Grid:
    default:
      return {true, false};
  }
}

const char* led_mode_name(LedMode mode) {
  switch (mode) {
    case LedMode::Battery: return "green=off blue=ON (battery)";
    case LedMode::GridOptedOut: return "green=SLOW-BLINK blue=off (grid, opted out)";
    case LedMode::Fault: return "green+blue=FAST-BLINK (fault, grid)";
    case LedMode::Grid:
    default: return "green=ON blue=off (grid)";
  }
}

// ---------------------------------------------------------------- parsing

namespace {

int hex_nibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

bool word_eq(const char* a, size_t alen, const char* upper) {
  const size_t n = strlen(upper);
  if (alen != n) return false;
  for (size_t i = 0; i < n; ++i) {
    if (toupper(static_cast<unsigned char>(a[i])) != upper[i]) return false;
  }
  return true;
}

// Parses a full decimal number (optional sign, optional fraction); rejects trailing junk.
bool parse_number(const char* s, size_t len, float& out) {
  if (len == 0 || len > 16) return false;
  char tmp[17];
  memcpy(tmp, s, len);
  tmp[len] = '\0';
  char* end = nullptr;
  const double v = strtod(tmp, &end);
  if (end != tmp + len) return false;
  if (!(v == v)) return false;
  out = static_cast<float>(v);
  return true;
}

}  // namespace

ParsedLine parse_line(const char* line) {
  ParsedLine p;
  if (line == nullptr) return p;
  const char* s = line;
  while (*s == ' ' || *s == '\t') ++s;
  size_t len = strlen(s);
  while (len > 0 && (s[len - 1] == ' ' || s[len - 1] == '\t' || s[len - 1] == '\r' ||
                     s[len - 1] == '\n')) {
    --len;
  }
  if (len == 0) return p;

  if (s[0] == '#') {
    // "#WORD [arg]"
    const char* w = s + 1;
    size_t rest = len - 1;
    while (rest > 0 && (*w == ' ' || *w == '\t')) { ++w; --rest; }
    size_t wl = 0;
    while (wl < rest && w[wl] != ' ' && w[wl] != '\t') ++wl;
    const char* arg = w + wl;
    size_t al = rest - wl;
    while (al > 0 && (*arg == ' ' || *arg == '\t')) { ++arg; --al; }

    if (word_eq(w, wl, "SOC")) {
      if (!parse_number(arg, al, p.value) || p.value < 0.0f || p.value > 100.0f) {
        p.kind = LineKind::Invalid;
      } else {
        p.kind = LineKind::SetSoc;
      }
    } else if (word_eq(w, wl, "OPTOUT")) {
      if (al == 1 && (arg[0] == '0' || arg[0] == '1')) {
        p.kind = LineKind::OptOut;
        p.flag = arg[0] == '1';
      } else {
        p.kind = LineKind::Invalid;
      }
    } else if (word_eq(w, wl, "DRAIN")) {
      if (!parse_number(arg, al, p.value) || p.value < 0.0f || p.value > 600.0f) {
        p.kind = LineKind::Invalid;
      } else {
        p.kind = LineKind::Drain;
      }
    } else if (word_eq(w, wl, "STATUS") && al == 0) {
      p.kind = LineKind::Status;
    } else if (word_eq(w, wl, "SENSORS") && al == 0) {
      p.kind = LineKind::Sensors;
    } else if (word_eq(w, wl, "HELP") && al == 0) {
      p.kind = LineKind::Help;
    } else {
      p.kind = LineKind::Comment;
    }
    return p;
  }

  if (len % 2 != 0 || len / 2 > MAX_FRAME) {
    p.kind = LineKind::Invalid;
    return p;
  }
  for (size_t i = 0; i < len; i += 2) {
    const int hi = hex_nibble(s[i]);
    const int lo = hex_nibble(s[i + 1]);
    if (hi < 0 || lo < 0) {
      p.kind = LineKind::Invalid;
      p.frame_len = 0;
      return p;
    }
    p.frame[i / 2] = static_cast<uint8_t>((hi << 4) | lo);
  }
  p.frame_len = len / 2;
  p.kind = LineKind::Frame;
  return p;
}

bool LineAssembler::push(char ch) {
  if (ch == '\r' || ch == '\n') {
    const bool ok = !overflow_ && len_ > 0;
    buf_[len_] = '\0';
    len_ = 0;
    const bool was_overflow = overflow_;
    overflow_ = false;
    if (was_overflow) buf_[0] = '\0';
    return ok;
  }
  if (overflow_) return false;
  if (len_ >= CAPACITY) {
    overflow_ = true;
    len_ = 0;
    return false;
  }
  buf_[len_++] = ch;
  return false;
}

float tmp117_raw_to_c(int16_t raw) { return static_cast<float>(raw) * 0.0078125f; }

void hex_encode(const uint8_t* data, size_t len, char* out) {
  static const char digits[] = "0123456789abcdef";
  for (size_t i = 0; i < len; ++i) {
    out[2 * i] = digits[data[i] >> 4];
    out[2 * i + 1] = digits[data[i] & 0x0F];
  }
  out[2 * len] = '\0';
}

// ---------------------------------------------------------------- BenchNode

namespace {
const char* event_name(ControllerEvent ev) {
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

long clamp_round(float v, long lo, long hi) {
  const long r = lroundf(v);
  return r < lo ? lo : (r > hi ? hi : r);
}
}  // namespace

BenchNode::BenchNode(uint16_t node_id, float reserve_pct, float capacity_wh,
                     uint32_t telemetry_ms, EmitFn emit, void* ctx)
    : node_id_(node_id),
      telemetry_ms_(telemetry_ms),
      emit_(emit),
      ctx_(ctx),
      controller_(node_id, reserve_pct, capacity_wh) {}

void BenchNode::begin(uint32_t now_ms, bool opted_out) {
  soc_.begin(now_ms);
  controller_.begin(now_ms, soc_.soc_pct(), opted_out);
  next_telemetry_ms_ = now_ms + 1000;
  after_state_change();
}

void BenchNode::log(const char* fmt, ...) {
  char msg[160];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(msg, sizeof(msg), fmt, ap);
  va_end(ap);
  char out[200];
  snprintf(out, sizeof(out), "# %s | SOC(injected)=%.1f%%", msg, soc_.soc_pct());
  if (emit_) emit_(ctx_, out);
}

bool BenchNode::fault() const { return controller_.sensor_fault() || !key_is_set(); }

void BenchNode::emit_frame(const uint8_t* frame, size_t n) {
  char hex[2 * MAX_FRAME + 1];
  hex_encode(frame, n, hex);
  if (emit_) emit_(ctx_, hex);
}

void BenchNode::after_state_change() {
  const bool on = controller_.relay_on();
  if (!relay_logged_valid_ || on != relay_logged_) {
    relay_logged_ = on;
    relay_logged_valid_ = true;
    log("RELAY %s", on ? "battery" : "grid");
  }
  const LedMode mode = led();
  if (!led_logged_valid_ || mode != led_logged_) {
    led_logged_ = mode;
    led_logged_valid_ = true;
    log("LED %s", led_mode_name(mode));
  }
}

Telemetry BenchNode::build_telemetry() {
  Telemetry t{};
  t.node_id = node_id_;
  t.seq = telemetry_seq_++;
  if (telemetry_seq_ == 0) telemetry_seq_ = 1;
  t.battery_mv = SAANJH_BENCH_NOMINAL_MV;
  t.load_w = controller_.relay_on() ? SAANJH_BENCH_NOMINAL_LOAD_W : 0;
  const float soc = soc_.soc_pct();
  t.soc_pct = static_cast<uint8_t>(clamp_round(soc, 0, 100));
  t.flags = 0;
  if (!fault() && controller_.reserve_ok(soc)) t.flags |= F_RESERVE_OK;
  if (controller_.opted_out()) t.flags |= F_OPTED_OUT;
  if (controller_.relay_on()) t.flags |= F_RELAY_ENERGISED;
  if (fault()) t.flags |= F_FAULT;
  t.reserved = R_SOC_INJECTED;
  if (temp_valid_) {
    t.temp_c = static_cast<int8_t>(clamp_round(temp_c_, -128, 127));
    t.reserved |= R_TEMP_VALID;
  } else {
    t.temp_c = SAANJH_TEMP_PLACEHOLDER_C;
  }
  return t;
}

void BenchNode::send_telemetry(uint32_t now_ms) {
  const Telemetry t = build_telemetry();
  uint8_t frame[MAX_FRAME];
  const size_t n = encode_telemetry(t, frame, sizeof(frame));
  if (n == 0) {
    log("TX encode failed (no key?)");
    next_telemetry_ms_ = now_ms + telemetry_ms_;
    return;
  }
  // Log first, then the frame line, so a terminal reads in order.
  if (temp_valid_) {
    log("TX seq=%u soc=%u flags=0x%02X reserved=0x%04X temp=%.2fC (TMP117)", t.seq,
        t.soc_pct, t.flags, t.reserved, temp_c_);
  } else {
    log("TX seq=%u soc=%u flags=0x%02X reserved=0x%04X temp=n/a (no TMP117)", t.seq,
        t.soc_pct, t.flags, t.reserved);
  }
  emit_frame(frame, n);
  next_telemetry_ms_ = now_ms + telemetry_ms_;
}

void BenchNode::send_ack(uint16_t seq, uint16_t command_id, uint8_t status) {
  Ack a{};
  a.node_id = node_id_;
  a.seq = seq;
  a.command_id = command_id;
  a.status = status;
  a.soc_pct = static_cast<uint8_t>(clamp_round(soc_.soc_pct(), 0, 100));
  uint8_t frame[MAX_FRAME];
  const size_t n = encode_ack(a, frame, sizeof(frame));
  if (n == 0) return;
  log("ACK id=%u seq=%u status=%s", command_id, seq, status_name(status));
  emit_frame(frame, n);
}

void BenchNode::handle_frame(const uint8_t* raw, size_t len, uint32_t now_ms) {
  Command cmd;
  const char* error = nullptr;
  if (!decode_command(raw, len, cmd, &error)) {
    ++rx_bad_;
    log("RX bad: %s (frame rejected, no ACK)", error ? error : "?");
    return;
  }
  if (cmd.node_id != node_id_) {
    log("RX cmd for node %u ignored", cmd.node_id);
    return;
  }
  ++rx_ok_;
  soc_.update(now_ms, controller_.relay_on());
  log("RX cmd id=%u seq=%u dur=%us limit=%uW flags=0x%02X (MAC ok)", cmd.command_id,
      cmd.seq, cmd.duration_s, cmd.power_limit_w, cmd.flags);
  const uint8_t status =
      controller_.apply_command(cmd, now_ms, soc_.soc_pct(), /*sensor_ok=*/true);
  if (status == ACK_REFUSED_REPLAY) {
    log("RX replay refused seq=%u", cmd.seq);
  }
  after_state_change();
  send_ack(cmd.seq, cmd.command_id, status);
  send_telemetry(now_ms);
}

void BenchNode::set_opted_out(bool value, uint32_t now_ms, const char* source) {
  controller_.set_opted_out(value, now_ms);
  log("OPT_OUT=%d (%s; not persisted on bench)", controller_.opted_out() ? 1 : 0, source);
  after_state_change();
  send_telemetry(now_ms);
}

void BenchNode::toggle_opt_out(uint32_t now_ms, const char* source) {
  set_opted_out(!controller_.opted_out(), now_ms, source);
}

void BenchNode::set_temperature(bool valid, float temp_c) {
  temp_valid_ = valid;
  temp_c_ = temp_c;
  const bool was = controller_.temp_blocked();
  controller_.set_battery_temp(valid, temp_c);
  const bool now = controller_.temp_blocked();
  if (now == was) return;
  const BatteryTempInterlock& t = controller_.temp_interlock();
  if (now) {
    log("TEMP INTERLOCK discharge blocked: %.2fC outside %.0f..%.0fC", temp_c, t.min_c(),
        t.max_c());
  } else {
    log("TEMP INTERLOCK cleared: %.2fC inside %.0f..%.0fC", temp_c,
        t.min_c() + t.hyst_c(), t.max_c() - t.hyst_c());
  }
}

void BenchNode::print_sensors() {
  if (inventory_ == nullptr || !inventory_->scanned) {
    log("SENSORS not scanned (no I2C bus in this build)");
    return;
  }
  char line[128];
  sensors::format_ack_list(*inventory_, line, sizeof(line));
  log("%s", line);
  for (size_t i = 0; i < sensors::SENSOR_COUNT; ++i) {
    sensors::format_entry(inventory_->entries[i], line, sizeof(line));
    log("%s", line);
  }
}

void BenchNode::status() {
  log("STATUS node=%u relay=%s opted_out=%d fault=%d drain=%.2f%%/min "
      "hb_timeout=%lums rx_ok=%lu rx_bad=%lu",
      node_id_, controller_.relay_on() ? "battery" : "grid",
      controller_.opted_out() ? 1 : 0, fault() ? 1 : 0, soc_.drain_pct_per_min(),
      static_cast<unsigned long>(SAANJH_GATEWAY_TIMEOUT_MS),
      static_cast<unsigned long>(rx_ok_), static_cast<unsigned long>(rx_bad_));
  const BatteryTempInterlock& t = controller_.temp_interlock();
  if (t.has_reading()) {
    log("TEMP %.2fC interlock=%s (discharge band %.0f..%.0fC, hysteresis %.0fC)",
        t.last_temp_c(), t.blocked() ? "BLOCKED" : "ok", t.min_c(), t.max_c(),
        t.hyst_c());
  } else {
    log("TEMP n/a interlock=%s", t.blocked() ? "BLOCKED (held: reading lost)"
                                             : "inactive (no reading)");
  }
  log("LED %s", led_mode_name(led()));
}

void BenchNode::handle_line(const char* line, uint32_t now_ms) {
  const ParsedLine p = parse_line(line);
  switch (p.kind) {
    case LineKind::Empty:
    case LineKind::Comment:
      return;
    case LineKind::Frame:
      handle_frame(p.frame, p.frame_len, now_ms);
      return;
    case LineKind::SetSoc: {
      soc_.update(now_ms, controller_.relay_on());
      if (controller_.relay_on() && p.value > soc_.soc_pct()) {
        // Raising SoC under load would (correctly) trip the coulomb-counter
        // plausibility fault, which latches until reboot. Refuse instead.
        log("SOC raise refused while discharging (would latch a plausibility fault)");
        return;
      }
      soc_.set(p.value);
      log("SOC set by bench console");
      send_telemetry(now_ms);
      return;
    }
    case LineKind::OptOut:
      set_opted_out(p.flag, now_ms, "console");
      return;
    case LineKind::Drain:
      soc_.set_drain_rate(p.value);
      log("DRAIN %.2f%%/min while relay on", soc_.drain_pct_per_min());
      return;
    case LineKind::Status:
      status();
      return;
    case LineKind::Sensors:
      print_sensors();
      return;
    case LineKind::Help:
      log("commands: <hex frame> | #SOC <0-100> | #OPTOUT 1|0 | #DRAIN <pct/min> | "
          "#STATUS | #SENSORS | #HELP");
      return;
    case LineKind::Invalid:
    default:
      ++rx_bad_;
      log("RX bad line (not hex frame / not a known #command)");
      return;
  }
}

void BenchNode::feed_char(char ch, uint32_t now_ms) {
  if (assembler_.push(ch)) {
    handle_line(assembler_.line(), now_ms);
  }
}

void BenchNode::tick(uint32_t now_ms) {
  soc_.update(now_ms, controller_.relay_on());
  const ControllerEvent ev =
      controller_.tick(now_ms, soc_.soc_pct(), /*sensor_ok=*/true, -1.0f);
  if (ev != ControllerEvent::None) {
    log("COMMAND %s", event_name(ev));
    after_state_change();
    const uint8_t status = (ev == ControllerEvent::FaultStop ||
                            ev == ControllerEvent::OverLimitStop)
                               ? ACK_ERROR
                               : ACK_DONE;
    send_ack(controller_.last_command_seq(), controller_.last_command_id(), status);
    send_telemetry(now_ms);
  }
  after_state_change();
  if (static_cast<int32_t>(now_ms - next_telemetry_ms_) >= 0) {
    send_telemetry(now_ms);
  }
}

}  // namespace bench
}  // namespace saanjh

#endif  // SAANJH_BENCH_ONE_BOARD || SAANJH_NATIVE_TEST
