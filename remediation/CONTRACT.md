# Remediation interface contract (shared by all workstreams)

Workstreams change different files. Where one produces data another consumes, the field names below are fixed. Consumers must tolerate a field being **absent**: until the producer's branch is merged, show a graceful fallback, never a crash.

## Data bundle (`backend/export.py` → `backend/data/dt_*/` → synced to `ui/public/data/`)

Producer: WS-B. Consumer: WS-C.

### `events.json`: per event, add
- `start_block` (int): 15-min block index within `date`. 00:00 = 0.
- `end_block` (int): exclusive. **May exceed 96** when the event crosses midnight; block 96 is 00:00 of the next day.
  - The UI must use these fields, never parse `end`.
  - `end` stays a display string; an event ending at midnight shows "24:00".
- `status`: keep `"planned"` as the base value. The UI derives lifecycle (Planned / Approved / Dispatching / Completed / Verified) from one shared helper; see WS-C.
- `mv.meter_trip_home_minutes` (float): meter trips under the essential band.
- `feeder_open` (bool): true when the whole 11 kV feeder was open, i.e. no DT supply and the battery locked out by anti-islanding.

### `day_*.json` → `blocks[]`: per block, add
- `imbalance_pct` (float): (max − min phase current) / mean phase current × 100.
- `neutral_a` (float): neutral current, approximated from phasor imbalance.
- `feeder_open` (bool).
- `meter_trips` (int): homes tripped by the meter in this block.
- `phase_a`: keep it, but it must be **DT secondary current**, i.e. after battery and relay contributions. The old gross LT load moves to `phase_a_gross`.

### New file: `event_households/<event_id>.json` (exported days only)
```json
[{"home_id": "H-0423-0001", "consumer_no": "SIM-0423-0001", "phase": "R", "lt_feeder": 1,
  "segment": "low_income", "state": "banded|shed|tripped|normal",
  "minutes_banded": 45, "minutes_shed": 0, "minutes_tripped": 0, "reconnect_time": "22:15"}]
```
`consumer_no` values are synthetic and must say so.

### `reports.json`: add
`reliability_indices`:
```
{saifi, saidi_min, caidi_min,
 by_lt_feeder: [{feeder, saifi, saidi_min}],
 planned_min, unplanned_min, label: "SIMULATED"}
```
Provide one block each for the baseline and SAANJH.

### `dts.json` / meta: per DT, add
- `battery_usable_kwh`
- `battery_power_kw`
- `dispatch_loading_limit_pct`
- `cea_monitor_pct` = 80
- `cea_augment_pct` = 90

The UI calculators must read these values, not hard-code them.

## Results (`simulation/results/results.json`)

Producer: WS-B. Consumers: WS-D docs, and `scripts/render_results.py`.

`annual.scenarios.<sc>` gains:
- `baseline_per_home`: the same metric block as `baseline`. Rotation is per home through smart meters, at the same granularity SAANJH uses.
- `saanjh_no_battery`: the same metric block.
- `saanjh.meter_trip_hours_per_home`.
- `feeder_trip_model`: a description of 11 kV feeder-open events and how they are counted.

`economics.scenarios.<sc>` gains:
- `reliability_only.annual.cost_energy_purchase`
- `battery_options`: `{new_lfp, second_life, right_sized_new_lfp}`. Each holds capex, npv and payback.
- `no_dfpo_npv`

## Protocol v2 (`gateway/protocol.py` ↔ `firmware/.../saanjh_protocol.*`)

Owner: WS-A.

- **Frame layout:** `header(6) | payload | mac(4) | crc16(2)`, with header version byte = 2.
- **MAC:** HMAC-SHA256(key, header|payload), truncated to 4 bytes.
- **CRC:** covers header|payload|mac.

Python API:
- `encode_*(obj, key=None)`
- `decode_frame(raw, key=None)`

Behaviour:
- With a key, v1 frames and bad MACs are rejected with `ValueError`.
- With no key, the gateway refuses to start in live mode unless `--insecure-dev` is passed.

Firmware:
- The key is set per node via `SAANJH_LORA_KEY_HEX` in config.h (dev default for native tests only).
- A command is rejected if its `seq` is not newer than the last accepted seq within a 64-entry window. Reply `ACK_REFUSED_REPLAY = 5`.

Shared constants: Python `ACK_REFUSED_REPLAY = 5`.
