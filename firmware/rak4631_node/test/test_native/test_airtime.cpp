// LoRa time on air (Semtech formula) and the duty-cycle limiter. The same golden
// values are asserted by tests/test_gateway_airtime.py against gateway/airtime.py.
#include <unity.h>

#include "config.h"
#include "saanjh_protocol.h"

using namespace saanjh;

void test_airtime_matches_semtech_reference_values() {
  // Reference points (Semtech LoRa calculator / TTN airtime tables).
  TEST_ASSERT_EQUAL_UINT32(41216, lora_airtime_us(10, 7, 125.0f, 1, 8));
  TEST_ASSERT_EQUAL_UINT32(2465792, lora_airtime_us(51, 12, 125.0f, 1, 8));  // LDRO on
  // SAANJH frames at SF9 / 125 kHz / CR 4/5 / preamble 8, CRC on, explicit header.
  TEST_ASSERT_EQUAL_UINT32(23, TELEMETRY_FRAME_LEN);
  TEST_ASSERT_EQUAL_UINT32(21, COMMAND_FRAME_LEN);
  TEST_ASSERT_EQUAL_UINT32(18, ACK_FRAME_LEN);
  TEST_ASSERT_EQUAL_UINT32(205824, lora_airtime_us(TELEMETRY_FRAME_LEN, 9, 125.0f, 1, 8));
  TEST_ASSERT_EQUAL_UINT32(185344, lora_airtime_us(COMMAND_FRAME_LEN, 9, 125.0f, 1, 8));
  TEST_ASSERT_EQUAL_UINT32(185344, lora_airtime_us(ACK_FRAME_LEN, 9, 125.0f, 1, 8));
}

void test_default_traffic_is_inside_one_percent() {
  const double tel = lora_airtime_us(TELEMETRY_FRAME_LEN, SAANJH_RADIO_SF,
                                     SAANJH_RADIO_BW_KHZ, SAANJH_RADIO_CR - 4,
                                     SAANJH_RADIO_PREAMBLE) / 1000.0;
  const double ack = lora_airtime_us(ACK_FRAME_LEN, SAANJH_RADIO_SF, SAANJH_RADIO_BW_KHZ,
                                     SAANJH_RADIO_CR - 4, SAANJH_RADIO_PREAMBLE) / 1000.0;
  // Worst case: discharging all hour with a keepalive (and its ACK) every 45 s.
  const double pct = 100.0 * (tel / SAANJH_TELEMETRY_MS + ack / 45000.0);
  TEST_ASSERT_TRUE(pct < SAANJH_DUTY_CYCLE_PCT);
  TEST_ASSERT_TRUE(SAANJH_DUTY_CYCLE_PCT < 1.0f);
}

void test_duty_cycle_defers_when_over_budget() {
  DutyCycle d(1.0f, 500.0f);       // 1 %, 500 ms burst
  d.begin(0);
  TEST_ASSERT_TRUE(d.can_send(0, 200.0f));
  d.record(0, 200.0f);
  d.record(0, 200.0f);
  TEST_ASSERT_FALSE(d.can_send(0, 200.0f));    // 100 ms left
  TEST_ASSERT_TRUE(d.can_send(10000, 200.0f));  // +100 ms after 10 s at 1 %
  // Urgent frames take the credit negative; non-urgent traffic waits for the debt.
  d.record(10000, 200.0f);
  d.record(10000, 200.0f);
  d.record(10000, 200.0f);
  TEST_ASSERT_TRUE(d.credit_ms() < 0.0f);
  TEST_ASSERT_FALSE(d.can_send(20000, 200.0f));
  TEST_ASSERT_TRUE(d.can_send(70000, 200.0f));
}

void test_duty_cycle_hour_stays_under_limit() {
  // Periodic telemetry every 60 s plus an ACK every 45 s, sent only when allowed
  // (telemetry) or always (ACK): airtime in any hour stays under 1 %.
  DutyCycle d(SAANJH_DUTY_CYCLE_PCT, SAANJH_DUTY_CAP_MS);
  d.begin(0);
  double used = 0;
  uint32_t next_tel = 0, next_ack = 0;
  for (uint32_t t = 0; t < 3600000UL; t += 100) {
    if (t >= next_ack) {
      d.record(t, 185.344f);
      used += 185.344;
      next_ack += 45000;
    }
    if (t >= next_tel) {
      if (d.can_send(t, 205.824f)) {
        d.record(t, 205.824f);
        used += 205.824;
        next_tel = t + SAANJH_TELEMETRY_MS;
      } else {
        next_tel = t + SAANJH_TELEMETRY_RETRY_MS;
      }
    }
  }
  TEST_ASSERT_TRUE(used < 36000.0);
}
