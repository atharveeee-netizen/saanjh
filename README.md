# SAANJH — Neighbourhood Flexibility Network for Renewable-Deficit Reliability

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python Version" />
  <img src="https://img.shields.io/badge/React%2018-TypeScript%205.9-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React TypeScript" />
  <img src="https://img.shields.io/badge/PlatformIO-RAK4631%20SX1262-FF7F00?style=for-the-badge&logo=platformio&logoColor=white" alt="PlatformIO Firmware" />
  <img src="https://img.shields.io/badge/FastAPI-OpenAPI%203.1-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/OpenADR-2.0b%20XML-1B5E8C?style=for-the-badge" alt="OpenADR 2.0b" />
  <img src="https://img.shields.io/badge/Tests-117%20Py%20%7C%2034%20C%2B%2B%20%7C%2015%20E2E-brightgreen?style=for-the-badge" alt="Test Suites" />
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License MIT" />
</p>

When a state runs short of power in the evening, DISCOMs switch off whole feeders in rotation and every home on them loses everything. **SAANJH** keeps every home's essential loads (lights, fans, refrigerator, phone charging) powered instead. It uses the smart meters DISCOMs are already installing to apply gentle essential bands (`1000 W -> 750 W -> 500 W`), shares a second-life community battery at the distribution transformer (DT), borrows spare energy strictly above a hardware-enforced **70% SoC floor** from homes with inverters via LoRa P2P relays, and schedules reserve each evening with probabilistic forecasting. Built for the **Schneider Electric Yuva Yodha 2026** hackathon (*Grid Reliability & Renewable Intermittency*).

<!-- results:headline:start -->
**These results hold only if the DISCOM allocates a supply shortfall per transformer (keeping the 11 kV feeder on) instead of opening whole 11 kV feeders, as is common today.** Under that DT-level allocation, on the simulated peri-urban low-income DT (250 homes), essential supply was kept during 59% of shortfall time with today's LT-feeder rotation, 71% with per-home rotation at the same smart-meter granularity SAANJH uses, 75% with SAANJH without its community battery and 98% with SAANJH: most of the gain comes from the community battery (+23 points, against +4 from coordination and +11 from granularity). Full disconnection was 274 → 197 → 163 → 14.0 hours per home per year; smart-meter trips added 0.53 h. Under 11 kV feeder opening (today's practice) SAANJH's gain is +0.0 points (9% → 9%): the band cannot act and the battery is locked out when the feeder is dead, so only homes with their own inverters keep essential supply, under every policy. Under that DT-level allocation, on the simulated mixed urban DT (200 homes), essential supply was kept during 62% of shortfall time with today's LT-feeder rotation, 73% with per-home rotation at the same smart-meter granularity SAANJH uses, 81% with SAANJH without its community battery and 100% with SAANJH: most of the gain comes from the community battery (+18 points, against +8 from coordination and +12 from granularity). Full disconnection was 69 → 47 → 32 → 0.8 hours per home per year; smart-meter trips added 0.06 h. Under 11 kV feeder opening (today's practice) SAANJH's gain is +0.0 points (16% → 16%): the band cannot act and the battery is locked out when the feeder is dead, so only homes with their own inverters keep essential supply, under every policy. All outage hours are shortfall outages only: fault outages are excluded (the model attributes deficit_share = 50% of ESMI outage minutes to supply shortfall). Mean of 30 Monte Carlo runs (feeder-opening regime: 10); SIMULATED on inputs calibrated to real data.
<!-- results:headline:end -->

<p align="center">
  <img src="docs/figures/saanjh_overview_diagram.jpg" alt="SAANJH Neighbourhood Flexibility Network Overview" width="880" />
</p>

---

## ⚡ Quick Access & Submission Highlights

| Resource | Purpose | Command / Link |
|---|---|---|
| 🧪 **One-Command Audit Gate** | Validates schemas, contracts, HIL replay, docs sync, OpenAPI & 117 tests | `python scripts/run_all.py --quick` |
| 📊 **Streamlit Evidence Console** | 7-tab scorecard: reliability, energy balance, economics, calibration, HIL | `streamlit run dashboard/app.py` |
| 🖥️ **React Operator, Field & USSD UI** | Interactive SLD, DFPO portfolio, What-if balance, `*123#` USSD, SHG app | [`ui/`](ui/package.json) · `cd ui && npm run dev` |
| 🌐 **FastAPI Replay & OpenAPI Spec** | Simulated DT clock, event workflow, fleet & band routes | [`docs/API.md`](docs/API.md) · [`docs/openapi.json`](docs/openapi.json) |
| 📡 **RAK4631 Firmware & Native Suite** | Three node images + 34 Unity tests (protocol, 70% reserve, OCV) | [`firmware/rak4631_node/`](firmware/rak4631_node/README.md) · `pio test -e native` |
| 📑 **Submission Write-up & Pitch Script** | Complete technical analysis and 5-minute demo runbook | [`docs/WRITEUP.md`](docs/WRITEUP.md) · [`docs/DEMO.md`](docs/DEMO.md) |
| ⚠️ **Evidence Boundary & Checklist** | Exact separation of `SIMULATED`, `TESTED`, `SEEDED REPLAY`, `BENCH-PENDING` | [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) · [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) |

---

## 📸 Visual Showcase Gallery

### 1. Operator Console — Interactive Single-Line Diagram & Shortfall Dispatch (`#overview`)
> *Real-time replay of a simulated 100 kVA DT (`DT-0423`, 250 homes), interactive LT feeder topology, P10–P90 demand forecasts, phase currents, tail-end voltage, and event plan approval/modification log.*

<p align="center">
  <img src="docs/figures/ui_overview.png" alt="Operator Console Overview" width="880" />
</p>

### 2. DFPO Sub-Division Aggregation & Transparent What-If Explorer
> *Portfolio aggregation across Sub-division 4 transformers aligned with state DFPO targets (`#portfolio`) paired with an interactive first-order energy-balance calculator (`#whatif`).*

<p align="center">
  <img src="docs/figures/ui_portfolio.png" alt="Portfolio & DFPO Aggregation View" width="49%" />
  <img src="docs/figures/ui_whatif.png" alt="Transparent What-If Energy Balance Calculator" width="49%" />
</p>

### 3. Equitable Reach — Local Operator App & Feature-Phone `*123#` USSD Fallback
> *Offline-first 360 px SHG/operator workflow (`#operator`), zero-data `*123#` feature-phone USSD menu with instant `STOP` opt-out (`#ussd`), and multilingual Hindi/Marathi/English SMS alerts (`#messages`).*

<p align="center">
  <img src="docs/figures/ui_operator.png" alt="Offline-First Operator Mobile App" width="32%" />
  <img src="docs/figures/ui_ussd.png" alt="Feature-Phone USSD Fallback Menu" width="33%" />
  <img src="docs/figures/ui_messages.png" alt="Multilingual SMS & WhatsApp Alerts" width="33%" />
</p>

### 4. Streamlit 7-Tab Evidence Console & Hardware-in-the-Loop (HIL) Gateway Telemetry
> *Primary verification scorecard (`dashboard/app.py`): Monte Carlo reliability (`1_reliability`), seeded 6-hour LoRa replay telemetry (`6_hil_gateway`), and 15-minute DISCOM dispatch trace (`7_discom_dispatch`).*

<p align="center">
  <img src="docs/figures/streamlit_reliability.png" alt="Streamlit Reliability Scorecard" width="880" />
</p>
<p align="center">
  <img src="docs/figures/dashboard/6_hil_gateway.png" alt="HIL Gateway Telemetry Tab" width="49%" />
  <img src="docs/figures/dashboard/7_discom_dispatch.png" alt="DISCOM Dispatch Decisions Tab" width="49%" />
</p>

---

## 🛰️ System Architecture

```mermaid
flowchart LR
    subgraph C1["1 · Utility & Planning"]
        direction TB
        ADMS["DISCOM ADMS<br/>OpenADR 2.0b XML"]
        FC["Forecaster & Sim<br/>Chronos-2 · XGBoost · PyPSA"]
        HES["RDSS Meter HES<br/>Band Limits"]
        MV["11 kV Feeder"]
    end

    subgraph C2["2 · 100 kVA DT Site"]
        direction TB
        GW["SAANJH CM4 Gateway<br/>Safety · Dispatch · SQLite · API"]
        DT["100 kVA DT + Meter<br/>+ 100 kWh / 40 kW LFP BESS<br/>4 LT Feeders · 95 kW Target"]
    end

    subgraph C3["3 · Homes & Edge (200–250 Consumers)"]
        direction TB
        NODE["RAK4631 LoRa Node<br/>SX1262 · INA226 0.05 Ω<br/>1.5 s Opt-Out Button"]
        SM["RDSS Smart Meter<br/>1000 → 750 → 500 W<br/>Powers Essential Band"]
        INV["Fail-Safe NC Relay & Inverter<br/>Grid Default · 70.0% SoC Floor<br/>Backed-Up Essentials"]
    end

    ADMS <-.->|"OpenADR 2.0b"| GW
    FC -.->|"P10/P50/P90"| GW
    GW -.->|"Band Cmd"| HES

    GW <-.->|"LoRa 865 MHz · CRC-16"| NODE
    HES -.->|"Band Limit"| SM
    MV -->|"11 kV"| DT
    DT -->|"415 / 230 V"| SM

    NODE -.->|"GPIO17"| INV
    SM -->|"NC Relay"| INV

    classDef pwr fill:#F4F7F5,stroke:#1D2421,stroke-width:1.5px,color:#1D2421
    classDef ctl fill:#EEF5FA,stroke:#1B5E8C,stroke-width:1.5px,color:#1D2421
    classDef saf fill:#F2F8F4,stroke:#2F7A4F,stroke-width:1.5px,color:#1D2421
    class MV,DT,SM pwr
    class ADMS,FC,HES,GW ctl
    class NODE,INV saf
    style C1 fill:#FAFAFA,stroke:#CBD5E1,stroke-width:1px
    style C2 fill:#F8FAFC,stroke:#93C5FD,stroke-width:1px
    style C3 fill:#F7FAF8,stroke:#86EFAC,stroke-width:1px
```

*(Additional sequence, data model, failure propagation, and cash-flow diagrams are in [`docs/architecture/`](docs/architecture/).)*

---

## 📊 Quantitative Benchmarks & Evaluation

### Annual DT Simulation (30 Monte Carlo Seeds · Calibrated to NASA POWER, eMARC & ESMI)

<!-- results:readme_results:start -->
*SIMULATED on inputs calibrated to real data. Mean of 30 Monte Carlo runs over one year (Lucknow 2023 weather, resampled within month for seeds ≥ 1). Shortfall outages only; fault outages are not modelled. Regime: DT-level allocation (the DISCOM trims supply per transformer instead of opening the 11 kV feeder); the last availability row is today's 11 kV feeder opening. Columns: today's practice (LT-feeder rotation) → per-home rotation → SAANJH without battery → SAANJH. Full tables, ranges and sensitivity: [docs/WRITEUP.md](docs/WRITEUP.md).*

| Metric | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Essential-supply availability in shortfall windows | 59% → 71% → 75% → 98% | 62% → 73% → 81% → 100% |
| Outage hours per home per year | 273.6 → 197.0 → 163.3 → 14.0 | 68.5 → 47.2 → 31.6 → 0.8 |
| Meter-trip hours per home per year | 0.00 → 0.00 → 3.96 → 0.53 | 0.00 → 0.00 → 1.48 → 0.06 |
| Energy not served (kWh/year) | 13,013 → 9,664 → 8,413 → 719 | 2,867 → 2,106 → 1,535 → 43 |
| Hours on essential band per home per year | 0.0 → 0.0 → 11.9 → 1.5 | 0.0 → 0.0 → 6.1 → 0.2 |
| DT peak loading | 87% → 86% → 87% → 89% | 83% → 82% → 83% → 88% |
| Availability under 11 kV feeder opening (today's practice) | 9% → 9% → 9% → 9% | 16% → 16% → 16% → 16% |
| DISCOM NPV, 10 years (with / without DFPO credit) | −Rs 18,20,553 / −Rs 24,10,431 | −Rs 17,38,315 / −Rs 23,28,193 |
| DISCOM NPV under 11 kV feeder opening (with / without DFPO) | −Rs 16,34,972 / −Rs 22,24,850 | −Rs 16,68,704 / −Rs 22,58,583 |
| Payback incl. battery replacement | does not pay back | does not pay back |
| Net cost per home per month (DISCOM-owned) | Rs 97 | Rs 116 |
| Cost per household-hour of essential supply preserved | Rs 8 | Rs 35 |
<!-- results:readme_results:end -->

### Automated Code, HIL Gateway & Firmware Verification Summary

| Verification Gate | Command | Measured Result | Scope Label |
|---|---|---|---|
| **Python Contracts & Suite** | `pytest -q` | **117 passed**, 0 failed (incl. API security, OpenADR, backup, soak, fault tests) | `TESTED` |
| **Native Firmware Unity Suite** | `cd firmware/rak4631_node && pio test -e native` | **34 passed**, 0 failed (CRC-16, golden frames, 70% reserve, OCV) | `TESTED` |
| **RAK4631 Firmware Images** | `pio run -e node101 -e node102 -e node103` | **3 / 3 built** (`14,328 B` RAM / 5.8%, `121,740 B` Flash / 14.9%) | `TESTED` |
| **React Typecheck, Build & E2E** | `cd ui && npm run typecheck && npm run build && npm run test:e2e` | **15 / 15 Chromium E2E passed** (`tsc -b` + Vite bundle clean) | `TESTED` |
| **HIL 6-Hour Gateway Replay** | `python -m gateway.service --mode replay --nodes 3 --hours 6` | `97.89%` telemetry (`6,343/6,480`), `100%` command/ACK (`11/11`), `0` reserve breaches (`min SoC 70.0%`), `139.9 ms` mean RTT | `SEEDED REPLAY` |
| **Container & Compose Config** | `docker compose config -q` | Exit `0` (non-root API + Streamlit compose stack) | `TESTED` |

<p align="center">
  <img src="docs/figures/availability_by_segment.png" alt="Essential-Supply Availability by Segment" width="49%" />
  <img src="docs/figures/event_day_peri_urban_low_income.png" alt="Simulated Event Day Profile" width="49%" />
</p>
<p align="center">
  <img src="docs/figures/monthly_outages_peri_urban_low_income.png" alt="Monthly Outage Reduction" width="49%" />
  <img src="docs/figures/sensitivity.png" alt="Sensitivity Sweeps across Battery, Band and Adoption" width="49%" />
</p>

---

## 📦 Project Structure

```text
├── config/                     # Parameter YAML files with SOURCE / ASSUMPTION provenance
│   ├── saanjh.yaml             # Transformer rating, 70% reserve, BESS, NASA site & scenarios
│   ├── load_segments.yaml      # Prayas eMARC calibrated load profiles (low_income, middle, affluent)
│   └── economics.yaml          # Component BOM, tariffs, DFPO, VoLL & O&M sensitivities
├── simulation/                 # 365-day 15-min Monte Carlo engine, dispatch & economics
│   ├── contracts.py            # Pydantic v2 contract models & JSON Schema generator
│   ├── dispatcher.py           # 7-step priority deficit dispatcher & fair rotation
│   ├── economics_engine.py     # Unit economics, NPV, payback & tornado analysis
│   ├── phase_unbalance.py      # Exploratory 3-phase 4-wire R-Y-B-N unbalance study
│   └── validators/             # PyPSA radial power-flow tail-voltage validator
├── ai_forecasting/             # Day-ahead quantile demand & deficit risk forecasting
│   ├── models.py               # Chronos-2, XGBoostQuantile, Seasonal/Weekly naive & CQR
│   ├── deficit_forecast.py     # Shortfall Monte Carlo quantiles (P10..P99.5) & BatteryPlanner
│   └── evaluate.py             # Rolling-origin MASE, pinball loss, coverage & decision value
├── gateway/                    # CM4 gateway runtime & HIL replay engine
│   ├── service.py              # Live (SPI/serial) & seeded replay service; 6-table SQLite/CSV
│   ├── dispatch.py & safety.py # 70% SoC percentage reserve gate, expiry cancel, C_CANCEL
│   ├── protocol.py             # Little-endian binary codec (CRC-16/CCITT-FALSE, HMAC helpers)
│   ├── openadr.py              # OpenADR 2.0b XML serializer/parser (VTN <-> VEN)
│   └── backup.py               # Online SQLite backup, PRAGMA integrity check & atomic restore
├── firmware/rak4631_node/      # PlatformIO C++17 firmware & 34 native Unity tests
├── backend/                    # FastAPI replay server (`main.py`) & bundle exporter (`export.py`)
├── dashboard/                  # Primary 7-tab Streamlit Evidence Console (`app.py`, `data.py`)
├── ui/                         # React 18 + TypeScript + Tailwind + uPlot + Playwright E2E
├── scripts/                    # `run_all.py`, `render_results.py`, `sync_ui_data.py`, `export_openapi.py`
├── schemas/                    # 12 exported Draft 2020-12 JSON Schemas
├── docs/                       # Submission write-up, API, BOM, FMEA, security, equity, figures
├── .spec/                      # SYZYGY 8-File Spec-Driven Development specs
├── Dockerfile & docker-compose.yml  # Non-root multi-service container definitions
└── tests/                      # 117 pytest checks across simulation, API, gateway & UI sync
```

---

## 🚀 Installation & Getting Started

### 1. Prerequisites
- **Python 3.11 or 3.12** (tested in `.venv` and GitHub Actions CI)
- **Node.js 22 LTS** (optional, for rebuilding React UI or running Playwright E2E)
- **PlatformIO** (already inside `requirements` / `pip install platformio`, optional for firmware builds)

### 2. Clone & Quick Verification (Fresh Machine)

```bash
git clone https://github.com/atharveeee-netizen/saanjh.git
cd saanjh

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# One-command audit: contracts, 6h replay, docs parity, OpenAPI check, UI sync & 117 tests
python scripts/run_all.py --quick
```

### 3. Launch Consoles & API

```bash
# Primary 7-tab Streamlit Evidence Console (http://localhost:8501)
streamlit run dashboard/app.py

# FastAPI Replay Backend (http://localhost:8000/docs for Swagger UI)
uvicorn backend.main:app --port 8000

# Secondary React 18 Operator Console (http://localhost:5173)
python scripts/sync_ui_data.py
cd ui && npm ci && npm run dev
```

Or run the containerized stack (non-root API on `:8000` and Streamlit dashboard on `:8501`):

```bash
docker compose up --build
```

---

## 🎮 Execution Modes & CLI Reference

| Action | Command |
|---|---|
| **Quick audit + firmware build & native tests** | `python scripts/run_all.py --quick --firmware` |
| **Build 3 RAK4631 node images** | `cd firmware/rak4631_node && pio run -e node101 -e node102 -e node103` |
| **Run 34 native C++ firmware unit tests** | `cd firmware/rak4631_node && pio test -e native` |
| **React typecheck, build & 15 Playwright tests** | `cd ui && npm run typecheck && npm run build && npm run test:e2e -- --workers=1` |
| **Seeded 6h HIL gateway replay** | `python -m gateway.service --mode replay --nodes 3 --hours 6 --duration-min 45` |
| **Live CM4 gateway mode (hardware attached)** | `python -m gateway.service --mode live --transport spi --nodes 3` |
| **SQLite online backup & integrity drill** | `python -m gateway.backup backup --src gateway/data/gateway.sqlite --dst gateway/data/gateway.bak.sqlite` |
| **Sample OpenADR 2.0b VTN XML round-trip** | `python -m gateway.openadr --sample` |
| **Full year-long Monte Carlo + analysis rebuild** | `python simulation/run_year.py && python ai_forecasting/evaluate.py && python simulation/economics_engine.py` |
| **Regenerate docs tables, figures & API schema** | `python scripts/make_figures.py && python backend/export.py && python scripts/render_results.py && python scripts/export_openapi.py` |

---

## 🔧 Hardware Prototype Architecture & Safety (`<=12 V DC`)

```text
+-----------------------------------------------------------------------+
|                    12 V DC BENCH PROTOTYPE TOPOLOGY                   |
|                 (Zero Mains Wiring — Safe Bench Setup)                |
+-----------------------------------+-----------------------------------+
                                    |
        +---------------------------+---------------------------+
        v                                                       v
+-------------------------------+                       +-------------------------------+
|     CM4 GATEWAY + SX1262      |    LoRa P2P 865 MHz   |      3x RAK4631 EDGE NODE     |
|  • Raspberry Pi CM4 / Linux   |<=====================>|  • Nordic nRF52840 + SX1262   |
|  • Sync Word 0x1424, SF9, 14dBm|  14-19B CRC-16 Frames |  • Persistent LittleFS optout |
|  • SQLite3 + CSV + SafetyGate |                       |  • Push-button override (1.5s)|
+-------------------------------+                       +---------------+---------------+
                                                                        |
                        +-----------------------------------------------+
                        | I2C (0x40, 0.05 Ω shunt)                      | GPIO17 (MOSFET Gate)
                        v                                               v
                +---------------+                               +---------------+
                | INA226 Sensor |                               | NC Power Relay|
                | 12.8V 6Ah Pack|                               | NC: 12V Grid  |
                | 70% SoC Floor |                               | NO: 12V Pack  |
                +---------------+                               +---------------+
```

- **Fail-Safe by Construction:** The relay's **Normally Closed (NC)** contact carries the grid/dummy-load path. Reset, brown-out, MCU crash, INA226 sensor failure, `70.0%` SoC boundary, or push-button opt-out immediately returns power to grid.
- **Honest Bench Status (`BENCH-PENDING`):** Firmware builds (`node101..node103`) and 34 native unit tests pass, and [`gateway/data/simulated_bench_report.json`](gateway/data/simulated_bench_report.json) (`scripts/simulate_bench.py`) documents simulated/mathematical model outputs (`NOT hardware data`) across all 7 bench scenarios; no live physical radio log (`gateway/data/live_summary.json`) is committed yet. Hardware bring-up verification is tracked in [`docs/HARDWARE.md`](docs/HARDWARE.md) and [`docs/BOM.md`](docs/BOM.md).

---

## ⚠️ What This Does and Does Not Prove

- **30-Seed Annual Simulation (`SIMULATED on inputs calibrated to real data`):** System availability (`98%` / `100%`) and outage reductions are simulated on inputs calibrated to NASA POWER (2023 weather), Prayas eMARC (residential load targets), and Prayas ESMI (UP feeder outage averages). See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
- **Control & Safety Interlocks (`TESTED`):** Proven across **117 Python tests**, **34 native C++ tests**, and **15 Chromium Playwright tests** covering the `70.0%` SoC floor, opt-out override, relay transfer logic, and OpenADR/SQLite resilience.
- **Legacy Correction:** An earlier 45-minute fixture claimed `42.19 kWh`; the reconciled audit delivers `7.22 kWh` and discloses `34.97 kWh` unmet. Annual Monte Carlo metrics never depended on that fixture.
- **Mandatory Reading Before Citing Figures:** [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

---

## 🗺️ Complete Repository Documentation Map

| Document | Focus |
|---|---|
| [`docs/WRITEUP.md`](docs/WRITEUP.md) | Master technical report, assumptions, results & sensitivity analysis |
| [`docs/PROJECT_BRIEF.md`](docs/PROJECT_BRIEF.md) | Project charter, sources & strict non-fabrication guardrails |
| [`docs/EVIDENCE_INDEX.md`](docs/EVIDENCE_INDEX.md) | Claim-to-file traceability matrix & test commands |
| [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md) | Literature & precedent comparison across 17 grid/DR systems |
| [`docs/RELIABILITY_METRICS.md`](docs/RELIABILITY_METRICS.md) | SAIDI, SAIFI, ASAI, Gini fairness & what-if model equations |
| [`docs/PILOT_PROTOCOL.md`](docs/PILOT_PROTOCOL.md) | Stage A matched-DT pilot design, IR/consent protocol & endpoints |
| [`docs/POLICY_ALIGNMENT.md`](docs/POLICY_ALIGNMENT.md) | Electricity Act, RDSS, state DFPO policies & DPDP Act 2023 |
| [`docs/EQUITY.md`](docs/EQUITY.md) | Distributional fairness across segments & low-income safeguards |
| [`docs/FMEA.md`](docs/FMEA.md) & [`docs/SECURITY.md`](docs/SECURITY.md) | Failure-mode RPN register, RF/API threat model & roadmap |
| [`docs/CARBON.md`](docs/CARBON.md) & [`docs/OWNERSHIP_MODEL.md`](docs/OWNERSHIP_MODEL.md) | Operational/embodied emissions boundary & unit economics |
| [`docs/API.md`](docs/API.md) & [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | REST endpoints, OpenADR 2.0b adapter & backup/restore runbook |
| [`docs/HARDWARE.md`](docs/HARDWARE.md) & [`docs/BOM.md`](docs/BOM.md) | Pinouts, radio parameters, safety interlocks & itemized BOM |
| [`docs/DEMO.md`](docs/DEMO.md) & [`docs/FAQ.md`](docs/FAQ.md) | 5-minute demonstration script & 28 judge Q&A responses |
| [`.spec/`](.spec/Tracker.md) | 8-File SYZYGY Spec-Driven Development specifications |

---

## 📄 Licence

Licensed under the MIT License. See [`LICENSE`](LICENSE) and [`docs/OPEN_SOURCE_NOTICES.md`](docs/OPEN_SOURCE_NOTICES.md). Third-party public datasets retain their original licences in [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
