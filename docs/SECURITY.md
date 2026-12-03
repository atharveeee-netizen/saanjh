# Security, Threat Model, and Privacy Architecture

**Status:** engineering security review, 3 December 2026  
**Scope:** SAANJH <=12 V bench prototype (RAK4631 LoRa P2P + CM4 gateway + FastAPI replay API) and the production security roadmap required before any DISCOM field pilot.

> **Honest posture:** As stated in [`docs/LIMITATIONS.md`](LIMITATIONS.md), **no penetration test, formal threat-model sign-off, or cyber certification has been completed**. The active over-the-air LoRa frame carries CRC-16 error detection without cryptographic authentication. Exploratory HMAC-SHA256 and anti-replay primitives exist in Python (`gateway/protocol.py`) and are unit-tested, but are **not yet wired into the live C++ firmware or gateway frame layout**.

## 1. Protected assets and trust boundaries

| Asset | Location | Security requirement | Consequence of compromise |
|---|---|---|---|
| **Relay actuation integrity** | RAK4631 GPIO 17 + NC relay | Only authorised gateway commands may energise relay; node safety rules always override | Unauthorised inverter discharge (capped by 70% reserve & max duration) or denial of flexibility |
| **Household reserve & consent** | `NodeController` + `/saanjh.cfg` (LittleFS) | Node refuses discharge <=70.0% SoC and honours opt-out regardless of RF input | Loss of household backup trust; mitigated locally on-device |
| **DT gateway host & logs** | CM4 gateway + `gateway.sqlite` | Integrity of M&V dispatch records, telemetry, and node registry | Tampered DFPO credit logs or stalled local dispatch |
| **DISCOM / HES interface** | Gateway <-> Cloud <-> OpenADR VTN | Mutual authentication, command authenticity, bounded authority | False load-limit triggers across feeder meters |
| **Household metadata** | API / UI / operator logs | DPDP Act 2023 compliance: data minimisation, consent, no leakage of PII | Exposure of occupancy patterns or sensitive medical-priority status |

```text
[RAK4631 Node] <--- 865 MHz LoRa P2P (Untrusted RF) ---> [CM4 Gateway] <--- 4G/VPN (Untrusted WAN) ---> [Cloud / DISCOM HES]
  (Physical)                                               (Locked DT Box)                                  (DISCOM Network)
```

## 2. Threat model (STRIDE summary)

| Threat category | Attack vector | Current control in prototype | Residual gap | Production control required |
|---|---|---|---|---|
| **Spoofing** | Rogue SX1262 transmits forged `0x02 COMMAND` (`node_id=101`, `C_DISCHARGE`) | Node enforces 70% SoC floor, opt-out, and 3600 s max duration (`node_controller.cpp`) | **Active LoRa frame lacks MAC/authentication** | Per-node symmetric key (`ATECC608B` / `CryptoCell`), 4–8 B truncated HMAC-SHA256 / AES-GCM MIC in every frame |
| **Tampering (RF / Data)** | Bit-flip or replay of an older `C_DISCHARGE` frame | CRC-16/CCITT-FALSE (`0x1021`) rejects corrupted frames; duplicate `command_id` does not extend deadline | **No monotonic anti-replay counter enforced in C++ firmware** | Monotonic 32-bit sequence counter persisted in LittleFS + sliding-window check (`AntiReplayFilter` pattern) |
| **Tampering (Host)** | Physical access to CM4 microSD or SPI link | Locked DT enclosure assumption; atomic `live_summary.json` snapshots | **No secure boot, full-disk encryption, or signed firmware** | Signed nRF52840 bootloader (`MCUboot`), `APPROTECT` enabled, dm-verity/LUKS on CM4 |
| **Repudiation** | Dispute over whether a household opted out or lent kWh | Dual SQLite + CSV logs on gateway (`commands`, `acks`, `telemetry`, `events`) | Logs are unsigned local files | Append-only hash-chained event ledger synced over mTLS; verified SQLite backups (`gateway/backup.py`) |
| **Information disclosure** | Passive sniffing of 865.0625 MHz LoRa telemetry or scraping `/api/*` | Frames contain only integer `node_id`, `battery_mv`, `load_w`, `soc_pct`, `flags`, `temp_c` — **zero names, addresses, or PII** | Cleartext RF reveals per-node instantaneous wattage (`load_w`) and relay state | AES-128-CTR payload encryption + rotating pseudonymous `node_id` mapping held only in encrypted registry |
| **Denial of service** | RF jamming on 865.0625 MHz or flooding gateway serial/API | Fail-safe NC relay returns load to grid on command expiry; gateway operates locally if cloud drops | Single fixed channel (no frequency hopping); FastAPI has no rate limiting/auth | Multi-channel hopping (LoRaWAN / LBT + channel mask), local API firewall & token auth |
| **Elevation of privilege** | Compromised cloud account attempts to override 70% reserve | **Blocked by architecture:** `SafetySupervisor` on gateway and `NodeController` on node enforce 70% independently | None in logic; physical flash reprogram requires USB/SWD access | Disable SWD in production (`APPROTECT`), RBAC + MFA on cloud & DISCOM ADMS endpoints |

## 3. Controls implemented today

### 3.1 Implemented and active in live/replay path
1. **Deterministic structural validation:** `decode_frame()` in `gateway/protocol.py` and `saanjh_protocol.cpp` validate magic bytes (`SJ`), protocol version (`1`), message type (`0x01..0x03`), minimum length, and CRC-16/CCITT-FALSE before any state mutation (`tests/test_gateway_protocol.py`, 34 native tests).
2. **Hard physical/firmware invariants:** Even under complete gateway compromise, `NodeController` refuses discharge when `soc_pct <= 70.0`, when `opted_out_` is set (persisted with CRC in LittleFS `/saanjh.cfg`), or when INA226 sensing fails (`SAANJH_ALLOW_NO_SENSOR = 0`).
3. **Timeout & idempotency guard:** `NodeController::apply_command()` caps requested duration to `SAANJH_COMMAND_MAX_DURATION_S` (3,600 s) and refuses to extend `deadline_ms_` on duplicate `command_id` frames.
4. **Network isolation / offline autonomy:** The DT gateway performs local 15-minute dispatch without requiring continuous cloud connectivity, preventing remote internet outages from blacking out the feeder.
5. **Data minimisation:** Telemetry schemas (`TelemetryV1` in `simulation/contracts.py`) store zero personal identifiers, GPS coordinates, or appliance signatures.

### 3.2 Exploratory security primitives (tested, not yet wired)
Commit `28b5663` added standalone cryptographic building blocks to `gateway/protocol.py`:
* `compute_hmac(data, key)` and `verify_hmac(data, key, token)`: constant-time (`hmac.compare_digest`) 4-byte truncated HMAC-SHA256 frame authentication.
* `AntiReplayFilter(window_size=64)`: 16-bit wrap-safe sliding window rejecting replayed sequence numbers.

These primitives pass unit tests in `tests/test_enhanced_features.py` (`test_hmac_authentication_and_verification`, `test_anti_replay_filter`), **but they are deliberately kept decoupled from the 19 B / 17 B / 14 B LoRa golden frames** (`docs/SUBMISSION_CHECKLIST.md`, `54e9bae`) until matching C++ verification and key provisioning are added to `firmware/rak4631_node/`.

## 4. Production security architecture (pre-pilot requirements)

Before deploying Stage A (`docs/PILOT_PROTOCOL.md`) on live customer premises, the following architecture upgrades are mandatory:

1. **Key provisioning & hardware root of trust:** Provision unique per-node 128-bit or 256-bit keys during commissioning; store keys inside nRF52840 CryptoCell-310 / external ATECC608B (never in shared source headers).
2. **Authenticated encrypted LoRa frames (Protocol v2):**
   * Upgrade header version from `1` to `2`.
   * Use AES-128-CCM (or ChaCha20-Poly1305 / HMAC-SHA256) with a 32-bit persistent monotonic nonce (`node_id || seq`) and a 4–8 byte Message Integrity Code (MIC).
   * Persist `last_valid_seq` across node reboots in LittleFS to defeat power-cycle replay attacks.
3. **Signed firmware & hardware lockdown:**
   * Enable MCUboot signed OTA/serial updates on RAK4631; enable `APPROTECT` to block SWD memory readout.
   * Harden CM4 OS (read-only rootfs, AppArmor/systemd sandboxing, no default SSH passwords, UART shell disabled).
4. **Transport & API security:**
   * All gateway-to-cloud MQTT/OpenADR 2.0b traffic over **TLS 1.3 with mutual certificate authentication (mTLS)** aligned with CEA cyber-security guidelines and **IEC 62443**.
   * Add OAuth2/JWT + Role-Based Access Control (Operator, Auditor, DISCOM Admin) on FastAPI endpoints (`backend/main.py`) before exposing beyond localhost.
5. **Key rotation & revocation:** Gateway maintains a per-node key table with dual-key grace slots for zero-downtime key rotation and immediate node revocation on physical tampering.

## 5. DPDP Act 2023 alignment and data governance

Under India's **Digital Personal Data Protection (DPDP) Act 2023**, smart-meter and household flexibility records linked to an identifiable consumer are personal data:

* **Explicit, granular consent:** Households separately consent to (a) essential band participation, (b) inverter relay control, and (c) pilot surveys (`docs/PILOT_PROTOCOL.md`, `docs/POLICY_ALIGNMENT.md`).
* **Purpose limitation:** Telemetry and command logs are used strictly for DT reliability control, safety verification, grievance audit, and flexibility settlement—never sold or used for behavioural profiling.
* **Storage limitation & anonymisation:**
  * Raw gateway telemetry (`telemetry.csv` / `gateway.sqlite`): 12-month rolling retention for M&V and audit, then aggregated to DT-level sums.
  * Anonymised research exports strip `node_id` -> consumer account mappings.
* **Consumer rights & grievance:** Households can withdraw consent instantaneously via the physical push button, SMS/USSD (`*123#`), or the local RWA/SHG operator without penalty.

## 6. Incident response & security test plan

| Scenario | Detection | Immediate automated action | Human response |
|---|---|---|---|
| Repeated `bad CRC` or invalid MIC bursts on 865 MHz | Gateway logs anomaly counter > threshold | Ignore malformed frames; node stays on grid or expires safely | Inspect RF spectrum / local interference; verify node key sync |
| Suspected replay or unauthorised `C_DISCHARGE` | `AntiReplayFilter` rejection or unlogged relay state in `Telemetry` | Gateway sends `C_CANCEL`; node stops at 70% SoC or expiry | Revoke node key, inspect gateway access logs, notify DISCOM cyber cell |
| Gateway tampering or missing heartbeat | Cloud M&V detects backhaul silence + DT meter mismatch | Existing nodes expire within <=3600 s; smart meters keep approved profile | Dispatch local operator to inspect DT enclosure tamper switch |

**Pre-pilot security verification gate:**
* Automated fuzzing of `saanjh_protocol.cpp` and `gateway/protocol.py` decoders (zero crashes on malformed lengths/flags).
* Negative tests verifying replay rejection, key mismatch rejection, and downgrade rejection (`version != 2`).
* External penetration review of CM4 gateway image, OpenADR XML parser (XXE disabled), and cloud API prior to Stage A sign-off.
