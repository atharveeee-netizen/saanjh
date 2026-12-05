# Frequently Asked Questions (Reviewer & Judge FAQ)

**Purpose:** concise, honest answers to the 28 questions reviewers, utility engineers, and hackathon judges ask most often. Every figure traces to [`docs/EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) and [`docs/LIMITATIONS.md`](LIMITATIONS.md).

---

## Problem & Motivation

**1. Why focus on Distribution Transformers (DTs) instead of substations or whole cities?**  
Indian DISCOMs currently shed entire 11 kV feeders because they lack granular control below the substation. Yet supply deficits are often 15–45% of demand, not 100%. The DT (typically 100 kVA, serving 200–250 homes) is the lowest point where a shared battery, smart-meter load limits, and local inverter capacity can balance supply without blacking out entire neighbourhoods.

**2. Why not just let Time-of-Day (ToD) tariffs solve the evening peak?**  
ToD price signals nudge affluent consumption, but they do not guarantee power during a state-level generation or feeder shortfall. Under rotational load shedding, a low-income home that turns off everything except a fan and LED bulb still loses 100% of supply because its neighbour's AC keeps the feeder overloaded. SAANJH turns a price mechanism into a physical essential-supply floor.

**3. Is SAANJH a replacement for DISCOM load-shedding rules or ADMS/DERMS?**  
No. SAANJH is a DT-level execution layer that takes allocation targets or OpenADR events from the DISCOM's ADMS/DERMS (`docs/RELATED_WORK.md`) and solves the shortfall locally using smart-meter bands and distributed storage before falling back to feeder disconnection.

---

## Solution & Architecture

**4. How does the "essential band" actually work without installing new hardware in every home?**  
India's RDSS Smart Meter National Programme (~5.53 crore consumer smart meters installed by June 2026) installs meters equipped with remote connect/disconnect relays and programmable load-limit profiles. SAANJH requests the DISCOM head-end (HES) to enforce a temporary 1,000 W, 750 W, or 500 W ceiling with a 30 s grace delay (`essential_band.grace_s`) for motor inrush, rather than tripping the whole feeder. Critical/medical homes keep a 1,000 W band (`config/saanjh.yaml`).

**5. What happens if a household does not have a smart meter yet?**  
SAANJH requires high smart-meter penetration (>=80% of homes in Stage A pilot selection, `docs/PILOT_PROTOCOL.md`) to enforce the essential band. Non-smart-metered homes cannot be individually load-limited unless fitted with a local relay/contactor.

**6. Why use a second-life community battery when inverter borrowing is cheaper?**  
Because Indian household inverter penetration is low (~4–5% overall in the IIT Madras 6-state study; 2% low-income, 20% middle, 50% affluent in our fleet mix). In `simulation/results/low_income.json`, inverter relays alone reach only 73.2%–79.4% essential availability. Adding the shared 100 kWh community battery lifts availability to **98.0%–99.0%**. Storage carries the reliability outcome.

**7. Why does the dispatcher reserve community battery energy instead of peak-shaving every evening?**  
If the battery drains itself shaving an early peak when the grid is healthy, it arrives empty when a shortfall hits at 20:00. Under SAANJH's fair-access rule (`simulation/dispatcher.py`), when battery energy cannot carry the full expected deficit event, it is reserved strictly to hold essential bands on for everyone—never spent lifting anyone above essentials.

**8. What is the difference between a brownout/band hour and an outage hour?**  
During an **outage hour** (SAIDI), the meter is fully disconnected (`0 W`). During a **banded hour**, the home remains continuously energised for lights, fans, phone charging, and a fridge within its 500–1,000 W essential ceiling (`docs/RELIABILITY_METRICS.md`).

---

## Evidence & Simulation

**9. Are the headline numbers (59% -> 98% availability, 240 -> 10.8 outage hours) real field measurements?**  
**No.** They are **SIMULATED** over 30 Monte Carlo seeds (365 days, 15-minute resolution) on inputs calibrated to real Indian datasets: NASA POWER (Lucknow 2023 weather), Prayas eMARC (load targets), and Prayas ESMI (outage baselines). See `docs/DATA_SOURCES.md` and `docs/LIMITATIONS.md`.

**10. Why did you correct the legacy 45-minute energy claim down from 42.19 kWh to 7.22 kWh?**  
The earlier prototype claimed 42.19 kWh delivered over 45 minutes using an unrealistic 70% inverter assumption. Our audited reconciliation (`simulation/energy_balance.py`, `energy_balance.json`) shows that a realistic fleet delivers **4.53 kWh** from inverter batteries and **2.69 kWh** from deferred appliances = **7.22 kWh** (17.1% of the legacy claim), leaving **34.97 kWh** unmet. The identity holds and is enforced by Pydantic contract validators (`simulation/contracts.py`). The annual simulation never depended on the legacy number.

**11. Why does the outage Gini rise from 0.00 to 0.02 (peri-urban) and 0.17 (mixed urban)?**  
Rotational shedding disconnects 100% of homes equally, yielding a Gini near 0.00 (equal misery: 240.3 h and 78.0 h per home). SAANJH cuts total outage hours by >95% (to 10.8 h and 0.7 h per home), leaving small residual disconnections on a subset of homes. Reporting both the sharp fall in absolute hours and the relative Gini rise avoids hiding a real allocation trade-off (`docs/EQUITY.md`).

**12. How good is the AI forecast, really?**  
In the frozen annual `results.json` forecast evaluation, Chronos-2 achieves only a slight improvement over seasonal naive (MASE 0.99 vs 1.02 on the peri-urban DT; 0.83 vs 1.01 on mixed urban), and raw P10–P90 intervals cover only 68–69% of days instead of 80%. The annual reliability result comes primarily from the battery and essential band—not forecast magic. In `ai_forecasting/train_real_model.py`, an exploratory Conformalized Quantile Regression (CQR) calibration benchmark on the UCI dataset raises coverage to 82.4% (`artifacts/real_data/model_comparison.json`).

**13. Why is the power-flow model a single balanced feeder? What about phase unbalance?**  
The annual simulation models a lumped balanced 3-phase LT equivalent (`config/saanjh.yaml`), which does not capture phase-wise tripping when Phase R is overloaded while Phases Y and B are healthy. `simulation/phase_unbalance.py` provides an exploratory 3-phase 4-wire phasor model (`tests/test_enhanced_features.py`), and 3-phase DT metering is flagged as a Stage A pilot requirement (`docs/LIMITATIONS.md`, `docs/FMEA.md`).

---

## Hardware & Safety

**14. Is the hardware safe? Does it touch 230 V AC mains?**  
No. The hardware prototype is strictly a **<=12 V DC bench system** (`docs/HARDWARE.md`): a 12 V DC adapter represents the grid, a 4S LiFePO4 pack plays the home battery, and a 12 V dummy load represents backed-up circuits. Mains integration in a pilot requires certified transfer/ESS gear and a licensed electrician.

**15. What happens if the RAK4631 node loses power, crashes, loses its sensor, or misses a LoRa cancel?**  
The load returns to the grid automatically. The relay's **Normally Closed (NC)** contact carries the grid path; the battery sits on Normally Open (NO). Reset, brown-out, MOSFET gate pull-down, missing INA226 (`SAANJH_ALLOW_NO_SENSOR=0`), opt-out button, or command expiry (`<=3600 s`) all drop the coil and return the load to grid (`node_controller.cpp`).

**16. What stops a gateway bug from draining a family's inverter completely?**  
The **70.0% SoC floor** is enforced independently in two places: `SafetySupervisor.check()` on the Python gateway and `NodeController::apply_command()` / `tick()` in C++ firmware on the RAK4631. Even a faulty or malicious gateway command is refused (`ACK_REFUSED_RESERVE`) once `soc_pct <= 70.0`.

**17. Has the physical bench hardware been tested over real LoRa radios yet?**  
**No.** Firmware compiles cleanly for all three nodes (`14,328 B` RAM, `121,740 B` flash) and passes 34 native C++ Unity tests, the gateway service runs a full 6-hour loopback replay (`gateway/data/replay_summary.json`: 97.89% telemetry success, 100.0% command ACK, 139.9 ms mean latency, 0 reserve breaches), and `scripts/simulate_bench.py` evaluates all 7 bench checks plus a `865.0625 MHz` RF link-budget model into `gateway/data/simulated_bench_report.json` (**SIMULATED data, not taken from hardware**). Physical RAK4631 + CM4 HAT assembly and live RSSI/SNR bench measurements remain **BENCH-PENDING** (`docs/HARDWARE.md` §"Evidence log").

**18. Is the LoRa protocol encrypted or authenticated?**  
Currently **no** (`docs/LIMITATIONS.md`, `docs/SECURITY.md`). Active LoRa frames carry a magic header (`SJ`) and CRC-16/CCITT-FALSE, not a cryptographic MIC. Exploratory HMAC-SHA256 and sliding-window anti-replay helpers exist in `gateway/protocol.py` (`tests/test_enhanced_features.py`), and a full per-node key + AES-128-CCM protocol v2 design is documented in `docs/SECURITY.md` for pre-pilot implementation.

---

## Economics, Policy & Privacy

**19. Does SAANJH pay for itself financially for a DISCOM?**  
In the base case, **no** (`docs/OWNERSHIP_MODEL.md`, `docs/EQUITY.md`). Simple payback for a 100 kWh shared battery + gateway + relays is ~10.7–11.0 years on DISCOM cash flows alone (energy arbitrage + assumed Rs 200/kW-month DFPO credit), and base-case DISCOM NPV is negative. SAANJH costs ~Rs 103/home/month (Rs 9 per household-hour of essential supply preserved on the peri-urban DT) and is funded as a reliability/equity service—or via CSR/state grant/DISCOM CAPEX recovery.

**20. Why do inverter owners participate instead of keeping 100% of their battery?**  
They keep **70% untouched** for their own whole-home outage reserve, earn ~Rs 20.6/kWh lent (above wear + charging losses, `config/economics.yaml`), and retain an instantaneous physical push-button and SMS/USSD opt-out with zero penalty.

**21. How do you reach low-income households who do not own smartphones?**  
No app is required. Households enrol through a paid local RWA/SHG community operator (who also gets a paper slip option), and receive alerts and controls via local-language **SMS, WhatsApp, IVR voice calls, and `*123#` USSD** in English, Hindi, and Marathi (`docs/SERVICE_BLUEPRINT.md`, `docs/EQUITY.md`).

**22. How does this align with Indian regulations and the DPDP Act 2023?**  
Three states (Maharashtra, Karnataka, Rajasthan) have moved toward Demand Flexibility Portfolio Obligations (DFPO), and RDSS smart meters support load limiting. SAANJH exports OpenADR 2.0b signals (Rajasthan draft rules cite OpenADR/IEEE 2030.5/OCPP) and follows DPDP Act 2023 data minimisation—frames contain only numeric `node_id`, millivolts, watts, and SoC, with zero household PII stored on the gateway (`docs/POLICY_ALIGNMENT.md`, `docs/SECURITY.md`).

**23. What about carbon savings?**  
SAANJH refuses to invent a CO₂ figure (`docs/CARBON.md`). Whether a battery lowers emissions depends on the real 15-minute solar charging mix vs evening marginal generation and avoided diesel gensets, which Stage A will meter before making any carbon claim.

---

## Scalability & Next Steps

**24. Can LoRa P2P scale beyond 3 nodes to a full neighbourhood of 200+ homes?**  
No, and it does not have to: the smart meter (via RDSS cellular/RF-mesh HES) handles the essential band for the 200+ homes, while LoRa only talks to the 5–15% of homes with enrolled inverter relays (~10–25 nodes per DT). Beyond a bench test of 3 nodes, production DTs would move from single-channel LoRa P2P (`865.0625 MHz`) to multi-channel LoRaWAN / an SX130x concentrator with duty-cycle management (`docs/LIMITATIONS.md`).

**25. What happens if the cloud or cellular backhaul fails during a deficit event?**  
The CM4 gateway keeps dispatching autonomously from local DT meter readings and its last approved plan, logging every event to local SQLite and CSV until backhaul recovers (`docs/architecture/failure_modes.mmd`).

**26. How fast can someone reproduce all checks on a fresh laptop?**  
About one minute: `python scripts/run_all.py --quick` regenerates JSON schemas, runs the 6-hour gateway replay, re-validates all 7 result bundles + gateway summary, checks that every markdown number matches `results.json`, syncs UI replay data, checks `docs/openapi.json`, and runs the full `pytest` suite (`117 passed`).

**27. Why are there both a Streamlit dashboard and a React UI?**  
The **Streamlit console** (`dashboard/app.py`) is the primary Phase 1 evidence viewer covering all 7 analytical and HIL gateway tabs directly from committed simulation/gateway artifacts. The **React console** (`ui/`) demonstrates the DISCOM operator workflow, local SHG agent app, and multi-language household SMS/USSD interfaces (`docs/WRITEUP.md`).

**28. What is the single most important next step after this hackathon phase?**  
First, assemble the physical 3-node bench (`docs/HARDWARE.md`) to replace the seeded replay with real radio RSSI/SNR and relay transfer oscilloscope measurements. Second, execute the 16-week Stage A matched-DT pilot (`docs/PILOT_PROTOCOL.md`) with a partner DISCOM sub-division to measure real household behaviour, meter profile persistence, and phase imbalance.
