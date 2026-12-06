// Battery-temperature discharge interlock (NodeController + BatteryTempInterlock).
#include <math.h>

#include <unity.h>

#include "config.h"
#include "node_controller.h"

using namespace saanjh;

namespace {
Command discharge(uint16_t command_id, uint16_t duration_s = 600) {
  Command cmd{};
  cmd.node_id = 101;
  cmd.seq = command_id;
  cmd.command_id = command_id;
  cmd.duration_s = duration_s;
  cmd.power_limit_w = 300;
  cmd.flags = C_DISCHARGE;
  return cmd;
}

NodeController fresh() {
  NodeController c(101, 70.0f, 100.0f);
  c.begin(0, 90.0f, false);
  return c;
}
}  // namespace

void test_temp_defaults_match_config() {
  const BatteryTempInterlock t;
  TEST_ASSERT_EQUAL_FLOAT(-10.0f, t.min_c());
  TEST_ASSERT_EQUAL_FLOAT(55.0f, t.max_c());
  TEST_ASSERT_EQUAL_FLOAT(3.0f, t.hyst_c());
}

void test_temp_in_band_accepts() {
  NodeController c = fresh();
  c.set_battery_temp(true, 25.0f);
  TEST_ASSERT_FALSE(c.temp_blocked());
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(discharge(1), 0, 90.0f, true));
  TEST_ASSERT_TRUE(c.relay_on());
  // Band edges are inside the band.
  c.set_battery_temp(true, 55.0f);
  TEST_ASSERT_FALSE(c.temp_blocked());
  c.set_battery_temp(true, -10.0f);
  TEST_ASSERT_FALSE(c.temp_blocked());
  TEST_ASSERT_EQUAL(ControllerEvent::None, c.tick(1000, 90.0f, true));
  TEST_ASSERT_TRUE(c.relay_on());
}

void test_temp_hot_refuses_like_reserve() {
  NodeController c = fresh();
  c.set_battery_temp(true, 55.5f);
  TEST_ASSERT_TRUE(c.temp_blocked());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE,
                          c.apply_command(discharge(1), 0, 90.0f, true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_temp_cold_refuses_like_reserve() {
  NodeController c = fresh();
  c.set_battery_temp(true, -10.5f);
  TEST_ASSERT_TRUE(c.temp_blocked());
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE,
                          c.apply_command(discharge(1), 0, 90.0f, true));
  TEST_ASSERT_FALSE(c.relay_on());
}

void test_temp_hysteresis() {
  BatteryTempInterlock t;  // -10..55, 3 C
  TEST_ASSERT_TRUE(t.update(true, 56.0f));
  TEST_ASSERT_TRUE(t.update(true, 54.0f));   // back in band, not past hysteresis
  TEST_ASSERT_TRUE(t.update(true, 52.1f));
  TEST_ASSERT_FALSE(t.update(true, 52.0f));  // max - hyst clears
  TEST_ASSERT_FALSE(t.update(true, 54.9f));  // in band again: stays clear

  TEST_ASSERT_TRUE(t.update(true, -11.0f));
  TEST_ASSERT_TRUE(t.update(true, -9.0f));
  TEST_ASSERT_TRUE(t.update(true, -7.1f));
  TEST_ASSERT_FALSE(t.update(true, -7.0f));  // min + hyst clears
}

void test_temp_hot_stops_running_discharge() {
  NodeController c = fresh();
  c.set_battery_temp(true, 40.0f);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(discharge(1), 0, 90.0f, true));
  TEST_ASSERT_EQUAL(ControllerEvent::None, c.tick(1000, 89.9f, true));
  c.set_battery_temp(true, 56.0f);
  TEST_ASSERT_EQUAL(ControllerEvent::TempStop, c.tick(2000, 89.8f, true));
  TEST_ASSERT_FALSE(c.relay_on());
  TEST_ASSERT_EQUAL_UINT32(0, c.deadline_ms());
  // A keepalive for the stopped command does not restart it.
  Command keep = discharge(1);
  keep.seq = 2;
  TEST_ASSERT_EQUAL_UINT8(ACK_DONE, c.apply_command(keep, 2500, 89.8f, true));
  TEST_ASSERT_FALSE(c.relay_on());
  // Cooled to 53 C: still inside the hysteresis band, a new command is refused.
  c.set_battery_temp(true, 53.0f);
  Command next = discharge(3);
  TEST_ASSERT_EQUAL_UINT8(ACK_REFUSED_RESERVE, c.apply_command(next, 3000, 89.8f, true));
  // 52 C clears the interlock: discharge allowed again.
  c.set_battery_temp(true, 52.0f);
  next = discharge(4);
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(next, 4000, 89.8f, true));
  TEST_ASSERT_TRUE(c.relay_on());
}

void test_temp_unknown_is_no_op() {
  // No reading ever: identical to a node without a temperature source.
  NodeController c = fresh();
  c.set_battery_temp(false, 99.0f);  // invalid readings carry no value
  TEST_ASSERT_FALSE(c.temp_blocked());
  TEST_ASSERT_FALSE(c.temp_interlock().has_reading());
  TEST_ASSERT_EQUAL_UINT8(ACK_ACCEPTED, c.apply_command(discharge(1), 0, 90.0f, true));
  TEST_ASSERT_EQUAL(ControllerEvent::None, c.tick(1000, 89.9f, true));
  TEST_ASSERT_TRUE(c.relay_on());
  // The reserve still applies as before.
  TEST_ASSERT_EQUAL(ControllerEvent::ReserveStop, c.tick(2000, 70.0f, true));
  // NaN is not a reading either.
  BatteryTempInterlock t;
  TEST_ASSERT_FALSE(t.update(true, NAN));
  TEST_ASSERT_FALSE(t.has_reading());
}

void test_temp_lost_reading_holds_block() {
  BatteryTempInterlock t;
  TEST_ASSERT_TRUE(t.update(true, 60.0f));
  TEST_ASSERT_TRUE(t.update(false, 0.0f));  // probe dropped out while hot: still blocked
  TEST_ASSERT_FALSE(t.has_reading());
  TEST_ASSERT_FALSE(t.update(true, 30.0f));
  TEST_ASSERT_FALSE(t.update(false, 0.0f));  // dropped out while fine: still allowed
}
