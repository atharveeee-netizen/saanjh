#include <cstdio>
#include <string.h>

#include <unity.h>

#include "config.h"
#include "saanjh_protocol.h"

using namespace saanjh;

// Golden v2 frames with the public development key (config.h default). The same hex
// strings are asserted by tests/test_gateway_protocol.py, so the Python and C++ codecs
// agree byte for byte, MAC included.
static const uint8_t GOLDEN_COMMAND[] = {
    0x53, 0x4a, 0x02, 0x02, 0x65, 0x00, 0x02, 0x00, 0x07, 0x00, 0x8c,
    0x0a, 0x5e, 0x01, 0x01, 0x7a, 0x43, 0x23, 0x70, 0x4f, 0x65};

void use_dev_key() { TEST_ASSERT_TRUE(set_key_hex(SAANJH_LORA_KEY_HEX)); }

static void expect_hex(const uint8_t* data, size_t len, const char* hex) {
  char got[2 * MAX_FRAME + 1];
  TEST_ASSERT_TRUE(len * 2 <= sizeof(got));
  for (size_t i = 0; i < len; ++i) {
    snprintf(got + i * 2, 3, "%02x", data[i]);
  }
  TEST_ASSERT_EQUAL_STRING(hex, got);
}

void test_crc16_check_value() {
  const uint8_t data[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
  TEST_ASSERT_EQUAL_HEX16(0x29B1, crc16(data, sizeof(data)));
}

void test_golden_telemetry_frame() {
  Telemetry t{};
  t.node_id = 101;
  t.seq = 1;
  t.battery_mv = 12300;
  t.load_w = 350;
  t.soc_pct = 80;
  t.flags = F_RESERVE_OK;
  t.temp_c = 31;
  t.reserved = 0;
  uint8_t out[MAX_FRAME];
  const size_t n = encode_telemetry(t, out, sizeof(out));
  TEST_ASSERT_EQUAL_UINT32(23, n);
  expect_hex(out, n, "534a0201650001000c305e0150011f00004bc13179bd76");
}

void test_golden_command_frame_decodes() {
  Command cmd;
  const char* err = "unset";
  TEST_ASSERT_TRUE(decode_command(GOLDEN_COMMAND, sizeof(GOLDEN_COMMAND), cmd, &err));
  TEST_ASSERT_NULL(err);
  TEST_ASSERT_EQUAL_UINT16(101, cmd.node_id);
  TEST_ASSERT_EQUAL_UINT16(2, cmd.seq);
  TEST_ASSERT_EQUAL_UINT16(7, cmd.command_id);
  TEST_ASSERT_EQUAL_UINT16(2700, cmd.duration_s);
  TEST_ASSERT_EQUAL_UINT16(350, cmd.power_limit_w);
  TEST_ASSERT_TRUE(cmd.discharge());
  TEST_ASSERT_FALSE(cmd.cancel());
}

void test_golden_ack_frame() {
  Ack a{};
  a.node_id = 101;
  a.seq = 2;
  a.command_id = 7;
  a.status = ACK_ACCEPTED;
  a.soc_pct = 80;
  uint8_t out[MAX_FRAME];
  const size_t n = encode_ack(a, out, sizeof(out));
  TEST_ASSERT_EQUAL_UINT32(18, n);
  expect_hex(out, n, "534a02036500020007000050f00ff581973b");
}

void test_bad_crc_rejected() {
  uint8_t raw[sizeof(GOLDEN_COMMAND)];
  memcpy(raw, GOLDEN_COMMAND, sizeof(raw));
  raw[sizeof(raw) - 1] ^= 0xFF;
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("bad CRC", err);
}

void test_bad_magic_rejected() {
  uint8_t raw[sizeof(GOLDEN_COMMAND)];
  memcpy(raw, GOLDEN_COMMAND, sizeof(raw));
  raw[0] = 0x58;
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("bad magic", err);
}

void test_short_frame_rejected() {
  const uint8_t raw[] = {0x53, 0x4a, 0x02, 0x02, 0x65, 0x00};
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("frame too short", err);
}

void test_wrong_type_rejected() {
  Telemetry t{};
  t.node_id = 101;
  t.seq = 1;
  t.battery_mv = 12000;
  t.load_w = 300;
  t.soc_pct = 80;
  uint8_t out[MAX_FRAME];
  const size_t n = encode_telemetry(t, out, sizeof(out));
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(out, n, cmd, &err));
  TEST_ASSERT_EQUAL_STRING("wrong message type", err);
}

void test_cancel_flag_decodes() {
  Command cmd{};
  cmd.node_id = 101;
  cmd.seq = 2;
  cmd.command_id = 9;
  cmd.duration_s = 0;
  cmd.power_limit_w = 0;
  cmd.flags = C_DISCHARGE | C_CANCEL;
  TEST_ASSERT_TRUE(cmd.cancel());
  TEST_ASSERT_FALSE(cmd.discharge());
}

void test_encoder_rejects_small_buffer() {
  Telemetry t{};
  t.node_id = 101;
  uint8_t out[4];
  TEST_ASSERT_EQUAL_UINT32(0, encode_telemetry(t, out, sizeof(out)));
}

void test_encoder_rejects_node_zero() {
  Telemetry t{};
  t.node_id = 0;
  uint8_t out[MAX_FRAME];
  TEST_ASSERT_EQUAL_UINT32(0, encode_telemetry(t, out, sizeof(out)));
}

void test_status_names() {
  TEST_ASSERT_EQUAL_STRING("accepted", status_name(ACK_ACCEPTED));
  TEST_ASSERT_EQUAL_STRING("refused_reserve", status_name(ACK_REFUSED_RESERVE));
  TEST_ASSERT_EQUAL_STRING("refused_opt_out", status_name(ACK_REFUSED_OPT_OUT));
  TEST_ASSERT_EQUAL_STRING("done", status_name(ACK_DONE));
  TEST_ASSERT_EQUAL_STRING("error", status_name(ACK_ERROR));
  TEST_ASSERT_EQUAL_STRING("refused_replay", status_name(ACK_REFUSED_REPLAY));
}

void test_forged_payload_rejected_by_mac() {
  // Power byte flipped and the CRC recomputed: only the MAC can catch this.
  const uint8_t raw[] = {0x53, 0x4a, 0x02, 0x02, 0x65, 0x00, 0x02, 0x00, 0x07, 0x00, 0x73,
                         0x0a, 0x5e, 0x01, 0x01, 0x7a, 0x43, 0x23, 0x70, 0x72, 0xe9};
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("bad MAC", err);
}

void test_wrong_key_rejected() {
  // Same command signed with key "k" * 32.
  const uint8_t raw[] = {0x53, 0x4a, 0x02, 0x02, 0x65, 0x00, 0x02, 0x00, 0x07, 0x00, 0x8c,
                         0x0a, 0x5e, 0x01, 0x01, 0xa7, 0xa5, 0x05, 0x1e, 0x73, 0xc7};
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("bad MAC", err);
}

void test_v1_frame_rejected() {
  const uint8_t raw[] = {0x53, 0x4a, 0x01, 0x02, 0x65, 0x00, 0x02, 0x00, 0x07,
                         0x00, 0x8c, 0x0a, 0x5e, 0x01, 0x01, 0xf7, 0xa3};
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(raw, sizeof(raw), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("unauthenticated v1 frame", err);
}

void test_no_key_fails_closed() {
  clear_key();
  Command cmd;
  const char* err = nullptr;
  TEST_ASSERT_FALSE(decode_command(GOLDEN_COMMAND, sizeof(GOLDEN_COMMAND), cmd, &err));
  TEST_ASSERT_EQUAL_STRING("no key", err);
  Telemetry t{};
  t.node_id = 101;
  uint8_t out[MAX_FRAME];
  TEST_ASSERT_EQUAL_UINT32(0, encode_telemetry(t, out, sizeof(out)));
  TEST_ASSERT_FALSE(set_key_hex("00112233"));  // too short
  TEST_ASSERT_FALSE(key_is_set());
}
