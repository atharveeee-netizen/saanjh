#include <unity.h>

#include "config.h"
#include "node_controller.h"

using namespace saanjh;

namespace {
Command discharge(uint16_t id, uint16_t command_id, uint16_t duration_s,
                  uint16_t power_w) {
  Command cmd{};
  cmd.node_id = id;
  cmd.seq = command_id;
  cmd.command_id = command_id;
  cmd.duration_s = duration_s;
  cmd.power_limit_w = power_w;
  cmd.flags = C_DISCHARGE;
  return cmd;
}
}

void test_accepts_above_reserve() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED,
                          c.apply_command(discharge(101, 1, 60, 300), 0, 90.0f,
                                          true));
  TEST_ASSERT_TRUE(c.relay_on());
  TEST_ASSERT_EQUAL_UINT32(60000, c.deadline_ms());
  TEST_ASSERT_EQUAL_UINT16(300, c.power_limit_w());
}

void test_refuses_exactly_at_reserve() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 70.0f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE,
                          c.apply_command(discharge(101, 1, 60, 300), 0, 70.0f,
                                          true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_refuses_below_reserve() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 69.9f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE,
                          c.apply_command(discharge(101, 1, 60, 300), 0, 69.9f,
                                          true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_refuses_opted_out_even_at_full_soc() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, true);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_OPT_OUT,
                          c.apply_command(discharge(101, 1, 60, 300), 0, 100.0f,
                                          true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_refuses_without_sensor() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_ERROR,
                          c.apply_command(discharge(101, 1, 60, 300), 0, 100.0f,
                                          false));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_wrong_node_ignored() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_ERROR,
                          c.apply_command(discharge(102, 1, 60, 300), 0, 100.0f,
                                          true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_cancel_opens_relay() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 1, 60, 300), 0, 100.0f, true);
  Command cancel{};
  cancel.node_id = 101;
  cancel.seq = 2;
  cancel.command_id = 2;
  cancel.flags = C_CANCEL;
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(cancel, 1000, 100.0f, true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_duplicate_does_not_extend_deadline() {
  // A keepalive re-sends the same command_id with a fresh seq.
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 7, 60, 300), 0, 100.0f, true);
  Command again = discharge(101, 7, 600, 300);
  again.seq = 8;
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(again, 30000, 100.0f, true));
  TEST_ASSERT_EQUAL_UINT32(60000, c.deadline_ms());
}

void test_expiry_stops_and_reports_completed() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 1, 60, 300), 0, 100.0f, true);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(59999, 100.0f, true)));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::Completed),
                    static_cast<int>(c.tick(60000, 100.0f, true)));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_reserve_stop_during_tick() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 90.0f, true);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::ReserveStop),
                    static_cast<int>(c.tick(1000, 70.0f, true)));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_fault_stop_during_tick() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 90.0f, true);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::FaultStop),
                    static_cast<int>(c.tick(1000, 90.0f, false)));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_opt_out_stops_immediately() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 90.0f, true);
  TEST_ASSERT_TRUE(c.toggle_opt_out(1000));
  TEST_ASSERT_TRUE(c.opted_out());
  TEST_ASSERT_FALSE(c.relay_on());
  TEST_ASSERT_FALSE(c.toggle_opt_out(2000));
  TEST_ASSERT_FALSE(c.opted_out());
}

void test_duration_is_clamped() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 1, 7200, 300), 0, 100.0f, true);
  TEST_ASSERT_EQUAL_UINT32(
      static_cast<uint32_t>(SAANJH_COMMAND_MAX_DURATION_S) * 1000UL,
      c.deadline_ms());
}

void test_reserve_ok_boundary() {
  NodeController c(101, 70.0f, 100.0f);
  TEST_ASSERT_FALSE(c.reserve_ok(70.0f));
  TEST_ASSERT_TRUE(c.reserve_ok(70.001f));
}

// ---- FW-05: anti-replay window -------------------------------------------------

void test_replayed_seq_refused() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED,
                          c.apply_command(discharge(101, 5, 60, 300), 0, 100.0f, true));
  Command cancel{};
  cancel.node_id = 101;
  cancel.seq = 6;
  cancel.command_id = 6;
  cancel.flags = C_CANCEL;
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(cancel, 1000, 100.0f, true));
  TEST_ASSERT_FALSE(c.relay_on());
  // The captured discharge frame (seq 5) replayed later is refused, relay stays off.
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY,
                          c.apply_command(discharge(101, 5, 60, 300), 900000, 100.0f,
                                          true));
  TEST_ASSERT_FALSE(c.relay_on());
  // Same for a replayed cancel.
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY, c.apply_command(cancel, 900000, 100.0f, true));
}

void test_replay_window_allows_reorder_but_not_old() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  TEST_ASSERT_TRUE(c.seq_is_fresh(100));
  c.apply_command(discharge(101, 100, 60, 300), 0, 100.0f, true);
  TEST_ASSERT_FALSE(c.seq_is_fresh(100));
  TEST_ASSERT_TRUE(c.seq_is_fresh(99));      // late but inside the window, unseen
  TEST_ASSERT_TRUE(c.seq_is_fresh(101));
  TEST_ASSERT_FALSE(c.seq_is_fresh(36));     // 64 behind: outside the window
  c.apply_command(discharge(101, 99, 60, 300), 0, 100.0f, true);
  TEST_ASSERT_FALSE(c.seq_is_fresh(99));
}

void test_replay_window_wraps() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 65535, 60, 300), 0, 100.0f, true);
  TEST_ASSERT_TRUE(c.seq_is_fresh(1));
  TEST_ASSERT_FALSE(c.seq_is_fresh(65535));
}

void test_restored_seq_floor_blocks_old_frames_after_reboot() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.restore_seq_floor(500);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY,
                          c.apply_command(discharge(101, 450, 60, 300), 0, 100.0f, true));
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_REPLAY,
                          c.apply_command(discharge(101, 500, 60, 300), 0, 100.0f, true));
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED,
                          c.apply_command(discharge(101, 501, 60, 300), 0, 100.0f, true));
}

void test_keepalive_does_not_restart_finished_command() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 100.0f, false);
  c.apply_command(discharge(101, 1, 60, 300), 0, 100.0f, true);
  c.tick(60000, 100.0f, true);
  TEST_ASSERT_FALSE(c.relay_on());
  Command ka = discharge(101, 1, 60, 300);
  ka.seq = 2;
  TEST_ASSERT_EQUAL_UINT8(ACK_DONE, c.apply_command(ka, 61000, 100.0f, true));
  TEST_ASSERT_FALSE(c.relay_on());
}

// ---- FW-03: gateway heartbeat --------------------------------------------------

void test_gateway_timeout_stops_discharge() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 3600, 300), 0, 90.0f, true);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(SAANJH_GATEWAY_TIMEOUT_MS - 1, 90.0f, true)));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::GatewayTimeout),
                    static_cast<int>(c.tick(SAANJH_GATEWAY_TIMEOUT_MS, 90.0f, true)));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_gateway_contact_keeps_discharge_alive() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 3600, 300), 0, 90.0f, true);
  c.note_gateway_contact(100000);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(200000, 90.0f, true)));
  // A keepalive (same id, new seq) also counts as contact.
  Command ka = discharge(101, 1, 3600, 300);
  ka.seq = 2;
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(ka, 210000, 90.0f, true));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(210000 + SAANJH_GATEWAY_TIMEOUT_MS - 1, 90.0f,
                                            true)));
  TEST_ASSERT_TRUE(c.relay_on());
}

void test_replayed_frame_is_not_gateway_contact() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 3600, 300), 0, 90.0f, true);
  c.apply_command(discharge(101, 1, 3600, 300), 100000, 90.0f, true);  // replay
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::GatewayTimeout),
                    static_cast<int>(c.tick(SAANJH_GATEWAY_TIMEOUT_MS, 90.0f, true)));
}

// ---- GW-05: power_limit_w is enforced -------------------------------------------

void test_over_limit_stops_after_hold() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 90.0f, true);
  // 300 W limit -> margin max(50 W, 60 W) -> stop above 360 W for > 5 s.
  TEST_ASSERT_FALSE(c.over_limit(360.0f));
  TEST_ASSERT_TRUE(c.over_limit(361.0f));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(1000, 90.0f, true, 500.0f)));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(6000, 90.0f, true, 500.0f)));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::OverLimitStop),
                    static_cast<int>(c.tick(6001, 90.0f, true, 500.0f)));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_over_limit_transient_tolerated() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 90.0f, true);
  c.tick(1000, 90.0f, true, 900.0f);  // motor inrush
  c.tick(4000, 90.0f, true, 310.0f);  // back under the limit: timer resets
  c.tick(8000, 90.0f, true, 900.0f);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(12000, 90.0f, true, 900.0f)));
  TEST_ASSERT_TRUE(c.relay_on());
}

// ---- FW-04: coulomb-counter plausibility ----------------------------------------

void test_soc_rising_while_discharging_is_fault() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 80.0f, false);
  c.apply_command(discharge(101, 1, 600, 300), 0, 80.0f, true);
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(1000, 79.0f, true)));
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::None),
                    static_cast<int>(c.tick(2000, 79.5f, true)));  // within noise
  TEST_ASSERT_EQUAL(static_cast<int>(ControllerEvent::FaultStop),
                    static_cast<int>(c.tick(3000, 80.5f, true)));
  TEST_ASSERT_FALSE(c.relay_on());
  TEST_ASSERT_TRUE(c.sensor_fault());
  // Latched: further discharge is refused until reboot (begin()).
  TEST_ASSERT_EQUAL_UINT8(ACK_ERROR,
                          c.apply_command(discharge(101, 2, 600, 300), 4000, 90.0f, true));
}
