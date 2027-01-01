# Limitations and honest claims

SAANJH claims that a DISCOM can keep essentials on for every home on a distribution
transformer (DT) during a supply shortfall, instead of switching the whole feeder off.
This document says how far the evidence goes, so reviewers do not have to find the gaps
themselves.

The short version: **the control logic is unit-tested, and the one-board bench
demonstrator has so far run only as a host (loopback) build, not on the MCU; the system
benefit is simulated on calibrated inputs; the RAK4631 sensor kit is wired and the
control-path bench build (radio link, battery, relay, current sensor) is in progress; nothing is
field-proven.**

Numbers are deliberately not repeated here. The generated results blocks in
[`README.md`](../README.md) and [`WRITEUP.md`](WRITEUP.md) are the single source, rendered
from `simulation/results/results.json` by `scripts/render_results.py`.

## Evidence status

| Claim | Status | Where the evidence is |
|---|---|---|
| SAANJH raises essential-supply availability and cuts outage hours on two simulated DTs, against today's practice and against per-home rotation | **SIMULATED**, calibrated inputs, 30 seeds | `simulation/results/results.json` → `annual`; README results block |
| Most of the gain comes from the community battery, not from coordination | **SIMULATED** (`saanjh_no_battery` policy) | same |
| 11 kV feeder-open events are outside any DT-level scheme | **SIMULATED**: regime B opens the feeder for every shortfall event (share 1.0); intermediate shares are assumed and appear only in the sensitivity sweep | `annual.scenarios.*.regimes`, `feeder_trip_model` |
| The 70% reserve is enforced by the node and by the gateway | **TESTED**: 95 native C++ tests and Python safety tests; firmware-enforced on an *estimated* SoC (OCV + coulomb counting) | `firmware/rak4631_node/test/`, `tests/test_gateway_safety.py` |
| Commands are authenticated and replays refused | **TESTED** (protocol v2, HMAC-SHA256 truncated to 4 bytes, sequence window). Authenticated, **not encrypted**; see the security limits below | `tests/test_remediation.py -k GW03`, native HMAC/replay tests |
| A three-node LoRa control path delivers telemetry and commands | **SEEDED SOFTWARE REPLAY** (no hardware); latency and loss are seeded draws | `gateway/data/replay_summary.json` |
| The production decoder, anti-replay, reserve stop, opt-out and heartbeat run on the real MCU | **BENCH: control path in progress**: `env:bench1` builds and passes 7/7 in loopback on the host; it has not yet been flashed and run on the board | [`firmware/rak4631_node/BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md) |
| The relay returns the load to grid on reset, fault, opt-out, expiry or gateway silence | **TESTED in logic**; **BENCH: control path in progress** on hardware | `src/node_controller.cpp`, [`HARDWARE.md`](HARDWARE.md) |
| Indian weather and load shapes are realistic | **CALIBRATED** to NASA POWER and Prayas eMARC/ESMI | `simulation/results/calibration.json` |
| The economics | **SIMULATED**: 10-year NPV with battery replacement and salvage. Negative NPV; as a DISCOM asset it never pays back, with or without a DFPO credit | `results.json` → `economics`; [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md) |

There is **no hardware measurement in this repository**. There is no live radio log
(`gateway/data/live_summary.json` does not exist), no relay-switching record and no
measured SoC. No photo or video of other sensor hardware should be presented as SAANJH
evidence.

## Hardware: what exists and what is in progress

* **Firmware.** Three node images (`node101..103`) and the bench image (`bench1`) build.
  95 native tests pass (`pio test -e native`).
* **One-board bench demonstrator** ([`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md)).
  One RAK4631 on a USB-C WisBlock base with a TMP117 sensor. `scripts/bench_demo.py` plays
  the gateway over USB serial.
  * **What it will prove once run on the board:** the production protocol-v2 decoder (MAC, CRC, anti-replay)
    runs on the nRF52840; forged frames are dropped; the node stops at 70% and refuses
    new commands; an opted-out node refuses; the node falls back to grid when the gateway
    goes silent; a real I²C sensor reading travels in signed telemetry.
  * **What it does not prove:** any RF hop (frames go over USB); any power switching (no
    relay, battery or load); any measured SoC (SoC is typed in and flagged
    `R_SOC_INJECTED`); the INA226 path; opt-out persistence; the live gateway loop.
  * **Status:** passes 7/7 in loopback on the host (`python scripts/bench_demo.py --loopback --auto`).
    **Not yet run on the physical board.**
* **Control-path bench build: pending.** This is the second radio, the INA226 with its
  shunt, the relay with its MOSFET driver, the 12.8 V LiFePO4 pack and the dummy load.
  The parts list and the 2-minute evidence clip that would close it are in
  [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md) (open items).

## Operating-model limits

These are covered in [`OPERATIONS.md`](OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps).

* **Today's practice opens whole 11 kV feeders.** SAANJH only helps if the DISCOM keeps
  the feeder energised and trims per DT through the meter head-end. The results are
  reported for both regimes. When the feeder is open, the DT is dead, the meter band
  cannot act and the battery must not island. A post-submission simulation of planned islanding
  ([`ISLANDING.md`](ISLANDING.md)) shows partial help, but nothing about it is built, approved or tested.
* **Protection coordination has not been studied.** The fault contribution of a 40 kW
  battery inverter has not been checked against LT fuses, MCCBs or the 11 kV drop-out fuse.
* **Meter behaviour.** An IS 16444 load limit is modelled as trip-and-reconnect, not as a
  soft cap. The real reconnect logic depends on the meter make and the AMISP's settings.
  Part-2 (CT-operated) meters have no disconnect relay and cannot enforce a band.
* **Head-end latency is unproven.** The plan assumes the HES can push a band to every
  meter on a DT within 15 minutes. Nobody has measured this for SAANJH.
* **Cold-load pickup.** Restoring hundreds of homes at once needs a staggered release.
  The model staggers relay re-closing, appliance rebound and meter reconnects over a few
  minutes (`config/saanjh.yaml`). No field data supports the stagger sizes.

## Simulation limits

* **One lumped, balanced feeder in the annual run.** The DT-secondary phase currents,
  imbalance and neutral-current fields in the exported data bundle are **simulated**
  (derived from the simulated per-home phase assignment), not measured. Voltage
  unbalance, conductor temperature and protection are not modelled in the annual results.
* **PyPSA scope.** The PyPSA check runs an AC power flow on the exported replay days for
  seed 0 and compares it, block by block, with the linear voltage-drop model. It
  validates the voltage model only. It is not part of the headline and uses the same
  lumped, balanced feeder.
* **Synthetic households.** Appliances, ownership and behaviour come from a parameterised
  fleet, not from metered homes. The segment split below "middle" is an assumption.
* **Outage calibration is aggregate.** Prayas ESMI gives category averages. The share of
  outages caused by supply shortfall (0.5) is an assumption, varied in sensitivity runs.
  The two regimes bracket the feeder-open share: 0 in regime A, 1.0 in regime B (every
  shortfall event opens the 11 kV feeder). How often a real DISCOM would keep the feeder
  on is unknown; intermediate shares appear only in the sensitivity sweep.
* **Weather.** NASA POWER reanalysis for one year (Lucknow 2023), resampled within the
  month for seeds ≥ 1. One year cannot show inter-annual variation.
* **Behaviour under the band.** Households are assumed to switch off heavy appliances
  when capped. Trips are counted as outage time when they do not.

## What the tests do not cover

The test suites are listed in [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md). These parts have
no end-to-end test, only a partial one, or none at all:

* **PyPSA validator.** Only a smoke test (`tests/test_remediation.py::test_T4_pypsa_validator_smoke`)
  checks that the power flow runs and behaves physically on a few blocks. The full
  `validate_annual` run over the exported replay days is not tested; it needs the
  year-long timeseries.
* **Forecasting pipeline end to end.** Training (`ai_forecasting/train_real_model.py`),
  evaluation (`ai_forecasting/evaluate.py`) and the forecast files the exporter reads are
  not run by any test. Tests cover the one-step forecaster's calendar features and the
  forecast blocks rendered into the docs, not the models' training.
* **Firmware drivers on hardware.** The INA226 driver and the SX1262 radio path are
  compiled, but the native tests stub them. Neither has run against a real chip.
* **UI in API mode, partly.** Most of the Playwright suite runs the console on the
  bundled static data. `ui/e2e/api.spec.ts` runs it against the FastAPI backend on a
  local port: the Overview read from the API, approval logged under the token's
  operator, the 409 on a second approval, modify, and one operator-app enrolment with
  its consent audio uploaded and acknowledged by the server. Not covered in API mode:
  the other console screens (Fleet, SLDC intake, bulk approval, reports, households),
  installation and call items, the offline-then-online path through a service worker,
  sync errors and retries, and a deployed backend behind TLS on another origin. The
  API itself is also tested directly (`tests/test_api.py`).

## Forecasting limits

* **The demand forecaster is a proxy.** The one-step XGBoost benchmark was trained on the
  UCI household dataset (one household near Paris), not on Indian metered data. The
  day-ahead forecasters run on the **simulated** DT demand.
* **The deficit forecast is circular.** It samples the same statistical shortfall model
  that generates the simulated shortfalls, so its calibration shows that the decision
  logic works. It does not show real forecast skill.
* **Skill is modest.** The best model beats seasonal naive only narrowly, and the
  P10–P90 intervals under-cover. See the generated forecast blocks in
  [`WRITEUP.md`](WRITEUP.md#7-forecasting-and-its-decision-value) and
  [`ai_forecasting/README.md`](../ai_forecasting/README.md).

## Economics limits

* **NPV, not simple payback.** The engine reports a 10-year NPV that includes battery
  replacement and salvage, plus a payback year that is "does not pay back" when the
  cumulative cash never turns positive. Earlier drafts quoted a simple payback. That
  figure ignored replacement and the cost of the energy sold, and has been withdrawn.
* **The DFPO credit is a policy assumption.** Uttar Pradesh, the modelled state, has no
  notified demand-flexibility obligation that we could find, so the no-DFPO NPV is the
  relevant case there. Whether a DT battery would count toward a DFPO at all is
  unconfirmed (see [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md)).
* **Compensation for capped homes is a modelled cost line.** It is not a tariff. The rate
  per capped hour and per trip has no regulatory basis yet.
* **Battery prices moved up in 2026.** The new-LFP pack price in `config/economics.yaml`
  was sourced from BloombergNEF's 2025 battery price survey. BNEF's 2026 survey (published
  1 December 2026) reports the first annual rise since 2022: the average pack price rose
  about 5% in real terms, and stationary-storage rack prices rose most sharply (about 23%).
  LFP packs remain the cheapest chemistry. A dearer new pack makes every battery option's
  NPV worse and narrows the gap to second-life packs. See
  [`DATA_SOURCES.md`](DATA_SOURCES.md) for the figures and the economics blocks for the
  sensitivity to this price.
* **VoLL is reported separately.** It is not DISCOM cash.
* **Public-good framing.** The case is the cost per household-hour of essential supply
  preserved, compared with other reliability spending. It is not an investment return.

## Overload and robustness

* "Success" means essential-supply availability and unserved energy, not thermal peak
  alone. The dispatcher keeps DT loading at or below 90%. The CEA thresholds (above 80%
  monitor, above 90% augment) are reported.
* Packet loss is modelled as independent per node and per block. Real LoRa fading is
  bursty.
* Node dropout is modelled as nodes offline. A node that can receive but not transmit,
  or a stuck relay, is not modelled.
* The meter band is assumed to survive a radio outage. That is a meter function, not a
  SAANJH function.

## Communications and security

* **Authenticated, not encrypted.** Protocol v2 adds a 4-byte truncated HMAC-SHA256 and a
  sequence window. Anyone in range can read every frame: node IDs, SoC, load, opt-out
  state and commands. Only forging and replaying are prevented.
* **One static key per deployment.** Every node and the gateway share one key, supplied
  at build time (`SAANJH_LORA_KEY_HEX`) and at gateway start (`SAANJH_LORA_KEY`). Anyone
  who reads the key out of one node's flash can command every node on that network.
  There are no per-node keys, no secure boot and no signed firmware.
* **Key rotation is manual and must happen before the sequence number wraps.** The
  anti-replay window runs on a 16-bit sequence number. Once it wraps, old frames would be
  accepted again under the same key, so the key must be rotated (all nodes re-flashed
  or re-keyed) before then. The procedure is in [`SECURITY.md`](SECURITY.md).
* **A node with no saved replay floor is exposed until its first command.** The
  anti-replay floor is kept in flash. A new or wiped node starts with none, so a recorded
  command from the same network would be accepted until the node has seen one fresh
  command from the gateway.
* **OpenADR signatures are not verified.** The adapter parses XML with defusedxml but does
  not check XML signatures.
* **API.** Write routes need a bearer token (`SAANJH_API_TOKEN`). There is no user
  directory, no audit log beyond the decision log, and no penetration test.
* See [`SECURITY.md`](SECURITY.md).

## Regulatory and commercial

* **Radio.** The licence exemption is the DoT's *Use of Low Power Equipment in the
  Frequency Band 865-868 MHz for Short Range Devices (Exemption from Licence) Rules,
  2021* (G.S.R. 853(E), Gazette of India, 10 December 2021). These rules superseded the
  2005 RFID rules (G.S.R. 564(E)) that earlier drafts cited, and they **do** set duty-cycle
  limits. For non-specific short-range devices (telemetry, telecommand) the limit is
  25 mW e.r.p. with a 1% duty cycle (or frequency hopping). For sensors and actuators
  (Table II, which names electricity sensors and controlling devices) it is 500 mW e.r.p.
  with adaptive power control, a duty cycle of at most 2.5% (10% for network access
  points such as the gateway) and at most 200 kHz bandwidth. The node transmits at 14 dBm
  (about 25 mW conducted, more e.r.p. with antenna gain) and has no adaptive power
  control yet, so the node and the gateway are both budgeted under Table I (≤ 1% airtime,
  planned to 0.9%): telemetry every 60 s, gateway keepalives every 45 s (62 s with three
  active nodes), a 180 s node heartbeat timeout and at most four discharging nodes per
  gateway. The airtime is computed, not measured on air, and the category has not been
  confirmed; see [`HARDWARE.md`](HARDWARE.md). The deployment has not been type-approved.
* **Load limiting needs SERC approval.** Section 56 of the Electricity Act provides for
  disconnection for non-payment. We found no provision that covers remotely capping a
  paying consumer, so treat SERC approval as required.
* **Battery safety.** A DT battery falls under the CEA safety regulations for BESS
  (Chapter XA).
* No DISCOM approval, metering certification, grid-code compliance or electrical
  inspectorate sign-off exists. See [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md).
* The Hindi and Marathi text was reviewed by Claude. A native-speaker review is still
  required.
* The USSD short code `*XXX#` is a placeholder. An aggregator must assign a real code.

## What would change the conclusions

1. **Field data from 20–50 homes:** load shapes, inverter availability, behaviour under
   the band and willingness to opt in.
2. **A measured feeder and a DISCOM operating agreement:** keep the feeder on and trim per
   DT, with measured HES latency.
3. **The control-path bench build**, with RSSI/SNR and relay timing.
4. **A protection coordination study** for the battery inverter.
5. **A tariff, subsidy and compensation design** agreed with the DISCOM and the SERC.

Until then the honest claim is: **the control logic and safety interlocks are tested;
the system-level benefit is simulated with calibrated inputs; the hardware is a firmware
build plus a one-board demonstrator, and the control-path bench is in progress.**
