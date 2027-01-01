# Demo guide: five minutes in the React console

The demo walks through the **React operator console** (`ui/`), using its `#/` routes. It
runs on the committed replay data, so it needs no radio and no backend.

Say **"simulated"** and **"seeded software replay"** out loud. Never let a replay look
like a field measurement. There is no hardware measurement in this repository. If the
one-board bench demonstrator has been run on the board, show that clip at the end
(see [`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md)). Otherwise say
that the control-path bench is in progress.

## Short finale demo (added January 2027)

On Windows, double-click `start_demo.bat` in the repository root. It builds the demo if needed and opens it; after the
first build it works without internet. The site opens on Home. **See it in three steps** leads to an evening the battery
covers, a harder evening it only softens, and the feeder-open case where SAANJH adds nothing. To jump to any moment, use a
link such as `#/?dt=DT-0423&date=2023-07-21&t=19:15`.

## Setup (10 minutes before)

```bash
# from the repository root, with the venv active
python scripts/run_all.py --quick          # must end "All requested stages completed."
python scripts/sync_ui_data.py             # copy backend/data into ui/public/data (gitignored)
cd ui
npm ci
npm run build                              # production build: needed for the offline operator app
npx vite preview --port 4173               # http://localhost:4173/
```

Use `npm run build` and `vite preview`, not `npm run dev`. The service worker that makes
the operator app work offline is registered in production builds only.

Recording:

* 1920×1080, 30 fps, one take, browser at 100% zoom with bookmarks hidden.
* Terminal font 18 pt or larger.
* Open **`#/settings`** and set the operator name (for example "Asha, SDO") before
  recording. Approvals are logged under that name.
* Record a ten-second test and watch it on a phone. If the text is unreadable there, it
  will be unreadable for a reviewer.

## Shot list

| Time | Route | What to show |
|---|---|---|
| 0:00–0:30 | `#/` (Overview) | The problem and the DT at a glance |
| 0:30–1:20 | `#/events` → `#/events/<id>` | Event detail, modify the plan, named approval |
| 1:20–2:00 | `#/fleet` | SLDC/ALDC instruction intake → per-DT caps |
| 2:00–2:30 | `#/events/<id>` → `#/households` | Per-event household list and CSV |
| 2:30–3:00 | `#/reports` | SAIFI / SAIDI per LT feeder |
| 3:00–3:50 | `#/household/ussd`, `#/household/messages` | USSD and SMS in Hindi and Marathi |
| 3:50–4:30 | `#/operator` | Offline operator app: enrol offline, reload, automatic sync |
| 4:30–5:00 | `docs/LIMITATIONS.md` | What is simulated and what is in progress |

## The script

### 0:00–0:30: the problem (`#/`)

> "When a state is short of power, the load despatch centre tells the DISCOM to cut
> megawatts. Today the DISCOM does that by opening whole 11 kV feeders. Every home loses
> everything: lights, fans, the fridge, phone charging. SAANJH asks the DISCOM to keep
> the feeder on and trim each transformer instead. Homes keep an essential band, and a
> battery at the transformer carries the gap."

Point at the single-line diagram, the forecast band and the DT loading chart with the
CEA 80% and 90% lines. State the headline from the README results block and say that it
is simulated. Read it from the block on screen. Do not quote numbers from memory.

### 0:30–1:20: event detail, modify, named approval (`#/events/<id>`)

Open `#/events` and click the next planned event.

> "This is tonight's plan for one transformer: how much the battery gives, which band
> applies and for how long."

Click **Modify plan** and change the battery reserve. Save. Point out that the status is
still *planned*: a modification is not an approval. Click **Approve plan**. The page
shows **"Approved by Asha, SDO"**, and the button is disabled.

> "Every approval is named, and every change is logged with its reason."

### 1:20–2:00: SLDC intake (`#/fleet`)

Open `#/fleet` (the transformer list for the sub-division). Below the list, in
**SLDC / ALDC instruction intake**, keep feeder **FDR-11kV-07**, enter an instruction
reference, **"Reduce by 0.05 MW"** and the window **19:00–22:00**.

With the current data bundle and DT-0423 selected, the two SAANJH transformers on that
feeder forecast about 137 kW together at 21:00, and can give about 80 kW with every
home on its band (the battery helping). 0.05 MW therefore splits into about 17 kW on
DT-0423 and 33 kW on DT-0187, with no disconnections. DT-0431 and DT-0192 have no SAANJH
gateway: they are listed as "not capped", not as shed.

> "The despatch centre gives us megawatts. Instead of opening the feeder, the console
> splits the cut across the SAANJH transformers on it, first from the headroom each one
> has above its essential floor, and exports the caps for the meter head-end."

Click **Export caps (CSV)**. Optionally show what happens when the instruction is too
big, honestly:

* **0.1 MW**: the caps go below the essential floor (about 100 homes off, mostly at
  DT-0423). **Apply caps** stays disabled until the operator ticks "I accept about N
  homes off at …". After applying, the event shows the SLDC estimate and "Projection not
  recalculated for this cap".
* **0.2 MW** (the infeasible instruction): even caps of 0 kW on both SAANJH
  transformers give only about 137 kW. The page says "63 of 200 kW could not be met by
  SAANJH caps; it needs a manual cut or opening the feeder".

These figures come from the bundled forecast and battery state; re-check them after a
new export. Then tick **Whole feeder open**:

> "This is today's practice. Every transformer goes to zero and the batteries are locked
> out, because a battery must never feed a dead feeder. SAANJH cannot help in this case,
> and our results report it separately."

### 2:00–2:30: household list (`#/events/<id>`, `#/households`)

On the event detail, click **Export CSV**:

> "For every event the DISCOM gets the list of affected households: who was capped, for
> how long, and who tripped."

Optionally show `#/households` and **Copy as CSV**.

### 2:30–3:00: reports (`#/reports`)

Open the **SAIFI / SAIDI** tab.

> "Reliability indices per LT feeder, per consumer per year, using IEEE 1366 definitions, split into
> planned and unplanned. These come from the simulation; in a pilot they would come
> from meter data."

### 3:00–3:50: USSD and SMS in Hindi and Marathi

`#/household/ussd`: dial the code. Show the menu, the opt-out flow and the session
timeout.

> "A feature phone is enough. The short code shown, `*XXX#`, is a placeholder; a real
> code has to be assigned through an aggregator."

`#/household/messages`: switch the language to हिन्दी, then मराठी. Show the day-ahead SMS
with the STOP opt-out, and the separate text for a home without an inverter.

> "Hindi says बिजली कटौती and Marathi says भारनियमन, the words people use. The text has
> been reviewed, but it still needs a native-speaker review before a pilot."

### 3:50–4:30: offline operator app (`#/operator`)

Open `#/operator` once while online. Then, in DevTools → Network, select **Offline**.

1. Enrol a household. The sync badge shows **Offline · 1 waiting to sync**.
2. Reload the page. The app still loads, and the queued enrolment is still there
   (IndexedDB).
3. Go back online (DevTools → Network → **No throttling**). The app syncs by itself when
   the connection returns; there is nothing to press. Watch the badge: the queue empties.
   In this static demo there is no server, so say that the upload is simulated.

> "The local operator often works without signal. The app shell, fonts and data are
> cached by a service worker, and enrolments wait in a queue on the phone until there is
> a connection. In this static demo the upload is simulated."

### 4:30–5:00: limits (`docs/LIMITATIONS.md`)

> "The control logic is tested: 95 firmware tests and the Python safety tests. The
> annual benefit is simulated on calibrated data. The gateway evidence is a seeded
> software replay, not radio. A one-board bench demonstrator exists; the full bench,
> with radio link, battery, relay and current sensor, is in progress. As a DISCOM
> asset the scheme never pays back; we argue for it as a reliability service. The next
> step is one DT, with the feeder kept on, and a measured head-end."

## Seeded software replay (terminal insert, optional)

```bash
python -m gateway.service --mode replay --nodes 3 --hours 6 \
  --duration-min 45 --packet-loss 0.02
```

Expected summary (`gateway/data/replay_summary.json`, seed 7). This is a seeded software
replay with no hardware: latency and loss are seeded draws, not measurements.

| Metric | Value |
|---|---:|
| Telemetry sent / received | 1,080 / 1,053 (97.5%) |
| Commands sent / delivered / accepted / refused | 19 / 19 / 18 / 1 |
| ACKs received | 19 (100.0%) |
| Mean / p95 command latency | 150.6 / 231.9 ms |
| Minimum SoC | 70.0% |
| Reserve breaches | 0 |
| Battery energy delivered | 1.660 kWh |
| Feeder peak before / after | 154.0 / 154.0 kW |
| Overload minutes before / after | 244 / 243 |
| Replay rejections / auth failures / bad frames | 0 / 0 / 0 |

Three home batteries of 76.8 Wh cannot move a 154 kW feeder, so the peak does not
change. The replay tests the command path, not the system benefit.

Firmware tests:

```bash
cd firmware/rak4631_node
pio test -e native            # 95 test cases, 95 succeeded
```

## One-board bench insert (only if it has been run on the board)

Follow the shot list in
[`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md) and keep its caption
on screen:

> **Single-board bench: real SAANJH firmware on RAK4631, commands over USB; radio link,
> battery and relay in progress**

Do not describe it as a field test, a radio test or a power-switching test. If it has not
been run on the board, do not show it. `--loopback` output is a host build, not the MCU.

## If something breaks

| Symptom | Recovery |
|---|---|
| Every screen says "Replay data did not load" | Run `python scripts/sync_ui_data.py`, then rebuild (`npm run build`) |
| Operator app does not work offline | You are on `npm run dev`, or the page was never opened online. Use `npm run build` + `vite preview` and open `#/operator` once online |
| Old URL such as `#overview` | It redirects to `#/`; the legacy short hashes still work |
| Port 4173 busy | `npx vite preview --port 4174` |
| Approval is blocked or carries no operator name | Set the name in `#/settings` |

## Appendix: Streamlit evidence console (optional)

The Streamlit console reads the committed result bundles directly. It is useful in Q&A
for the energy-balance correction and the calibration checks.

```bash
streamlit run dashboard/app.py     # http://localhost:8501
```

| Tab | Use |
|---|---|
| 1 · Reliability | Scorecard and fairness |
| 2 · Energy balance | The 42.19 → 7.22 kWh correction of the legacy 45-minute claim |
| 3 · Low-income economics | Adoption routes |
| 4 · Overload & robustness | Packet loss and node dropout |
| 5 · India calibration | NASA POWER, Prayas eMARC and ESMI checks |
| 6 · Gateway replay (seeded, no hardware) | The replay summary above |
| 7 · DISCOM dispatch | 15-minute dispatch trace |

Regenerate the tab screenshots after a change:

```bash
pip install playwright
python scripts/capture_dashboard.py --url http://localhost:8501
```

## Live gateway (only with assembled hardware)

The live gateway refuses to start without a network key:

```bash
export SAANJH_LORA_KEY=<hex key>                 # the same key the nodes were built with
python -m gateway.service --mode live --transport spi --nodes 3
# or, with a RAK4631 as a USB bridge:
python -m gateway.service --mode live --transport serial --nodes 3
```

`--insecure-dev` runs without a key, unauthenticated, for development only. Never demo
with `SAANJH_ALLOW_NO_SENSOR=1`: that build flag disables the measured SoC.
