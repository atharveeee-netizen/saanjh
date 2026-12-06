#include <unity.h>

void use_dev_key();

void test_crc16_check_value();
void test_golden_telemetry_frame();
void test_golden_command_frame_decodes();
void test_golden_ack_frame();
void test_bad_crc_rejected();
void test_bad_magic_rejected();
void test_short_frame_rejected();
void test_wrong_type_rejected();
void test_cancel_flag_decodes();
void test_encoder_rejects_small_buffer();
void test_encoder_rejects_node_zero();
void test_status_names();
void test_forged_payload_rejected_by_mac();
void test_wrong_key_rejected();
void test_v1_frame_rejected();
void test_no_key_fails_closed();

void test_sha256_abc();
void test_sha256_two_blocks();
void test_hmac_rfc4231_case1();
void test_hmac_rfc4231_case2();
void test_hmac_rfc4231_case6_long_key();
void test_ct_equal();

void test_accepts_above_reserve();
void test_refuses_exactly_at_reserve();
void test_refuses_below_reserve();
void test_refuses_opted_out_even_at_full_soc();
void test_refuses_without_sensor();
void test_wrong_node_ignored();
void test_cancel_opens_relay();
void test_duplicate_does_not_extend_deadline();
void test_expiry_stops_and_reports_completed();
void test_reserve_stop_during_tick();
void test_fault_stop_during_tick();
void test_opt_out_stops_immediately();
void test_duration_is_clamped();
void test_reserve_ok_boundary();
void test_replayed_seq_refused();
void test_replay_window_allows_reorder_but_not_old();
void test_replay_window_wraps();
void test_restored_seq_floor_blocks_old_frames_after_reboot();
void test_keepalive_does_not_restart_finished_command();
void test_gateway_timeout_stops_discharge();
void test_gateway_contact_keeps_discharge_alive();
void test_replayed_frame_is_not_gateway_contact();
void test_over_limit_stops_after_hold();
void test_over_limit_transient_tolerated();
void test_soc_rising_while_discharging_is_fault();
void test_old_seq_refused_after_gateway_seq_jump();
void test_restored_floor_refuses_old_and_accepts_newer();
void test_fresh_start_refuses_first_discharge();
void test_fresh_start_cancel_syncs_then_discharge_accepted();
void test_restored_floor_clears_fresh_start();
void test_dev_key_is_detected();
void test_airtime_matches_semtech_reference_values();
void test_default_traffic_is_inside_one_percent();
void test_duty_cycle_defers_when_over_budget();
void test_duty_cycle_hour_stays_under_limit();

void test_ocv_curve_endpoints();
void test_ocv_curve_is_monotonic();
void test_boot_from_ocv();
void test_low_voltage_is_implausible();
void test_coulomb_counting_discharge();
void test_coulomb_counting_charge();
void test_rest_correction_moves_towards_ocv();
void test_soc_is_clamped();

void test_bench_injected_soc_set_clamps();
void test_bench_injected_soc_drains_only_with_relay_on();
void test_bench_injected_soc_rate_validation();
void test_bench_injected_soc_never_negative();
void test_bench_led_mode_mapping();
void test_bench_led_pins();
void test_bench_parse_hex_frame();
void test_bench_parse_commands();
void test_bench_line_assembler();
void test_bench_tmp117_conversion();
void test_bench_node_accepts_signed_command_and_marks_injected();
void test_bench_node_replay_and_forgery_refused();
void test_bench_node_reserve_stop_live();
void test_bench_node_opt_out_refuses();
void test_bench_node_heartbeat_fallback();
void test_bench_node_soc_raise_refused_while_discharging();
void test_bench_node_every_log_line_shows_injected_soc();
void test_bench_node_temp_interlock_live();
void test_bench_node_sensors_command();

void test_temp_defaults_match_config();
void test_temp_in_band_accepts();
void test_temp_hot_refuses_like_reserve();
void test_temp_cold_refuses_like_reserve();
void test_temp_hysteresis();
void test_temp_hot_stops_running_discharge();
void test_temp_unknown_is_no_op();
void test_temp_lost_reading_holds_block();

void test_scan_id_decoders();
void test_scan_full_wired_kit();
void test_scan_empty_bus_and_wrong_ids();

// Every test starts with the public development key loaded (config.h default).
extern "C" void setUp(void) { use_dev_key(); }
extern "C" void tearDown(void) {}

int main(int, char**) {
  UNITY_BEGIN();

  RUN_TEST(test_crc16_check_value);
  RUN_TEST(test_golden_telemetry_frame);
  RUN_TEST(test_golden_command_frame_decodes);
  RUN_TEST(test_golden_ack_frame);
  RUN_TEST(test_bad_crc_rejected);
  RUN_TEST(test_bad_magic_rejected);
  RUN_TEST(test_short_frame_rejected);
  RUN_TEST(test_wrong_type_rejected);
  RUN_TEST(test_cancel_flag_decodes);
  RUN_TEST(test_encoder_rejects_small_buffer);
  RUN_TEST(test_encoder_rejects_node_zero);
  RUN_TEST(test_status_names);
  RUN_TEST(test_forged_payload_rejected_by_mac);
  RUN_TEST(test_wrong_key_rejected);
  RUN_TEST(test_v1_frame_rejected);
  RUN_TEST(test_no_key_fails_closed);

  RUN_TEST(test_sha256_abc);
  RUN_TEST(test_sha256_two_blocks);
  RUN_TEST(test_hmac_rfc4231_case1);
  RUN_TEST(test_hmac_rfc4231_case2);
  RUN_TEST(test_hmac_rfc4231_case6_long_key);
  RUN_TEST(test_ct_equal);

  RUN_TEST(test_accepts_above_reserve);
  RUN_TEST(test_refuses_exactly_at_reserve);
  RUN_TEST(test_refuses_below_reserve);
  RUN_TEST(test_refuses_opted_out_even_at_full_soc);
  RUN_TEST(test_refuses_without_sensor);
  RUN_TEST(test_wrong_node_ignored);
  RUN_TEST(test_cancel_opens_relay);
  RUN_TEST(test_duplicate_does_not_extend_deadline);
  RUN_TEST(test_expiry_stops_and_reports_completed);
  RUN_TEST(test_reserve_stop_during_tick);
  RUN_TEST(test_fault_stop_during_tick);
  RUN_TEST(test_opt_out_stops_immediately);
  RUN_TEST(test_duration_is_clamped);
  RUN_TEST(test_reserve_ok_boundary);
  RUN_TEST(test_replayed_seq_refused);
  RUN_TEST(test_replay_window_allows_reorder_but_not_old);
  RUN_TEST(test_replay_window_wraps);
  RUN_TEST(test_restored_seq_floor_blocks_old_frames_after_reboot);
  RUN_TEST(test_keepalive_does_not_restart_finished_command);
  RUN_TEST(test_gateway_timeout_stops_discharge);
  RUN_TEST(test_gateway_contact_keeps_discharge_alive);
  RUN_TEST(test_replayed_frame_is_not_gateway_contact);
  RUN_TEST(test_over_limit_stops_after_hold);
  RUN_TEST(test_over_limit_transient_tolerated);
  RUN_TEST(test_soc_rising_while_discharging_is_fault);
  RUN_TEST(test_old_seq_refused_after_gateway_seq_jump);
  RUN_TEST(test_restored_floor_refuses_old_and_accepts_newer);
  RUN_TEST(test_fresh_start_refuses_first_discharge);
  RUN_TEST(test_fresh_start_cancel_syncs_then_discharge_accepted);
  RUN_TEST(test_restored_floor_clears_fresh_start);
  RUN_TEST(test_dev_key_is_detected);
  RUN_TEST(test_airtime_matches_semtech_reference_values);
  RUN_TEST(test_default_traffic_is_inside_one_percent);
  RUN_TEST(test_duty_cycle_defers_when_over_budget);
  RUN_TEST(test_duty_cycle_hour_stays_under_limit);

  RUN_TEST(test_ocv_curve_endpoints);
  RUN_TEST(test_ocv_curve_is_monotonic);
  RUN_TEST(test_boot_from_ocv);
  RUN_TEST(test_low_voltage_is_implausible);
  RUN_TEST(test_coulomb_counting_discharge);
  RUN_TEST(test_coulomb_counting_charge);
  RUN_TEST(test_rest_correction_moves_towards_ocv);
  RUN_TEST(test_soc_is_clamped);

  RUN_TEST(test_bench_injected_soc_set_clamps);
  RUN_TEST(test_bench_injected_soc_drains_only_with_relay_on);
  RUN_TEST(test_bench_injected_soc_rate_validation);
  RUN_TEST(test_bench_injected_soc_never_negative);
  RUN_TEST(test_bench_led_mode_mapping);
  RUN_TEST(test_bench_led_pins);
  RUN_TEST(test_bench_parse_hex_frame);
  RUN_TEST(test_bench_parse_commands);
  RUN_TEST(test_bench_line_assembler);
  RUN_TEST(test_bench_tmp117_conversion);
  RUN_TEST(test_bench_node_accepts_signed_command_and_marks_injected);
  RUN_TEST(test_bench_node_replay_and_forgery_refused);
  RUN_TEST(test_bench_node_reserve_stop_live);
  RUN_TEST(test_bench_node_opt_out_refuses);
  RUN_TEST(test_bench_node_heartbeat_fallback);
  RUN_TEST(test_bench_node_soc_raise_refused_while_discharging);
  RUN_TEST(test_bench_node_every_log_line_shows_injected_soc);
  RUN_TEST(test_bench_node_temp_interlock_live);
  RUN_TEST(test_bench_node_sensors_command);

  RUN_TEST(test_temp_defaults_match_config);
  RUN_TEST(test_temp_in_band_accepts);
  RUN_TEST(test_temp_hot_refuses_like_reserve);
  RUN_TEST(test_temp_cold_refuses_like_reserve);
  RUN_TEST(test_temp_hysteresis);
  RUN_TEST(test_temp_hot_stops_running_discharge);
  RUN_TEST(test_temp_unknown_is_no_op);
  RUN_TEST(test_temp_lost_reading_holds_block);

  RUN_TEST(test_scan_id_decoders);
  RUN_TEST(test_scan_full_wired_kit);
  RUN_TEST(test_scan_empty_bus_and_wrong_ids);

  return UNITY_END();
}
