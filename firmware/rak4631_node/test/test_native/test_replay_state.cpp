// Anti-replay state on the node (fix round FR-A): gateway seq jumps, the restored
// floor after a reboot, the fresh-start handshake and the dev-key guard.
#include <string.h>

#include <unity.h>

#include "config.h"
#include "node_controller.h"
#include "saanjh_protocol.h"

using namespace saanjh;

namespace {
Command cmd(uint16_t seq, uint16_t command_id, uint8_t flags) {
  Command c{};
  c.node_id = 101;
  c.seq = seq;
  c.command_id = command_id;
  c.duration_s = (flags & C_DISCHARGE) ? 600 : 0;
  c.power_limit_w = (flags & C_DISCHARGE) ? 300 : 0;
  c.flags = flags;
  return c;
}

void put16(uint8_t* p, uint16_t v) {
  p[0] = static_cast<uint8_t>(v & 0xFF);
  p[1] = static_cast<uint8_t>(v >> 8);
}

// Build a signed command frame as the gateway does (gateway/protocol.py
// encode_command) and decode it again, so the MAC and the window are both exercised.
uint8_t deliver(NodeController& n, const Command& c, uint32_t now_ms = 0) {
  uint8_t frame[MAX_FRAME];
  frame[0] = 'S';
  frame[1] = 'J';
  frame[2] = 2;
  frame[3] = MSG_COMMAND;
  put16(frame + 4, c.node_id);
  put16(frame + 6, c.seq);
  put16(frame + 8, c.command_id);
  put16(frame + 10, c.duration_s);
  put16(frame + 12, c.power_limit_w);
  frame[14] = c.flags;
  compute_mac(frame, 15, frame + 15);
  put16(frame + 19, crc16(frame, 19));
  const size_t len = 21;
  Command got;
  const char* err = nullptr;
  TEST_ASSERT_TRUE(decode_command(frame, len, got, &err));
  return n.apply_command(got, now_ms, 90.0f, true);
}
}  // namespace

// Item 1: the gateway moves its seq forward legitimately (ACK_REFUSED_REPLAY for a
// frame it sent, or a restart skipping 512). Frames captured before the jump must
// still be refused, and the node must accept the new, higher seqs.
void test_old_seq_refused_after_gateway_seq_jump() {
  NodeController n(101, 70.0f, 76.8f);
  n.begin(0, 90.0f, false);
  const Command old_discharge = cmd(100, 1, C_DISCHARGE);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, old_discharge));
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(101, 2, C_CANCEL)));
  // Gateway seq jumps by 2 * 256 + 1.
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(101 + 513, 3, C_CANCEL)));
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, old_discharge));
  TEST_ASSERT_FALSE(n.relay_on());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(101, 2, C_CANCEL)));
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(101 + 514, 4, C_DISCHARGE)));
  TEST_ASSERT_TRUE(n.relay_on());
  // A replay of the jump frame itself is refused too.
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(101 + 513, 3, C_CANCEL)));
  TEST_ASSERT_TRUE(n.relay_on());
}

void test_restored_floor_refuses_old_and_accepts_newer() {
  NodeController n(101, 70.0f, 76.8f);
  n.begin(0, 90.0f, false);
  n.restore_seq_floor(1000 + 256);
  TEST_ASSERT_FALSE(n.awaiting_sync());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(1000, 55, C_DISCHARGE)));
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(1300, 57, C_DISCHARGE)));
}

// Item 6: no saved floor. The first fresh command only sets the window: a discharge
// is refused (so a single captured discharge replayed after a reboot does nothing),
// and the gateway's next frame is accepted.
void test_fresh_start_refuses_first_discharge() {
  NodeController n(101, 70.0f, 76.8f);
  n.begin(0, 90.0f, false);
  n.require_fresh_start();
  TEST_ASSERT_TRUE(n.awaiting_sync());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(1000, 55, C_DISCHARGE)));
  TEST_ASSERT_FALSE(n.relay_on());
  TEST_ASSERT_FALSE(n.awaiting_sync());
  TEST_ASSERT_TRUE(n.has_seq());
  TEST_ASSERT_EQUAL_UINT16(1000, n.highest_seq());
  // The same frame again is now an ordinary replay.
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(1000, 55, C_DISCHARGE)));
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(1001, 56, C_DISCHARGE)));
  TEST_ASSERT_TRUE(n.relay_on());
}

void test_fresh_start_cancel_syncs_then_discharge_accepted() {
  NodeController n(101, 70.0f, 76.8f);
  n.begin(0, 90.0f, false);
  n.require_fresh_start();
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(20, 1, C_CANCEL)));
  TEST_ASSERT_FALSE(n.awaiting_sync());
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(21, 2, C_DISCHARGE)));
  TEST_ASSERT_TRUE(n.relay_on());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, deliver(n, cmd(20, 1, C_CANCEL)));
  TEST_ASSERT_TRUE(n.relay_on());
}

void test_restored_floor_clears_fresh_start() {
  NodeController n(101, 70.0f, 76.8f);
  n.begin(0, 90.0f, false);
  n.require_fresh_start();
  n.restore_seq_floor(300);
  TEST_ASSERT_FALSE(n.awaiting_sync());
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, deliver(n, cmd(301, 9, C_DISCHARGE)));
}

void test_dev_key_is_detected() {
  TEST_ASSERT_TRUE(set_key_hex(SAANJH_LORA_KEY_HEX));
  TEST_ASSERT_TRUE(key_is_dev_key());
  TEST_ASSERT_TRUE(set_key_hex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"));
  TEST_ASSERT_FALSE(key_is_dev_key());
  TEST_ASSERT_TRUE(set_key_hex(SAANJH_LORA_KEY_HEX));
}
