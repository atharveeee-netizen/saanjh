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
| **Spoofing** | Rogue SX1262 transmits forged `0x02 COMMAND` (`node_id=101`, `C_DISCHARGE`) | Protocol v2: node verifies HMAC-SHA256/32 over header+payload with the network key before acting; v1 (unauthenticated) frames are refused. Reserve, opt-out, 3600 s cap and 180 s gateway heartbeat still bound any accepted command | One network key shared by all nodes (a key extracted from one node forges for all); 32-bit MAC allows online guessing at 2^-32 per frame | Per-node keys in `ATECC608B` / CryptoCell, key table on gateway, 8-byte MIC or AES-CCM |
| **Tampering / replay (RF)** | Bit-flip, or re-transmission of a captured `C_DISCHARGE` | CRC-16 catches corruption; MAC catches tampering; node refuses any command `seq` not fresh in a 64-entry sliding window (`ACK_REFUSED_REPLAY = 5`); the window floor is persisted in `/saanjh.cfg` so a reboot does not reopen it; gateway checks telemetry `seq` per node with `AntiReplayFilter` | 16-bit `seq`: once a counter has moved half the space (32 768) past a captured frame, that frame looks new again. At normal traffic that takes ≥ 22 days for telemetry and ≥ 7.8 days for gateway commands even at the full gateway duty budget (§3.4); the gateway raises `key_rotation_due` at half of that. A node with **no** saved floor (first boot, LittleFS failure) refuses its first discharge, but an attacker holding two captures can spend one to set the window and replay the other. Fixed: a replayed ACK used to change gateway state (70 replayed `ACK_REFUSED_REPLAY` frames drove the seq round the space; an old `ACK_DONE` stopped keepalives); ACKs are now matched to outstanding frames (§3.1) | Rotate the network key before the horizon (§3.4), or move to a 32-bit counter in a v3 header |
| **Tampering (Host)** | Physical access to CM4 microSD or SPI link | Locked DT enclosure assumption; atomic `live_summary.json` snapshots | **No secure boot, full-disk encryption, or signed firmware** | Signed nRF52840 bootloader (`MCUboot`), `APPROTECT` enabled, dm-verity/LUKS on CM4 |
| **Repudiation** | Dispute over whether a household opted out or lent kWh | Dual SQLite + CSV logs on gateway (`commands`, `acks`, `telemetry`, `events`), committed at least every 5 s in live mode | Logs are unsigned local files | Append-only hash-chained event ledger synced over mTLS; verified SQLite backups (`gateway/backup.py`) |
| **Information disclosure** | Passive sniffing of 865.0625 MHz LoRa telemetry or scraping `/api/*` | Frames contain only integer `node_id`, `battery_mv`, `load_w`, `soc_pct`, `flags`, `temp_c` — **zero names, addresses, or PII** | Frames are authenticated, **not encrypted**: cleartext RF reveals per-node wattage and relay state | AES-128-CTR/CCM payload encryption + rotating pseudonymous `node_id` mapping |
| **Denial of service** | RF jamming on 865.0625 MHz or flooding gateway serial/API | Fail-safe NC relay returns load to grid on command expiry or after 180 s without gateway contact; malformed frames are logged and skipped (the live loop does not crash); write API needs a bearer token | Single fixed channel (no frequency hopping); no API rate limiting | Multi-channel hopping (LoRaWAN / LBT + channel mask), API rate limiting behind a TLS reverse proxy |
| **Elevation of privilege** | Compromised cloud account or stolen key attempts to override 70% reserve | **Blocked by architecture:** `SafetySupervisor` on gateway and `NodeController` on node enforce the reserve independently | The node's reserve is a firmware check on an *estimated* SoC (OCV + coulomb counting), not a BMS cut-off; the pack's own BMS is the last line of defence | Disable SWD in production (`APPROTECT`), RBAC + MFA on cloud & DISCOM ADMS endpoints |

## 3. Controls implemented today

### 3.1 LoRa protocol v2 (firmware and gateway)

Frame layout (`gateway/protocol.py`, `firmware/rak4631_node/src/saanjh_protocol.cpp`):

```text
magic "SJ"(2) | version=2 (1) | msg_type (1) | node_id (2) | payload | MAC (4) | CRC-16 (2)
MAC = HMAC-SHA256(key, header|payload)[0:4]      CRC-16/CCITT-FALSE over header|payload|MAC
```

* **Authentication.** The firmware uses an in-tree SHA-256/HMAC (`saanjh_hmac.cpp`, checked against FIPS 180-4 vectors and RFC 4231 test cases 1, 2 and 6). Python uses `hmac`/`hashlib`; MAC comparison is constant-time on both sides. With a key configured, v1 frames and bad MACs raise `ValueError` in Python and are dropped by the node. The golden frames in `tests/test_gateway_protocol.py` and `test_protocol.cpp` are byte-identical, MAC included.
* **Key handling.** Node images take the key from the `SAANJH_LORA_KEY_HEX` environment variable at build time (`platformio.ini`: `${sysenv.SAANJH_LORA_KEY_HEX}`). Without it, or with an empty or short key, the build stops (`#error` / `static_assert` in `config.h`); there is no silent fallback. Only `env:native` and `env:bench1` opt in to the **public development key** (`-DSAANJH_ALLOW_DEV_KEY=1`), and a node image given the dev key explicitly refuses it at boot. CI builds the node images with a throwaway key and checks that a keyless build fails. The live gateway reads `SAANJH_LORA_KEY` (hex, 16–64 bytes), refuses to start without it, and refuses the public dev key, unless `--insecure-dev` is passed. In that mode frames are not authenticated and real firmware ignores the gateway's v1 commands.
* **Anti-replay (commands).** Commands carry a gateway-wide sequence number (1..65535, never 0, shared by commands, keepalives and cancels, persisted across gateway restarts with a 512 skip-ahead). The node accepts a `seq` only once, within a 64-entry window, and answers `ACK_REFUSED_REPLAY = 5` otherwise. The node persists a window floor every 256 commands and refuses every seq at or below it after a reboot. Frames captured before a legitimate gateway seq jump stay refused (native test `test_old_seq_refused_after_gateway_seq_jump`).
* **Fresh-start handshake.** A node with no saved floor (first boot, LittleFS failure) has an empty window, so any capture would look fresh. Until one authenticated, fresh command has set the window, it refuses a discharge with `ACK_REFUSED_REPLAY` (that frame's seq still sets the window); a cancel is applied normally. The gateway sends a cancel when it first hears a node, so no real discharge is lost. Residual gap: an attacker holding two captured frames from the same key can spend the first to set the window and replay the second (still bounded by reserve, consent, the 3600 s cap and the heartbeat). `env:bench1` keeps no floor and has no handshake; it only speaks the public dev key.
* **ACKs are matched, not just authenticated.** The MAC proves a node once sent an ACK, not that it answers the gateway's current frame. The gateway keeps the frames it sent and has not seen answered; an ACK acts only if `(node_id, seq, command_id)` names one of them, and consumes it. The one other ACK used is the node's own stop report (DONE/ERROR), which must name the node's active command and that command's seq. Anything else is logged `ack_ignored` and changes nothing: no seq jump, no `active` change, no statistics (`tests/test_gateway_ack_replay.py`). On a matched `ACK_REFUSED_REPLAY` the gateway jumps its seq by 512 at most once per jump epoch (a refusal of a frame sent before the last jump is already covered) and at most 16 times per session.
* **Anti-replay (telemetry).** The gateway checks telemetry `seq` per node with the same 64-entry window (`NodeRegistry.accept_seq`). Each node's high-water mark is saved with the seq state (`live_seq_state.json`, every 10 s and at exit) and restored on restart, so telemetry captured before a gateway restart is refused after it.
* **Liveness.** While energised, a node stops if no authenticated, fresh frame has arrived from the gateway for 180 s (`SAANJH_GATEWAY_TIMEOUT_MS`). The gateway re-sends each active command (same `command_id`, new `seq`) as a keepalive every 45 s, slower when its 1 % duty budget is shared by several active nodes (`max(45 s, N × 185 ms / 0.9 %)`, 62 s for three; `docs/HARDWARE.md`). A keepalive never extends the deadline and never restarts a command that has already stopped.

### 3.2 Node-local invariants
1. **Reserve, consent and sensor checks:** even under complete gateway compromise, `NodeController` refuses or stops discharge when the estimated SoC is at or below 70.0%, when the household has opted out (persisted with CRC in LittleFS `/saanjh.cfg`), or when INA226 sensing fails (`SAANJH_ALLOW_NO_SENSOR = 0` in every release environment). This is a firmware check on an estimated SoC, not a hardware cut-off.
2. **Timeout & idempotency:** requested duration is capped at 3,600 s; duplicate `command_id` frames never extend `deadline_ms_`.
3. **Power limit:** the relay moves the whole household load, so `power_limit_w` cannot throttle it. If the measured load stays above `power_limit_w + max(50 W, 20 %)` for more than 5 s the node stops and reports `ACK_ERROR`.
4. **Coulomb-counter plausibility:** an SoC estimate that rises by more than 1 % while discharging latches a sensor fault (`FaultStop`, `F_FAULT`) until reboot.
5. **Hardware watchdog:** the nRF52 WDT (8 s) is fed every loop pass; a hang resets the MCU and the external gate pull-down drops the relay to the grid contact.

### 3.3 Gateway and API
1. **Robust decoding:** decoders check exact payload lengths and raise `ValueError` only. The live loop logs any malformed frame and continues; on every exit path (end, SIGINT, SIGTERM, exception) it sends cancels to every known node, then commits and closes the log.
2. **Stale nodes:** a node silent for 150 s (2.5 telemetry periods) is dropped from the relief estimate and sent a real cancel; its own heartbeat timeout is the backstop if the cancel is lost.
3. **API:** state-changing routes (approve / modify / cancel / simulated clock) need `Authorization: Bearer <token>` from `SAANJH_API_TOKEN`; the operator identity logged comes from the token configuration, not the request body. No token configured means writes are disabled (503) unless `SAANJH_API_INSECURE_DEV=1` is set for a local demo; that flag never overrides configured tokens (with a token set, a missing or wrong one is 401). Bounds: POST bodies ≤ 1 MB (413), operator-sync payloads ≤ 16 KB serialized per item and ≤ 500 items per request, operator inbox ≤ 10 000 items (507), `exclude_homes` ≤ 300 pattern-checked household IDs, notes ≤ 500 characters. An event is approved only from `planned` or `modified`; a second approve is 409 ("already approved by X"). CORS allows only configured origins, `GET`/`POST`, and the `Authorization`/`Content-Type` headers. `docker-compose.yml` binds the ports to `127.0.0.1`.
4. **OpenADR:** XML is parsed with `defusedxml` (DTDs, entities and external references refused), with a DOCTYPE/ENTITY rejection as fallback. `oadrSignedObject` signatures are **not** verified; authenticity must come from mTLS until XML-DSig verification is added.
5. **Data minimisation:** telemetry schemas (`TelemetryV1` in `simulation/contracts.py`) store zero personal identifiers, GPS coordinates, or appliance signatures.

### 3.4 Sequence horizon and key rotation

The 16-bit counters are the practical weak point: once a counter has moved 32 768 values past a captured frame, the window treats that capture as new. ACK replay can no longer drive the counter (§3.1), so the horizon is set by real traffic:

| Counter | Rate | Half-space (replay possible) | `key_rotation_due` (16 384) |
|---|---|---|---|
| Node telemetry (per node) | 1 per 60 s | 22.7 days | 11.4 days |
| Gateway commands, pilot (3 nodes, ~4 h discharge/evening, keepalive 62 s) | ~750/day | ~44 days | ~22 days |
| Gateway commands, ceiling (0.9 % duty budget, 185 ms frames, all day) | ≤ 4 196/day | ≥ 7.8 days | ≥ 3.9 days |
| Gateway seq jumps | ≤ 16 × 512 per session | adds ≤ 8 192 per gateway restart | — |

The gateway stores a key fingerprint and the seqs used under it, writes `seq_horizon_used`, `seq_horizon` and `key_rotation_due` into `live_summary.json`, and logs a `key_rotation_due` event at 16 384.

**Rotation procedure** (outside the evening peak):

1. Generate a key: `python -c "import secrets; print(secrets.token_hex(32))"`. Keep it out of the repository and build logs.
2. Build every node image with it (`export SAANJH_LORA_KEY_HEX=<new>; pio run -e node101 -e node102 -e node103`) and flash the nodes. Nodes keep their saved seq floors; a node whose flash was wiped does the fresh-start handshake.
3. Stop the gateway (it cancels every node), set `SAANJH_LORA_KEY=<new>`, start it. It sees the new fingerprint, logs `key_rotated`, **resets the telemetry windows and the horizon counters**, and keeps counting command seqs, so nodes that kept their floor accept them without a window reset. Frames captured under the old key no longer verify, which is what removes the wrap risk.
4. Until a node is reflashed it cannot talk to the gateway (`auth_failed`), so it never discharges; an energised node falls back to grid on its heartbeat.
5. Rotate at the first `key_rotation_due` or every 10 days in the pilot configuration, whichever is earlier.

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
| Suspected replay or unauthorised `C_DISCHARGE` | Node answers `ACK_REFUSED_REPLAY`; gateway logs `replay_rejected` for telemetry and `ack_ignored` for ACKs that answer nothing it sent | Replayed frame not acted on | Rotate the network key, inspect gateway access logs, notify DISCOM cyber cell |
| Sequence horizon reached | `key_rotation_due` event / live-summary flag | none | Rotate the key (§3.4) |
| Gateway tampering or missing heartbeat | Cloud M&V detects backhaul silence + DT meter mismatch | Energised nodes return to grid within 180 s (heartbeat) and at most 3600 s (command cap); smart meters keep approved profile | Dispatch local operator to inspect DT enclosure tamper switch |

**Automated checks today:** `tests/test_gateway_protocol.py`, `tests/test_gateway_live.py`, `tests/test_gateway_ack_replay.py` (replayed ACKs, seq-jump bound, persisted telemetry window, key rotation, sync cancel), `tests/test_gateway_lora_driver.py`, `tests/test_gateway_airtime.py`, `tests/test_api.py` (auth and bounds), `tests/test_fault_injection.py`, `tests/test_remediation.py` (GW-01..GW-08), and the 82 native firmware tests (`pio test -e native`).

**Pre-pilot security verification gate (open):**
* Coverage-guided fuzzing of `saanjh_protocol.cpp` and `gateway/protocol.py` decoders.
* Over-the-air replay and key-mismatch tests on two physical radios.
* External penetration review of the CM4 gateway image, OpenADR XML handling, and the cloud API before Stage A sign-off.
