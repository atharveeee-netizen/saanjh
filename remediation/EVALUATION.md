# SAANJH: Evaluation Report

> **Who scored this:** every persona in this file is a simulated reviewer role played during our own self-review. No Schneider Electric employee, hackathon judge, DISCOM, household or investor scored SAANJH, and none of these numbers is an official score.

**Repo:** github.com/atharveeee-netizen/saanjh (one commit, `f633251`) · **Evaluated:** 2026-12-05
**Method:**
- Ran the repo's CI workflow locally.
- Ran 4 engineering review agents: simulation, gateway/firmware/backend, tests/claims, front-end.
- Ran 4 persona agents: hackathon judge, DISCOM operator, household + SHG operator, impact investor. They used the real UI in Playwright and checked facts on the web.
- Re-checked the key findings myself.

---

## 1. Bottom line

**This is a strong hackathon submission: about 7.5/10.**

**Strengths:**
- The engineering is thorough and the work is unusually honest about its evidence.
- CI is fully green.
- The energy accounting is sound, and the firmware and gateway protocol agree byte for byte.
- The documents openly admit uncomfortable facts, such as a negative NPV and forecasts that barely beat a naive one.

**Weaknesses:**
- **The headline result is framed generously.** About a third of the 59%→98% gain comes from a coarse baseline. Most of what remains comes from a community battery sized to the deficit, not from the coordination software.
- **The operating model doesn't match how Indian load shedding works.** DISCOMs shed by opening 11 kV feeders, which kills the transformer the system relies on.
- **Some UI claims don't hold.** "Offline-first" isn't implemented, and "hardware-in-the-loop" is a simulated replay.
- **There are real bugs** in the gateway, the data export and the UI.

| Persona | Verdict |
|---|---|
| Simulated hackathon judge (our own self-review role, not a Schneider Electric score) | **31/50**. Innovation 7, Feasibility 6, Impact 7, Business 4, Presentation 7 |
| DISCOM sub-division operator | **Pilot only**, on 1–2 transformers, with no battery at first |
| Household / SHG operator | Usable for literate inverter owners; excludes the no-inverter majority in places |
| Impact investor | **No to equity; conditional yes to a ₹40–60L pilot grant** |

---

## 2. CI workflow: all green (run locally)

| Step | Result |
|---|---|
| `python -m simulation.contracts` | ✅ |
| `pytest -q` | ✅ **117 passed** (53 s) |
| `render_results.py --check` (docs match results.json) | ✅ |
| `export_openapi.py --check` | ✅ |
| Gateway replay + re-validate | ✅ |
| `run_all.py --quick` | ✅ |
| UI data sync, typecheck, build | ✅ |
| Playwright e2e | ✅ **15 passed** |
| Firmware native tests (PlatformIO) | ✅ **34/34** |
| Firmware build (`node101`) | ✅ |
| Docker build / compose | ⏭️ not run: no Docker daemon in this container |

The README badge counts (117 / 34 / 15) are accurate.

**Minor:** the replay step rewrites the committed `gateway/data/*.csv` and `.sqlite`. I restored them and nothing was committed.

---

## 3. Verified bugs (most severe first)

| # | Severity | Where | Bug | Verified by |
|---|---|---|---|---|
| 1 | **High** | `gateway/service.py:521-543` | A frame with a valid CRC but a short payload raises `struct.error`. Only `ValueError` is caught, so the live gateway crashes. It sends no cancel commands, so nodes keep discharging for up to 45 min, and all logged data is lost because `Store` commits only on close. SIGTERM isn't handled either. With no MAC on frames, anyone with a radio can trigger this. | Agent reproduced; I confirmed the except clause |
| 2 | **High** | `backend/export.py:106` | Event end `"00:00"` isn't treated as midnight (only `"24:00"` is), so `iloc[b0:0]` is an empty slice. **73 of 230 events** show 0 deficit and 0 outage avoided, though one (EV-0423-0506-2030) shed 146 homes and used 73.5 kWh of battery. The same function hard-codes `status: "planned"`, so every past event shows "Planned". | I confirmed in data and code |
| 3 | **High** | firmware + `gateway/protocol.py:193-232` | No authentication or replay protection on LoRa. A captured command replayed later is accepted again with a fresh 45-min deadline. The HMAC and anti-replay code exists but is never called. | Agent compiled the firmware natively and replayed a frame |
| 4 | High | `ui/src/design/TimeSeriesChart.tsx`, `EventDetail.tsx:39-53` | Charts label time by array index. A 19:15–22:15 event is drawn as **02:00–05:00**, and zoomed Overview charts restart at 00:00 and lose the shortfall shading. | I confirmed from the screenshot |
| 5 | High | `ui/src/main.tsx` | `MemoryRouter`: the URL never changes, Back leaves the app, deep links and refresh don't work, and operators can't share a link. | Agent and I confirmed |
| 6 | Med-High | `gateway/registry.py:46`, `service.py:611`, firmware `main.cpp:173` | Live dispatch sizing doesn't match the firmware. Firmware reports 0 W load while the relay is off, so the gateway turns every command into 50 W. Firmware ignores `power_limit_w`. The gateway assumes a 1800 Wh battery; the node has 76.8 Wh. Live commands always use `seq=0`. | Agent ran it |
| 7 | Medium | `ui/src/console/Overview.tsx:67` | After approving on the Overview, the event detail is stale (`staleTime: Infinity`), so the plan can be approved twice. | Agent reproduced |
| 8 | Medium | `gateway/lora_driver.py:147-203` | The fallback SX1262 driver gets packet params, RX buffer status order and ReadBuffer wrong against the datasheet. The default driver is unaffected. | Agent read against the datasheet; not run |
| 9 | Medium | `ui/src/console/ModifyPlanDialog.tsx` | An empty reserve field saves as 0 kWh. "Modify" also auto-approves. Actions are stamped with the real wall-clock time on a 2023 replay. | Agent |
| 10 | Low | Various | `Shell.tsx:105` hard-codes "Meter data 3 min old". Error text names the wrong script. The USSD note says 160 characters, but Hindi/Marathi Unicode allows 70. Hindi/Marathi SMS omit "Reply STOP". | Agents |

---

## 4. Do the headline claims hold?

**Claim:** "98% vs 59% essential-supply availability; 240 → 10.8 h/home/yr disconnection."

- **Reproducible:** yes. A seed-0 rerun gave 59.4% / 98.6%, against the published 30-seed means of 59.3% / 98.2%. Nothing is hard-coded. The energy balance is asserted every block, and battery charge, efficiency and SoC bounds are handled correctly.
- **But the baseline sheds whole LT feeders** (`lt_feeders: 4`), while SAANJH sheds one home at a time through smart meters. Giving the baseline the same per-home rotation raises it to **71%** (74% on mixed urban).
- **The battery does most of the work.** Breakdown: roughly **71% → 77%** with SAANJH's flexibility only, then **98%** with the battery. The battery is 100 kWh / 40 kW on a DT with a **72 kW peak**, and it fully covers 79% of event-days. Sensitivity: 0 / 50 / 100 / 200 kWh gives 76 / 93 / 98 / 99.9%.
- **"240 h" covers only the shortfall half of outages** (`deficit_share: 0.5`). Fault outages are excluded, and the README sentence doesn't say so.
- **The meter band is modelled as a 15-minute average cap.** A real IS 16444 meter trips and reconnects. Trips aren't counted as outages.
- **Forecasting doesn't feed the annual headline.** The XGBoost model is trained on one French household from UCI and barely beats persistence (MAE 0.309 vs 0.323). `forecast.py:26` hard-codes weekday and month. I found no data leakage.
- **The PyPSA "validation"** is a 1-bus, 1-line model used only in a legacy single-day case. It validates nothing in the headline.

**Fair framing:** *"A right-sized community battery plus meter-based essential bands lifts essential supply from about 71% to about 98% in simulation."*

---

## 5. Domain and real-world viability (from the personas)

**Operating model (DISCOM, judge):**
- The SLDC orders "cut X MW", and substations open **whole 11 kV feeders**. When a feeder is open, the transformer is dead. The meter bands do nothing, and anti-islanding rules forbid the battery from carrying the homes.
- SAANJH needs the DISCOM to change procedure to "keep feeders on, trim per transformer".
- No screen takes in an SLDC instruction, and nothing converts MW into a kW cap per transformer.

**Protection and loading:**
- There is no study of the 40 kW battery inverter's fault contribution against LT fuses and the 11 kV drop-out fuse.
- The simulated peak transformer loading rises to 93% against the dispatch target of 95%. CEA norms are ">80% monitor, >90% augment".

**Regulation:**
- Remote load-capping isn't a Supply Code ground for disconnection.
- Battery installations now fall under CEA Chapter XA safety rules.
- UP rolled back prepaid smart meters after protests in May 2026.
- Some policy facts are stale: Rajasthan's DFPO rules are final (Apr 2026), and Karnataka's were notified in Mar 2026.

**Economics (investor re-ran the engine):**
- The arithmetic is right: NPV −₹24L per transformer, 146.5-year payback.
- But `DEMO.md` and `LIMITATIONS.md` still say an **"11-year payback"**, which contradicts this.
- The utility-battery benchmark (₹40k/kW) is about 2.5× too high; the current CTUIL benchmark is about ₹16k/kW.
- **Second-life storage buys nothing.** New LFP at about ₹7k/kWh gives a *better* NPV (−₹15.3L).
- The DFPO credit is 57% of DISCOM benefits, but UP, the modelled state, has no such obligation.
- **Bug:** about 2,760 kWh/yr is credited at the retail tariff with no purchase cost, overstating benefits by about ₹28k/yr.

**Prior art the docs don't cite:**
- Tata Power-DDL: a 2021 community battery, an ADB-funded 10 MWh DT-level pilot, and OpenADR 2.0b since 2015.
- JVVNL's DT-level sodium-ion pilot.
- Brookings' 2014 "guaranteed minimum supply" proposal.
- Reguant & Wagner's "Smart Power Limits".
- Novelty lies in the integration and the equity guarantee, not the parts.

**Households and SHG operators:**
- **"Offline-first" is false.** There's no service worker or IndexedDB. Offline enrolments are a counter that is lost on tab close, and the sync badge says "all synced" while offline. (I confirmed: zero matches for `serviceWorker` or `indexedDB`.)
- **STOP opt-out does nothing for homes without an inverter,** about 98% of low-income homes, because the 500 W cap still applies.
- The Hindi STOP screen says "your inverter will not be used" *before* the user opts out.
- Capped households get no compensation; only inverter owners are paid.
- `*123#` is already Airtel/BSNL's balance code. No operator is named to run the short code, and there's no session timeout.
- **Translation errors:**
  - Marathi agreement errors: चालेल should be चालतील.
  - "देयके" (meaning "bills") is used for payouts.
  - People's own word for these cuts is "भारनियमन"/"कटौती", which isn't used.
  - Literal calques such as "आपका घर चालू है".
  - Native-speaker review needed.
- Labelling neighbours as "low-income / well-off" on the enrolment form is stigmatising.

---

## 6. Evidence honesty and hygiene

**Good:**
- Labels (SIMULATED / TESTED / SEEDED REPLAY / BENCH-PENDING) are applied consistently.
- The team self-corrected an earlier claim (42.19 → 7.22 kWh).
- All 79 relative doc links resolve, and the citations spot-checked are real.

**Overclaims:**
- **"Hardware-in-the-loop"** is a seeded software replay. No hardware is involved, and the "139.9 ms RTT" is a seeded number.
- The replay's "0 reserve breaches" is guaranteed by construction (`nodes.py:162` clamps SoC).
- **"Hardware-enforced 70% floor"** is a firmware check on an estimated SoC. The OCV curve is steep (10 mV ≈ 2%). A build flag (`SAANJH_ALLOW_NO_SENSOR=1`) substitutes a fixed 85%, and there's no watchdog.

**Broken audit trail:** `EVIDENCE_INDEX.md` and `SECURITY.md` cite commits (`bc3b475`, `54e9bae`, `28b5663`) that don't exist; the history is one squashed commit.

**Docs disagree:** `DEMO.md` says 33/34 commands at 154 ms, while the README says 11/11 at 139.9 ms. The demo script walks the Streamlit dashboard, not the React UI.

**Fresh-clone footgun:** `ui/public/data` is gitignored, so `npm run build` on a clean clone shows "Replay data did not load" on every screen until `scripts/sync_ui_data.py` is run.

**Test depth:**
- Python has real invariant tests (battery energy conservation, opted-out homes never dispatched) and cross-language golden frames.
- But 14 of 15 e2e tests are render smoke tests, which is why the UI bugs pass CI.
- Untested: `lora_driver`, the PyPSA validator, the forecasting pipeline, firmware hardware drivers, and UI API mode.

**Front-end:**
- About 4k lines of clean, strict TypeScript, with good loading, error and empty states.
- Problems:
  - One 624 kB bundle with no code splitting.
  - axe-core flags 3 unlabelled selects and a 3.86:1 contrast ratio.
  - react-router 6.30 has a high-severity advisory (low exposure here).
- `.spec/` contains AI-agent scaffolding (`slopWordsFound`, "8-File Spec-Driven Development"). The project was heavily AI-assisted.

---

## 7. Top recommendations (by impact)

1. **Reframe the headline:**
   - Give the baseline the same per-home rotation.
   - Report the battery's contribution separately.
   - State that the 240 h figure covers shortfall outages only.
2. **Fix the 3 high bugs:**
   - Catch `struct.error` and put the gateway loop in try/finally with per-telemetry commits.
   - Handle the `"00:00"` end time in `export.py:106` and derive event status.
   - Wire up the existing HMAC and anti-replay code in both the gateway and the firmware.
3. **Add a feeder-level operating mode:**
   - SLDC MW instruction → caps per transformer.
   - Battery locked out when the feeder is open.
   - A per-event household list with CSV export, and SAIFI/SAIDI reports.
4. **UI fixes:**
   - Switch to `HashRouter`.
   - Pass the block offset to charts.
   - Invalidate event queries on approve.
   - Implement a real service worker and IndexedDB, or drop the "offline-first" claim.
5. **Consistent economics:**
   - Remove the "11-year payback".
   - Compare new LFP against second-life.
   - Right-size the battery to about 40–50 kWh.
   - Fix the energy-sales credit.
   - Update the battery benchmark and DFPO facts.
6. **Rename "HIL"** to "simulated replay" until there's bench evidence. A 2-minute relay/RSSI clip would add the most credibility.
7. **Household equity:**
   - A real band opt-out or downgrade for homes without an inverter.
   - "STOP" in every SMS language.
   - Native-speaker translation review.
   - A post-trip reconnection message.
   - Count meter trips as outages.

---

*Agent artefacts (screenshots and scripts) are in `/tmp/claude-0/s/184236250637/scratchpad/` under `agent_*` and `persona_*`. The repo was not modified.*
