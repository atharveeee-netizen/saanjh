# SAANJH: essential supply for every home on the transformer

In an evening power shortfall, keep the 11 kV feeder on and hold every home on the
distribution transformer to an essential band, with a community battery carrying the gap.

**[▶ Live demo](https://atharveeee-netizen.github.io/saanjh/)** (operator console, simulated replay data, no backend) ·
**[🎬 Demo video](https://claude.ai/artifact/QJd25oHsmtWUxBjZqDANRD)** (6 min, narrated, captioned)

**Result (SIMULATED, mean of 30 runs).** If the DISCOM allocates the shortfall per
transformer and keeps the 11 kV feeder on (regime A), essential supply during shortfall
time goes from **59.4% → 97.9%** on a peri-urban low-income DT and **62.2% → 99.6%** on a
mixed urban DT (today's LT-feeder rotation → SAANJH). Under 11 kV feeder opening, today's
practice, SAANJH adds **+0** points. Most of the gain comes from the community battery.

**Cost.** With the smaller 75 kWh battery used for costing, the peri-urban DT keeps 96% of essential supply at about Rs 8 per
household-hour, against Rs 19 for the same hour from a home inverter. It never pays back as a DISCOM asset.

> **Updated in January 2027.** The entry as submitted in December 2026 is commit
> [`68c8fc5`](https://github.com/atharveeee-netizen/saanjh/tree/68c8fc542d6dfaa37f26615f97ee5afa2277f97a); its results are
> the ones above and have not changed. Added since: a simulated [islanding study](docs/ISLANDING.md) for feeder openings, a [CO2 range](docs/CARBON.md), a
> technical-loss estimate, and a clearer demo.

**Run it** (Python 3.11+, Node 22):

```bash
pip install -r requirements.txt
python scripts/run_all.py --quick      # contracts, seeded replay, docs-vs-results check, tests
python scripts/sync_ui_data.py && cd ui && npm ci && npm run dev   # console on http://localhost:5173
```

<p align="center">
  <img src="docs/figures/console_demo.gif" alt="Operator console: DT overview, event review with the recommended plan, households on the DT" width="880" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11 | 3.12" />
  <img src="https://img.shields.io/badge/React%2018-TypeScript%205.9-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 18, TypeScript 5.9" />
  <img src="https://img.shields.io/badge/PlatformIO-RAK4631%20SX1262-FF7F00?style=for-the-badge&logo=platformio&logoColor=white" alt="PlatformIO RAK4631 firmware" />
  <img src="https://img.shields.io/badge/FastAPI-OpenAPI%203.1-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/OpenADR-2.0b%20XML-1B5E8C?style=for-the-badge" alt="OpenADR 2.0b" />
  <img src="https://img.shields.io/badge/Tests-270%20Py%20%7C%2095%20C%2B%2B%20%7C%2097%20E2E-brightgreen?style=for-the-badge" alt="Tests: 270 Python collected, 95 native C++, 97 end-to-end" />
  <img src="https://img.shields.io/badge/Hardware-RAK4631%20sensor%20kit%20wired-2E7D32?style=for-the-badge" alt="Hardware: RAK4631 sensor kit wired; control path in progress" />
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License MIT" />
</p>

The live demo is a static build of the React console (GitHub Pages, deployed by
[`.github/workflows/pages.yml`](.github/workflows/pages.yml)). It replays simulated days from the
committed data; plan approvals are kept in your browser only. LIVE labels in the console carry a
"Simulated data (demo)" note. One-time setup by the repository owner: Settings → Pages →
Build and deployment → Source: **GitHub Actions**.

When a state runs short of power in the evening, the load despatch centre tells the
DISCOM to cut megawatts. Today the DISCOM does that by opening whole 11 kV feeders, and
every home on them loses everything. **SAANJH** asks the DISCOM to keep the feeder on
and trim each distribution transformer (DT) instead:

- the smart meters DISCOMs are installing hold homes to an essential band
  (1,000 → 750 → 500 W) for lights, fans, the fridge and phone charging;
- a community battery at the DT carries the gap;
- homes with inverters can lend part of their battery over LoRa-controlled relays. The
  firmware enforces a 70% reserve on an estimated state of charge (OCV + coulomb
  counting);
- a probabilistic forecast sets how much battery to hold back each evening.

Built for the **Schneider Electric Yuva Yodha 2026** hackathon (*Grid Reliability &
Renewable Intermittency*).

**Evidence boundary:**
- `SIMULATED`: the annual results.
- `TESTED`: the control logic.
- `SEEDED SOFTWARE REPLAY (no hardware)`: the gateway run.
- `BENCH: control path in progress`: the control-path hardware (INA226 current sensor,
  relay, battery) is not yet on the bench. The RAK4631 sensor kit (TMP117, SCD41, BME68x,
  LIS3DH, INMP441 and temperature probes on I²C) is wired.

Read [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) before quoting any number.

<!-- results:headline:start -->
**Precondition: these results hold only if the DISCOM allocates a supply shortfall per transformer, keeping the 11 kV feeder on (regime A), instead of opening whole 11 kV feeders as is common today.** Essential supply kept during shortfall time (LT-feeder rotation → per-home rotation → SAANJH without its battery → SAANJH): peri-urban low-income DT 59% → 71% → 75% → 98%; mixed urban DT 62% → 74% → 81% → 99.6%. The community battery gives the largest share of the gain (22.5 of 38.5 points and 18.5 of 37.4 points). Under 11 kV feeder opening, today's practice, SAANJH adds +0.0 points on both DTs. Shortfall outages only; fault outages excluded. Mean of 30 runs; SIMULATED. Detail below.
<!-- results:headline:end -->

<!-- results:headline_detail:start -->
Under DT-level allocation (regime A), on the simulated peri-urban low-income DT (250 homes), essential supply was kept during 59% of shortfall time with today's LT-feeder rotation, 71% with per-home rotation at the same smart-meter granularity SAANJH uses, 75% with SAANJH without its community battery and 98% with SAANJH (100 kWh battery): most of the gain comes from the community battery (+22.5 points, against +4.5 from coordination and +11.4 from granularity). Time off supply was 271 → 195 → 165 → 14.2 hours per home per year, counting smart-meter load-limit trips and lockouts as outage (4.17 h of SAANJH's figure; 2.0 trips per affected home per event). With the right-sized 75 kWh battery used in the economics, availability is 96% (30 seeds). Under 11 kV feeder opening (today's practice, every shortfall event) SAANJH adds +0.0 points (9% → 9%): the band cannot act and the battery is locked out when the feeder is dead; homes with their own inverters ride through under every policy, so that is not a SAANJH gain. Economics (base case 75 kWh / 30 kW new LFP, DISCOM-owned, without DFPO since Uttar Pradesh has none): 10-year NPV −Rs 22,07,336, never pays back; each extra kWh served from the grid costs the DISCOM Rs 3.5, so the case is societal: it breaks even at a blended value of lost load of Rs 36/kWh.

Under DT-level allocation (regime A), on the simulated mixed urban DT (200 homes), essential supply was kept during 62% of shortfall time with today's LT-feeder rotation, 74% with per-home rotation at the same smart-meter granularity SAANJH uses, 81% with SAANJH without its community battery and 99.6% with SAANJH (100 kWh battery): most of the gain comes from the community battery (+18.5 points, against +7.4 from coordination and +11.5 from granularity). Time off supply was 67 → 46 → 33 → 0.7 hours per home per year, counting smart-meter load-limit trips and lockouts as outage (0.31 h of SAANJH's figure; 1.6 trips per affected home per event). With the right-sized 50 kWh battery used in the economics, availability is 96% (30 seeds). Under 11 kV feeder opening (today's practice, every shortfall event) SAANJH adds +0.0 points (16% → 16%): the band cannot act and the battery is locked out when the feeder is dead; homes with their own inverters ride through under every policy, so that is not a SAANJH gain. Economics (base case 50 kWh / 20 kW new LFP, DISCOM-owned, without DFPO since Uttar Pradesh has none): 10-year NPV −Rs 17,15,734, never pays back; each extra kWh served from the grid costs the DISCOM Rs 3.5, so the case is societal: it breaks even at a blended value of lost load of Rs 119/kWh.

All outage hours are shortfall outages only: fault outages are excluded (the model attributes deficit_share = 50% of ESMI outage minutes to supply shortfall). Mean of 30 Monte Carlo runs (feeder-opening regime: 10); SIMULATED on inputs calibrated to real data.
<!-- results:headline_detail:end -->

<p align="center">
  <img src="docs/figures/saanjh_overview_diagram.jpg" alt="SAANJH overview" width="880" />
</p>

---

## Quick access

| Resource | Purpose | Command / link |
|---|---|---|
| One-command check | Contracts, seeded replay, docs-vs-results check, OpenAPI, UI data sync, Python tests | `python scripts/run_all.py --quick` |
| React operator console | DT overview, events with named approval, SLDC intake, household CSV, SAIFI/SAIDI, USSD/SMS, offline operator app | [`ui/`](ui/package.json): `python scripts/sync_ui_data.py`, then `cd ui && npm ci && npm run dev` |
| Streamlit evidence console | Seven tabs over the committed result bundles | `streamlit run dashboard/app.py` |
| FastAPI replay API | Simulated DT clock, event workflow; write routes need a bearer token | [`docs/API.md`](docs/API.md), [`docs/openapi.json`](docs/openapi.json) |
| RAK4631 firmware | Node images, the one-board bench image, 95 native tests | [`firmware/rak4631_node/`](firmware/rak4631_node/README.md): `pio test -e native` |
| Write-up and demo | Technical write-up and the five-minute React demo | [`docs/WRITEUP.md`](docs/WRITEUP.md), [`docs/DEMO.md`](docs/DEMO.md) |
| Limits and open items | What is simulated, tested, replayed or still open | [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md), [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) |

---

## How it would operate

1. The SLDC/ALDC instructs the DISCOM to cut a number of MW on a feeder for a window.
2. **Today:** the substation opens whole 11 kV feeders. The DT is dead, the meter band
   cannot act, and the battery must stay off (anti-islanding).
3. **With SAANJH:** the feeder stays on. The console splits the MW into per-DT caps. Each
   DT gateway turns its cap into a band that the DISCOM's meter head-end (HES) pushes to
   the meters. The battery and relays fill the gap.

The results are reported for both regimes: **A, DT-level allocation** (the headline) and
**B, 11 kV feeder opening** (today's practice).

Preconditions, none of them in place yet:
- SERC approval for meter-based load limiting;
- HES bulk-command latency within 15 minutes;
- a protection coordination study for the battery inverter;
- CEA Chapter XA compliance for the battery;
- a staggered cold-load pickup.

IS 16444 meters enforce a limit by tripping and reconnecting; the model counts trips as
outage time. See
[`docs/OPERATIONS.md`](docs/OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps)
and [`docs/POLICY_ALIGNMENT.md`](docs/POLICY_ALIGNMENT.md).

**Prior art.** DT-level batteries (Tata Power-DDL, JVVNL), OpenADR in an Indian DISCOM
(Tata Power-DDL, since 2015), load limiting instead of load-shedding (Eskom), and the
guaranteed-minimum-supply idea (Brookings India, 2014) all exist. SAANJH's contribution is
the integration and the equity guarantee. See [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md).

**Cost.** As a DISCOM asset the scheme has a negative NPV and never pays back, with or
without a flexibility credit. It is argued as a public-good reliability service. See
[`docs/OWNERSHIP_MODEL.md`](docs/OWNERSHIP_MODEL.md).

---

## Screens

### Operator console (`#/`)
> *Simulated 100 kVA DT (`DT-0423`, 250 homes): single-line diagram, P10–P90 forecast, DT
> loading with the CEA 80% / 90% bands, and the event plan with named approval.*

<p align="center">
  <img src="docs/figures/ui_overview.png" alt="Operator console overview" width="880" />
</p>

### Portfolio (`#/portfolio`) and what-if (`#/what-if`); SLDC intake is on `#/fleet`

<p align="center">
  <img src="docs/figures/ui_portfolio.png" alt="Portfolio" width="49%" />
  <img src="docs/figures/ui_whatif.png" alt="What-if energy balance" width="49%" />
</p>

### Local operator app (`#/operator`), USSD (`#/household/ussd`) and messages (`#/household/messages`)
> *The operator app works offline in production builds: a service worker caches the app,
> self-hosted fonts and data, and enrolments wait in an IndexedDB queue. This does not
> apply to `npm run dev`. The USSD code `*XXX#` is a placeholder until an aggregator
> assigns one. Hindi and Marathi text still needs a native-speaker review. The
> screenshots may predate the latest UI changes.*

<p align="center">
  <img src="docs/figures/ui_operator.png" alt="Local operator app" width="32%" />
  <img src="docs/figures/ui_ussd.png" alt="USSD menu" width="33%" />
  <img src="docs/figures/ui_messages.png" alt="SMS and WhatsApp messages" width="33%" />
</p>

### Streamlit evidence console
> *Reliability scorecard (tab 1), the seeded gateway replay (tab 6, "Gateway replay
> (seeded, no hardware)") and the DISCOM dispatch trace (tab 7).*

<p align="center">
  <img src="docs/figures/streamlit_reliability.png" alt="Streamlit reliability scorecard" width="880" />
</p>
<p align="center">
  <img src="docs/figures/dashboard/6_hil_gateway.png" alt="Seeded software replay of the gateway (no hardware)" width="49%" />
  <img src="docs/figures/dashboard/7_discom_dispatch.png" alt="DISCOM dispatch tab" width="49%" />
</p>

---

## Architecture

```mermaid
flowchart LR
    subgraph C1["1 · Utility & planning"]
        direction TB
        SLDC["SLDC / ALDC<br/>MW instruction"]
        ADMS["DISCOM ADMS<br/>OpenADR 2.0b"]
        FC["Forecast & simulation<br/>XGBoost · Chronos-2 · PyPSA check"]
        HES["Meter head-end (HES)<br/>AMISP"]
        MV["11 kV feeder<br/>(kept on in regime A)"]
    end

    subgraph C2["2 · 100 kVA DT site"]
        direction TB
        GW["SAANJH gateway<br/>per-DT cap · safety · SQLite · API"]
        DT["100 kVA DT<br/>+ 100 kWh / 40 kW battery<br/>(anti-islanding lockout)<br/>dispatch ≤ 90% loading"]
    end

    subgraph C3["3 · Homes"]
        direction TB
        SM["IS 16444 smart meter<br/>1000 → 750 → 500 W band<br/>(trip-and-reconnect)"]
        NODE["RAK4631 node<br/>protocol v2 (HMAC, anti-replay)<br/>INA226 · opt-out button"]
        INV["NC relay + inverter<br/>grid by default<br/>70% reserve on estimated SoC"]
    end

    SLDC -.->|"MW cut"| ADMS
    ADMS <-.->|"OpenADR 2.0b"| GW
    FC -.->|"P10/P50/P90"| GW
    GW -.->|"band request"| HES
    HES -.->|"band profile"| SM
    GW <-.->|"LoRa 865 MHz"| NODE
    MV -->|"11 kV"| DT
    DT -->|"415 / 230 V"| SM
    NODE -.->|"GPIO17"| INV
    SM -->|"supply"| INV

    classDef pwr fill:#F4F7F5,stroke:#1D2421,stroke-width:1.5px,color:#1D2421
    classDef ctl fill:#EEF5FA,stroke:#1B5E8C,stroke-width:1.5px,color:#1D2421
    classDef saf fill:#F2F8F4,stroke:#2F7A4F,stroke-width:1.5px,color:#1D2421
    class MV,DT,SM pwr
    class SLDC,ADMS,FC,HES,GW ctl
    class NODE,INV saf
```

More diagrams (event sequence, data model, failure propagation, cash flows) are in
[`docs/architecture/`](docs/architecture/).

---

## Results

### Annual DT simulation (30 Monte Carlo seeds, calibrated to NASA POWER, Prayas eMARC and ESMI)

<!-- results:readme_results:start -->
*SIMULATED on inputs calibrated to real data. Mean of 30 Monte Carlo runs over one year (Lucknow 2023 weather, resampled within month for seeds ≥ 1). Shortfall outages only; fault outages are not modelled. Regime: DT-level allocation (the DISCOM trims supply per transformer instead of opening the 11 kV feeder); the availability row marked 'feeder opening' is today's practice. Columns: today's practice (LT-feeder rotation) → per-home rotation → SAANJH without battery → SAANJH (100 kWh). Outage hours count meter trips and lockouts. Economics: base case a right-sized new LFP battery; primary NPV without DFPO (Uttar Pradesh has none). Full tables, ranges and sensitivity: [docs/WRITEUP.md](docs/WRITEUP.md).*

| Metric | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Essential-supply availability in shortfall windows | 59% → 71% → 75% → 98% | 62% → 74% → 81% → 99.6% |
| Outage hours per home per year (incl. meter trips) | 271.4 → 194.8 → 165.0 → 14.2 | 66.6 → 46.3 → 33.3 → 0.7 |
| …of which meter trips and lockouts | 0.00 → 0.00 → 45.38 → 4.17 | 0.00 → 0.00 → 14.33 → 0.31 |
| Energy not served (kWh/year) | 12,820 → 9,408 → 9,031 → 806 | 2,757 → 1,992 → 1,742 → 47 |
| Hours on essential band per home per year | 0.0 → 0.0 → 7.5 → 1.0 | 0.0 → 0.0 → 3.5 → 0.1 |
| DT peak loading | 87% → 86% → 87% → 89% | 83% → 82% → 83% → 88% |
| SAANJH availability with the right-sized battery (economics base case) | 96% (75 kWh) | 96% (50 kWh) |
| Availability under 11 kV feeder opening (today's practice) | 9% → 9% → 9% → 9% | 16% → 16% → 16% → 16% |
| DISCOM NPV, 10 years, without DFPO (primary) / with DFPO | −Rs 22,07,336 / −Rs 17,64,927 | −Rs 17,15,734 / −Rs 14,20,795 |
| DISCOM NPV under 11 kV feeder opening (no DFPO: battery locked out) | −Rs 18,77,276 | −Rs 15,88,271 |
| Payback without DFPO, incl. replacement | does not pay back | does not pay back |
| DISCOM margin per extra kWh served from the grid | −Rs 3.5 | −Rs 3.5 |
| Blended VoLL break-even (societal NPV = 0) | Rs 36/kWh | Rs 119/kWh |
| Net cost per home per month (DISCOM-owned, no DFPO) | Rs 116 | Rs 112 |
| Cost per household-hour of essential supply preserved | Rs 8 | Rs 29 |
<!-- results:readme_results:end -->

### Verification summary

| Gate | Command | Result | Label |
|---|---|---|---|
| Python suite | `pytest -q` | 270 tests collected (contracts, physics, gateway, API, remediation regressions) | `TESTED` |
| Native firmware tests | `cd firmware/rak4631_node && pio test -e native` | 95 test cases, 95 succeeded (CRC, golden v2 frames, HMAC, anti-replay, 70% reserve, heartbeat, plausibility, OCV, battery-temperature interlock) | `TESTED` |
| Firmware images | `export SAANJH_LORA_KEY_HEX=<64 hex>; pio run -e node101 -e node102 -e node103 -e bench1` | Build in CI | `TESTED` |
| React UI | `python scripts/sync_ui_data.py && cd ui && npm run typecheck && npm run build && npm run test:e2e` | 97 Playwright tests (routing, charts, approvals, SLDC split, Marathi, offline operator app, axe, API mode against the FastAPI backend) | `TESTED` |
| Gateway replay | `python -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45 --packet-loss 0.02` | 97.5% telemetry (1,053 / 1,080), 19 / 19 commands acknowledged (18 accepted, 1 refused after an opt-out), 150.6 ms mean latency (seeded), minimum SoC 70.0%, 0 reserve breaches | `SEEDED SOFTWARE REPLAY (no hardware)` |
| One-board bench script | `python scripts/bench_demo.py --loopback --auto` | 7 / 7 on the host. **Not yet run on the board** | `BENCH: control path in progress` |
| Containers | `docker compose config -q` | Exit 0; ports bound to 127.0.0.1 | `TESTED` |

<p align="center">
  <img src="docs/figures/availability_by_segment.png" alt="Essential-supply availability by segment" width="49%" />
  <img src="docs/figures/event_day_peri_urban_low_income.png" alt="Simulated shortfall evening" width="49%" />
</p>
<p align="center">
  <img src="docs/figures/monthly_outages_peri_urban_low_income.png" alt="Monthly outages" width="49%" />
  <img src="docs/figures/sensitivity.png" alt="Sensitivity sweeps" width="49%" />
</p>

---

## Getting started

### Prerequisites
- Python 3.11 or 3.12
- Node.js 22 LTS (for the React UI and Playwright)
- PlatformIO (`pip install platformio`, for firmware)
- A C++17 compiler (for `scripts/bench_demo.py --loopback`)

### Quick check

```bash
git clone https://github.com/atharveeee-netizen/saanjh.git
cd saanjh
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python scripts/run_all.py --quick          # ends "All requested stages completed."
```

### React UI

`ui/public/data` is gitignored. **Run `python scripts/sync_ui_data.py` before any UI
build or e2e run.** Otherwise every screen says "Replay data did not load".

```bash
python scripts/sync_ui_data.py
cd ui
npm ci
npm run dev                                # http://localhost:5173 (no offline support in dev)
npm run build && npx vite preview --port 4173   # production build: offline operator app works
npx playwright install chromium            # or set PW_CHROMIUM_PATH to an installed Chromium
npm run test:e2e
```

### API and Streamlit

```bash
# Write routes need a bearer token; each entry is token or token:Operator name
export SAANJH_API_TOKEN="tok-abc:Asha (SDO),tok-def:Ravi (JE)"
uvicorn backend.main:app --port 8000       # http://localhost:8000/docs
# local demo only, unauthenticated writes: SAANJH_API_INSECURE_DEV=1

streamlit run dashboard/app.py             # http://localhost:8501
docker compose up --build                  # both, on 127.0.0.1 only
```

### Firmware and bench

```bash
cd firmware/rak4631_node
pio test -e native                         # 95 native tests
export SAANJH_LORA_KEY_HEX=<64 hex>        # e.g. python -c "import secrets; print(secrets.token_hex(32))"
pio run -e node101 -e node102 -e node103   # node images: a build without the key stops by design
pio run -e bench1 -t upload                # one-board bench demonstrator (public dev key, no export needed)
cd ../..
python scripts/bench_demo.py --port /dev/ttyACM0      # on the board
python scripts/bench_demo.py --loopback --auto        # host build, no board
```

See [`firmware/rak4631_node/BENCH_ONE_BOARD.md`](firmware/rak4631_node/BENCH_ONE_BOARD.md)
for what the bench proves and does not prove.

### Environment variables and flags

| Name | Where | Meaning |
|---|---|---|
| `SAANJH_LORA_KEY` | gateway, live mode | Network key in hex. The live gateway refuses to start without it and refuses the public development key |
| `--insecure-dev` | `python -m gateway.service --mode live` | Run live without a key and accept injected-SoC bench telemetry. Development only |
| `SAANJH_LORA_KEY_HEX` | firmware build, node images | Node key, 32–128 hex digits (64 for a 32-byte key), the same value as the gateway's `SAANJH_LORA_KEY`. Required: `pio run -e node101` stops with `#error`/`static_assert` without it. Only `native` and `bench1` build with the public development key |
| `SAANJH_API_TOKEN` | FastAPI | Comma-separated `token` or `token:Operator name` entries. The operator name in the decision log comes from the token |
| `SAANJH_API_INSECURE_DEV` | FastAPI | `1` allows unauthenticated writes for a local demo |
| `PW_CHROMIUM_PATH` | Playwright | Path to an installed Chromium, instead of `npx playwright install` |
| `SAANJH_PYTHON` | Playwright | Python with `requirements.txt` installed; the e2e run starts the FastAPI backend with it on port 8765 for `ui/e2e/api.spec.ts` (default `python3`) |
| `SAANJH_CORS_ORIGINS` | FastAPI | Comma-separated allowed origins. Default: the local Vite dev and preview origins (`localhost`/`127.0.0.1` on 5173, 4173, 8000) |
| `bench1` | PlatformIO env | One-board bench demonstrator (USB serial, injected SoC, TMP117) |
| `SAANJH_RADIO_BACKEND`, `SAANJH_SERIAL` | gateway | Radio backend (`auto`, `lorarf`, `custom`) and serial port |

### Command reference

| Action | Command |
|---|---|
| Quick check plus firmware | `python scripts/run_all.py --quick --firmware` |
| Seeded software replay | `python -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45 --packet-loss 0.02` |
| Live gateway (assembled hardware only) | `SAANJH_LORA_KEY=<hex> python -m gateway.service --mode live --transport spi --nodes 3` |
| SQLite backup | `python -m gateway.backup backup --src gateway/data/gateway.sqlite --dst gateway/data/gateway.bak.sqlite` |
| OpenADR round trip | `python -m gateway.openadr --sample` |
| Full annual rebuild | `python simulation/run_year.py && python ai_forecasting/evaluate.py && python simulation/economics_engine.py` |
| Regenerate docs, figures, API schema | `python scripts/make_figures.py && python backend/export.py && python scripts/render_results.py && python scripts/export_openapi.py` |
| Check doc links | `python scripts/check_doc_links.py` |
| Post-submission studies | `python -m simulation.islanding_study && python -m simulation.footprint && python scripts/render_finale.py` |
| Finale demo on Windows, offline after the first build | `start_demo.bat` |

---

## Hardware

The design is a ≤ 12 V DC bench with no mains wiring: RAK4631 nodes with an INA226, a
relay whose normally-closed contact is the grid path, a 12.8 V LiFePO4 pack, a dummy load
and a CM4 + SX1262 gateway. Reset, watchdog, sensor fault, opt-out, command expiry, 180 s
of gateway silence or the 70% reserve all return the load to grid.
Telemetry every 60 s and gateway keepalives every 45 s (62 s with three active nodes)
keep node and gateway inside the 1% duty cycle of G.S.R. 853(E) (2021), which allows at
most four simultaneously discharging nodes per gateway (see
[`docs/HARDWARE.md`](docs/HARDWARE.md)).

| What | Status |
|---|---|
| Firmware for three nodes and the bench image | Builds; 95 native tests pass |
| One-board bench demonstrator (one RAK4631 + TMP117, commands over USB, injected SoC) | Built. It runs the same firmware logic compiled for the host (loopback), 7/7 there; **not yet run on the MCU**. Once run on the board it would show the protocol and safety logic on the MCU; it cannot show RF, power switching or measured SoC |
| Control-path bench (second radio, INA226, relay, pack, load) | **In progress**: the RAK4631 sensor kit is wired; INA226, relay and battery are not yet on the bench |
| Radio, power or SoC measurements | **None in this repository** |

See [`docs/HARDWARE.md`](docs/HARDWARE.md) and [`docs/BOM.md`](docs/BOM.md).

---

## What this does and does not prove

- **Simulated:** reliability and economics, on inputs calibrated to NASA POWER, Prayas
  eMARC and Prayas ESMI. Most of the gain comes from the community battery. Feeder-open
  hours are outside any DT-level scheme. See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
- **Tested:** the control logic (70% reserve, opt-out, expiry, heartbeat, protocol v2
  authentication and anti-replay, fail-safe gateway) in Python, C++ and the browser.
- **Seeded software replay:** the gateway packet path, with no hardware.
- **Security limits:** radio frames are authenticated (truncated HMAC, anti-replay), not
  encrypted, so anyone in range can read them. One static key covers a whole deployment;
  it has to be rotated before the 16-bit sequence number wraps (procedure in
  [`docs/SECURITY.md`](docs/SECURITY.md)). A node with no saved replay floor accepts a
  replayed command until it has seen its first fresh one. See
  [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md#communications-and-security).
- **Open:**
  - the control-path bench (in progress);
  - a DISCOM partner and an AMISP latency trial;
  - SERC approval;
  - a protection study;
  - native-speaker translation review;
  - a real USSD short code.

  These are listed as open items in
  [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md).
- **Legacy correction:** an earlier 45-minute case claimed 42.19 kWh. The audit finds
  7.22 kWh delivered and 34.97 kWh unmet.

---

## Documentation map

| Document | Focus |
|---|---|
| [`docs/WRITEUP.md`](docs/WRITEUP.md) | Technical write-up, assumptions, results, sensitivity |
| [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) | What is and is not proven |
| [`docs/EVIDENCE_INDEX.md`](docs/EVIDENCE_INDEX.md) | Claim-to-file map and test commands |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | Operating model (SLDC → per-DT caps) and runbook |
| [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md) | Prior art and what is new |
| [`docs/POLICY_ALIGNMENT.md`](docs/POLICY_ALIGNMENT.md) | DFPO status, RDSS, Supply Code, CEA BESS safety, consumer rights |
| [`docs/OWNERSHIP_MODEL.md`](docs/OWNERSHIP_MODEL.md) | NPV, ownership models, funding, SHG operators |
| [`docs/EQUITY.md`](docs/EQUITY.md) | Consent script, band choice, compensation, Gini disclosure |
| [`docs/RELIABILITY_METRICS.md`](docs/RELIABILITY_METRICS.md) | SAIDI, SAIFI, Gini and availability definitions |
| [`docs/PILOT_PROTOCOL.md`](docs/PILOT_PROTOCOL.md) | One-DT pilot design |
| [`docs/FMEA.md`](docs/FMEA.md), [`docs/SECURITY.md`](docs/SECURITY.md) | Failure modes, threat model |
| [`docs/CARBON.md`](docs/CARBON.md) | Carbon accounting boundary and a simulated range |
| [`docs/ISLANDING.md`](docs/ISLANDING.md) | Post-submission study: running the DT as an island when the 11 kV feeder is open |
| [`docs/API.md`](docs/API.md) | REST endpoints and OpenADR adapter |
| [`docs/HARDWARE.md`](docs/HARDWARE.md), [`docs/BOM.md`](docs/BOM.md) | Pinouts, radio, interlocks, parts |
| [`docs/DEMO.md`](docs/DEMO.md), [`docs/FAQ.md`](docs/FAQ.md) | Five-minute demo, reviewer Q&A |
| [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) | Submission gates and open items |

`.spec/` holds the project's process history (planning specs). It is not evidence.

---

## Licence

MIT. See [`LICENSE`](LICENSE) and [`docs/OPEN_SOURCE_NOTICES.md`](docs/OPEN_SOURCE_NOTICES.md).
Third-party datasets keep their own licences; see [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
