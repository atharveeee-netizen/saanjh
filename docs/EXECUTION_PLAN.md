# Execution plan - Tier 1-3 improvements

**Status:** active
**Started:** 3 December 2026
**Working deadline:** 7 December 2026, 23:59 IST (YouNoodle)
**Repository:** `https://github.com/atharveeee-netizen/saanjh`
**Baseline:** `54e9bae` (clean, `HEAD == origin/main`, CI run 19 green)

This plan turns the post-review gap analysis into a controlled delivery campaign. It
covers three tiers:

* **Tier 1 - evidence and narrative.** Documents that let a reviewer verify every claim,
  understand the prior art, and see a credible pilot and policy path.
* **Tier 2 - engineering assurance.** CI for the React console, a documented API, an
  OpenADR adapter, database backup/restore, fault-injection tests, and a reproducible
  container deployment.
* **Tier 3 - product and UX.** A multi-DT portfolio view, a USSD fallback for feature
  phones, and a transparent what-if calculator.

The tiers can run in parallel **only where they do not touch the same files**. Documents
are independent and can be drafted in parallel. Code changes to shared files
(`backend/main.py`, `gateway/`, `.github/workflows/ci.yml`, `ui/src/App.tsx`,
`ui/src/console/Shell.tsx`) are serialised. Every batch ends at a green test gate and a
commit. Code batches are pushed only after their gate passes.

## 1. Ground rules

1. **Never invent evidence.** Every result number must come from a committed results
   file or be clearly labelled illustrative. Hardware and radio claims stay at
   "logic-tested, bench-pending" until `gateway/data/live_summary.json` exists.
2. **Keep the annual result frozen.** `simulation/results/results.json` and tag
   `v0.9-baseline` are not touched. New analyses are separate bundles.
3. **No model retraining.** The committed models and forecasts are sufficient for this
   submission.
4. **Safety scope.** The prototype remains a <=12 V DC bench. No mains wiring, no
   certified-product claims. A production pilot needs a certified ESS and a licensed
   electrician.
5. **Preserve the gates.** The 95 Python tests, 34 native tests, three firmware images,
   dashboard, contracts, and docs render must stay green. Test counts are updated only
   after a verified run.
6. **Git cadence.** One logical commit per workstream. Push after the gate passes.
   Never push a red commit. If a push fails CI, fix forward immediately or revert.
7. **Honest labels.** Use REAL DATA, CALIBRATED TO REAL DATA, SIMULATED, TESTED,
   SEEDED REPLAY, and BENCH-PENDING exactly as defined in `docs/LIMITATIONS.md`.

## 2. Schedule reality check

The official YouNoodle page has shown a Prototype Phase ending 22 November 2026, with
top teams announced 6 December 2026 and the finale in January 2027. The repository has
worked to 7 December 2026. **Verify the portal before spending the remaining days on
Tier 3.** If the portal is closed, the repository and write-up are still the deliverable
of record; do not fabricate a submission confirmation.

Priority if time compresses:

1. Tier 1 documents and the corrected write-up (highest scoring, lowest risk).
2. Tier 2 CI, API docs, backup/restore, and fault tests (proves engineering quality).
3. Tier 3 portfolio, USSD, and what-if (differentiation, but not submission-critical).

## 3. Workstream map

| ID | Tier | Deliverable | Primary files | Depends on | Risk | Gate |
|---|---|---|---|---|---|---|
| T1-A | 1 | Prior art and evidence index | `docs/RELATED_WORK.md`, `docs/EVIDENCE_INDEX.md`, `docs/RELIABILITY_METRICS.md` | none | low | links resolve; numbers trace to JSON |
| T1-B | 1 | Pilot, policy, equity | `docs/PILOT_PROTOCOL.md`, `docs/POLICY_ALIGNMENT.md`, `docs/EQUITY.md` | T1-A metrics | low | no unsourced numeric claims |
| T1-C | 1 | Assurance documents | `docs/FMEA.md`, `docs/SECURITY.md`, `docs/CARBON.md`, `docs/FAQ.md` | T1-A, T1-B | low | consistent with `LIMITATIONS.md` |
| T1-D | 1 | Narrative integration | `docs/WRITEUP.md`, `docs/PROJECT_BRIEF.md`, `README.md`, `docs/SUBMISSION_CHECKLIST.md`, `docs/LIMITATIONS.md`, `.spec/Tracker.md` | T1-A..C | medium | `render_results.py --check`; links |
| T2-A | 2 | UI data sync and CI job | `scripts/sync_ui_data.py`, `.github/workflows/ci.yml`, `scripts/run_all.py` | T1-D | medium | `npm ci`, typecheck, build, Playwright |
| T2-B | 2 | API docs and OpenAPI export | `docs/API.md`, `scripts/export_openapi.py`, `docs/openapi.json`, `tests/test_openapi.py` | T2-A | low | schema check is deterministic |
| T2-C | 2 | OpenADR 2.0b adapter | `gateway/openadr.py`, `tests/test_openadr.py`, `docs/API.md` | T2-B | medium | XML round-trip and validation tests |
| T2-D | 2 | SQLite backup/restore | `gateway/backup.py`, `tests/test_backup.py`, `docs/OPERATIONS.md` | T2-C | low | integrity check and restore test |
| T2-E | 2 | Fault injection and soak | `tests/test_fault_injection.py`, `tests/test_soak.py` | T2-D | medium | no reserve breach; bounded runtime |
| T2-F | 2 | Container deployment | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, CI config check | T2-E | medium | `docker compose config` |
| T3-A | 3 | Portfolio / DFPO view | `ui/src/console/Portfolio.tsx`, `ui/src/data/fleet.ts`, routes | T2-A | medium | typecheck, build, e2e |
| T3-B | 3 | USSD fallback | `ui/src/household/Ussd.tsx`, routes, `ui/src/i18n.ts` | T3-A | medium | typecheck, build, e2e |
| T3-C | 3 | What-if calculator | `ui/src/console/WhatIf.tsx`, routes | T3-B | medium | typecheck, build, e2e |
| T3-D | 3 | Enrolment/agent polish | `ui/src/operator/OperatorApp.tsx`, `ui/src/household/Messages.tsx` | T3-C | low | only if time remains |

## 4. Parallelisation rules

**Safe to parallelise**

* Independent Markdown documents in `docs/` (T1-A, T1-B, T1-C).
* Read-only inspection of results JSON and existing code.
* Test authoring in separate new files.
* UI page authoring in new files, before route integration.

**Must be serialised**

* Edits to `docs/WRITEUP.md`, `docs/PROJECT_BRIEF.md`, `README.md`,
  `docs/SUBMISSION_CHECKLIST.md`, `docs/LIMITATIONS.md`, `.spec/Tracker.md`.
* Edits to `backend/main.py`, `gateway/service.py`, `gateway/protocol.py`,
  `.github/workflows/ci.yml`, `scripts/run_all.py`.
* Edits to `ui/src/App.tsx`, `ui/src/main.tsx`, `ui/src/console/Shell.tsx`,
  `ui/e2e/console.spec.ts`.
* Any change that alters test counts or CI duration.

**Rule:** if two workstreams need the same file, the later one rebases on the earlier
commit rather than editing the same working tree concurrently.

## 5. Detailed workstreams

### T1-A - Prior art and evidence index

**`docs/RELATED_WORK.md`**

* Desk review of Indian and international precedents: JVVNL Jaipur ADR, BSES Yamuna ADR,
  Tata Power-DDL behavioural DR, BRPL Kilokari BESS, Perinjanam community BESS,
  SparkMeter, SteamaCo, Husk, Okra Solar, OpenEMS, FlexMeasures/EMHASS,
  OpenEnergyMonitor, OpenADR, Eskom load limiting, AutoGrid/Uplight, Schneider
  ADMS/DERMS.
* A comparison table with columns: programme, geography, who participates, mechanism,
  reported outcome, what SAANJH learns, source.
* A "what is genuinely different" section: guaranteed essential supply per home, universal
  DT coverage, equity as a constraint, fail-safe edge control, low-cost hardware, open
  protocols, evidence discipline.
* A "what SAANJH does not claim" section: not the first ADR, not the first BESS, not the
  first VPP, not field-proven.
* Replace the unsourced "17-20% peak cut" claim with qualified wording and a source note.

**`docs/EVIDENCE_INDEX.md`**

* One table mapping every major claim to its file, label, reproduction command, and status.
* A ten-minute verification path for a reviewer.
* A list of claims that are not yet supported (live radio, bench relay timing, field
  household response, tariff approval, cyber review).

**`docs/RELIABILITY_METRICS.md`**

* Definitions and formulas for SAIDI, SAIFI, CAIDI, ASAI, essential-supply availability,
  window availability, brownout hours, unserved energy, reserve breach, command success,
  telemetry success, latency, and the equity metrics (Gini, max/median, share affected).
* Where each is computed in the repository.
* Reporting conventions and caveats.
* Mapping to regulatory reporting language.

**Acceptance:** every numeric example is read from a committed JSON file; no dead links;
the three documents agree with `docs/LIMITATIONS.md`.

### T1-B - Pilot, policy, equity

**`docs/PILOT_PROTOCOL.md`**

* Hypotheses and endpoints.
* Pragmatic quasi-experimental design: treatment DT plus matched control DT, four-week
  baseline, twelve-week intervention, pre-registered analysis.
* Site selection, sample size, consent, data protection, safety, governance.
* Measurement plan: smart-meter data, DT meter, gateway logs, voltage monitors, surveys,
  complaints, costs.
* Analysis: intention-to-treat, difference-in-differences, mixed-effects models,
  subgroup and equity analysis.
* Go/no-go criteria, timeline, budget categories, risks.

**`docs/POLICY_ALIGNMENT.md`**

* Indian policy context: Electricity Act 2003, RDSS, Smart Meter National Programme,
  state demand-flexibility obligations, ToD tariffs, CEA distribution code, OpenADR and
  metering standards, DPDP Act 2023.
* State table for Maharashtra, Karnataka, Rajasthan, Uttar Pradesh, Delhi, Tamil Nadu,
  Kerala; mark unverified entries explicitly.
* Regulatory asks and gaps.
* Standards map: OpenADR 2.0b, DLMS/COSEM, OCPP, IEC 61850, MQTT/TLS.
* Data protection, accessibility, and consumer-protection alignment.

**`docs/EQUITY.md`**

* Definition: equal essential supply, not equal energy.
* Who benefits, who pays, who decides.
* Metrics from `simulation/results/low_income.json` and `reliability.json`.
* Safeguards: opt-out, critical-load register, local-language consent, USSD/SMS, local
  operator, grievance route, no new disconnection penalty.
* Risks: elite capture, battery siting, operator bias, gender data gap, privacy.
* What the pilot will measure.

**Acceptance:** no invented programme details; state-level facts either cited or marked
"verify"; equity numbers trace to JSON.

### T1-C - Assurance documents

**`docs/FMEA.md`**

* Failure modes across node, radio, gateway, battery, data, cyber, and operations.
* Severity, occurrence, detection, RPN, mitigation, evidence, residual risk.
* Top ten risks and the test that covers each.
* Explicit statement that RPN is qualitative, not a reliability prediction.

**`docs/SECURITY.md`**

* Assets and threat model.
* Current controls: CRC, sequence numbers, reserve and opt-out, network isolation,
  data minimisation.
* Exploratory HMAC/anti-replay primitives in `gateway/protocol.py`; not yet wired into
  the frame.
* Production architecture: per-node keys, secure element, frame MIC, anti-replay,
  signed firmware, secure boot, TLS, RBAC, audit logs, key rotation.
* DPDP Act 2023 alignment, incident response, security test plan, known gaps.

**`docs/CARBON.md`**

* Boundary and method, with formulas only; no fabricated result.
* Marginal emissions, charging mix, round-trip losses, second-life allocation, embodied
  carbon, avoided diesel.
* What the pilot must measure before any carbon claim is made.

**`docs/FAQ.md`**

* 25-30 reviewer questions with short, honest answers.
* Grouped by problem, solution, evidence, hardware, safety, economics, policy, privacy,
  scalability, and next steps.

**Acceptance:** consistent with `docs/LIMITATIONS.md`; no unsupported numeric claim; all
new documents linked from the README documentation map.

### T1-D - Narrative integration

* Rewrite `docs/WRITEUP.md` section 10 as a sourced competitive matrix. Remove the
  unsourced "17-20% peak cut" cell. Add a short "what is different" paragraph.
* Correct the same claim in `docs/PROJECT_BRIEF.md`.
* Add a documentation map to `README.md`.
* Update `docs/SUBMISSION_CHECKLIST.md` with new artefacts, the correct test counts, and
  the portal-date warning.
* Update `docs/LIMITATIONS.md` and `.spec/Tracker.md` only after the final test run.
* Run `python scripts/render_results.py --check` and the docs link check.

**Acceptance:** no stale test count; no unsourced claim; all links resolve; rendered
sections unchanged.

### T2-A - UI data sync and CI job

* Add `scripts/sync_ui_data.py`:
  * copies `backend/data/` to `ui/public/data/`;
  * `--check` compares file sets and hashes without writing;
  * `--source` and `--dest` for tests.
* Add a `ui` job to `.github/workflows/ci.yml`:
  * Node 22, `npm ci`;
  * copy data with Python or shell;
  * `npm run typecheck`, `npm run build`;
  * install Chromium and run `npm run test:e2e`.
* Add the sync stage to `scripts/run_all.py` so a fresh clone can build the UI.
* Add `tests/test_ui_data_sync.py`.

**Gate:** local `npm ci`, typecheck, build, and Playwright all pass; CI `ui` job green.

### T2-B - API docs and OpenAPI export

* Add `docs/API.md`: endpoint table, request/response examples, replay clock, error codes,
  data labels, OpenAPI URL, and the OpenADR endpoint plan.
* Add `scripts/export_openapi.py` with `--check`.
* Commit `docs/openapi.json`.
* Add `tests/test_openapi.py` asserting route coverage and schema validity.
* Add the check to CI and `run_all.py`.

**Gate:** `python scripts/export_openapi.py --check` exits 0; API tests pass.

### T2-C - OpenADR 2.0b adapter

* Add `gateway/openadr.py`:
  * `DemandResponseEvent` dataclass;
  * `to_oadr_distribute_event()` producing OpenADR 2.0b XML;
  * `to_oadr_created_event()` and `to_oadr_report()` helpers;
  * `from_oadr_event()` parser with validation;
  * a CLI for a sample event.
* Add `tests/test_openadr.py`: XML namespace and required fields, round-trip, invalid
  input, report payload.
* Document the adapter in `docs/API.md` and `docs/POLICY_ALIGNMENT.md`.

**Gate:** adapter tests pass; XML parses with `xml.etree.ElementTree`; no new runtime
dependency.

### T2-D - SQLite backup/restore and operations runbook

* Add `gateway/backup.py`:
  * `backup_database(src, dst)` using the SQLite backup API;
  * `verify_database(path)` with `PRAGMA integrity_check`;
  * `restore_database(backup, dst)` with a verified atomic replace;
  * CLI: `backup`, `verify`, `restore`.
* Add `tests/test_backup.py`: round-trip, corrupt-file detection, missing-file handling.
* Add `docs/OPERATIONS.md`: daily checks, backup schedule, retention, restore drill,
  incident response, log locations, health checks.

**Gate:** backup/restore test passes on Windows and Linux paths.

### T2-E - Fault injection and soak tests

* Add `tests/test_fault_injection.py`:
  * bad magic, bad CRC, short frame, unknown message type;
  * duplicate command and anti-replay window;
  * stale telemetry, offline node, opted-out node;
  * 100% packet loss replay;
  * corrupted SQLite backup.
* Add `tests/test_soak.py`: a bounded multi-hour replay with invariants
  (`reserve_breaches == 0`, `soc_min_pct >= 70`, command counts consistent).
* Keep the soak under 30 seconds.

**Gate:** full `pytest -q` passes; no test depends on wall-clock timing.

### T2-F - Container deployment

* Add `Dockerfile` (Python 3.11 slim) for the API and dashboard.
* Add `docker-compose.yml` with `api` and `dashboard` services, health checks, and
  read-only mounts where possible.
* Add `.dockerignore`.
* Add a CI job that runs `docker compose config` (no full build) to catch YAML errors.
* Document local use in `docs/API.md` or `docs/OPERATIONS.md`.

**Gate:** `docker compose config` exits 0; the API container responds on `/api/meta`.

### T3-A - Portfolio / DFPO view

* Add `ui/src/data/fleet.ts` with the shared `FleetRow` type and `useFleet()` hook.
* Refactor `ui/src/console/Fleet.tsx` to use it.
* Add `ui/src/console/Portfolio.tsx`:
  * portfolio KPIs: DTs, homes, aggregate P90 risk, weighted outage hours, DTs at risk;
  * sortable table with risk badges and segment mix;
  * drill-down sets the active DT and opens the overview;
  * explicit "DFPO" explanation and data label.
* Add route, nav item, `main.tsx` start token, and e2e screen.

**Gate:** typecheck, build, e2e; no new dependency.

### T3-B - USSD fallback

* Add `ui/src/household/Ussd.tsx`: a `*123#` menu tree in English, Hindi, and Marathi.
* Menus: my supply, next shortfall, my band, report a problem, stop SAANJH, language.
* Use the replay event time when available; otherwise show a labelled demo state.
* Add route, start token, e2e screen, and a link from the household messages page.

**Gate:** typecheck, build, e2e; text fits a 160-character SMS where relevant.

### T3-C - What-if calculator

* Add `ui/src/console/WhatIf.tsx`:
  * inputs: homes, community battery kWh, inverter adoption, shortfall hours, band W;
  * transparent energy-balance formula;
  * outputs: essential demand, battery energy, inverter energy, served fraction,
    unserved kWh, homes fully served;
  * a prominent label: "Illustrative energy balance, not a simulation result";
  * a link to the committed low-income and reliability bundles.
* Add route, nav item, start token, and e2e screen.

**Gate:** typecheck, build, e2e; formula documented in the page and in
`docs/RELIABILITY_METRICS.md`.

### T3-D - Enrolment and agent polish (only if time remains)

* Add a USSD/SMS fallback note to the enrolment flow.
* Add a "print enrolment slip" action if it can be done without new dependencies.
* Do not refactor working screens for style alone.

## 6. Test gates

Run after every code batch:

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m simulation.contracts
.venv\Scripts\python.exe scripts\render_results.py --check
.venv\Scripts\python.exe scripts\export_openapi.py --check
```

Run after firmware-affecting changes (none planned, but verify before submission):

```powershell
cd firmware\rak4631_node
pio run -e node101 -e node102 -e node103
pio test -e native
```

Run after UI changes:

```powershell
cd ui
npm ci
npm run typecheck
npm run build
npm run test:e2e
```

Run the dashboard health check:

```powershell
streamlit run dashboard\app.py --server.port 8599
# GET http://localhost:8599/_stcore/health -> 200
```

Run the one-command gate before the final push:

```powershell
.venv\Scripts\python.exe scripts\run_all.py --quick
```

## 7. Commit and push sequence

Each row is a separate commit. Push after the gate passes. If CI fails, fix forward in a
new commit; do not force-push `main`.

| # | Commit message | Contents | Gate | Push |
|---|---|---|---|---|
| 1 | `docs: add tiered execution plan` | `docs/EXECUTION_PLAN.md` | links only | yes |
| 2 | `docs: add prior art, evidence index and reliability metrics` | T1-A | docs check | yes |
| 3 | `docs: add pilot protocol, policy alignment and equity analysis` | T1-B | docs check | yes |
| 4 | `docs: add FMEA, security, carbon and FAQ` | T1-C | docs check | yes |
| 5 | `docs: integrate related work and correct unsourced claim` | T1-D | `render_results.py --check`, pytest | yes |
| 6 | `ci: add UI data sync and Playwright job` | T2-A | pytest, npm typecheck/build/e2e | yes |
| 7 | `feat(api): export OpenAPI schema and document endpoints` | T2-B | pytest, schema check | yes |
| 8 | `feat(gateway): add OpenADR 2.0b adapter` | T2-C | pytest | yes |
| 9 | `feat(gateway): add SQLite backup and restore` | T2-D | pytest | yes |
| 10 | `test: add fault-injection and bounded soak coverage` | T2-E | pytest | yes |
| 11 | `build: add container deployment for API and dashboard` | T2-F | compose config | yes |
| 12 | `feat(ui): add portfolio and DFPO view` | T3-A | typecheck/build/e2e | yes |
| 13 | `feat(ui): add USSD fallback` | T3-B | typecheck/build/e2e | yes |
| 14 | `feat(ui): add transparent what-if calculator` | T3-C | typecheck/build/e2e | yes |
| 15 | `docs: finalize test counts and submission checklist` | T1-D final pass | full gate | yes |

If a commit touches both docs and code, split it. If a commit changes a test count,
update every reference in the same commit.

## 8. Rollback points

* **Before each push:** `git reset --soft HEAD~1` is safe for an unpushed local commit.
* **After a red push:** revert the commit with `git revert <sha>` and push the revert.
  Do not rewrite `main`.
* **UI regression:** the console is not required for the Python gates; revert the UI
  commit and keep the docs/API work.
* **OpenADR or backup regression:** these modules are additive; remove the new module and
  its tests without touching the existing gateway path.
* **Data sync regression:** `ui/public/data` is generated and git-ignored; delete it and
  re-run the sync script.

## 9. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Portal deadline already passed | Medium | High | Verify YouNoodle first; keep the repo submission-ready regardless |
| UI dependencies fail to install | Medium | Medium | Pin Node 22; commit `package-lock.json`; CI uses `npm ci` |
| Playwright is flaky in CI | Medium | Medium | One worker, retries 1, explicit waits, screenshots on failure |
| New docs make unsourced claims | Medium | High | Evidence index; cite or mark "verify"; no invented numbers |
| Test count references drift | High | Low | Search for `95` and `34` before the final commit |
| Docker is unavailable locally | Medium | Low | Validate YAML with Python; CI runs `docker compose config` |
| OpenADR XML namespaces differ | Medium | Medium | Test with `ElementTree`; keep the adapter mapping narrow |
| SQLite file locks on Windows | Medium | Medium | Close connections; use temp files; retry once |
| Tier 3 delays Tier 1/2 | Medium | High | Timebox Tier 3; ship Tier 1/2 first |

## 10. Definition of done

The campaign is done when:

1. All Tier 1 documents exist, are linked from the README, and contain no unsourced
   numeric claims.
2. The write-up's prior-art section is sourced and the "17-20% peak cut" claim is gone.
3. The UI CI job passes typecheck, build, and Playwright.
4. The OpenAPI schema is committed and checked.
5. The OpenADR adapter, backup/restore, and fault-injection tests pass.
6. The portfolio, USSD, and what-if screens render in the built UI and pass e2e.
7. `pytest -q` reports the new count with zero failures; native tests remain 34/34.
8. `python scripts/run_all.py --quick` completes.
9. The dashboard health endpoint returns 200.
10. `git status` is clean, every commit is pushed, and CI is green.
11. `docs/LIMITATIONS.md` still states the hardware and field-evidence gaps honestly.

## 11. Status log

| Date | Workstream | State | Commit | Notes |
|---|---|---|---|---|
| 3 Dec 2026 | Plan | done | `bc3b475` | `docs/EXECUTION_PLAN.md` |
| 3 Dec 2026 | T1-A | done | `82f5583` | `RELATED_WORK.md`, `EVIDENCE_INDEX.md`, `RELIABILITY_METRICS.md` |
| 3 Dec 2026 | T1-B | done | `2ab8804` | `PILOT_PROTOCOL.md`, `POLICY_ALIGNMENT.md`, `EQUITY.md` |
| 3 Dec 2026 | T1-C | done | `6d1c7e9` | `FMEA.md`, `SECURITY.md`, `CARBON.md`, `FAQ.md` |
| 3 Dec 2026 | T1-D (narrative) | done | `5164857` | `WRITEUP.md` §10, `PROJECT_BRIEF.md`, `README.md`, `SUBMISSION_CHECKLIST.md` |
| 3 Dec 2026 | T2-A | done | `d70e3a1` | `sync_ui_data.py`, UI CI job, `run_all.py` sync |
| 3 Dec 2026 | T2-B | done | `b74a216` | `docs/API.md`, `export_openapi.py`, `docs/openapi.json` |
| 3 Dec 2026 | T2-C | done | `036d024` | `gateway/openadr.py`, `tests/test_openadr.py` |
| 3 Dec 2026 | T2-D | done | `a4c38a9` | `gateway/backup.py`, `tests/test_backup.py`, `docs/OPERATIONS.md` |
| 3 Dec 2026 | T2-E | done | `c601075`, `0a8a123` | `tests/test_fault_injection.py`, `tests/test_soak.py` |
| 3 Dec 2026 | T2-F | done | `9301462` | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, CI compose check |
| 3 Dec 2026 | T3-A | done | `36050d8` | `ui/src/data/fleet.ts`, `Portfolio.tsx`, `Fleet.tsx` refactor |
| 3 Dec 2026 | T3-B | done | `4e253a4` | `ui/src/household/Ussd.tsx`, `i18n.ts`, links |
| 3 Dec 2026 | T3-C | done | `c821660` | `ui/src/console/WhatIf.tsx`, formula in `RELIABILITY_METRICS.md` |
| 3 Dec 2026 | T3-D | done | `7d93622` | `OperatorApp.tsx` USSD note & print slip action |
| 3 Dec 2026 | T1-D (final) | done | `25b0ee4` | Updated test counts (114 Python / 34 native), docs links & tracker |
| 3 Dec 2026 | CI UI fix | done | — | Regenerated `ui/package-lock.json` (`playwright-core@1.57.0` peer) and pinned Node 22 in CI |

Note: Node.js/npm was not preinstalled on this Windows host; `npm ci`, `npm run typecheck`, `npm run build`, and all 15 Playwright e2e tests were verified locally via portable Node v22.23.5 in addition to the GitHub Actions `ui` job.
