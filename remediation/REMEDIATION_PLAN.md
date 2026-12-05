# SAANJH remediation plan and issue register

**Baseline:** upstream `f633251`. All fixes were made and verified in the Claude Code session; the person applying the patches only runs `APPLY.md`.

**Workstreams:**
- **WS-A:** gateway, firmware and backend security
- **WS-B:** simulation, export and economics
- **WS-C:** UI and household UX
- **WS-D:** documentation and claims (written after WS-B, using its numbers)
- **VER:** independent verification

**Verify column:**
- `T:<id>` = test in `tests/test_remediation.py`
- `U:` = Unity firmware test
- `E:` = Playwright `ui/e2e/remediation.spec.ts`
- `R:` = manual review by the verification agent

Status is filled in at the end of verification. See §Status.

## A. Gateway, firmware, backend (WS-A)
| ID | Sev | Issue | Fix | Verify |
|---|---|---|---|---|
| GW-01 | High | `struct.error` on a CRC-valid short payload | Length checks in decode_* raise ValueError | T:GW01 |
| GW-02 | High | Live gateway crash leaves nodes discharging and loses data; SIGTERM ignored | try/finally shutdown, periodic commits, SIGTERM handler | T:GW02, GW02b |
| GW-03 | High | No LoRa authentication or anti-replay (HMAC code unused) | Protocol v2: 4-byte HMAC-SHA256, seq window, ACK_REFUSED_REPLAY in Python and firmware | T:GW03×3, U:hmac, replay |
| GW-04 | Med | Live commands use seq 0 | Shared incrementing non-zero seq | T:GW04 |
| GW-05 | Med-High | load_w 0 → 50 W sizing; firmware ignores power_limit_w | Keep last real load, nominal default; firmware enforces the limit | T:GW05, U:limit |
| GW-06 | Med | Live capacity 1800 Wh vs 76.8 Wh node | Default from firmware config | T:GW06 |
| GW-07 | Med | Replay model clamps SoC ("0 breaches" by construction), ACK codes differ from firmware | Parity with NodeController; no clamp | T:GW07 |
| GW-08 | Med | SX1262 fallback driver violates the datasheet | Correct SetPacketParams, RX buffer status, ReadBuffer | T:GW08 |
| GW-09 | Low | Replay output not reproducible (CRLF line endings, sqlite bytes) | `\n` line terminators; stable sqlite | verify.sh replay_deterministic |
| GW-10 | Low | `mark_stale` logs "relay opened" but sends nothing | Send cancel and log truthfully | R |
| GW-11 | Low | backup.py builds the SQLite URI from an unescaped path | Escape the URI | R |
| GW-12 | Low | OpenADR parsed with stdlib ElementTree; signatures unverified | defusedxml; document the signature gap | R |
| FW-01 | High | No watchdog | nRF52 WDT | T:FW01 |
| FW-02 | Guard | Sensor bypass must not ship in node envs | — | T:FW02 |
| FW-03 | Med | No gateway heartbeat timeout | `note_gateway_contact` + timeout stop | U |
| FW-04 | Med | Coulomb counter trusts the current sign | Plausibility check → FaultStop | U |
| SEC-01 | Med | API control routes have no auth; operator name spoofable | Bearer token; operator taken from the token | R + test_api |
| SEC-02 | Low | Compose publishes ports on all interfaces | Bind 127.0.0.1 | R |
| DOC-A | Med | FMEA pull-down claim, LoRa "duty cycle" reasoning, "hardware-enforced", non-existent commit hashes in SECURITY.md | Rewrite | T:DOC03, DOC05, DOC08 |

## B. Simulation, export, economics (WS-B)
| ID | Sev | Issue | Fix | Verify |
|---|---|---|---|---|
| EX-01 | High | 90/303 events that end at or cross midnight exported with zero M&V; same bug in event-block marking | Absolute block index from start + blocks | T:EX01×2 |
| SIM-01 | High | Baseline sheds whole LT feeders; SAANJH sheds per home | Add `baseline_per_home`; relabel the existing baseline | T:SIM01 |
| SIM-02 | High | Headline hides that the battery does most of the work | Report `saanjh_no_battery` | T:SIM02 |
| SIM-03 | Med | Headline omits shortfall-only scope | Regenerated headline template | T:SIM03 |
| SIM-04 | Med | Band modelled as a soft 15-min cap; real meters trip | Trip/reconnect model; trips count as outage | T:SIM04 |
| SIM-05 | Low | Forecast hard-codes weekday and month | Real calendar | T:SIM05 |
| SIM-06 | High | Real shedding opens 11 kV feeders (DT dead, battery must not island) | Feeder-open events; battery lockout | R + results field |
| SIM-07 | Med | Dispatch limit 95% vs CEA 80/90% | 90% limit; export the CEA thresholds | R |
| SIM-08 | Low | One weather year; calibration on seed 0 only | Perturbation / per-seed calibration, or documented | R |
| SIM-09 | Low | PyPSA validator irrelevant to the headline | Validate exported days, or relabel | R |
| ECO-01 | Med | Grid-served energy credited at retail with no purchase cost | `cost_energy_purchase` | T:ECO01 |
| ECO-02 | Med | Second-life storage not compared with new LFP; battery not right-sized | `battery_options` | T:ECO02 |
| ECO-03 | Med | Utility-BESS benchmark about 2.5× too high | ≤ ₹20k/kW, cited | T:ECO03 |
| ECO-04 | Med | DFPO credit is 57% of benefits but UP has no DFPO; payback ignores replacement | `no_dfpo_npv`; replacement and salvage included | R |
| ECO-05 | Low | No compensation for capped homes | Cost line | R |
| FC-01 | Low | Forecaster is a French-household proxy; deficit forecaster is circular | Honest labels | R |
| DATA-01 | Med | DISCOM needs per-event household lists, SAIFI/SAIDI, imbalance, neutral current, DT-secondary phase currents | Data bundle per CONTRACT | R + E |

## C. UI and household UX (WS-C)
| ID | Sev | Issue | Fix | Verify |
|---|---|---|---|---|
| UI-01 | High | MemoryRouter: no URLs, Back leaves the app | HashRouter + legacy redirects | E |
| UI-02 | High | Charts mislabel time (19:15 drawn as 02:00); zoom loses shading | `offset` prop | E |
| UI-03 | High | "No shortfall expected" during a midnight-ending event | start_block/end_block | E |
| UI-04 | Med | List says Planned, detail says Completed | Shared lifecycle helper | E |
| UI-05 | Med | Stale event detail after approving (double approval possible) | Query invalidation | E |
| UI-06 | Med | Modify dialog: empty reserve = 0 kWh, modify auto-approves, wall-clock stamps, stale plan text, lost focus | Fix all | E |
| UI-07 | Med | Approvals not named; no bulk approval | Operator ID; bulk approve | E/R |
| UI-08 | Low | Hard-coded "Meter data 3 min old"; wrong script in error text | Derived value; correct text | T:DOC09 |
| UI-09 | Low | What-if constants hard-coded; "homes fully served" misnamed | From meta; rename | R |
| UI-10 | Low | Chart rebuilt on every step; single 624 kB bundle | Memoise; code split | R |
| UI-11 | Low | axe: unlabelled selects, contrast, landmarks, lang mixing, 360 px label overlap | Fix | E (axe) |
| UI-12 | Med | DISCOM: no SLDC intake, per-event household list, SAIFI/SAIDI, CEA alarms, feeder-open state | Implement | E/R |
| UI-13 | High | "Offline-first" not implemented (no service worker or IndexedDB; badge lies) | Service worker, IndexedDB queue, self-hosted fonts | E + T:DOC07 |
| UI-14 | Med | Non-inverter homes shown inverter text; STOP does nothing for them; complaint filed without confirmation | Separate flows; band choice; confirm step | R/E |
| UI-15 | Med | *123# collides with Airtel/BSNL codes; no USSD timeout | Placeholder short code; timeout | R |
| UI-16 | Med | Enrolment labels neighbours' income; no consent script; transliterated jargon | Fix | R |
| I18N-01 | Med | Marathi grammar, देयके, बसवणी, calques, "click below" | Fix | T:I18N01 |
| I18N-02 | Med | hi/mr day-ahead SMS lack STOP | Add | T:I18N02 |
| I18N-03 | Low | Unicode limit stated as 160 | 70 | T:I18N03 |
| UI-17 | Low | react-router advisory; e2e only smoke tests | Upgrade; real e2e | verify.sh audit, E |

## D. Documentation and claims (WS-D)
| ID | Sev | Issue | Fix | Verify |
|---|---|---|---|---|
| DOC-01 | Med | "11 years' simple payback" contradicts 146.5 years / negative NPV | Single source: results.json | T:DOC01 |
| DOC-02 | Med | "HIL" label on a seeded software replay | Rename | T:DOC02 |
| DOC-03 | Low | Docs cite commits not in history | Remove | T:DOC03 |
| DOC-04 | Low | DEMO.md replay numbers stale; demo walks Streamlit, not the React UI | Regenerate; React walkthrough | T:DOC04 |
| DOC-05 | Med | "Hardware-enforced 70% floor" | "Firmware-enforced on estimated SoC" | T:DOC05 |
| DOC-06 | Med | Missing prior art (TPDDL, ADB, JVVNL, Brookings 2014, Reguant & Wagner, Eskom, Kilokari) | RELATED_WORK | T:DOC06 |
| DOC-07 | Med | Offline claim vs implementation | Consistent | T:DOC07 |
| DOC-08 | Low | POSOCO → Grid-India; Chronos missing from notices; LoRa duty-cycle reasoning | Fix | T:DOC08 |
| DOC-09 | Med | Operating model: 11 kV feeder shedding, SLDC → per-DT caps, anti-islanding, protection coordination, IS 16444 trip behaviour, head-end latency | New OPERATIONS section + LIMITATIONS | R |
| DOC-10 | Med | Policy facts stale (Rajasthan final Apr 2026, Karnataka notified Mar 2026, MERC %, DFPO incentive), UP prepaid rollback, BESS safety rules (CEA Chapter XA), Supply Code grounds | POLICY_ALIGNMENT, OWNERSHIP_MODEL | R |
| DOC-11 | Low | LIMITATIONS "simple payback not NPV" vs WRITEUP NPV; DATA_SOURCES "no per-phase imbalance" | Reconcile | R |
| DOC-12 | Low | README quick-start must run `scripts/sync_ui_data.py` before the UI build | Document | R |
| DOC-13 | Med | Equity: Vidyut Sakhi / DAY-NRLM models, renters excluded from PM Surya Ghar, cap compensation, Gini rise | EQUITY, OWNERSHIP_MODEL | R |
| DOC-14 | Low | Headline/test-count badges must match the new results and counts | Update | R |

## E. Out-of-repo actions (code cannot close these; docs state them as open)
- **Bench evidence:** relay click, refusal at the 70% floor, RSSI/SNR log (a 2-minute clip).
- **DISCOM:** a letter of intent from a DISCOM, and agreement with the metering provider (AMISP) on a band push to at least 200 meters with latency measured.
- **Regulatory:** SERC approval for meter-based load limiting, and a DT-level battery approval route.
- **Translation:** native-speaker review of the Hindi/Marathi text.
- **USSD:** a short code assigned through an aggregator.
- **Protection:** a coordination study for the battery inverter against LT fuses and the 11 kV drop-out fuse.

## Status
To be filled in after verification.
