# Submission checklist: Prototype Phase

**Working deadline: 7 December 2026, 23:59 IST. Portal: YouNoodle.**
> **Portal schedule check:** public competition schedules have listed the Prototype Phase
> ending 22 November 2026, with top teams announced on 6 December 2026. Check the live
> portal before relying on the 7 December working date.

Track: *Grid Reliability & Renewable Intermittency*, Schneider Electric Yuva Yodha 2026.
Work backwards from **7 December 18:00 IST**, not 23:59.

## 1. What must be true

| # | Requirement | Evidence | State |
|---|---|---|---|
| 1 | Reliability scorecard against two baselines (today's practice; per-home rotation) and SAANJH without its battery | `simulation/results/results.json`, README results block | ✅ |
| 2 | Both operating regimes: DT-level allocation and 11 kV feeder opening | `results.json`, [`OPERATIONS.md`](OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps) | ✅ (final numbers from WS-B) |
| 3 | Battery vs deferred energy reconciliation | `simulation/results/energy_balance.json` | ✅ |
| 4 | Economics: NPV with replacement, new vs second-life battery, no-DFPO case | `results.json` → `economics`, [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md) | ✅ |
| 5 | DISCOM workflow: SLDC intake, named approval, per-event household CSV, SAIFI/SAIDI | React console (`#/fleet`, `#/events/<id>`, `#/reports`) | ✅ |
| 6 | Household channels: USSD, SMS in en/hi/mr with STOP, separate non-inverter flow | `#/household/ussd`, `#/household/messages` | ✅ (native-speaker review open) |
| 7 | Offline operator app | `#/operator`; service worker + IndexedDB queue, production builds only | ✅ |
| 8 | Authenticated LoRa protocol (v2), fail-safe gateway, watchdog, heartbeat | `gateway/`, `firmware/rak4631_node/` | ✅ TESTED in logic |
| 9 | Tests and fresh-clone runnability | 261 Python tests collected, 95 native firmware tests, 93 Playwright e2e tests; CI | ✅ |
| 10 | One-board bench demonstrator | `env:bench1`, `scripts/bench_demo.py`; 7/7 in loopback | ⚠️ built; **not yet run on the board** |
| 11 | Control-path bench build: 2–3 RAK4631 nodes with INA226, relay, LiFePO4 pack, dummy load | [`HARDWARE.md`](HARDWARE.md), [`BOM.md`](BOM.md) | ⚠️ **in progress**: RAK4631 sensor kit wired; INA226, relay and battery not yet on the bench |
| 12 | Demo video | [`DEMO.md`](DEMO.md) | ⬜ record |

Legend: ✅ done, ⚠️ partial, ⬜ not started.

**Hardware evidence rule.** Only the SAANJH control path counts as hardware evidence: the
one-board demonstrator run on the board, or the full bench. Footage of other sensor
hardware is not SAANJH evidence and must not be presented as such. Until a clip exists,
say "RAK4631 sensor kit wired; control path in progress".

## 2. Open items outside the repository

Code cannot close these. They are listed here so that no one claims they are done.

| # | Item | What closes it | Owner | State |
|---|---|---|---|---|
| E-1 | **Bench evidence** | A 2-minute clip: relay click, refusal at the 70% floor, RSSI/SNR in the gateway log (shot list in [`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md) for the one-board stage). Parts for the full bench: INA226, SRD-12VDC relay, IRLZ44N, resistors, flyback diode, 2 A fuse, 12 V adapter and dummy load, a 12.8 V LiFePO4 pack | team | open |
| E-2 | **DISCOM letter of intent** | A letter from a DISCOM sub-division willing to host a one-DT pilot with the feeder kept on | team | open |
| E-3 | **AMISP / HES trial** | Agreement with the metering service provider to push a band profile to at least 200 meters, with measured end-to-end latency (target ≤ 15 minutes) | team | open |
| E-4 | **Regulatory approvals** | SERC approval for meter-based load limiting; an approval route for a DT-level battery (CEA safety regulations, Chapter XA) | team | open |
| E-5 | **Translation review** | Native-speaker review of all Hindi and Marathi text | team | open |
| E-6 | **USSD short code** | A short code assigned through a USSD aggregator (replace the `*XXX#` placeholder) | team | open |
| E-7 | **Protection study** | A coordination study for the battery inverter against LT fuses/MCCBs and the 11 kV drop-out fuse | team | open |
| E-8 | **Battery price quote** (tranche-2 gate, [`PILOT_PROTOCOL.md`](PILOT_PROTOCOL.md#122-tranche-2-the-battery)) | An itemised quote meeting both caps from `config/economics.yaml`: pack at most ₹8,900 per kWh, and all-in installed at most ₹13.1 lakh for 75 kWh / 30 kW (about ₹17,400 per kWh; ₹10.05 lakh for 50 kWh / 20 kW). That is the base case, whose NPV is already negative; a dearer quote makes it worse | team | open |

## 3. Artefacts to upload or link

| Artefact | Path | Notes |
|---|---|---|
| Written submission | [`WRITEUP.md`](WRITEUP.md) | The long-form document |
| Repository | `https://github.com/atharveeee-netizen/saanjh` | MIT licence |
| Live demo | `https://atharveeee-netizen.github.io/saanjh/` | Static console (simulated replay data, no backend), deployed by [`pages.yml`](../.github/workflows/pages.yml) on every push to `main`. **One manual step, once, by the repository owner:** Settings → Pages → Build and deployment → Source: **GitHub Actions**. Then re-run the workflow (Actions → Deploy UI demo to GitHub Pages → Run workflow) |
| Demo video | _to record_ | 3–5 min, follows [`DEMO.md`](DEMO.md) |
| Limitations | [`LIMITATIONS.md`](LIMITATIONS.md) | Do not hide this |
| Evidence index, FAQ | [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md), [`FAQ.md`](FAQ.md) | Claim-to-file map |
| Prior art, policy, equity | [`RELATED_WORK.md`](RELATED_WORK.md), [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md), [`EQUITY.md`](EQUITY.md), [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md) | |
| Operations | [`OPERATIONS.md`](OPERATIONS.md) | Operating model and runbook |
| Assurance | [`FMEA.md`](FMEA.md), [`SECURITY.md`](SECURITY.md) | |
| Replay evidence | `gateway/data/replay_summary.json` | SEEDED SOFTWARE REPLAY (no hardware) |
| Test evidence | CI run, `pytest -q`, `pio test -e native`, `npm run test:e2e` | Screenshot or log |

## 4. Three claims to get right

### 4.1 The headline is simulated

> "These numbers come from a simulation: 30 Monte Carlo seeds on inputs calibrated to
> NASA POWER, Prayas eMARC and Prayas ESMI. They are not from a field trial. Most of the
> gain comes from the battery. During 11 kV feeder-open hours, nothing at the DT helps."

Quote the numbers from the README results block on screen, never from memory.

### 4.2 It costs money

> "As a DISCOM asset, it has a negative NPV and never pays back, with or without a
> flexibility credit. We argue for it as a reliability service: so many rupees per
> household-hour of essential supply."

### 4.3 The hardware is firmware plus a one-board demonstrator

> "The node firmware and gateway are built and unit-tested. A one-board demonstrator runs
> the real decoder, anti-replay, reserve and opt-out logic on a RAK4631 over USB. The
> radio link, battery, relay and current-sensor bench is in progress."

If the one-board demonstrator has not been run on the board by recording day, drop the
second sentence.

## 5. Final verification (6 December)

```bash
git clone https://github.com/atharveeee-netizen/saanjh.git /tmp/saanjh-check
cd /tmp/saanjh-check
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/run_all.py --quick
python scripts/render_results.py --check

cd firmware/rak4631_node
export SAANJH_LORA_KEY_HEX=$(python -c "import secrets; print(secrets.token_hex(32))")  # node images need a key
pio run -e node101 -e node102 -e node103 -e bench1
pio test -e native
cd ../..

python scripts/sync_ui_data.py
cd ui && npm ci && npm run typecheck && npm run build && npm run test:e2e
```

Acceptance gates:

* `run_all.py --quick` ends with `All requested stages completed.`
* `pytest -q` passes (261 tests collected at the time of writing).
* `pio test -e native` reports **95 test cases, 95 succeeded**.
* `npm run test:e2e` reports **93 passed**.
* `python scripts/render_results.py --check` exits 0.
* `python scripts/bench_demo.py --loopback --auto` reports 7/7.
* The live demo opens at `https://atharveeee-netizen.github.io/saanjh/` and the last
  "Deploy UI demo to GitHub Pages" run is green (`cd ui && npm run build:pages` reproduces
  the build locally and checks that every path in `dist/` is relative).

## 6. Repository hygiene

* [ ] `git status` is clean; no `.pio/`, `.venv/`, `__pycache__/`, `ui/public/data/` or logs staged.
* [ ] No `SAANJH_LORA_KEY`, `SAANJH_API_TOKEN` or other secrets in the tree, in screenshots or in the video.
* [ ] `LICENSE` is MIT and matches [`OPEN_SOURCE_NOTICES.md`](OPEN_SOURCE_NOTICES.md).
* [ ] The README quick start works from a fresh clone (including `scripts/sync_ui_data.py`).
* [ ] [`LIMITATIONS.md`](LIMITATIONS.md) is linked from the README.
* [ ] The latest commit is pushed and CI is green.

## 7. Demo video plan

Follow [`DEMO.md`](DEMO.md). Rules:

* Say "simulated" and "seeded software replay" out loud.
* Show the 70% refusal only from the real board (bench) or from a native test, never from
  an edited number.
* Use the exact bench caption from [`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md).
* Keep the terminal font readable at 1080p.

## 8. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| One-board demonstrator does not boot or enumerate on the day | Medium | Medium | Loopback run as backup, clearly labelled as a host build |
| A reviewer challenges the simulated headline | High | Medium | Lead with [`LIMITATIONS.md`](LIMITATIONS.md); say feeder-open hours are out of scope |
| A reviewer asks about prior art | High | Medium | [`RELATED_WORK.md`](RELATED_WORK.md): the novelty is the integration and the equity guarantee |
| A reviewer asks "who pays?" | High | Medium | [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md): public-good framing, negative NPV stated |
| Portal upload fails near the deadline | Low | High | Upload by 18:00 IST; keep a zip and a private video link |
| `ui/public/data` missing on a fresh clone | Medium | Medium | `python scripts/sync_ui_data.py` before `npm run build` |

## 9. What "done" means

A reviewer can clone the repository, run `python scripts/run_all.py --quick`, open the
console, read [`LIMITATIONS.md`](LIMITATIONS.md), and see which claims are simulated,
which are tested and which are still on the control-path bench (`BENCH: control path in progress`). Nothing should need a verbal
footnote to be honest.
