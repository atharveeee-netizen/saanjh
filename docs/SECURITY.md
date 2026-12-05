# Security, Threat Model, and Privacy Architecture

**Status:** engineering security review, updated 5 December 2026 (protocol v2)  
**Scope:** SAANJH <=12 V bench prototype (RAK4631 LoRa P2P + CM4 gateway + FastAPI replay API) and the production security roadmap required before any DISCOM field pilot.

> **Honest posture:** As stated in [`docs/LIMITATIONS.md`](LIMITATIONS.md), **no penetration test, formal threat-model sign-off, or cyber certification has been completed**. Since protocol v2, every LoRa frame carries a 4-byte truncated HMAC-SHA256 and command sequence numbers pass an anti-replay window, in both the C++ firmware and the Python gateway. This is tested in software (native Unity tests and pytest), **not on radios**. Keys are a single network key compiled into each node image, not hardware-protected per-node keys; see §4.

## 1. Protected assets and trust boundaries

| Asset | Location | Security requirement | Consequence of compromise |
|---|---|---|---|
| **Relay actuation integrity** | RAK4631 GPIO 17 + NC relay | Only authorised gateway commands may energise relay; node safety rules always override | Unauthorised inverter discharge (capped by 70% reserve, max duration and heartbeat) or denial of flexibility |
| **Household reserve & consent** | `NodeController` + `/saanjh.cfg` (LittleFS) | Node refuses discharge at or below 70.0% estimated SoC and honours opt-out regardless of RF input | Loss of household backup trust; mitigated locally on-device |
| **LoRa network key** | `SAANJH_LORA_KEY_HEX` in each node image; `SAANJH_LORA_KEY` env on the gateway | Never committed; never the public dev key in the field | Anyone holding it can forge commands within the node's safety limits |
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
| **Spoofing** | Rogue SX1262 transmits forged `0x02 COMMAND` (`node_id=101`, `C_DISCHARGE`) | Protocol v2: node verifies HMAC-SHA256/32 over header+payload with the network key before acting; v1 (unauthenticated) frames are refused. Reserve, opt-out, 3600 s cap and 120 s gateway heartbeat still bound any accepted command | One network key shared by all nodes (a key extracted from one node forges for all); 32-bit MAC allows online guessing at 2^-32 per frame | Per-node keys in `ATECC608B` / CryptoCell, key table on gateway, 8-byte MIC or AES-CCM |
| **Tampering / replay (RF)** | Bit-flip, or re-transmission of a captured `C_DISCHARGE` | CRC-16 catches corruption; MAC catches tampering; node refuses any command `seq` not fresh in a 64-entry sliding window (`ACK_REFUSED_REPLAY = 5`); the window floor is persisted in `/saanjh.cfg` so a reboot does not reopen it; gateway checks telemetry `seq` per node with `AntiReplayFilter` | 16-bit `seq` wraps (gateway commands: after 65 535 commands; telemetry: ~7.6 days at 10 s). After half a wrap an old capture looks new again. Telemetry window state is not persisted on the gateway, so the first frame after a gateway restart is accepted unconditionally. ACKs are authenticated but not replay-checked (they actuate nothing; a replayed ACK can only distort statistics) | Rotate the network key well before a wrap, or move to a 32-bit counter in a v3 header |
| **Tampering (Host)** | Physical access to CM4 microSD or SPI link | Locked DT enclosure assumption; atomic `live_summary.json` snapshots | **No secure boot, full-disk encryption, or signed firmware** | Signed nRF52840 bootloader (`MCUboot`), `APPROTECT` enabled, dm-verity/LUKS on CM4 |
| **Repudiation** | Dispute over whether a household opted out or lent kWh | Dual SQLite + CSV logs on gateway (`commands`, `acks`, `telemetry`, `events`), committed at least every 5 s in live mode | Logs are unsigned local files | Append-only hash-chained event ledger synced over mTLS; verified SQLite backups (`gateway/backup.py`) |
| **Information disclosure** | Passive sniffing of 865.0625 MHz LoRa telemetry or scraping `/api/*` | Frames contain only integer `node_id`, `battery_mv`, `load_w`, `soc_pct`, `flags`, `temp_c` — **zero names, addresses, or PII** | Frames are authenticated, **not encrypted**: cleartext RF reveals per-node wattage and relay state | AES-128-CTR/CCM payload encryption + rotating pseudonymous `node_id` mapping |
| **Denial of service** | RF jamming on 865.0625 MHz or flooding gateway serial/API | Fail-safe NC relay returns load to grid on command expiry or after 120 s without gateway contact; malformed frames are logged and skipped (the live loop does not crash); write API needs a bearer token | Single fixed channel (no frequency hopping); no API rate limiting | Multi-channel hopping (LoRaWAN / LBT + channel mask), API rate limiting behind a TLS reverse proxy |
| **Elevation of privilege** | Compromised cloud account or stolen key attempts to override 70% reserve | **Blocked by architecture:** `SafetySupervisor` on gateway and `NodeController` on node enforce the reserve independently | The node's reserve is a firmware check on an *estimated* SoC (OCV + coulomb counting), not a BMS cut-off; the pack's own BMS is the last line of defence | Disable SWD in production (`APPROTECT`), RBAC + MFA on cloud & DISCOM ADMS endpoints |

## 3. Controls implemented today

### 3.1 LoRa protocol v2 (firmware and gateway)

Frame layout (`gateway/protocol.py`, `firmware/rak4631_node/src/saanjh_protocol.cpp`):

```text
magic "SJ"(2) | version=2 (1) | msg_type (1) | node_id (2) | payload | MAC (4) | CRC-16 (2)
MAC = HMAC-SHA256(key, header|payload)[0:4]      CRC-16/CCITT-FALSE over header|payload|MAC
```

* **Authentication.** The firmware uses an in-tree SHA-256/HMAC (`saanjh_hmac.cpp`, checked against FIPS 180-4 vectors and RFC 4231 test cases 1, 2 and 6). Python uses `hmac`/`hashlib`; MAC comparison is constant-time on both sides. With a key configured, v1 frames and bad MACs raise `ValueError` in Python and are dropped by the node. The golden frames in `tests/test_gateway_protocol.py` and `test_protocol.cpp` are byte-identical, MAC included.
* **Key handling.** Nodes take the key from `SAANJH_LORA_KEY_HEX` at build time. Without it they compile with a **public development key** and the build prints a warning. The live gateway reads `SAANJH_LORA_KEY` (hex, 16–64 bytes), refuses to start without it, and refuses the public dev key, unless `--insecure-dev` is passed. In that mode frames are not authenticated and real firmware ignores the gateway's v1 commands.
* **Anti-replay.** Commands carry a gateway-wide sequence number (1..65535, never 0, shared by commands, keepalives and cancels, persisted across gateway restarts with a skip-ahead). The node accepts a `seq` only once, within a 64-entry window, and answers `ACK_REFUSED_REPLAY = 5` otherwise; the gateway then skips its counter ahead. The node persists a window floor every 256 commands and resumes 256 above it after a reboot. Telemetry uses the same rule per node on the gateway (`NodeRegistry.accept_seq`).
* **Liveness.** While energised, a node stops if no authenticated, fresh frame has arrived from the gateway for 120 s (`SAANJH_GATEWAY_TIMEOUT_MS`). The gateway re-sends each active command (same `command_id`, new `seq`) every 30 s as a keepalive. A keepalive never extends the deadline and never restarts a command that has already stopped.

### 3.2 Node-local invariants
1. **Reserve, consent and sensor checks:** even under complete gateway compromise, `NodeController` refuses or stops discharge when the estimated SoC is at or below 70.0%, when the household has opted out (persisted with CRC in LittleFS `/saanjh.cfg`), or when INA226 sensing fails (`SAANJH_ALLOW_NO_SENSOR = 0` in every release environment). This is a firmware check on an estimated SoC, not a hardware cut-off.
2. **Timeout & idempotency:** requested duration is capped at 3,600 s; duplicate `command_id` frames never extend `deadline_ms_`.
3. **Power limit:** the relay moves the whole household load, so `power_limit_w` cannot throttle it. If the measured load stays above `power_limit_w + max(50 W, 20 %)` for more than 5 s the node stops and reports `ACK_ERROR`.
4. **Coulomb-counter plausibility:** an SoC estimate that rises by more than 1 % while discharging latches a sensor fault (`FaultStop`, `F_FAULT`) until reboot.
5. **Hardware watchdog:** the nRF52 WDT (8 s) is fed every loop pass; a hang resets the MCU and the external gate pull-down drops the relay to the grid contact.

### 3.3 Gateway and API
1. **Robust decoding:** decoders check exact payload lengths and raise `ValueError` only. The live loop logs any malformed frame and continues; on every exit path (end, SIGINT, SIGTERM, exception) it sends cancels to every known node, then commits and closes the log.
2. **Stale nodes:** a node silent for 30 s is dropped from the relief estimate and sent a real cancel; its own heartbeat timeout is the backstop if the cancel is lost.
3. **API:** state-changing routes (approve / modify / cancel / simulated clock) need `Authorization: Bearer <token>` from `SAANJH_API_TOKEN`; the operator identity logged comes from the token configuration, not the request body. No token configured means writes are disabled (503) unless `SAANJH_API_INSECURE_DEV=1` is set for a local demo. CORS allows only configured origins, `GET`/`POST`, and the `Authorization`/`Content-Type` headers. `docker-compose.yml` binds the ports to `127.0.0.1`.
4. **OpenADR:** XML is parsed with `defusedxml` (DTDs, entities and external references refused), with a DOCTYPE/ENTITY rejection as fallback. `oadrSignedObject` signatures are **not** verified; authenticity must come from mTLS until XML-DSig verification is added.
5. **Data minimisation:** telemetry schemas (`TelemetryV1` in `simulation/contracts.py`) store zero personal identifiers, GPS coordinates, or appliance signatures.

## 4. Production security architecture (pre-pilot requirements)

Before deploying Stage A (`docs/PILOT_PROTOCOL.md`) on live customer premises, the following upgrades are still required:

1. **Per-node keys & hardware root of trust:** replace the single network key with unique per-node keys provisioned at commissioning, stored in nRF52840 CryptoCell-310 / an external ATECC608B (never in source or build logs), and a gateway key table with dual-key slots for rotation and revocation.
2. **Protocol v3:** encrypt payloads (AES-128-CCM), lengthen the MIC to 8 bytes, and use a 32-bit persistent counter so sequence numbers never wrap within a key's life.
3. **Signed firmware & hardware lockdown:** MCUboot signed updates on the RAK4631, `APPROTECT` to block SWD readout; read-only rootfs, AppArmor/systemd sandboxing and no default credentials on the CM4.
4. **Transport & API security:** gateway-to-cloud MQTT/OpenADR 2.0b over **TLS 1.3 with mutual authentication (mTLS)**, aligned with CEA cyber-security guidelines and **IEC 62443**; replace static API tokens with OAuth2/OIDC + RBAC (Operator, Auditor, DISCOM Admin) and serve the API only behind a TLS reverse proxy.
5. **XML signatures:** verify `oadrSignedObject` XML-DSig against the VTN certificate.

## 5. DPDP Act 2023 alignment and data governance

Under India's **Digital Personal Data Protection (DPDP) Act 2023**, smart-meter and household flexibility records linked to an identifiable consumer are personal data:

* **Explicit, granular consent:** Households separately consent to (a) essential band participation, (b) inverter relay control, and (c) pilot surveys (`docs/PILOT_PROTOCOL.md`, `docs/POLICY_ALIGNMENT.md`).
* **Purpose limitation:** Telemetry and command logs are used strictly for DT reliability control, safety verification, grievance audit, and flexibility settlement—never sold or used for behavioural profiling.
* **Storage limitation & anonymisation:**
  * Raw gateway telemetry (`telemetry.csv` / `gateway.sqlite`): 12-month rolling retention for M&V and audit, then aggregated to DT-level sums.
  * Anonymised research exports strip `node_id` -> consumer account mappings.
* **Consumer rights & grievance:** Households can withdraw consent instantaneously via the physical push button, SMS/USSD, or the local RWA/SHG operator without penalty.

## 6. Incident response & security test plan

| Scenario | Detection | Immediate automated action | Human response |
|---|---|---|---|
| Repeated `bad CRC` / `bad MAC` bursts on 865 MHz | `auth_failures` and `bad_frames` counters in the live summary; `auth_failed` / `bad_frame` events | Frames ignored; nodes stay on grid or stop on expiry/heartbeat | Inspect RF spectrum / local interference; verify node key provisioning |
| Suspected replay or unauthorised `C_DISCHARGE` | Node answers `ACK_REFUSED_REPLAY`; gateway logs `replay_rejected` for telemetry | Replayed frame not acted on | Rotate the network key, inspect gateway access logs, notify DISCOM cyber cell |
| Gateway tampering or missing heartbeat | Cloud M&V detects backhaul silence + DT meter mismatch | Energised nodes return to grid within 120 s (heartbeat) and at most 3600 s (command cap); smart meters keep approved profile | Dispatch local operator to inspect DT enclosure tamper switch |

**Automated checks today:** `tests/test_gateway_protocol.py`, `tests/test_gateway_live.py`, `tests/test_fault_injection.py`, `tests/test_remediation.py` (GW-01..GW-08), and the 55 native firmware tests (`pio test -e native`).

**Pre-pilot security verification gate (open):**
* Coverage-guided fuzzing of `saanjh_protocol.cpp` and `gateway/protocol.py` decoders.
* Over-the-air replay and key-mismatch tests on two physical radios.
* External penetration review of the CM4 gateway image, OpenADR XML handling, and the cloud API before Stage A sign-off.
