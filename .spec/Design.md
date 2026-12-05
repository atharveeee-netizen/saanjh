# Design & Human Interface Guidelines — SAANJH

**Project:** SAANJH  
**Scope:** React 18 Operator/Field/Household Design System (`ui/`) and Streamlit 7-Tab Evidence Console (`dashboard/`)

---

## 1. React Design System Tokens (`ui/src/design/tokens.css`, `DesignPage.tsx`)

The React suite defaults to a light **engineering drawing sheet** aesthetic with an explicit night-shift dark toggle persisted in `localStorage` (`saanjh.theme`):

- **Light Sheet Default:** Canvas `#F3F4F1`, Raised panels `#FFFFFF`, Sunken wells `#E8EAE6`, Primary ink `#1D2421`, Primary accent `#1B5E8C` (trustworthy utility blue).
- **Night-Shift Mode (`[data-theme="dark"]`):** Canvas `#141917`, Raised panels `#1B211F`, Sunken wells `#222926`, Primary ink `#E9ECEA`.
- **Semantic Status (always paired with icon + text):**
  - `Normal / OK`: `#2F7A4F`
  - `Watch / Banded / Stale`: `#B4690E`
  - `Alarm / Shed / Error`: `#B3261E`
  - `Offline`: `#6B7470`
- **Colour-Blind-Safe Chart Series:** Baseline `#C24D1D`, Net `#1B5E8C`, Battery `#2F7A4F`, PV `#9C6A00`, Forecast wash translucent blue.

## 2. React Application Surfaces (`ui/src/`)

- **Operator Console (`Shell.tsx`):**
  - `Overview` (`/#overview`): Interactive SVG single-line diagram (`SingleLineDiagram.tsx`), 24h uPlot time series with brush zoom, replay scrubber, phase current bars, tail-end voltage, and event plan actions (`ModifyPlanDialog`).
  - `Events` (`/#events`) & `EventDetail`: Full-year filterable event table, 6-step workflow stepper, M&V reconciliation, operator audit log.
  - `Forecast` (`/#forecast`): P10–P90 demand/deficit bands, reserve plan steps, accuracy (`MASE`, `MAE`, coverage) & decision-value comparison.
  - `Households` (`/#households`): Anonymised DT consumer table, formula-safe CSV export, drawer with 96-block load vs band overlay.
  - `Reports` (`/#reports`): 12-month reliability and flexibility summary.
  - `Fleet` (`/#fleet`) & `Portfolio` (`/#portfolio`): Sub-division 4 transformer risk ranking and sortable DFPO aggregation metrics.
  - `WhatIf` (`/#whatif`): Interactive first-order energy-balance explorer (labelled illustrative, linking back to 30-seed simulation).
  - `Settings` (`/#settings`): Static vs API URL switcher, delayed-meter demo toggle, local action reset, keyboard shortcut reference (`g o/e/f/h/r/t/p/w/s`).
- **Field & Household Mobile Surfaces (`PhoneFrame`, 360 px):**
  - `OperatorApp` (`/#operator`): Offline-capable 5-tab SHG app (`Today`, `Enrol` with printable slip & `*123#` note, `Install` safety checklist, `Battery`, `Payouts`).
  - `Messages` (`/#messages`), `StatusPage` (`/#status`), and `Ussd` (`/#ussd`): Feature-phone `*123#` menu, SMS `STOP` opt-out, 160-char GSM length indicator, English / Hindi (हिन्दी) / Marathi (मराठी) machine-translation switch with explicit review note (`REVIEW_NOTE`).
- **System Docs Views:** `DesignPage` (`/#design`) and `ServiceBlueprint` (`/#blueprint`).

## 3. Streamlit 7-Tab Evidence Console (`dashboard/app.py`)

Interactive verification dashboard displaying headline KPIs (with P10–P90 intervals) and 7 dedicated tabs: **1. Reliability**, **2. Energy balance**, **3. Low-income economics**, **4. Overload & robustness**, **5. India calibration**, **6. HIL gateway**, and **7. DISCOM dispatch** (plus sidebar safety invariants switching cleanly between `live_summary.json` and `replay_summary.json`).
