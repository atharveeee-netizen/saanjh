# Technical Specification — SAANJH

**Project:** SAANJH  
**Scope:** Runtime Stack, RF Protocol, Hardware Interfaces, Forecasting, API & CI Infrastructure

---

## 1. System Technology Stack

| Subsystem | Stack & Frameworks | Scope & Implementation |
|---|---|---|
| **Edge Node Firmware** | C++17, PlatformIO (`wiscore_rak4631`), nRF52 Arduino Core, RadioLib, Adafruit LittleFS | RAK4631 WisBlock (nRF52840 + internal SX1262), INA226 I2C sensor, NC relay, persistent opt-out (`firmware/rak4631_node/`) |
| **Edge Gateway Service** | Python 3.11 / 3.12, SQLite3, CSV, `pyserial` / `LoRaRF` / direct SX1262 SPI | `gateway/service.py` (live + HIL replay), `dispatcher.py` (`dispatch.py`), `safety.py`, `openadr.py` (OpenADR 2.0b XML), `backup.py` |
| **Simulation & Calibration** | NumPy, Pandas, PyYAML, PyPSA 1.3.0, Pydantic 2.14, JSON Schema | 365-day 15-min Monte Carlo (`simulation/`), PyPSA tail-end power flow, exploratory `phase_unbalance.py`, `economics_engine.py`, `contracts.py` |
| **Day-Ahead Forecasting** | Chronos-2 (covariate zero-shot), XGBoost 3.2.0 Quantile, HistGradientBoosting, Scikit-learn | `ai_forecasting/` probabilistic quantiles + `ConformalQuantileCalibrator` + `BatteryPlanner` decision-value runner |
| **Replay Backend API** | FastAPI, Uvicorn, Pydantic v2 (`backend/main.py`, `backend/export.py`) | Simulated replay clock, event approval/modify/cancel, fleet portfolio & band routes, versioned `docs/openapi.json` |
| **Evidence Console (Primary)** | Streamlit 1.65, Plotly 7.1, Pandas (`dashboard/app.py`, `data.py`) | 7-tab reliability, energy reconciliation, low-income economics, overload/robustness, India calibration, HIL gateway, DISCOM dispatch |
| **Operator & Field UI** | React 18, TypeScript 5.9, Vite 5.4, Node 22 LTS, TailwindCSS, Radix UI, TanStack Query/Table, uPlot, Playwright | Multi-view console (`Portfolio`, `WhatIf`, `SingleLineDiagram`, etc.), 360 px Operator app, Household EN/HI/MR + `*123#` USSD fallback |
| **Containers & CI** | Docker (`python:3.11-slim` non-root), Docker Compose, GitHub Actions | 5 CI jobs: `python`, `firmware`, `quickstart`, `ui` (Node 22 + Playwright), `container` (`docker compose config` + image build) |

## 2. LoRa P2P Radio & Framing Specification

- **Frequency & Regional Band:** `865.0625 MHz` (India 865–867 MHz license-exempt ISM band).
- **Modulation:** LoRa P2P, `SF9`, `BW 125 kHz`, `CR 4/5`, `Preamble 8`, `TCXO 1.8 V`, `Tx Power 14 dBm` (~25 mW).
- **Sync Word:** `0x1424` (`RADIOLIB_SX126X_SYNC_WORD_PRIVATE` in `firmware/rak4631_node/src/main.cpp`, `SYNC_WORD = 0x1424` in `gateway/lora_driver.py`).
- **Frame Encoding:** Little-endian binary packets (`magic b"SJ"`, `version 1`, `msg_type`, `node_id`, typed payload, `CRC-16/CCITT-FALSE` init `0xFFFF`, poly `0x1021`). Exploratory 4-byte truncated HMAC & sliding-window anti-replay helpers live in `gateway/protocol.py` (not wired into OTA frames).

## 3. Physical Hardware Interfaces (`<=12 V DC` Bench Prototype)

- **Power Sensor (INA226):** I2C `0x40` at `400 kHz`, **`0.05 Ω` high-side shunt** (`INA226_SHUNT_OHMS 0.05f`, `INA226_CURRENT_LSB_A 0.001f`, `INA226_CALIBRATION 102`, up to `1.6 A` within `±81.92 mV` shunt window), `10.5 V–15.0 V` LiFePO4 sanity range (`SAANJH_BATTERY_CAPACITY_WH 76.8f`, `12.8 V x 6 Ah`).
- **Fail-Safe Relay (`PIN_RELAY 17`):** Active-high MOSFET gate drive (`WB_IO1`). De-energised = grid (NC contact); energised = 12 V battery backup (NO contact).
- **Consent Push-Button (`PIN_BUTTON 21`):** Active-low with internal pull-up (`WB_IO3`, `30 ms` debounce, `1.5 s` hold to toggle opt-out, persisted to `/saanjh.cfg` in LittleFS).
- **Fault / Reserve Indicators:** Status LED (`PIN_LED_STATUS 35`), Fault LED (`PIN_LED_FAULT 36`); node refuses discharge when INA226 sensor is absent unless explicit bench escape flag `SAANJH_ALLOW_NO_SENSOR=1` is compiled.

## 4. Machine Learning & Forecasting Specifications

- **Day-Ahead Net Load Quantiles (`ai_forecasting/models.py`):** $q \in \{0.1, 0.5, 0.9\}$ across 96 × 15-min blocks (`MASE` vs seasonal naive scale, mean pinball loss, empirical `P10–P90` coverage), plus optional `ConformalQuantileCalibrator`.
- **Deficit Risk Quantiles (`ai_forecasting/deficit_forecast.py`):** 400-sample Monte Carlo over P10/P50/P90 demand paths and ESMI shortfall model yielding window deficit energy quantiles $\{0.1, 0.5, 0.9, 0.97, 0.995\}$.
- **Real-Data Benchmark (`ai_forecasting/train_real_model.py`):** Evaluates the 9-feature `OneStepLoadForecaster` (`artifacts/models/real_xgboost_model.pkl`) alongside optional 30-feature HistGBM/XGBoost ensembles and CQR intervals on UCI-derived real load series (`artifacts/real_data/model_comparison.json`).
