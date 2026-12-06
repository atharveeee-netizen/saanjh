#include "node_controller.h"

namespace saanjh {

bool BatteryTempInterlock::update(bool valid, float temp_c) {
  have_temp_ = valid && temp_c == temp_c;  // NaN is not a reading
  if (!have_temp_) {
    return blocked_;  // unknown: hold (never blocks if no reading was ever seen)
  }
  last_c_ = temp_c;
  if (blocked_) {
    if (temp_c >= min_c_ + hyst_c_ && temp_c <= max_c_ - hyst_c_) blocked_ = false;
  } else {
    if (temp_c < min_c_ || temp_c > max_c_) blocked_ = true;
  }
  return blocked_;
}

NodeController::NodeController(uint16_t node_id, float reserve_pct,
                               float capacity_wh)
    : node_id_(node_id),
      reserve_pct_(reserve_pct),
      capacity_wh_(capacity_wh) {}

void NodeController::begin(uint32_t now_ms, float soc_pct, bool opted_out) {
  relay_on_ = false;
  opted_out_ = opted_out;
  sensor_fault_ = false;
  last_command_id_ = 0;
  last_command_seq_ = 0;
  power_limit_w_ = 0;
  deadline_ms_ = 0;
  last_contact_ms_ = now_ms;
  over_active_ = false;
  soc_min_ = soc_pct;
  have_seq_ = false;
  fresh_start_ = false;
  last_seq_ = 0;
  seq_bitmap_ = 0;
}

void NodeController::stop() {
  relay_on_ = false;
  power_limit_w_ = 0;
  deadline_ms_ = 0;
  over_active_ = false;
}

bool NodeController::seq_is_fresh(uint16_t seq) const {
  if (!have_seq_) return true;
  const uint16_t diff = static_cast<uint16_t>(seq - last_seq_);
  if (diff == 0) return false;
  if (diff < 0x8000) return true;
  const uint16_t back = static_cast<uint16_t>(last_seq_ - seq);
  if (back >= SAANJH_REPLAY_WINDOW) return false;
  return ((seq_bitmap_ >> back) & 1ULL) == 0;
}

bool NodeController::accept_seq(uint16_t seq) {
  if (!seq_is_fresh(seq)) return false;
  if (!have_seq_) {
    have_seq_ = true;
    last_seq_ = seq;
    seq_bitmap_ = 1ULL;
    return true;
  }
  const uint16_t diff = static_cast<uint16_t>(seq - last_seq_);
  if (diff < 0x8000) {
    seq_bitmap_ = diff < SAANJH_REPLAY_WINDOW ? ((seq_bitmap_ << diff) | 1ULL) : 1ULL;
    last_seq_ = seq;
  } else {
    seq_bitmap_ |= 1ULL << static_cast<uint16_t>(last_seq_ - seq);
  }
  return true;
}

void NodeController::restore_seq_floor(uint16_t floor) {
  have_seq_ = true;
  fresh_start_ = false;
  last_seq_ = floor;
  seq_bitmap_ = ~0ULL;
}

void NodeController::note_gateway_contact(uint32_t now_ms) {
  last_contact_ms_ = now_ms;
}

bool NodeController::over_limit(float load_w) const {
  if (load_w < 0.0f || power_limit_w_ == 0) return false;
  const float limit = static_cast<float>(power_limit_w_);
  float margin = limit * SAANJH_OVER_LIMIT_MARGIN_PCT / 100.0f;
  if (margin < SAANJH_OVER_LIMIT_MARGIN_W) margin = SAANJH_OVER_LIMIT_MARGIN_W;
  return load_w > limit + margin;
}

uint8_t NodeController::apply_command(const Command& cmd, uint32_t now_ms,
                                      float soc_pct, bool sensor_ok) {
  if (cmd.node_id != node_id_) {
    return ACK_ERROR;
  }
  if (!accept_seq(cmd.seq)) {
    return ACK_REFUSED_REPLAY;
  }
  if (fresh_start_) {
    fresh_start_ = false;
    if (!cmd.cancel()) {
      return ACK_REFUSED_REPLAY;
    }
  }
  note_gateway_contact(now_ms);

  if (cmd.cancel()) {
    stop();
    last_command_id_ = cmd.command_id;
    last_command_seq_ = cmd.seq;
    return ACK_ACCEPTED;
  }

  if (!cmd.discharge()) {
    return ACK_ERROR;
  }
  if (last_command_id_ != 0 && cmd.command_id == last_command_id_) {
    // Keepalive / duplicate: never extends the deadline and never restarts a
    // command that has already stopped.
    return relay_on_ ? ACK_ACCEPTED : ACK_DONE;
  }
  if (opted_out_) {
    return ACK_REFUSED_OPT_OUT;
  }
  if (!sensor_ok || sensor_fault_) {
    return ACK_ERROR;
  }
  if (!reserve_ok(soc_pct)) {
    return ACK_REFUSED_RESERVE;
  }
  if (temp_.blocked()) {
    // Battery outside its discharge temperature band: same answer as the reserve
    // (not available now, retry later). See node_controller.h for why no new code.
    return ACK_REFUSED_RESERVE;
  }
  if (cmd.duration_s == 0 || cmd.power_limit_w == 0) {
    return ACK_ERROR;
  }

  uint16_t duration = cmd.duration_s;
  if (duration > SAANJH_COMMAND_MAX_DURATION_S) {
    duration = SAANJH_COMMAND_MAX_DURATION_S;
  }
  relay_on_ = true;
  power_limit_w_ = cmd.power_limit_w;
  last_command_id_ = cmd.command_id;
  last_command_seq_ = cmd.seq;
  deadline_ms_ = now_ms + static_cast<uint32_t>(duration) * 1000UL;
  over_active_ = false;
  soc_min_ = soc_pct;
  return ACK_ACCEPTED;
}

ControllerEvent NodeController::tick(uint32_t now_ms, float soc_pct,
                                     bool sensor_ok, float load_w) {
  if (!relay_on_) {
    return ControllerEvent::None;
  }
  if (!sensor_ok) {
    stop();
    return ControllerEvent::FaultStop;
  }
  // Coulomb-counter sanity: while discharging the estimate can only fall (the OCV
  // rest correction is disabled under load). A rise means the current sign or the
  // sensor is wrong, so the reserve check cannot be trusted: stop and latch.
  if (soc_pct > soc_min_ + SAANJH_SOC_RISE_FAULT_PCT) {
    sensor_fault_ = true;
    stop();
    return ControllerEvent::FaultStop;
  }
  if (soc_pct < soc_min_) soc_min_ = soc_pct;
  if (!reserve_ok(soc_pct)) {
    stop();
    return ControllerEvent::ReserveStop;
  }
  if (temp_.blocked()) {
    stop();
    return ControllerEvent::TempStop;
  }
  if (now_ms - last_contact_ms_ >= SAANJH_GATEWAY_TIMEOUT_MS) {
    stop();
    return ControllerEvent::GatewayTimeout;
  }
  if (over_limit(load_w)) {
    if (!over_active_) {
      over_active_ = true;
      over_since_ms_ = now_ms;
    } else if (now_ms - over_since_ms_ > SAANJH_OVER_LIMIT_HOLD_MS) {
      stop();
      return ControllerEvent::OverLimitStop;
    }
  } else {
    over_active_ = false;
  }
  if (static_cast<int32_t>(now_ms - deadline_ms_) >= 0) {
    stop();
    return ControllerEvent::Completed;
  }
  return ControllerEvent::None;
}

bool NodeController::set_opted_out(bool value, uint32_t now_ms) {
  (void)now_ms;
  if (value == opted_out_) {
    return false;
  }
  opted_out_ = value;
  if (value) {
    stop();
  }
  return true;
}

bool NodeController::toggle_opt_out(uint32_t now_ms) {
  set_opted_out(!opted_out_, now_ms);
  return opted_out_;
}

}
