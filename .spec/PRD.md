# Product Requirements Document (PRD) — SAANJH

**Project:** SAANJH (Neighbourhood Flexibility Network for Renewable-Deficit Reliability)  
**Author:** Akshit Aggarwal & Team  
**Competition:** Schneider Electric Yuva Yodha 2026 (Track: Grid Reliability & Renewable Intermittency)  
**Phase:** Prototype Round (Submission Deadline: 7 December 2026, 23:59 IST; internal rehearsal buffer in `docs/SUBMISSION_CHECKLIST.md`)

---

## 1. Problem Statement & Opportunity

In Indian distribution networks, evening supply deficits (17:00–23:00 IST) force DISCOMs to impose blunt rotational feeder load-shedding, cutting 100% of power to every connected household on a distribution transformer (DT). With only ~4–5% of households owning private inverters (concentrated among higher-income groups), low-income and peri-urban consumers disproportionately suffer total blackouts.

SAANJH adds a coordinated essential-supply layer at the 100 kVA DT tier (200–250 households) so essential domestic loads (lights, fans, refrigerator, phone charging) remain powered during feeder deficits.

## 2. Core Value Propositions

1. **Guaranteed Essential Supply:** Preserves critical household circuits via smart-meter essential bands (1000 W → 750 W → 500 W; 1000 W critical-load floor), community battery dispatch, and household inverter borrowing.
2. **Frugal & Retrofit-Friendly Hardware (`<=12 V DC` Phase 1 Bench Prototype):**
   - Uses existing RDSS smart meters (`₹0` base incremental meter hardware assumed; `₹300` high sensitivity).
   - Second-life EV LFP battery pack at the DT (`100 kWh / 40 kW`).
   - LoRa P2P inverter relay node (`₹2,500` volume base / `₹1,500` low assumption in `config/economics.yaml`; measured hand-built prototype node BOM `₹7,073` in `docs/BOM.md`, gateway BOM `₹22,420`).
3. **Regulatory & Financial Alignment:** Aligns with state Demand Flexibility Portfolio Obligations (DFPO) in Maharashtra, Karnataka, and Rajasthan (`docs/POLICY_ALIGNMENT.md`) via an OpenADR 2.0b XML helper (`gateway/openadr.py`).
4. **Safety & Fail-Safe by Construction:** Normally-closed (NC) hardware relays default to mains/grid feed on power loss or fault; independent **70.0% SoC** reserve floor and physical opt-out push-button (persisted in internal LittleFS) protect homeowner consent.

## 3. Stakeholders & Surfaces

- **Low-Income & Non-Inverter Households:** Maintain unbroken essential power instead of rotational blackouts; receive notices in **English, Hindi (हिन्दी), and Marathi (मराठी)** with zero-data `*123#` USSD fallback (`ui/src/household/Ussd.tsx`), SMS `STOP` opt-out, and status views.
- **Inverter-Owning Households:** Lend spare capacity strictly above `70.0%` SoC, earn monthly credits (`wear + charging loss` with compensation margin), and retain physical button and SMS `STOP` override.
- **Local DT Operator / SHG:** Uses offline-first 360 px mobile interface (`ui/src/operator/OperatorApp.tsx`) for verbal/audio consent enrolment, printable slips, safe isolation checklists, and battery health.
- **DISCOM Control Engineer:** Monitors 7-tab Streamlit Evidence Console (`dashboard/app.py`), React Operator Console (`Overview`, `Events`, `Forecast`, `Households`, `Reports`, `Fleet`, `Portfolio` DFPO view, `WhatIf` calculator), and FastAPI replay endpoints (`backend/main.py`).

## 4. Benchmark Targets & Measured Simulation Outcomes

*(All annual figures below are `SIMULATED` on 30 Monte Carlo seeds calibrated to NASA POWER, Prayas eMARC, and Prayas ESMI; committed in `simulation/results/results.json`.)*

| Metric | Peri-Urban Low-Income DT | Mixed Urban DT |
|---|---:|---:|
| **Essential Availability (Deficit Windows)** | `59% -> 98%` | `62% -> 100%` |
| **Outage Hours / Home / Year** | `240.3 h -> 10.8 h` | `78.0 h -> 0.7 h` |
| **Inverter Reserve Breaches (<70.0% SoC)** | `0` (verified in simulation, HIL replay & 34 C++ tests) | `0` |
| **Net DISCOM Cost / Household-Hour Preserved** | `₹9` (`₹103/home/month`) | `₹35` (`₹138/home/month`) |
