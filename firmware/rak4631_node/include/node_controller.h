#pragma once

#include <stdint.h>

#include "config.h"
#include "saanjh_protocol.h"

namespace saanjh {

enum class ControllerEvent : uint8_t {
  None = 0,
  Completed,
  ReserveStop,
  OptOut,
  FaultStop,        // sensor missing/implausible, or coulomb counter implausible
  GatewayTimeout,   // no authenticated gateway frame for SAANJH_GATEWAY_TIMEOUT_MS
  OverLimitStop,    // measured load above power_limit_w + margin for > hold time
  TempStop,         // battery temperature left the discharge band (reported ACK_DONE,
                    // like ReserveStop: the battery is unavailable, nothing is broken)
};

// Battery-temperature discharge interlock with hysteresis. Source-agnostic: the
// caller feeds whatever battery-temperature reading it has (bench1: the TMP117; a
// DS18B20 probe on the pack later) through update(). Pure, unit-tested natively.
//  * no valid reading ever seen: never blocks (a node without a temperature source
//    behaves exactly as before the interlock existed);
//  * valid reading outside [min_c, max_c]: blocks;
//  * blocked: clears only once a valid reading is inside [min_c + hyst, max_c - hyst];
//  * reading lost after one was seen: the last state is held (a sensor that drops out
//    while the pack is hot does not re-enable discharge).
class BatteryTempInterlock {
 public:
  BatteryTempInterlock(float min_c = SAANJH_BATT_DISCHARGE_MIN_C,
                       float max_c = SAANJH_BATT_DISCHARGE_MAX_C,
                       float hyst_c = SAANJH_BATT_TEMP_HYST_C)
      : min_c_(min_c), max_c_(max_c), hyst_c_(hyst_c) {}

  // Returns blocked().
  bool update(bool valid, float temp_c);
  void reset() { blocked_ = false; have_temp_ = false; }

  bool blocked() const { return blocked_; }
  bool has_reading() const { return have_temp_; }
  float last_temp_c() const { return last_c_; }
  float min_c() const { return min_c_; }
  float max_c() const { return max_c_; }
  float hyst_c() const { return hyst_c_; }

 private:
  float min_c_;
  float max_c_;
  float hyst_c_;
  bool blocked_ = false;
  bool have_temp_ = false;  // the latest update() carried a valid reading
  float last_c_ = 0.0f;
};

// Pure decision logic for one node: no Arduino, no radio, unit-tested natively.
//
// Safety rules (all enforced here, independent of the gateway):
//  * reserve: discharge only while the ESTIMATED SoC is above reserve_pct;
//  * consent: opted-out nodes never discharge;
//  * freshness: a command seq must pass a 64-entry anti-replay window;
//  * liveness: the relay opens if the gateway goes silent for the timeout;
//  * power: the relay moves the whole load, so it cannot throttle. If the measured
//    load stays above power_limit_w + max(margin_w, margin_pct) for longer than the
//    hold time, the node stops (ACK_ERROR) instead of exceeding what was budgeted;
//  * plausibility: SoC rising while discharging means the current sign or the sensor
//    is wrong; the node stops and latches a fault until reboot;
//  * battery temperature: outside the LiFePO4 discharge band (config.h, with
//    hysteresis) a discharge is refused with ACK_REFUSED_RESERVE and a running one
//    stops (TempStop -> ACK_DONE), exactly like the reserve. No new wire code: the
//    gateway already treats both as "battery not available now, nothing broken".
class NodeController {
 public:
  NodeController(uint16_t node_id, float reserve_pct, float capacity_wh);

  void begin(uint32_t now_ms, float soc_pct, bool opted_out);

  uint8_t apply_command(const Command& cmd, uint32_t now_ms, float soc_pct,
                        bool sensor_ok);

  // load_w < 0 means "no load measurement this pass" (over-limit check skipped).
  ControllerEvent tick(uint32_t now_ms, float soc_pct, bool sensor_ok,
                       float load_w = -1.0f);

  // Called for every authenticated, non-replayed frame from the gateway.
  void note_gateway_contact(uint32_t now_ms);

  // Battery temperature from whatever source the node has (see BatteryTempInterlock).
  // Never called => interlock inactive. Takes effect on the next apply_command/tick.
  void set_battery_temp(bool valid, float temp_c) { temp_.update(valid, temp_c); }
  bool temp_blocked() const { return temp_.blocked(); }
  const BatteryTempInterlock& temp_interlock() const { return temp_; }

  bool toggle_opt_out(uint32_t now_ms);
  bool set_opted_out(bool value, uint32_t now_ms);

  // Anti-replay window (same rule as gateway/protocol.py AntiReplayFilter).
  bool seq_is_fresh(uint16_t seq) const;
  // After a reboot: treat every seq at or before `floor` as already used.
  void restore_seq_floor(uint16_t floor);
  // Fresh-start handshake, for a boot with no saved floor (first boot, LittleFS
  // failure). The window is empty, so any captured frame would look fresh. Until one
  // authenticated, fresh command has set the window, a discharge is refused with
  // ACK_REFUSED_REPLAY (its seq still sets the window); a cancel is applied as usual.
  // The gateway sends a cancel when it first hears a node, so a real gateway never
  // loses a discharge to this. Residual gap (docs/SECURITY.md): an attacker holding
  // two captured frames can spend the first to set the window and replay the second.
  void require_fresh_start() { fresh_start_ = true; }
  bool awaiting_sync() const { return fresh_start_; }
  bool has_seq() const { return have_seq_; }
  uint16_t highest_seq() const { return last_seq_; }

  bool relay_on() const { return relay_on_; }
  bool opted_out() const { return opted_out_; }
  bool sensor_fault() const { return sensor_fault_; }
  bool reserve_ok(float soc_pct) const { return soc_pct > reserve_pct_ + 1e-4f; }
  bool over_limit(float load_w) const;
  uint16_t node_id() const { return node_id_; }
  uint16_t last_command_id() const { return last_command_id_; }
  uint16_t last_command_seq() const { return last_command_seq_; }
  uint32_t deadline_ms() const { return deadline_ms_; }
  uint16_t power_limit_w() const { return power_limit_w_; }
  float reserve_pct() const { return reserve_pct_; }

 private:
  void stop();
  bool accept_seq(uint16_t seq);

  uint16_t node_id_;
  float reserve_pct_;
  float capacity_wh_;
  bool relay_on_ = false;
  bool opted_out_ = false;
  bool sensor_fault_ = false;
  uint16_t last_command_id_ = 0;
  uint16_t last_command_seq_ = 0;
  uint16_t power_limit_w_ = 0;
  uint32_t deadline_ms_ = 0;
  uint32_t last_contact_ms_ = 0;
  bool over_active_ = false;
  uint32_t over_since_ms_ = 0;
  float soc_min_ = 0.0f;
  bool have_seq_ = false;
  bool fresh_start_ = false;
  uint16_t last_seq_ = 0;
  uint64_t seq_bitmap_ = 0;  // bit i set => (last_seq_ - i) already seen
  BatteryTempInterlock temp_;
};

}
