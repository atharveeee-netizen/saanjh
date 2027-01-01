# SAANJH: before vs after remediation

> **Who scored this:** every persona in this file is a simulated reviewer role played during our own self-review. No Schneider Electric employee, hackathon judge, DISCOM, household or investor scored SAANJH, and none of these numbers is an official score.

**Baseline:** upstream `f633251` (evaluated 5 Dec 2026). **After:** the `remediation` branch, delivered as one squashed patch plus a git bundle.

**How it was checked:**
- the repo's CI workflow, run locally;
- 4 independent engineering reviewers (simulation and economics; gateway, firmware and security; tests and claims; front-end);
- 4 personas (hackathon judge; DISCOM operator; household and SHG operator; impact investor), who used the real UI through a browser and checked facts on the web;
- two re-verification rounds and a final spot-check;
- `remediation/verify.sh`, run on a fresh clone with the patch applied.

## 1. Scorecards
| Reviewer | Before | After |
|---|---|---|
| Simulated hackathon judge (our own self-review role, not a Schneider Electric score) | 31/50 | **33/50** (after one interim re-score of 32) |
| DISCOM sub-division AE | "Pilot only, no battery first" | "Decision support for the SDO; pilot on one battery DT with a SERC order" |
| Household / SHG operator | Offline-first false; no-inverter homes misled; translation errors | Offline queue real and verified; opt-out consistent across USSD/SMS; screens fit; native-speaker review still pending |
| Impact investor | No equity; conditional ₹40–60L grant | Same verdict, stronger: tranched grant, tranche 1 with no battery; every number recomputed and matching |

## 2. Engineering
| | Before | After |
|---|---|---|
| Python tests | 117 | **261**, including behavioural regression tests checked by putting the original bug back |
| Firmware native tests | 34 | **82** (HMAC RFC 4231 vectors, replay window, heartbeat, plausibility, power limit, airtime) |
| UI end-to-end | 15, render smoke only | **92**: behavioural, axe accessibility, offline, API mode, simulated deploy, Home and City Grid |
| Fresh-clone CI (`verify.sh`) | n/a | All stages pass, e2e passes 3 runs in a row with no retries, replay output reproducible, keyless firmware build refused |
| LoRa security | Unauthenticated, replayable | Protocol v2: HMAC-SHA256/4-byte MAC, 64-entry anti-replay window kept across reboots, replayed ACKs ignored, per-deployment key required |
| Gateway robustness | Crashed on a short frame, leaving nodes discharging | Fail-safe loop, cancels on every exit path, periodic commits, SIGTERM handled |
| Radio regulation | "No duty-cycle limit" (wrong) | ≤1% duty under G.S.R. 853(E) 2021, with a limiter; telemetry every 60 s |
| UI | MemoryRouter, charts drawn at wrong times, stale cache, fake offline, 615 kB bundle | Hash routing with the DT in the URL; correct charts; real offline queue; 289 kB entry chunk; 1.9 MB precache |

## 3. Findings and claims
| | Before | After |
|---|---|---|
| Headline | "98% vs 59%", with the baseline weakened by LT-feeder granularity | **Two regimes stated up front.** With DT-level allocation: 59 → 71 → 75 → 97.9% (peri-urban) and 62 → 74 → 81 → 99.6% (mixed urban), for today's LT-feeder rotation → per-home rotation → SAANJH without battery → SAANJH. Under 11 kV feeder opening (today's practice): **+0 points**. Meter re-trips and lockout count as outage |
| What drives the gain | Not stated | The battery supplies most of the energy; the band's value is equity, not energy |
| Economics | 146.5-year payback in some docs, "11-year payback" in others | One source of truth. Right-sized new LFP base case. NPV without DFPO −₹22.1 L / −₹17.2 L. **Never pays back as a DISCOM asset**: a public-good case judged on cost per household-hour and value of lost load |
| Evidence labels | "Hardware-in-the-loop" for a software replay; "hardware-enforced" floor | Seeded software replay; firmware-enforced reserve on estimated SoC; hardware **BENCH-PENDING** everywhere |
| Data bugs | 90 of 303 events exported with zeroed outcomes (midnight); SAIFI counted per 15-min block | Fixed and tested; SAIFI per outage spell; roll-up by feeder and sub-division counts unequipped DTs at baseline |
| Prior art and policy | Missing or stale | TPDDL/ADB, JVVNL, Kilokari, Brookings 2014, Reguant & Wagner and Eskom cited; RERC/KERC/CEA/UP facts updated with sources |

## 4. Still open (cannot be fixed in code)
1. **Hardware bench.** Run `env:bench1` on the team's RAK4631 (`firmware/rak4631_node/BENCH_ONE_BOARD.md`), then build the control path (relay, INA226, battery). This is the judge's top request.
2. **DISCOM letter and AMISP head-end latency trial:** push the band to ≥200 meters in under 15 minutes. This is pilot gate 1.
3. **SERC pilot order** for meter-based load limiting, and M&V method acceptance.
4. **Native-speaker review** of the Hindi and Marathi text.
5. **A USSD short code** from an aggregator.
6. **A protection-coordination study** for the battery inverter.

**Strategic note for the pitch:** the judge's main remaining question is "why the band, if the battery does the energy work?" The deck answers it: the band is how every home stays partly on instead of some going fully off, and it runs on meters already being installed under RDSS. Rehearse that answer.

## 5. A note on the teammate's hardware video
It shows an environmental sensor kit (SCD41, BME680-type, LIS3DH, INMP441, TMP117) around a RAK4631. It is **not** SAANJH control-path evidence; see `remediation/HARDWARE_VIDEO_REVIEW.md`. The RAK4631 and TMP117 from that kit are enough to record the one-board bench demo.
