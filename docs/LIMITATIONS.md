# Limitations and honest claims

SAANJH claims that a DISCOM can keep essentials on for every home on a distribution
transformer (DT) during a supply shortfall, instead of switching the whole feeder off.
This document says how far the evidence goes, so reviewers do not have to find the gaps
themselves.

The short version: **the control logic is unit-tested and runs on a one-board bench
demonstrator; the system benefit is simulated on calibrated inputs; the control-path
bench build (radio link, battery, relay, current sensor) is pending; nothing is
field-proven.**

Numbers are deliberately not repeated here. The generated results blocks in
[`README.md`](../README.md) and [`WRITEUP.md`](WRITEUP.md) are the single source, rendered
from `simulation/results/results.json` by `scripts/render_results.py`.

## Evidence status

| Claim | Status | Where the evidence is |
|---|---|---|
| SAANJH raises essential-supply availability and cuts outage hours on two simulated DTs, against today's practice and against per-home rotation | **SIMULATED**, calibrated inputs, 30 seeds | `simulation/results/results.json` → `annual`; README results block |
| Most of the gain comes from the community battery, not from coordination | **SIMULATED** (`saanjh_no_battery` policy) | same |
| 11 kV feeder-open events are outside any DT-level scheme | **SIMULATED**, with an assumed feeder-open share | `annual.scenarios.*.feeder_trip_model` |
| The 70% reserve is enforced by the node and by the gateway | **TESTED**: 72 native C++ tests and Python safety tests; firmware-enforced on an *estimated* SoC (OCV + coulomb counting) | `firmware/rak4631_node/test/`, `tests/test_gateway_safety.py` |
| Commands are authenticated and replays refused | **TESTED** (protocol v2, HMAC-SHA256 truncated to 4 bytes, sequence window) | `tests/test_remediation.py -k GW03`, native HMAC/replay tests |
| A three-node LoRa control path delivers telemetry and commands | **SEEDED SOFTWARE REPLAY** (no hardware); latency and loss are seeded draws | `gateway/data/replay_summary.json` |
| The production decoder, anti-replay, reserve stop, opt-out and heartbeat run on the real MCU | **BENCH-PENDING**: `env:bench1` builds and passes 7/7 in loopback on the host; it has not yet been flashed and run on the board | [`firmware/rak4631_node/BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md) |
| The relay returns the load to grid on reset, fault, opt-out, expiry or gateway silence | **TESTED in logic**; **BENCH-PENDING** on hardware | `src/node_controller.cpp`, [`HARDWARE.md`](HARDWARE.md) |
| Indian weather and load shapes are realistic | **CALIBRATED** to NASA POWER and Prayas eMARC/ESMI | `simulation/results/calibration.json` |
| The economics | **SIMULATED**: 10-year NPV with battery replacement and salvage. Negative NPV; as a DISCOM asset it never pays back, with or without a DFPO credit | `results.json` → `economics`; [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md) |

There is **no hardware measurement in this repository**. There is no live radio log
(`gateway/data/live_summary.json` does not exist), no relay-switching record and no
measured SoC. No photo or video of other sensor hardware should be presented as SAANJH
evidence.

## Hardware: what exists and what is pending

* **Firmware.** Three node images (`node101..103`) and the bench image (`bench1`) build.
  72 native tests pass (`pio test -e native`).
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
  cannot act and the battery must not island.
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
  outages caused by supply shortfall (0.5) and the share of shortfall events that open the
  whole 11 kV feeder are assumptions, varied in sensitivity runs.
* **Weather.** NASA POWER reanalysis for one year (Lucknow 2023), resampled within the
  month for seeds ≥ 1. One year cannot show inter-annual variation.
* **Behaviour under the band.** Households are assumed to switch off heavy appliances
  when capped. Trips are counted as outage time when they do not.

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
  sequence window. Frames are readable over the air. The network uses one static key,
  supplied at build time (`SAANJH_LORA_KEY_HEX`) and at gateway start (`SAANJH_LORA_KEY`).
  There is no key rotation, secure boot or signed firmware.
* **OpenADR signatures are not verified.** The adapter parses XML with defusedxml but does
  not check XML signatures.
* **API.** Write routes need a bearer token (`SAANJH_API_TOKEN`). There is no user
  directory, no audit log beyond the decision log, and no penetration test.
* See [`SECURITY.md`](SECURITY.md).

## Regulatory and commercial

* **Radio.** India's 865–867 MHz exemption (DoT G.S.R. 564(E)) is a power limit (1 W
  transmitter power, 4 W ERP, 200 kHz carrier bandwidth), not a duty-cycle limit. The
  node transmits at 14 dBm. The deployment has not been type-approved.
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
build plus a one-board demonstrator, and the control-path bench is pending.**
