// One-board bench demonstrator: injected SoC, LED mapping, line parser and the
// BenchNode glue that bench1 and the host loopback both run.
#include <string.h>

#include <string>
#include <vector>

#include <unity.h>

#include "bench_node.h"
#include "config.h"
#include "saanjh_protocol.h"

using namespace saanjh;
using namespace saanjh::bench;

namespace {

std::vector<std::string> g_lines;

void capture(void*, const char* line) { g_lines.push_back(line); }

// Build a signed v2 COMMAND frame with the current key (firmware has no encoder
// for gateway->node frames, so the test assembles one from the spec).
size_t make_command(uint8_t* out, uint16_t node, uint16_t seq, uint16_t cid,
                    uint16_t dur, uint16_t limit, uint8_t flags) {
  size_t n = 0;
  out[n++] = MAGIC0;
  out[n++] = MAGIC1;
  out[n++] = VERSION;
  out[n++] = MSG_COMMAND;
  out[n++] = node & 0xFF;
  out[n++] = node >> 8;
  const uint16_t fields[] = {seq, cid, dur, limit};
  for (uint16_t f : fields) {
    out[n++] = f & 0xFF;
    out[n++] = f >> 8;
  }
  out[n++] = flags;
  compute_mac(out, n, out + n);
  n += MAC_LEN;
  const uint16_t crc = crc16(out, n);
  out[n++] = crc & 0xFF;
  out[n++] = crc >> 8;
  return n;
}

std::string command_hex(uint16_t seq, uint16_t cid, uint16_t dur = 600,
                        uint16_t limit = 50, uint8_t flags = C_DISCHARGE,
                        uint16_t node = 101) {
  uint8_t frame[MAX_FRAME];
  const size_t n = make_command(frame, node, seq, cid, dur, limit, flags);
  char hex[2 * MAX_FRAME + 1];
  hex_encode(frame, n, hex);
  return hex;
}

// Last emitted hex line whose msg_type matches; returns false if none.
bool last_frame(uint8_t type, ParsedLine& out) {
  for (auto it = g_lines.rbegin(); it != g_lines.rend(); ++it) {
    if (it->empty() || (*it)[0] == '#') continue;
    ParsedLine p = parse_line(it->c_str());
    if (p.kind == LineKind::Frame && p.frame_len > 4 && p.frame[3] == type) {
      out = p;
      return true;
    }
  }
  return false;
}

uint8_t last_ack_status() {
  ParsedLine p;
  TEST_ASSERT_TRUE(last_frame(MSG_ACK, p));
  // header(6) | seq(2) cid(2) status(1) soc(1) | mac(4) | crc(2)
  TEST_ASSERT_EQUAL_UINT32(HEADER_LEN + ACK_PAYLOAD_LEN + MAC_LEN + 2, p.frame_len);
  return p.frame[HEADER_LEN + 4];
}

uint16_t last_telemetry_reserved() {
  ParsedLine p;
  TEST_ASSERT_TRUE(last_frame(MSG_TELEMETRY, p));
  return static_cast<uint16_t>(p.frame[HEADER_LEN + 9] |
                               (p.frame[HEADER_LEN + 10] << 8));
}

int8_t last_telemetry_temp() {
  ParsedLine p;
  TEST_ASSERT_TRUE(last_frame(MSG_TELEMETRY, p));
  return static_cast<int8_t>(p.frame[HEADER_LEN + 8]);
}

bool any_line_contains(const char* needle) {
  for (const auto& l : g_lines) {
    if (l.find(needle) != std::string::npos) return true;
  }
  return false;
}

struct Bench {
  BenchNode node{101, 70.0f, 76.8f, 10000, capture, nullptr};
  Bench(float soc = 85.0f) {
    g_lines.clear();
    node.soc().set(soc);
    node.begin(0, false);
  }
  void line(const std::string& s, uint32_t now) { node.handle_line(s.c_str(), now); }
};

}  // namespace

// ------------------------------------------------------------- injected SoC

void test_bench_injected_soc_set_clamps() {
  InjectedSoc s(85.0f, 6.0f);
  TEST_ASSERT_EQUAL_FLOAT(100.0f, s.set(140.0f));
  TEST_ASSERT_EQUAL_FLOAT(0.0f, s.set(-3.0f));
  TEST_ASSERT_EQUAL_FLOAT(72.5f, s.set(72.5f));
}

void test_bench_injected_soc_drains_only_with_relay_on() {
  InjectedSoc s(80.0f, 6.0f);
  s.begin(0);
  s.update(60000, false);
  TEST_ASSERT_EQUAL_FLOAT(80.0f, s.soc_pct());
  s.update(120000, true);  // one minute at 6 %/min
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 74.0f, s.soc_pct());
  s.update(130000, true);  // 10 s -> 1 %
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 73.0f, s.soc_pct());
}

void test_bench_injected_soc_rate_validation() {
  InjectedSoc s(80.0f, 6.0f);
  TEST_ASSERT_FALSE(s.set_drain_rate(-1.0f));
  TEST_ASSERT_EQUAL_FLOAT(6.0f, s.drain_pct_per_min());
  TEST_ASSERT_TRUE(s.set_drain_rate(0.0f));
  s.begin(0);
  s.update(600000, true);
  TEST_ASSERT_EQUAL_FLOAT(80.0f, s.soc_pct());
}

void test_bench_injected_soc_never_negative() {
  InjectedSoc s(1.0f, 600.0f);
  s.begin(0);
  s.update(60000, true);
  TEST_ASSERT_EQUAL_FLOAT(0.0f, s.soc_pct());
}

// ------------------------------------------------------------- LED mapping

void test_bench_led_mode_mapping() {
  TEST_ASSERT_EQUAL_UINT8(LedMode::Grid, led_mode(false, false, false));
  TEST_ASSERT_EQUAL_UINT8(LedMode::Battery, led_mode(true, false, false));
  TEST_ASSERT_EQUAL_UINT8(LedMode::GridOptedOut, led_mode(false, true, false));
  TEST_ASSERT_EQUAL_UINT8(LedMode::Fault, led_mode(true, false, true));
  TEST_ASSERT_EQUAL_UINT8(LedMode::Fault, led_mode(false, true, true));
}

void test_bench_led_pins() {
  LedPins p = led_pins(LedMode::Grid, 12345);
  TEST_ASSERT_TRUE(p.green);
  TEST_ASSERT_FALSE(p.blue);
  p = led_pins(LedMode::Battery, 12345);
  TEST_ASSERT_FALSE(p.green);
  TEST_ASSERT_TRUE(p.blue);
  // fault: both together, 5 Hz (100 ms on / 100 ms off)
  p = led_pins(LedMode::Fault, 50);
  TEST_ASSERT_TRUE(p.green && p.blue);
  p = led_pins(LedMode::Fault, 150);
  TEST_ASSERT_TRUE(!p.green && !p.blue);
  // opted out: green 1 Hz, blue off
  TEST_ASSERT_TRUE(led_pins(LedMode::GridOptedOut, 200).green);
  TEST_ASSERT_FALSE(led_pins(LedMode::GridOptedOut, 700).green);
  TEST_ASSERT_FALSE(led_pins(LedMode::GridOptedOut, 200).blue);
}

// ------------------------------------------------------------- parser

void test_bench_parse_hex_frame() {
  ParsedLine p = parse_line("  534A0201  \r");
  TEST_ASSERT_EQUAL_UINT8(LineKind::Frame, p.kind);
  TEST_ASSERT_EQUAL_UINT32(4, p.frame_len);
  TEST_ASSERT_EQUAL_HEX8(0x53, p.frame[0]);
  TEST_ASSERT_EQUAL_HEX8(0x4A, p.frame[1]);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("534").kind);    // odd
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("53zz").kind);   // non-hex
  std::string big(2 * (MAX_FRAME + 1), 'a');
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line(big.c_str()).kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Empty, parse_line("   ").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("hello").kind);
}

void test_bench_parse_commands() {
  ParsedLine p = parse_line("#SOC 70");
  TEST_ASSERT_EQUAL_UINT8(LineKind::SetSoc, p.kind);
  TEST_ASSERT_EQUAL_FLOAT(70.0f, p.value);
  p = parse_line("# soc   71.5 ");
  TEST_ASSERT_EQUAL_UINT8(LineKind::SetSoc, p.kind);
  TEST_ASSERT_EQUAL_FLOAT(71.5f, p.value);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("#SOC abc").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("#SOC 101").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("#SOC").kind);
  p = parse_line("#OPTOUT 1");
  TEST_ASSERT_EQUAL_UINT8(LineKind::OptOut, p.kind);
  TEST_ASSERT_TRUE(p.flag);
  p = parse_line("#optout 0");
  TEST_ASSERT_EQUAL_UINT8(LineKind::OptOut, p.kind);
  TEST_ASSERT_FALSE(p.flag);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("#OPTOUT 2").kind);
  p = parse_line("#DRAIN 12");
  TEST_ASSERT_EQUAL_UINT8(LineKind::Drain, p.kind);
  TEST_ASSERT_EQUAL_FLOAT(12.0f, p.value);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Invalid, parse_line("#DRAIN -1").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Status, parse_line("#STATUS").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Help, parse_line("#help").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Comment, parse_line("# TX seq=1 soc=85").kind);
}

void test_bench_line_assembler() {
  LineAssembler a;
  const char* in = "#SOC 80\r\nab";
  int done = 0;
  for (const char* c = in; *c; ++c) {
    if (a.push(*c)) {
      ++done;
      TEST_ASSERT_EQUAL_STRING("#SOC 80", a.line());
    }
  }
  TEST_ASSERT_EQUAL_INT(1, done);  // "\r\n" ends one line, the empty one is skipped
  TEST_ASSERT_TRUE(a.push('\n'));
  TEST_ASSERT_EQUAL_STRING("ab", a.line());
  // over-long line is dropped whole, next line is fine
  for (size_t i = 0; i < LineAssembler::CAPACITY + 10; ++i) TEST_ASSERT_FALSE(a.push('a'));
  TEST_ASSERT_FALSE(a.push('\n'));
  TEST_ASSERT_FALSE(a.push('x'));
  TEST_ASSERT_TRUE(a.push('\n'));
  TEST_ASSERT_EQUAL_STRING("x", a.line());
}

void test_bench_tmp117_conversion() {
  TEST_ASSERT_EQUAL_FLOAT(25.0f, tmp117_raw_to_c(0x0C80));
  TEST_ASSERT_EQUAL_FLOAT(-1.5625f, tmp117_raw_to_c(static_cast<int16_t>(0xFF38)));
  TEST_ASSERT_EQUAL_FLOAT(0.0078125f, tmp117_raw_to_c(1));
}

// ------------------------------------------------------------- BenchNode

void test_bench_node_accepts_signed_command_and_marks_injected() {
  Bench b(85.0f);
  b.line(command_hex(10, 1), 1000);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, last_ack_status());
  TEST_ASSERT_TRUE(b.node.relay_on());
  TEST_ASSERT_EQUAL_UINT8(LedMode::Battery, b.node.led());
  TEST_ASSERT_TRUE(last_telemetry_reserved() & R_SOC_INJECTED);
  TEST_ASSERT_FALSE(last_telemetry_reserved() & R_TEMP_VALID);
  TEST_ASSERT_TRUE(any_line_contains("LED green=off blue=ON"));
}

void test_bench_node_replay_and_forgery_refused() {
  Bench b(85.0f);
  const std::string frame = command_hex(10, 1);
  b.line(frame, 1000);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, last_ack_status());
  b.line(frame, 2000);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, last_ack_status());

  // forged: signed with a different key -> no ACK at all, rx_bad counted
  const size_t acks_before = g_lines.size();
  static const uint8_t other_key[32] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                                        17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32};
  TEST_ASSERT_TRUE(set_key(other_key, sizeof(other_key)));
  const std::string forged = command_hex(11, 2);
  TEST_ASSERT_TRUE(set_key_hex(SAANJH_LORA_KEY_HEX));
  b.line(forged, 3000);
  TEST_ASSERT_EQUAL_UINT32(1, b.node.rx_bad());
  TEST_ASSERT_TRUE(any_line_contains("RX bad: bad MAC"));
  for (size_t i = acks_before; i < g_lines.size(); ++i) {
    TEST_ASSERT_EQUAL_CHAR('#', g_lines[i][0]);  // nothing but log lines
  }
}

void test_bench_node_reserve_stop_live() {
  Bench b(71.0f);
  b.line(command_hex(10, 1), 0);
  TEST_ASSERT_TRUE(b.node.relay_on());
  // 6 %/min default => 1 % in 10 s; keepalive at 5 s keeps the heartbeat fresh.
  b.line(command_hex(11, 1), 5000);
  b.node.tick(5000);
  TEST_ASSERT_TRUE(b.node.relay_on());
  b.node.tick(10001);
  TEST_ASSERT_FALSE(b.node.relay_on());
  TEST_ASSERT_EQUAL_UINT8(ACK_DONE, last_ack_status());
  TEST_ASSERT_TRUE(any_line_contains("COMMAND reserve_stop"));
  TEST_ASSERT_EQUAL_UINT8(LedMode::Grid, b.node.led());
  // a new command at <= 70% is refused
  b.line(command_hex(12, 2), 11000);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE, last_ack_status());
}

void test_bench_node_opt_out_refuses() {
  Bench b(85.0f);
  b.line("#OPTOUT 1", 100);
  TEST_ASSERT_EQUAL_UINT8(LedMode::GridOptedOut, b.node.led());
  b.line(command_hex(10, 1), 200);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_OPT_OUT, last_ack_status());
  TEST_ASSERT_FALSE(b.node.relay_on());
  b.line("#OPTOUT 0", 300);
  b.line(command_hex(11, 2), 400);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, last_ack_status());
}

void test_bench_node_heartbeat_fallback() {
  Bench b(90.0f);
  b.line("#DRAIN 0", 0);
  b.line(command_hex(10, 1, 3600), 0);
  TEST_ASSERT_TRUE(b.node.relay_on());
  b.node.tick(SAANJH_GATEWAY_TIMEOUT_MS - 1);
  TEST_ASSERT_TRUE(b.node.relay_on());
  b.node.tick(SAANJH_GATEWAY_TIMEOUT_MS);
  TEST_ASSERT_FALSE(b.node.relay_on());
  TEST_ASSERT_TRUE(any_line_contains("COMMAND gateway_timeout"));
  TEST_ASSERT_EQUAL_UINT8(ACK_DONE, last_ack_status());
}

void test_bench_node_soc_raise_refused_while_discharging() {
  Bench b(80.0f);
  b.line(command_hex(10, 1), 0);
  b.line("#SOC 95", 1000);
  TEST_ASSERT_TRUE(b.node.soc_pct() < 80.0f + 1e-3f);
  TEST_ASSERT_FALSE(b.node.controller().sensor_fault());
  b.line("#SOC 75", 1000);  // lowering is allowed
  TEST_ASSERT_FLOAT_WITHIN(1e-3f, 75.0f, b.node.soc_pct());
}

void test_bench_node_every_log_line_shows_injected_soc() {
  Bench b(85.0f);
  b.node.set_temperature(true, 23.4f);
  b.line("#STATUS", 0);
  b.line("garbage!", 0);
  b.line(command_hex(10, 1), 0);
  b.node.tick(20000);
  TEST_ASSERT_TRUE(g_lines.size() > 5);
  for (const auto& l : g_lines) {
    if (l[0] == '#') {
      TEST_ASSERT_TRUE_MESSAGE(l.find("SOC(injected)=") != std::string::npos, l.c_str());
    } else {
      TEST_ASSERT_EQUAL_UINT8(LineKind::Frame, parse_line(l.c_str()).kind);
    }
  }
  TEST_ASSERT_TRUE(last_telemetry_reserved() & R_TEMP_VALID);
  TEST_ASSERT_EQUAL_INT8(23, last_telemetry_temp());
}

// ------------------------------------------------------------- temperature interlock

void test_bench_node_temp_interlock_live() {
  Bench b(85.0f);
  b.node.set_temperature(true, 30.0f);
  b.line(command_hex(10, 1), 0);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, last_ack_status());
  b.node.set_temperature(true, 56.0f);  // TMP117 reads above the 55 C limit
  TEST_ASSERT_TRUE(any_line_contains("TEMP INTERLOCK discharge blocked: 56.00C"));
  b.node.tick(1000);
  TEST_ASSERT_FALSE(b.node.relay_on());
  TEST_ASSERT_TRUE(any_line_contains("COMMAND temp_stop"));
  TEST_ASSERT_EQUAL_UINT8(ACK_DONE, last_ack_status());
  b.line(command_hex(11, 2), 2000);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE, last_ack_status());
  b.node.set_temperature(true, 50.0f);
  TEST_ASSERT_TRUE(any_line_contains("TEMP INTERLOCK cleared"));
  b.line(command_hex(12, 3), 3000);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, last_ack_status());
  g_lines.clear();
  b.line("#STATUS", 3000);
  TEST_ASSERT_TRUE(any_line_contains("TEMP 50.00C interlock=ok"));
}

void test_bench_node_sensors_command() {
  TEST_ASSERT_EQUAL_UINT8(LineKind::Sensors, parse_line("#SENSORS").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Sensors, parse_line("  #sensors ").kind);
  TEST_ASSERT_EQUAL_UINT8(LineKind::Comment, parse_line("#SENSORS now").kind);
  Bench b(85.0f);
  g_lines.clear();
  b.line("#SENSORS", 0);
  TEST_ASSERT_TRUE(any_line_contains("SENSORS not scanned"));

  sensors::Inventory inv;
  inv.scanned = true;
  for (size_t i = 0; i < sensors::SENSOR_COUNT; ++i) {
    inv.entries[i].id = static_cast<sensors::SensorId>(i);
  }
  inv.entries[0].state = sensors::SensorState::Ok;
  inv.entries[0].addr = 0x48;
  inv.entries[0].id_value = 0x0117;
  inv.entries[2].addr = 0x18;
  b.node.set_inventory(&inv);
  g_lines.clear();
  b.line("#SENSORS", 0);
  TEST_ASSERT_EQUAL_UINT32(1 + sensors::SENSOR_COUNT, g_lines.size());
  for (const auto& l : g_lines) {
    TEST_ASSERT_EQUAL_CHAR('#', l[0]);  // gateway SerialDriver skips '#' lines
  }
  TEST_ASSERT_TRUE(any_line_contains("I2C ACK: none"));
  TEST_ASSERT_TRUE(any_line_contains("SENSOR TMP117 @0x48 ok id=0x0117"));
  TEST_ASSERT_TRUE(any_line_contains("SENSOR LIS3DH @0x18 absent"));
}
