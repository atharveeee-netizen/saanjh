# Frequently asked questions (reviewers and judges)

Short, honest answers to the questions reviewers ask most often. Every result number is in
the generated blocks of [`README.md`](../README.md) and [`WRITEUP.md`](WRITEUP.md). The caveats
are in [`LIMITATIONS.md`](LIMITATIONS.md), and the claim-to-file map is
[`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md).

---

## Problem and operating model

**1. Why the distribution transformer (DT)?**
Indian DISCOMs shed load by opening whole 11 kV feeders at the substation. Shortfalls are
often 15–45% of demand, not 100%. The DT (typically 100 kVA, 200–250 homes) is the lowest
point where a shared battery, smart-meter limits and local inverters can close the gap
without blacking out everyone.

**2. But today the substation opens the whole feeder. What can SAANJH do then?**
Nothing. When the 11 kV feeder is open, the DT is dead, the meter band cannot act, and the
battery must not island. SAANJH requires the DISCOM to keep the feeder on and trim per DT
through the meter head-end. The results are reported for both regimes: A, DT-level
allocation, and B, feeder opening. See
[`OPERATIONS.md`](OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps).

After the submission we simulated the next step: isolate the transformer from the dead feeder first, then run it on its
battery.

<!-- finale:islanding_headline:start -->
With every shortfall delivered as an 11 kV feeder opening, and a 100 kWh / 40 kW battery (SIMULATED, mean of 10 seeds): Peri-urban low-income DT: 9% with the battery locked out, 56% as an island; Mixed urban DT: 16% with the battery locked out, 68% as an island.
<!-- finale:islanding_headline:end -->

It needs a protection study, its own earthing and DISCOM approval. See [`ISLANDING.md`](ISLANDING.md).

**3. How does an SLDC instruction become a DT cap?**
The operator enters the MW, feeder and window in the console (`#/fleet`). The cut is
split across the feeder's DTs in proportion to their forecast load, and the caps are
exported for the head-end. Each DT gateway turns its cap into a band and dispatches its
battery and relays.

**4. Why not rely on Time-of-Day tariffs?**
Price signals shape routine use. They do not guarantee a low-income home its lights
during a shortfall.

**5. Does SAANJH replace ADMS/DERMS?**
No. It is a DT-level layer that takes targets or OpenADR events from the DISCOM's systems.

**6. Isn't this already done elsewhere?**
The parts are, yes:
- Tata Power-DDL (community and DT-level batteries, OpenADR since 2015);
- JVVNL (DT-level sodium-ion pilot);
- Eskom (load limiting instead of load-shedding);
- Brookings India (guaranteed minimum supply, 2014);
- Reguant & Wagner (smart power limits).

SAANJH's contribution is the integration and the equity guarantee. See
[`RELATED_WORK.md`](RELATED_WORK.md).

---

## How it works

**7. How does the essential band work without new hardware in homes?**
RDSS smart meters (about 5.7 crore installed under RDSS by mid-2026) have a supply
contactor and programmable load limits. The DISCOM's head-end sets a temporary limit:
1,000 W, 750 W or 500 W, with a 30 s grace time for motor inrush. Critical/medical homes
keep 1,000 W (`config/saanjh.yaml`). Bulk band pushes need a change request to the AMISP
contract, and their latency is unproven.

**8. What happens when a home goes over the band?**
An IS 16444 meter trips and reconnects after a delay; it is not a soft cap. The model
counts trips as outage time. The consent script tells households this up front.

**9. What about homes without a smart meter, or with CT-operated (Part-2) meters?**
They cannot be banded. Part-2 meters have no supply contactor. The pilot selects a DT
with high smart-meter penetration.

**10. Why a community battery?**
Few homes have inverters (about 4–5% overall in the IIT Madras six-state study). The
`saanjh_no_battery` policy shows that most of the gain comes from the battery. The
economics compare new LFP with second-life packs; new LFP does better over the asset's
life.

**11. Banded hour versus outage hour?**
In a banded hour, the home is powered within its essential limit. In an outage hour it
has no supply: the feeder is open, the home was disconnected as a last resort, or the
meter tripped.

---

## Evidence

**12. Are the headline numbers field measurements?**
No. They are SIMULATED over 30 Monte Carlo seeds on inputs calibrated to NASA POWER,
Prayas eMARC and Prayas ESMI. See [`DATA_SOURCES.md`](DATA_SOURCES.md).

**13. Why was the legacy 45-minute claim corrected from 42.19 to 7.22 kWh?**
A realistic fleet delivers 4.53 kWh from batteries and 2.69 kWh from deferred appliances.
That leaves 34.97 kWh unmet. The identity is enforced by the contract validators. The
annual results never depended on the legacy number.

**14. Why does the Gini of outage hours rise?**
Under rotation everyone is cut almost equally. SAANJH removes most outage hours, but the
ones that remain fall on fewer homes. We report both facts. See
[`EQUITY.md`](EQUITY.md#42-the-gini-rises-disclosure).

**15. How good is the forecast?**
It is modest. The best model beats seasonal naive only narrowly. The one-step benchmark
uses one French household (UCI) as a proxy. The deficit forecast is circular: it uses
the same shortfall model as the simulation. See
[`ai_forecasting/README.md`](../ai_forecasting/README.md).

**16. Phase imbalance?**
The annual run is a lumped, balanced feeder. The phase currents, imbalance and neutral
current in the console are simulated. `simulation/phase_unbalance.py` is an exploratory
phasor model. PyPSA checks only the voltage model.

---

## Hardware and safety

**17. Does the prototype touch mains?**
No. It is a ≤ 12 V DC design. Mains integration needs certified equipment and a licensed
electrician.

**18. What happens if a node crashes, loses its sensor or misses a cancel?**
The load returns to grid. The relay's normally-closed contact is the grid path. Any of
these drops the coil:
- reset or watchdog reset;
- a missing sensor or a plausibility fault;
- an opt-out or command expiry (≤ 3,600 s);
- 180 s without an authenticated gateway frame (the gateway sends a keepalive every 45 s,
  62 s with three active nodes, so one lost keepalive is tolerated).

**19. What stops a gateway bug from draining a family's battery?**
Two independent checks:
- **Gateway:** `SafetySupervisor`.
- **Node:** `NodeController`, which refuses or stops at 70.0% SoC.

The node's reserve is firmware-enforced on an *estimated* SoC (OCV + coulomb counting),
not measured by certified hardware.

**20. Has the hardware been tested?**
No hardware measurement exists yet. What exists:
- Firmware builds, and 95 native tests pass.
- The gateway runs a seeded software replay (no hardware).
- A one-board bench demonstrator runs the production protocol and safety logic on a
  RAK4631 over USB. It passes 7/7 in loopback on the host but has not yet been run on
  the board.

The RAK4631 sensor kit is wired; the control-path bench (radio link, INA226, relay, pack) is in progress.

**21. Is the LoRa link authenticated?**
Yes; this is protocol v2. Frames carry a 4-byte truncated HMAC-SHA256 and a sequence
number checked against an anti-replay window. Forged or replayed commands are refused.
Frames are not encrypted, and the network uses one static key. See
[`SECURITY.md`](SECURITY.md).

---

## Economics, policy and people

**22. Does it pay for itself?**
No. As a DISCOM asset the NPV is negative, and the scheme never pays back, with or without
a DFPO credit. UP, the modelled state, has no DFPO. We argue for it as a public-good
reliability service, judged by its cost per household-hour of essential supply. See
[`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md).

**Does it cut CO2 emissions or technical losses?**
We do not claim either. Compared with homes sitting in the dark, emissions rise, because homes get more electricity.
Compared with the same supply from home inverters, they fall slightly. Technical losses rise slightly. The ranges are in
[`CARBON.md`](CARBON.md) and [`RELIABILITY_METRICS.md`](RELIABILITY_METRICS.md).

**23. Is it legal today?**
Not without approval. Remote load limiting of a paying consumer is not a disconnection
ground under the Electricity Act, so it needs SERC approval. The battery falls under the
CEA BESS safety regulations (Chapter XA). See [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md).

**24. Why would inverter owners take part?**
They keep 70% of their battery for themselves, they are paid above wear and charging
loss, and they can opt out at any time.

**25. What about homes without an inverter, which are most low-income homes?**
They stay in the band by default. They can ask for 750 W (`B750`), or leave with `STOP`,
in which case they may be fully cut instead. A modelled payment covers capped hours and
meter trips. See [`EQUITY.md`](EQUITY.md).

**26. How do you reach homes without smartphones?**
Through SMS, voice and USSD in English, Hindi and Marathi, and through a paid local
operator from a self-help group (for example a Vidyut Sakhi). The USSD code `*XXX#` is a
placeholder until an aggregator assigns one. The translations still need a native-speaker
review.

**27. Why both Streamlit and React?**
The Streamlit console shows the committed result bundles, including tab 6, the seeded
gateway replay. The React console is the DISCOM and household workflow: approvals, SLDC
intake, household CSV, reports, USSD/SMS and the offline operator app.

**28. What is the most important next step?**
1. Run the one-board demonstrator on the board.
2. Build the control-path bench.
3. Find a DISCOM willing to keep a feeder on for one DT, with an AMISP latency trial and
   a SERC pilot order.

The open items are listed in [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md).
