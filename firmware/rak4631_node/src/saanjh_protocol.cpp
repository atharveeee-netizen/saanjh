#include "saanjh_protocol.h"

#include <string.h>

#include "saanjh_hmac.h"

namespace saanjh {
namespace {

uint8_t g_key[MAX_KEY_LEN];
size_t g_key_len = 0;

void put_u16(uint8_t* p, uint16_t v) {
  p[0] = static_cast<uint8_t>(v & 0xFF);
  p[1] = static_cast<uint8_t>((v >> 8) & 0xFF);
}

uint16_t get_u16(const uint8_t* p) {
  return static_cast<uint16_t>(p[0]) |
         static_cast<uint16_t>(static_cast<uint16_t>(p[1]) << 8);
}

int hex_nibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

size_t encode_frame(uint8_t msg_type, uint16_t node_id, const uint8_t* payload,
                    size_t payload_len, uint8_t* out, size_t cap) {
  const size_t signed_len = HEADER_LEN + payload_len;
  const size_t total = signed_len + MAC_LEN + 2;
  if (out == nullptr || total > cap || node_id == 0 || g_key_len == 0) {
    return 0;
  }
  out[0] = MAGIC0;
  out[1] = MAGIC1;
  out[2] = VERSION;
  out[3] = msg_type;
  put_u16(out + 4, node_id);
  for (size_t i = 0; i < payload_len; ++i) {
    out[HEADER_LEN + i] = payload[i];
  }
  compute_mac(out, signed_len, out + signed_len);
  const uint16_t crc = crc16(out, signed_len + MAC_LEN);
  put_u16(out + signed_len + MAC_LEN, crc);
  return total;
}

bool check_header(const uint8_t* raw, size_t len, uint8_t expected_type,
                  uint16_t& node_id, size_t& payload_len, const char** error) {
  auto fail = [&](const char* msg) {
    if (error != nullptr) *error = msg;
    return false;
  };
  if (raw == nullptr) return fail("null frame");
  if (len < HEADER_LEN + 2) return fail("frame too short");
  if (raw[0] != MAGIC0 || raw[1] != MAGIC1) return fail("bad magic");
  if (raw[2] == 1) return fail("unauthenticated v1 frame");
  if (raw[2] != VERSION) return fail("unsupported version");
  if (raw[3] != expected_type) return fail("wrong message type");
  node_id = get_u16(raw + 4);
  if (node_id == 0) return fail("node id 0");
  if (len < HEADER_LEN + MAC_LEN + 2) return fail("frame too short");
  const uint16_t want = static_cast<uint16_t>(raw[len - 2]) |
                        static_cast<uint16_t>(
                            static_cast<uint16_t>(raw[len - 1]) << 8);
  if (crc16(raw, len - 2) != want) return fail("bad CRC");
  if (g_key_len == 0) return fail("no key");
  const size_t signed_len = len - 2 - MAC_LEN;
  uint8_t mac[MAC_LEN];
  compute_mac(raw, signed_len, mac);
  if (!ct_equal(mac, raw + signed_len, MAC_LEN)) return fail("bad MAC");
  payload_len = signed_len - HEADER_LEN;
  return true;
}

}  // namespace

bool set_key(const uint8_t* key, size_t len) {
  if (key == nullptr || len < MIN_KEY_LEN || len > MAX_KEY_LEN) {
    return false;
  }
  memcpy(g_key, key, len);
  g_key_len = len;
  return true;
}

bool set_key_hex(const char* hex) {
  if (hex == nullptr) return false;
  const size_t n = strlen(hex);
  if (n % 2 != 0 || n / 2 > MAX_KEY_LEN) return false;
  uint8_t key[MAX_KEY_LEN];
  for (size_t i = 0; i < n / 2; ++i) {
    const int hi = hex_nibble(hex[2 * i]);
    const int lo = hex_nibble(hex[2 * i + 1]);
    if (hi < 0 || lo < 0) return false;
    key[i] = static_cast<uint8_t>((hi << 4) | lo);
  }
  return set_key(key, n / 2);
}

bool key_is_set() { return g_key_len > 0; }

uint32_t lora_airtime_us(size_t payload_len, uint8_t sf, float bw_khz, uint8_t cr,
                         uint16_t preamble, bool crc, bool explicit_header) {
  const double t_sym_us = static_cast<double>(1UL << sf) * 1000.0 / bw_khz;
  const int de = t_sym_us > 16000.0 ? 1 : 0;
  const int ih = explicit_header ? 0 : 1;
  const long num = 8L * static_cast<long>(payload_len) - 4L * sf + 28 +
                   16L * (crc ? 1 : 0) - 20L * ih;
  const long den = 4L * (sf - 2 * de);
  long blocks = num > 0 ? (num + den - 1) / den : 0;
  const long n_payload = 8 + blocks * (cr + 4);
  const double us = (preamble + 4.25) * t_sym_us + n_payload * t_sym_us;
  return static_cast<uint32_t>(us + 0.5);
}

void DutyCycle::refill(uint32_t now_ms) {
  const uint32_t dt = now_ms - last_ms_;
  last_ms_ = now_ms;
  credit_ms_ += static_cast<float>(dt) * rate_;
  if (credit_ms_ > cap_ms_) credit_ms_ = cap_ms_;
}

bool DutyCycle::can_send(uint32_t now_ms, float airtime_ms) {
  refill(now_ms);
  return credit_ms_ >= airtime_ms;
}

void DutyCycle::record(uint32_t now_ms, float airtime_ms) {
  refill(now_ms);
  credit_ms_ -= airtime_ms;
}

bool key_is_dev_key() {
  static const char kDev[] = "SAANJH-DEV-KEY-DO-NOT-DEPLOY-000";
  return g_key_len == sizeof(kDev) - 1 &&
         ct_equal(g_key, reinterpret_cast<const uint8_t*>(kDev), g_key_len);
}

void clear_key() {
  memset(g_key, 0, sizeof(g_key));
  g_key_len = 0;
}

void compute_mac(const uint8_t* data, size_t len, uint8_t out[MAC_LEN]) {
  uint8_t digest[SHA256_DIGEST];
  hmac_sha256(g_key, g_key_len, data, len, digest);
  memcpy(out, digest, MAC_LEN);
}

uint16_t crc16(const uint8_t* data, size_t len) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < len; ++i) {
    crc ^= static_cast<uint16_t>(data[i]) << 8;
    for (int bit = 0; bit < 8; ++bit) {
      if (crc & 0x8000) {
        crc = static_cast<uint16_t>((crc << 1) ^ 0x1021);
      } else {
        crc = static_cast<uint16_t>(crc << 1);
      }
    }
  }
  return crc;
}

size_t encode_telemetry(const Telemetry& t, uint8_t* out, size_t cap) {
  uint8_t payload[TELEMETRY_PAYLOAD_LEN];
  put_u16(payload + 0, t.seq);
  put_u16(payload + 2, t.battery_mv);
  put_u16(payload + 4, t.load_w);
  payload[6] = t.soc_pct;
  payload[7] = t.flags;
  payload[8] = static_cast<uint8_t>(t.temp_c);
  put_u16(payload + 9, t.reserved);
  return encode_frame(MSG_TELEMETRY, t.node_id, payload, sizeof(payload), out, cap);
}

size_t encode_ack(const Ack& a, uint8_t* out, size_t cap) {
  uint8_t payload[ACK_PAYLOAD_LEN];
  put_u16(payload + 0, a.seq);
  put_u16(payload + 2, a.command_id);
  payload[4] = a.status;
  payload[5] = a.soc_pct;
  return encode_frame(MSG_ACK, a.node_id, payload, sizeof(payload), out, cap);
}

bool decode_command(const uint8_t* raw, size_t len, Command& out,
                    const char** error) {
  uint16_t node_id = 0;
  size_t payload_len = 0;
  if (!check_header(raw, len, MSG_COMMAND, node_id, payload_len, error)) {
    return false;
  }
  if (payload_len != COMMAND_PAYLOAD_LEN) {
    if (error != nullptr) *error = "bad command payload length";
    return false;
  }
  const uint8_t* p = raw + HEADER_LEN;
  out.node_id = node_id;
  out.seq = get_u16(p + 0);
  out.command_id = get_u16(p + 2);
  out.duration_s = get_u16(p + 4);
  out.power_limit_w = get_u16(p + 6);
  out.flags = p[8];
  if (error != nullptr) *error = nullptr;
  return true;
}

const char* status_name(uint8_t status) {
  switch (status) {
    case ACK_ACCEPTED: return "accepted";
    case ACK_REFUSED_RESERVE: return "refused_reserve";
    case ACK_REFUSED_OPT_OUT: return "refused_opt_out";
    case ACK_DONE: return "done";
    case ACK_ERROR: return "error";
    case ACK_REFUSED_REPLAY: return "refused_replay";
    default: return "unknown";
  }
}

}
