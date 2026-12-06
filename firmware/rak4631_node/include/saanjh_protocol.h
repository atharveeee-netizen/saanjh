#pragma once

#include <stddef.h>
#include <stdint.h>

namespace saanjh {

// Protocol v2: header(6) | payload | mac(4) | crc16(2).
// mac = first 4 bytes of HMAC-SHA256(key, header|payload); CRC-16/CCITT-FALSE covers
// header|payload|mac. v1 frames (no MAC) are rejected. Keep in sync with
// gateway/protocol.py; golden frames in test_protocol.cpp pin both sides.
constexpr uint8_t MAGIC0 = 'S';
constexpr uint8_t MAGIC1 = 'J';
constexpr uint8_t VERSION = 2;
constexpr size_t MAC_LEN = 4;
constexpr size_t MIN_KEY_LEN = 16;
constexpr size_t MAX_KEY_LEN = 64;

constexpr uint8_t MSG_TELEMETRY = 0x01;
constexpr uint8_t MSG_COMMAND = 0x02;
constexpr uint8_t MSG_ACK = 0x03;

constexpr uint8_t F_RESERVE_OK = 1 << 0;
constexpr uint8_t F_OPTED_OUT = 1 << 1;
constexpr uint8_t F_RELAY_ENERGISED = 1 << 2;
constexpr uint8_t F_FAULT = 1 << 3;

// Telemetry `reserved` field bits (gateway/protocol.py R_* mirror these).
constexpr uint16_t R_TEMP_VALID = 1 << 0;    // temp_c is a real sensor reading
constexpr uint16_t R_SOC_INJECTED = 1 << 1;  // soc_pct is bench-injected, not measured
                                             // (env:bench1 only; never set in node envs)

constexpr uint8_t C_DISCHARGE = 1 << 0;
constexpr uint8_t C_CANCEL = 1 << 1;

constexpr uint8_t ACK_ACCEPTED = 0;
constexpr uint8_t ACK_REFUSED_RESERVE = 1;
constexpr uint8_t ACK_REFUSED_OPT_OUT = 2;
constexpr uint8_t ACK_DONE = 3;
constexpr uint8_t ACK_ERROR = 4;
constexpr uint8_t ACK_REFUSED_REPLAY = 5;

constexpr size_t HEADER_LEN = 6;
constexpr size_t TELEMETRY_PAYLOAD_LEN = 11;
constexpr size_t COMMAND_PAYLOAD_LEN = 9;
constexpr size_t ACK_PAYLOAD_LEN = 6;
constexpr size_t MAX_FRAME = 32;

struct Telemetry {
  uint16_t node_id = 0;
  uint16_t seq = 0;
  uint16_t battery_mv = 0;
  uint16_t load_w = 0;
  uint8_t soc_pct = 0;
  uint8_t flags = 0;
  int8_t temp_c = 0;
  uint16_t reserved = 0;
};

struct Command {
  uint16_t node_id = 0;
  uint16_t seq = 0;
  uint16_t command_id = 0;
  uint16_t duration_s = 0;
  uint16_t power_limit_w = 0;
  uint8_t flags = 0;

  bool discharge() const { return (flags & C_DISCHARGE) && !cancel(); }
  bool cancel() const { return (flags & C_CANCEL) != 0; }
};

struct Ack {
  uint16_t node_id = 0;
  uint16_t seq = 0;
  uint16_t command_id = 0;
  uint8_t status = ACK_ERROR;
  uint8_t soc_pct = 0;
};

uint16_t crc16(const uint8_t* data, size_t len);

// Network key used by the encoders and decode_command(). Until a valid key
// (16..64 bytes) is set, every encode returns 0 and every decode fails "no key".
bool set_key(const uint8_t* key, size_t len);
bool set_key_hex(const char* hex);
bool key_is_set();
// True if the key in use is the public development key (gateway.protocol.DEV_KEY).
// Deployment images refuse it at boot even when it is passed in explicitly.
bool key_is_dev_key();
void clear_key();
void compute_mac(const uint8_t* data, size_t len, uint8_t out[MAC_LEN]);

size_t encode_telemetry(const Telemetry& t, uint8_t* out, size_t cap);
size_t encode_ack(const Ack& a, uint8_t* out, size_t cap);

// Checks magic, version 2, type, CRC and MAC, then the payload length.
bool decode_command(const uint8_t* raw, size_t len, Command& out,
                    const char** error = nullptr);

const char* status_name(uint8_t status);

// ---- Time on air and duty cycle (India SRD rules, G.S.R. 853(E) Table I: 1 %) ----

constexpr size_t TELEMETRY_FRAME_LEN = HEADER_LEN + TELEMETRY_PAYLOAD_LEN + MAC_LEN + 2;
constexpr size_t COMMAND_FRAME_LEN = HEADER_LEN + COMMAND_PAYLOAD_LEN + MAC_LEN + 2;
constexpr size_t ACK_FRAME_LEN = HEADER_LEN + ACK_PAYLOAD_LEN + MAC_LEN + 2;

// LoRa packet time on air in microseconds (Semtech SX1261/2 datasheet 6.1.4):
//   Tsym = 2^SF / BW;  Tpreamble = (preamble + 4.25) * Tsym
//   n = 8 + max(ceil((8*PL - 4*SF + 28 + 16*CRC - 20*IH) / (4*(SF - 2*DE))) * (CR+4), 0)
// cr is the coding-rate denominator offset (4/5 -> 1). Low-data-rate optimisation
// (DE) is applied when Tsym > 16 ms. Same function as gateway/airtime.py.
uint32_t lora_airtime_us(size_t payload_len, uint8_t sf, float bw_khz, uint8_t cr,
                         uint16_t preamble, bool crc = true,
                         bool explicit_header = true);

// Token-bucket duty-cycle limiter (same rule as gateway/airtime.py DutyCycleBudget).
// Airtime credit accrues at pct % of elapsed time up to cap_ms. Non-urgent frames use
// can_send(); every transmitted frame, urgent or not, is record()ed and may take the
// credit negative (that debt then defers non-urgent frames).
class DutyCycle {
 public:
  DutyCycle(float pct, float cap_ms) : rate_(pct / 100.0f), cap_ms_(cap_ms),
                                       credit_ms_(cap_ms) {}
  void begin(uint32_t now_ms) { last_ms_ = now_ms; credit_ms_ = cap_ms_; }
  bool can_send(uint32_t now_ms, float airtime_ms);
  void record(uint32_t now_ms, float airtime_ms);
  float credit_ms() const { return credit_ms_; }
  uint32_t deferred() const { return deferred_; }
  void note_deferred() { ++deferred_; }

 private:
  void refill(uint32_t now_ms);
  float rate_;
  float cap_ms_;
  float credit_ms_;
  uint32_t last_ms_ = 0;
  uint32_t deferred_ = 0;
};

}
