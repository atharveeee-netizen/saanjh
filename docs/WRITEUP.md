# SAANJH: essential supply for everyone on the transformer

Schneider Electric Yuva Yodha 2026 · Track: Grid Reliability & Renewable Intermittency

<!-- results:headline:start -->
On the simulated peri-urban low-income DT (250 homes), essential supply was kept during 34% of shortfall time under today's practice (LT-feeder rotation), 39% with per-home rotation at the same smart-meter granularity SAANJH uses, 41% with SAANJH without its community battery and 53% with SAANJH: most of the gain comes from the community battery (+11 points, against +2 from coordination and +6 from granularity). Full disconnection was 261 → 239 → 229 → 186 hours per home per year, of which 184 h are 11 kV feeder-open events that no DT-level scheme can touch; SAANJH's smart-meter trips added 0.1 h. If the DISCOM keeps the feeder on and trims per transformer (no feeder-open events), the same four numbers are 59% → 71% → 75% → 98%. On the simulated mixed urban DT (200 homes), essential supply was kept during 39% of shortfall time under today's practice (LT-feeder rotation), 45% with per-home rotation at the same smart-meter granularity SAANJH uses, 49% with SAANJH without its community battery and 58% with SAANJH: most of the gain comes from the community battery (+9 points, against +4 from coordination and +6 from granularity). Full disconnection was 63 → 57 → 52 → 43 hours per home per year, of which 43 h are 11 kV feeder-open events that no DT-level scheme can touch; SAANJH's smart-meter trips added 0.0 h. If the DISCOM keeps the feeder on and trims per transformer (no feeder-open events), the same four numbers are 62% → 74% → 82% → 100%. All outage hours are shortfall outages only: fault outages are excluded (the model attributes deficit_share = 50% of ESMI outage minutes to supply shortfall), and 50% of shortfall events are assumed to open the whole 11 kV feeder [ASSUMPTION]. Mean of 30 Monte Carlo runs; SIMULATED on inputs calibrated to real data.
<!-- results:headline:end -->

Every result number in this document is produced by code in this repository and
rendered from `simulation/results/results.json` into the generated blocks. Each input is
labelled REAL DATA, CALIBRATED TO REAL DATA or SIMULATED (see
[`DATA_SOURCES.md`](DATA_SOURCES.md)). The annual results are simulated.

The node firmware and the gateway are built and unit-tested. A one-board bench
demonstrator runs the production protocol and safety logic on a RAK4631 over USB. It
passes in loopback on the host but has not yet been run on the board. The control-path
bench (radio link, battery, relay, current sensor) is pending. The gateway evidence in
`gateway/data/` is a **seeded software replay** with no hardware. There are no radio or
power measurements in this submission. See [`LIMITATIONS.md`](LIMITATIONS.md).

## 1. The problem

As India adds solar, the hard hour moves to the evening. Solar output falls to zero
between about 17:00 and 18:30 while household demand climbs to its peak around 21:00.
On hot, cloudy or monsoon days the gap between what the grid can supply and what homes
want widens. When a state is short, the grid operator orders DISCOMs to cut load, and
DISCOMs do it the only way their networks allow: they switch off whole feeders in
rotation.

Rotational shedding is blunt. To cut 20% of a transformer's load, a quarter or half of
its homes lose everything, including the lights, fans, fridge and phone charging that
make an evening liveable. Homes that can afford inverters ride through; most low-income
homes cannot. Prayas (Energy Group)'s Electricity Supply Monitoring Initiative measured
this at consumer premises across Uttar Pradesh between 2016 and 2019. Evening outages
(17:00–23:00) averaged about 12 minutes a day in Lucknow, 53 minutes in other municipal
areas and about 90 minutes in rural areas. An IIT Madras six-state study found only 4–5%
of households own inverters, concentrated among affluent homes.

## 2. What SAANJH does

SAANJH is an essential-supply layer for a distribution transformer (DT). During a
shortfall, every home on the DT keeps its essentials on, instead of a whole feeder
going dark. It combines three mechanisms with a forecast:

1. **Essential band.** The smart meters DISCOMs are installing under RDSS can limit a
   home's load rather than disconnect it. SAANJH caps homes that draw above an essential
   band (the gentlest of 1,000, 750 or 500 W that closes the gap). Homes flagged as
   critical (a medical device, a shop fridge) keep a higher band. A short grace period
   stops fridge and fan start-up currents from tripping the meter.
2. **Community battery.** A battery at the DT, charged in solar hours, carries the gap
   for everyone, including homes with no storage of their own. The economics compare a
   new LFP pack with a second-life EV pack. New LFP comes out better over the asset's
   life (section 8).
3. **Household flexibility, where it exists.** Inverter homes can lend part of their
   battery. A normally-closed relay on the inverter's mains input puts its backed-up
   circuits on battery, never below 70% charge, so the family's own backup is untouched.
   The 70% reserve is firmware-enforced on an estimated SoC (OCV + coulomb counting),
   and the gateway checks it again.
   Geysers, pumps and ACs can be deferred where a smart plug or contactor is fitted.
   Deferred energy returns later, and the model counts it.
4. **Probabilistic forecast.** A day-ahead forecast of the DT's demand and deficit
   (P10/P50/P90) tells the operator how much battery energy to keep back for the evening.

**Dispatch policy** (`simulation/dispatcher.py`), applied every 15 minutes:

1. Close the gap with flexibility that costs no one their essentials: hold appliance
   rebound, open inverter relays, defer appliances, discharge the community battery (if
   it has enough energy for the whole expected event).
2. If still short, apply the gentlest essential band that closes the gap.
3. If still short, use battery energy held back for exactly this case.
4. Only then disconnect single homes through their smart meters, rotating fairly, with
   critical homes last.

Every decision is logged with its reason, and the operator console shows it.

## 3. Why it suits Indian distribution grids, and what it needs

- **It builds on meters DISCOMs are installing.** About 5.7 crore smart meters had been
  installed under RDSS by 30 June 2026, against about 20 crore sanctioned
  ([Parliament reply via T&D India](https://www.tndindia.com/indias-smart-meter-population-at-7-24-crore-parliament/amp/)).
  The band needs no new hardware in most homes. It does need a change request to the
  AMISP contract, for bulk band pushes with a latency guarantee.
- **Flexibility obligations are arriving.** Rajasthan finalised its demand-flexibility
  regulations in April 2026 (0.25% of peak in FY 2026-27, rising to 2% in FY 2029-30).
  Karnataka notified its regulations in March 2026. Maharashtra's are still a draft.
  Uttar Pradesh, the modelled state, has none. Whether a DT battery counts toward a DFPO
  is unconfirmed. See [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md).
- **It runs locally.** The gateway at the DT keeps running the approved plan if the
  backhaul fails, and every actuator fails toward normal supply.
- **It reaches people without apps.** SMS, USSD and voice in Hindi, Marathi or English,
  and a paid local operator from a women's self-help group.
- **It has precedent.** Brookings India proposed a guaranteed minimum supply instead of
  load-shedding in 2014. Eskom load-limits smart-meter customers instead of shedding them.
  Reguant & Wagner (NBER w34196) find that smart power limits save as much as rolling
  blackouts while affecting fewer households. Tata Power-DDL and JVVNL already run
  DT-level batteries. See [`RELATED_WORK.md`](RELATED_WORK.md).
- **What it needs:**
  - SERC approval for meter-based load limiting, which is not a disconnection ground
    today;
  - a DISCOM willing to keep the 11 kV feeder on and trim per DT;
  - CEA Chapter XA compliance for the battery;
  - a protection coordination study.

## 4. Key assumptions

| Assumption | Value | Label |
|---|---|---|
| Household load shapes | Calibrated so a typical home draws 100–150 W at night and 200–250 W at 21:00 outside summer, AC homes about 600 W and water-heater homes about 500 W at peak | CALIBRATED TO REAL DATA (Prayas eMARC) |
| Weather and PV | Lucknow, 2023, hourly irradiance and temperature | REAL DATA (NASA POWER) |
| Baseline outages | Shortfall outages = 50% of ESMI evening outage minutes for the location type | CALIBRATED TO REAL DATA; the 50% is an ASSUMPTION varied 30–70% |
| Shortfall depth | 15–45% of load during an event | ASSUMPTION (25–60% tested) |
| Inverter ownership | Low-income 2%, middle 20%, affluent 50%; 60% of owners enrol | ASSUMPTION, consistent with the IIT Madras finding |
| Community battery | 100 kWh / 40 kW LFP, 85% round-trip, 10–90% usable; new and second-life packs compared, plus right-sized options | ASSUMPTION (0–200 kWh tested) |
| Inverter battery | 1.8 kWh lead-acid, 80% round-trip, reserve 70% | ASSUMPTION |
| Baseline policies | Today's practice (rotation of whole LT feeders) and per-home rotation at the same smart-meter granularity SAANJH uses | SIMULATED |
| 11 kV feeder opening | A share of shortfall events opens the whole 11 kV feeder; the DT is dead and the battery is locked out (anti-islanding) | ASSUMPTION, varied in sensitivity |
| Meter load limit | IS 16444 trip-and-reconnect after a grace time; trips count as outage | ASSUMPTION |
| DT loading | Dispatch keeps loading ≤ 90% (CEA: > 80% monitor, > 90% augment) | SOURCE: CEA advisory |

## 5. Architecture

![System architecture: energy, data and money flows](architecture/system_architecture.svg)

The gateway at the DT runs dispatch locally; the cloud forecasts, plans, verifies and
settles.

**Operating model.** The SLDC or ALDC instructs the DISCOM to cut a number of MW. Today the
DISCOM opens whole 11 kV feeders. SAANJH needs the DISCOM to keep the feeder on and
trim each DT instead, through the meter head-end (HES). The results are reported for both
regimes:
- **A, DT-level allocation** (the headline);
- **B, 11 kV feeder opening** (today's practice).

Feeder-open hours are outside any DT-level scheme. The battery must lock out when the
feeder is dead. The full operating model (anti-islanding, protection coordination,
IS 16444 trip behaviour, HES latency, cold-load pickup, CEA loading norms, Part-2 meters)
is in [`OPERATIONS.md`](OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps). The diagrams of one deficit event, the failure modes, the data model and the
money flows are in `docs/architecture/`.

![Sequence of one deficit event](architecture/deficit_event_sequence.svg)

## 6. Reliability results against a defined baseline

**Baselines:**
- **Today's practice:** rotational shedding of whole LT feeders until the DT's demand fits
  its allocation.
- **Per-home rotation:** the same rotation done per home, using the smart meters SAANJH
  uses.

SAANJH is also run **without its community battery**, to separate the battery's
contribution from coordination. Homes with inverters fall back on their own batteries in
every policy.
**Headline metric:** essential-supply availability during deficit windows, the share of
shortfall time in which a home's essentials were powered (by the grid within its band,
or by its own inverter). All policies see identical homes, appliance use, weather and
shortfalls in each run.

<!-- results:annual:start -->
*SIMULATED on inputs CALIBRATED TO REAL DATA (see docs/DATA_SOURCES.md). Mean over 30 Monte Carlo seeds, 365 days at 15-minute resolution, weather for Lucknow 2023 (seed 0; other seeds resample its days within each month); P10–P90 across seeds in brackets. Shortfall-driven outages only (deficit_share of ESMI outage minutes); fault outages are not modelled. Calibration: per seed: each seed's fleet, weather and event draws are calibrated to ESMI.*

**Peri-urban low-income DT**: 250 homes on a 100 kVA DT (segment mix Low-income 70%, Middle 25%, Affluent 5%). The LT-feeder baseline is calibrated to ESMI 'other municipal' locations: 27 shortfall outage minutes per evening (target 26.5), 50 per day (target 45.0). A share of 50% of shortfall events opens the whole 11 kV feeder [ASSUMPTION]; then no policy can supply the DT and the community battery is locked out.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 34% (31%–36%) | 39% (36%–42%) | 41% (38%–45%) | 53% (48%–58%) |
| Outage hours per home per year (full disconnection, shortfall only) | 260.7 (241.7–285.7) | 238.7 (221.6–258.8) | 228.7 (210.7–247.8) | 185.6 (166.6–203.0) |
| …of which 11 kV feeder open (same for every policy) | 184.0 (163.9–201.8) | 184.0 (163.9–201.8) | 184.0 (163.9–201.8) | 184.0 (163.9–201.8) |
| …of which disconnected at the DT | 76.7 (63.6–95.2) | 54.8 (45.1–65.6) | 44.7 (36.8–52.1) | 1.6 (0.7–2.6) |
| Smart-meter load-limit trip hours per home per year | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 1.20 (1.02–1.41) | 0.07 (0.02–0.12) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 3.2 (2.6–3.9) | 0.2 (0.0–0.3) |
| Energy not served (kWh/year) | 12,375 (11,616–13,331) | 11,423 (10,698–12,491) | 11,060 (10,366–12,130) | 8,834 (8,120–9,632) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 181 (148–219) | 9 (3–15) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 88% | 88% | 88% | 88% |
| Minimum tail-end voltage, simplified model (V) | 219 | 220 | 220 | 219 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.00 | 0.00 | 0.00 |
| SAIFI / SAIDI per home per year (interruptions / minutes, incl. meter trips) | 335.7 / 15,642 | 301.9 / 14,324 | 276.1 / 13,794 | 96.5 / 11,138 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 28% | 34% | 37% | 49% |
| Middle | 42% | 47% | 49% | 59% |
| Affluent | 63% | 66% | 67% | 73% |

Household-hours of essential supply preserved per year: 17,083 against the LT-feeder baseline, 12,097 against per-home rotation. Flexibility delivered per year: 0.4 MWh of demand flexibility (inverter relays 0.4 MWh, essential band 0.01 MWh, appliances 0.01 MWh) plus 2.3 MWh from the community battery (25 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 10.8 per year.

**Mixed urban DT**: 200 homes on a 100 kVA DT (segment mix Low-income 40%, Middle 45%, Affluent 15%). The LT-feeder baseline is calibrated to ESMI 'megacity' locations: 6 shortfall outage minutes per evening (target 6.0), 11 per day (target 10.5). A share of 50% of shortfall events opens the whole 11 kV feeder [ASSUMPTION]; then no policy can supply the DT and the community battery is locked out.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 39% (35%–44%) | 45% (39%–51%) | 49% (42%–56%) | 58% (50%–67%) |
| Outage hours per home per year (full disconnection, shortfall only) | 63.3 (56.1–72.5) | 57.0 (50.8–65.4) | 52.4 (46.5–60.7) | 43.3 (36.2–51.1) |
| …of which 11 kV feeder open (same for every policy) | 43.1 (36.2–50.9) | 43.1 (36.2–50.9) | 43.1 (36.2–50.9) | 43.1 (36.2–50.9) |
| …of which disconnected at the DT | 20.2 (14.0–26.1) | 13.9 (8.9–18.1) | 9.2 (6.0–12.2) | 0.2 (0.0–0.5) |
| Smart-meter load-limit trip hours per home per year | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 0.45 (0.31–0.63) | 0.01 (0.00–0.05) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 1.7 (1.1–2.4) | 0.0 (0.0–0.1) |
| Energy not served (kWh/year) | 2,648 (2,364–2,898) | 2,429 (2,162–2,661) | 2,258 (2,045–2,508) | 1,819 (1,553–2,062) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 94 (53–141) | 2 (0–6) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 83% | 83% | 83% | 85% |
| Minimum tail-end voltage, simplified model (V) | 220 | 220 | 220 | 220 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.00 | 0.00 | 0.00 |
| SAIFI / SAIDI per home per year (interruptions / minutes, incl. meter trips) | 81.3 / 3,797 | 74.9 / 3,423 | 62.0 / 3,169 | 21.9 / 2,597 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 28% | 35% | 40% | 51% |
| Middle | 41% | 47% | 50% | 59% |
| Affluent | 64% | 67% | 69% | 75% |

Household-hours of essential supply preserved per year: 3,321 against the LT-feeder baseline, 2,283 against per-home rotation. Flexibility delivered per year: 0.2 MWh of demand flexibility (inverter relays 0.2 MWh, essential band 0.00 MWh, appliances 0.01 MWh) plus 0.5 MWh from the community battery (5 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 2.9 per year.
<!-- results:annual:end -->

![Essential-supply availability by segment](figures/availability_by_segment.svg)

![A shortfall evening on the peri-urban DT](figures/event_day_peri_urban_low_income.svg)

![The Streamlit console rendering the committed reliability bundle](figures/streamlit_reliability.png)

### Sensitivity

<!-- results:sensitivity:start -->
*SIMULATED. Each row changes one input; mean of 10 seeds. Availability = essential-supply availability in shortfall windows. Inputs that cannot change the LT-feeder baseline reuse its main runs.*

| Input | Value | Peri-urban low-income DT: baseline / SAANJH availability, SAANJH outage h | Mixed urban DT: baseline / SAANJH availability, SAANJH outage h |
|---|---|---:|---:|
| Essential band floor (W) | 300 | 34% / 55%, 181.2 h | 41% / 61%, 40.5 h |
| Essential band floor (W) | 500 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Essential band floor (W) | 1000 | 34% / 55%, 181.6 h | 41% / 61%, 40.6 h |
| Community battery (kWh) | 0 | 34% / 43%, 227.0 h | 41% / 52%, 50.3 h |
| Community battery (kWh) | 25 | 34% / 49%, 203.7 h | 41% / 58%, 44.1 h |
| Community battery (kWh) | 50 | 34% / 52%, 190.6 h | 41% / 60%, 41.8 h |
| Community battery (kWh) | 75 | 34% / 54%, 184.4 h | 41% / 61%, 40.9 h |
| Community battery (kWh) | 100 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Community battery (kWh) | 200 | 34% / 55%, 180.0 h | 41% / 62%, 40.5 h |
| Community battery (kWh), no feeder-open events | 0 | 59% / 75%, 161.9 h | 62% / 82%, 31.5 h |
| Community battery (kWh), no feeder-open events | 50 | 59% / 92%, 53.8 h | 62% / 96%, 5.8 h |
| Community battery (kWh), no feeder-open events | 75 | 59% / 95%, 28.9 h | 62% / 99%, 2.4 h |
| Community battery (kWh), no feeder-open events | 100 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Inverter owners enrolled | 0.0 | 34% / 54%, 182.2 h | 41% / 61%, 40.7 h |
| Inverter owners enrolled | 0.6 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Inverter owners enrolled | 1.0 | 34% / 55%, 181.2 h | 41% / 61%, 40.6 h |
| Segment mix | base | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Segment mix | more affluent | 37% / 56%, 186.3 h | 46% / 65%, 39.7 h |
| Share of outages caused by shortfall | 0.3 | 35% / 55%, 104.4 h | 41% / 60%, 23.8 h |
| Share of outages caused by shortfall | 0.5 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Share of outages caused by shortfall | 0.7 | 33% / 52%, 268.2 h | 40% / 60%, 57.6 h |
| Shortfall depth | 15-45% | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Shortfall depth | 25-60% | 28% / 54%, 168.1 h | 35% / 61%, 39.2 h |
| Share of shortfall events that open the 11 kV feeder | 0.0 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Share of shortfall events that open the 11 kV feeder | 0.25 | 46% / 76%, 123.7 h | 50% / 78%, 27.4 h |
| Share of shortfall events that open the 11 kV feeder | 0.5 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Share of shortfall events that open the 11 kV feeder | 0.75 | 22% / 33%, 221.7 h | 29% / 40%, 52.4 h |
| Meter-trip peak-to-average factor (median) | 1.1 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Meter-trip peak-to-average factor (median) | 1.25 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Meter-trip peak-to-average factor (median) | 1.5 | 34% / 54%, 181.5 h | 41% / 61%, 40.6 h |

Essential-supply availability by share of feeder-open events, all four policies (LT-feeder → per-home → SAANJH no battery → SAANJH):

| Feeder-open share | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| 0.0 | 59% → 71% → 75% → 98% | 62% → 74% → 82% → 100% |
| 0.25 | 46% → 55% → 59% → 76% | 50% → 59% → 64% → 78% |
| 0.5 | 34% → 40% → 43% → 55% | 41% → 47% → 52% → 61% |
| 0.75 | 22% → 26% → 27% → 33% | 29% → 33% → 35% → 40% |
<!-- results:sensitivity:end -->

![Sensitivity](figures/sensitivity.svg)

What the sensitivity runs show:

- The community battery does most of the work. On a low-income DT, most homes already
  draw less than 500 W in the evening, so the essential band has little to cut. Without
  storage, SAANJH still beats rotational shedding, because it disconnects single homes
  rather than whole feeders. It does not reach near-full essential supply.
- Inverter relays help, but only a little, because few homes have inverters.
- Deeper shortfalls hurt both policies; SAANJH degrades more gracefully.

## 7. Forecasting and its decision value

<!-- results:forecast_accuracy:start -->
*Forecasts of SIMULATED DT demand on REAL weather (see ai_forecasting/README.md). Day-ahead, 96 blocks, issued at midnight; test days 28–364 of seed 0. MASE below 1 beats yesterday's profile. Chronos: amazon/chronos-2 (zero-shot): seed-0 demand forecasts reused from the committed run (seed-0 inputs are unchanged); Chronos was not re-run, so it is not in the decision-value runs.*

- The demand series is simulated by the household model, not metered Indian data.
- The deficit forecast samples the same statistical shortfall model that generates the simulated shortfalls (it knows the true event rates, not the draws), so its calibration is circular: it shows the decision logic works, not that real shortfalls are forecastable.
- The one-step XGBoost model in artifacts/models/ (legacy evening case) is trained on one French household (UCI dataset): a methodology proxy, not an Indian-trained forecaster.

**Peri-urban low-income DT**

| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |
|---|---:|---:|---:|---:|
| Seasonal naive | 1.02 | 1.2 | 0.48 | 53% |
| Weekly naive | 1.91 | 2.2 | 1.11 | – |
| XGBoost quantile | 1.54 | 1.8 | 0.65 | 68% |
| Chronos-2 (zero-shot) | 0.99 | 1.2 | 0.42 | 68% |

| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |
|---|---:|---:|---:|---:|
| Seasonal naive | 88% | 12% | 75.4 | 26.5 |
| XGBoost quantile | 88% | 12% | 63.8 | 26.5 |
| Chronos-2 (zero-shot) | 88% | 12% | 71.3 | 26.5 |

**Mixed urban DT**

| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |
|---|---:|---:|---:|---:|
| Seasonal naive | 1.01 | 1.6 | 0.60 | 53% |
| Weekly naive | 1.60 | 2.5 | 1.26 | – |
| XGBoost quantile | 1.37 | 2.2 | 0.74 | 68% |
| Chronos-2 (zero-shot) | 0.83 | 1.3 | 0.45 | 69% |

| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |
|---|---:|---:|---:|---:|
| Seasonal naive | 92% | 8% | 4.2 | 6.9 |
| XGBoost quantile | 92% | 8% | 2.4 | 6.9 |
| Chronos-2 (zero-shot) | 92% | 8% | 2.8 | 6.9 |
<!-- results:forecast_accuracy:end -->

The forecast is worth what it changes. The decision it drives is how much battery
energy to keep back for deficits while using the rest to shave the evening peak, the
dearest Time-of-Day block:

<!-- results:forecast_decision:start -->
*SIMULATED. Year-long SAANJH runs, mean of 5 seeds. The community battery shaves the 18:00–22:00 peak but keeps a deficit reserve set by each policy.*

| Reserve policy | Peri-urban low-income DT: availability / outage h / peak shaved (MWh) | Mixed urban DT: availability / outage h / peak shaved (MWh) |
|---|---:|---:|
| full reserve (no peak shaving) | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.0 |
| fixed 25% reserve (no forecast) | 52.3% / 192.9 h / 17.1 | 58.8% / 44.3 h / 18.6 |
| fixed 50% reserve (no forecast) | 53.6% / 188.2 h / 10.6 | 59.8% / 43.5 h / 11.7 |
| fixed 75% reserve (no forecast) | 54.0% / 186.5 h / 4.3 | 60.0% / 43.3 h / 4.7 |
| Seasonal naive P90 reserve | 54.1% / 186.0 h / 1.6 | 58.0% / 45.2 h / 19.8 |
| Seasonal naive P97 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 4.2 |
| Seasonal naive P99.5 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.1 |
| XGBoost quantile P90 reserve | 54.1% / 186.3 h / 3.0 | 57.7% / 45.5 h / 21.0 |
| XGBoost quantile P97 reserve | 54.1% / 186.0 h / 0.0 | 59.6% / 43.6 h / 6.1 |
| XGBoost quantile P99.5 reserve | 54.1% / 186.0 h / 0.0 | 60.0% / 43.3 h / 0.2 |
<!-- results:forecast_decision:end -->

Details and limitations: `ai_forecasting/README.md`.

## 8. Ownership, operations and unit economics

The economics are a 10-year DISCOM NPV, including battery replacement, salvage and the
purchase cost of the energy sold. They are reported with and without a DFPO credit, for
new LFP and second-life packs, and for right-sized batteries. **The NPV is negative in
every case, and the scheme never pays back as a DISCOM asset.** SAANJH is argued as a
public-good reliability service, judged by its cost per household-hour of essential
supply.

<!-- results:economics:start -->
*Computed by simulation/economics_engine.py from config/economics.yaml (base case) and the year-long results. Per DT, DISCOM-owned model, simulated 100 kWh second-life battery. Payback counts every battery replacement; NPV credits the replacement battery's remaining value at year 10. Uttar Pradesh (the modelled state) has no Demand Flexibility Portfolio Obligation, so the NPV without the DFPO credit is the relevant one there.*

| | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Up-front cost (community battery + edge) | Rs 14,04,232 | Rs 14,30,070 |
| …of which community battery | Rs 12,90,000 | Rs 12,90,000 |
| Annual DISCOM benefits | Rs 1,19,022 | Rs 1,01,393 |
| …of which DFPO credit | Rs 96,000 | Rs 96,000 |
| Annual operating cost | Rs 1,27,152 | Rs 1,06,394 |
| …evening power bought for the extra energy served | Rs 12,471 | Rs 3,430 |
| …compensation to homes capped at the band or tripped [ASSUMPTION rate] | Rs 949 | Rs 156 |
| DISCOM NPV over 10 years | −Rs 16,82,972 | −Rs 16,89,576 |
| DISCOM NPV without the DFPO credit | −Rs 22,72,851 | −Rs 22,79,454 |
| Payback including battery replacement | does not pay back | does not pay back |
| Battery replaced every | 8.0 years | 8.0 years |
| Up-front cost to a low-income household | Rs 0 | Rs 0 |
| Net cost per home per month if spread across the DT | Rs 90 | Rs 112 |
| Cost per household-hour of essential supply preserved | Rs 23 | Rs 112 |
| Same hour from a home inverter the family buys itself | Rs 20 | Rs 81 |
| Up-front cost per kW of flexibility (utility BESS benchmark) | Rs 35,106 (Rs 16,000) | Rs 35,752 (Rs 16,000) |
| Payment to an inverter home per kWh lent (wear + charging loss) | Rs 20.6 (Rs 15.5 + Rs 1.6) | Rs 20.6 (Rs 15.5 + Rs 1.6) |
| Societal value of lost load avoided per year (not DISCOM cash) | Rs 1,20,105 | Rs 28,414 |

**Battery options** (same simulation; new LFP lasts longer and, at current prices, costs little more than a repurposed pack):

| Option | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Second-life pack (base) | 100 kWh / 40 kW: capex Rs 14,04,232, NPV −Rs 16,82,972 (no DFPO −Rs 22,72,851), payback does not pay back, availability 53% | 100 kWh / 40 kW: capex Rs 14,30,070, NPV −Rs 16,89,576 (no DFPO −Rs 22,79,454), payback does not pay back, availability 58% |
| New LFP pack, same size | 100 kWh / 40 kW: capex Rs 15,34,232, NPV −Rs 15,08,921 (no DFPO −Rs 20,98,800), payback does not pay back, availability 53% | 100 kWh / 40 kW: capex Rs 15,60,070, NPV −Rs 15,15,525 (no DFPO −Rs 21,05,404), payback does not pay back, availability 58% |
| Right-sized new LFP pack | 75 kWh / 30 kW: capex Rs 12,79,232, NPV −Rs 14,08,742 (no DFPO −Rs 18,51,151), payback does not pay back, availability 54% (simulated size on the same 10 seeds: 55%) | 50 kWh / 20 kW: capex Rs 10,50,070, NPV −Rs 12,84,936 (no DFPO −Rs 15,79,876), payback does not pay back, availability 60% (simulated size on the same 10 seeds: 61%) |

Right-sizing rule: smallest simulated size with SAANJH availability >= 95% in DT-level operation (feeder-open share 0); its economics use the sensitivity runs.

Peri-urban low-income DT: if the community battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (fixed 75% reserve (no forecast)), the DISCOM NPV becomes −Rs 15,29,257 and the net cost per home Rs 81 per month.

Mixed urban DT: if the community battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (fixed 50% reserve (no forecast)), the DISCOM NPV becomes −Rs 12,68,290 and the net cost per home Rs 84 per month.
<!-- results:economics:end -->

Low-income households pay nothing up front and nothing monthly. Homes that lend an
inverter battery are paid more per kWh than the battery wear and charging losses cost
them. Homes held at the band or tripped by their meter get a modelled payment per hour
and per trip. The rates are assumptions, to be set by the SERC. The full comparison of DISCOM-owned, community-owned and aggregator-owned models,
with O&M responsibilities and the inputs that move the numbers most, is in
[`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md). We recommend DISCOM-owned assets operated by
a paid local operator from the community, for example a Vidyut Sakhi. The DISCOM has the
lowest cost of capital, and any flexibility credit stays with the party that carries the
obligation. Funding routes (DISCOM capex with SERC approval, multilateral or CSR grants)
are listed there. BESS viability gap funding covers tendered utility-scale storage only.

## 9. Design artefacts

The React operator console, local operator app and household channels are in `ui/`. They
use hash routes (`#/…`), so every screen has a URL:

- `#/`: DT overview with a single-line diagram, forecast, plan approval and the CEA 80% /
  90% loading bands;
- `#/events/<id>`: the event, its decision log, plan modification, named approval and the
  per-event household list as CSV;
- `#/portfolio`: SLDC/ALDC instruction intake that splits a MW cut into per-DT caps, with
  the feeder-open state;
- `#/households`, `#/reports`: the household table and SAIFI/SAIDI/CAIDI per LT feeder;
- `#/operator`: the local operator's field app in English, Hindi and Marathi. It works
  offline in production builds (service worker and an IndexedDB queue) and includes the
  consent script;
- `#/household/messages`, `#/household/ussd`, `#/household/status`: SMS/WhatsApp, USSD
  (placeholder code `*XXX#`, with a session timeout) and the status page. Homes with and
  without an inverter get separate flows, including a 750 W band choice;
- the service blueprint ([`SERVICE_BLUEPRINT.md`](SERVICE_BLUEPRINT.md)).

The Hindi and Marathi text was reviewed by Claude and still needs a native-speaker
review. 36 Playwright tests, including axe accessibility checks, cover the console.

![Operator console overview](figures/ui_overview.png)

![Event list with measurement and verification](figures/ui_events.png)

![Forecast screen](figures/ui_forecast.png)

![Local operator app](figures/ui_operator.png)

![Household messages with SMS length checks](figures/ui_messages.png)

## 10. How this differs from existing programmes

None of SAANJH's parts is new:
- Tata Power-DDL has run a community battery since 2021, has an ADB-funded DT-level
  storage pilot, and has used OpenADR 2.0b with Honeywell since 2015.
- JVVNL is piloting a DT-level sodium-ion battery.
- BRPL/IndiGrid's Kilokari battery is a regulated 20 MW / 40 MWh system at a 33/11 kV
  substation.
- Eskom load-limits instead of load-shedding.
- Brookings India proposed a guaranteed minimum supply in 2014.
- Reguant & Wagner give the welfare case for smart power limits.

What SAANJH adds is the **integration**: an SLDC instruction split per DT, enforced
through the meter band, with the gap filled by a community battery and optional
inverter relays. It also adds the **equity guarantee** as a design constraint: an
essential band for every home, including those with no inverter, no smartphone and no
ability to pay, with fairness reported next to the totals. Sources and the full
comparison are in [`RELATED_WORK.md`](RELATED_WORK.md).

## 11. Pilot plan

One DT for three months, with a cooperating sub-division:

1. **Before month 1:**
   - a SERC pilot order for load limiting;
   - a DISCOM agreement to keep the feeder on and trim per DT;
   - an AMISP change request, with HES latency measured on at least 200 meters;
   - a protection coordination study;
   - a CEA Chapter XA review of the battery site.
2. **Month 1:** enable load limiting on the DT's smart meters; install the gateway and
   a community battery; enrol households with the consent script; fit relays in the few
   inverter homes that want them.
3. **Months 2–3:** run SAANJH during real shortfall orders. A neighbouring DT under
   normal rotational shedding serves as the control.
4. **What we measure:** outage minutes and essential-supply minutes per home (meter
   data, plus ESMI-style voltage monitors at a sample of homes); battery cycles and
   temperature; complaints; household satisfaction by segment.
5. **What we need from the DISCOM:** head-end access for load limits, the DT meter
   feed, shortfall schedules in advance, a site for the battery, and a named
   sub-division engineer.

## 12. Hardware prototype: RAK4631 node and CM4 gateway

The prototype closes the control path that the simulation assumes. It is a ≤12 V DC
design with no mains wiring: a 12 V adapter plays the grid, a 4S LiFePO4 pack plays the
home battery, and a 12 V dummy load plays the backed-up circuits.

**Node.** A RAK4631 (nRF52840 + SX1262) on a WisBlock base:
- measures battery voltage and current through an INA226;
- drives a relay through an IRLZ44N MOSFET;
- has a push-button opt-out.

The relay's **normally-closed contact is the grid path**. Any of the following
de-energises the coil and returns the load to grid:
- reset or watchdog reset;
- a firmware fault or a coulomb-plausibility fault;
- a missing sensor or an opt-out;
- command expiry, a power limit, or 120 s without an authenticated gateway frame.

The node refuses to discharge at or below **70.0% estimated SoC** (OCV + coulomb
counting), and the gateway independently refuses to send such a command. The opt-out is
stored in flash.

**Radio and protocol (v2).** LoRa point-to-point at 865.0625 MHz, SF9, 125 kHz, 14 dBm.
Frames are header | payload | 4-byte HMAC-SHA256 MAC | CRC-16:
- telemetry 23 B, every 10 s;
- command 21 B;
- ACK 18 B.

Commands carry a sequence number checked against an anti-replay window. Replays are
refused with `ACK_REFUSED_REPLAY`. Golden frames are byte-identical in Python and C++.
India's 865–867 MHz exemption is a power limit (1 W transmitter power, 4 W ERP), not a
duty cycle.

**Gateway.** A Raspberry Pi CM4 with an SX1262 HAT, or a second RAK4631 as a USB bridge,
runs the Python service:
- applies the reserve and opt-out rules;
- records telemetry and commands to CSV and SQLite;
- sends cancels and returns nodes to grid on a crash or SIGTERM;
- refuses to run live without a network key (`SAANJH_LORA_KEY`) unless `--insecure-dev`.

`--mode replay` drives the same packet path with a Python node model. It is a seeded
software replay with no hardware.

**What is verified.**
- **Firmware.** The node images and the `bench1` image build. 72 native C++ tests pass:
  CRC and golden frames, SHA-256 and HMAC vectors, anti-replay, the 70.0% boundary,
  opt-out, expiry, heartbeat, power limit, plausibility, coulomb counting and OCV.
- **Seeded software replay.** A six-hour, three-node replay (seed 7, 2% loss) receives
  6,336 of 6,480 telemetry frames (97.78%). All 18 commands are delivered, accepted and
  acknowledged, with a mean latency of 123.5 ms (p95 239.4 ms). The minimum SoC is
  70.0%, with zero reserve breaches. These are seeded draws, not measurements. The
  replay commands about 1.7 kWh against a 154 kW feeder, so it exercises the control
  path, not the system benefit.
- **One-board bench demonstrator** (`env:bench1`,
  [`BENCH_ONE_BOARD.md`](../firmware/rak4631_node/BENCH_ONE_BOARD.md)). It runs the
  production decoder, anti-replay, reserve stop, opt-out and heartbeat logic on one
  RAK4631, with commands over USB and an injected SoC. It passes 7/7 in loopback on the
  host. **It has not yet been run on the board.** It proves no RF link and no power
  switching.

**What is not verified.**
- The control-path bench has not been assembled: second radio, INA226, relay, pack and
  dummy load.
- `gateway/data/live_summary.json` does not exist.
- There is no RSSI/SNR, relay-timing or measured-SoC evidence.

The checklist and the evidence still missing are in [`HARDWARE.md`](HARDWARE.md).

## 13. Limitations and what we would validate next

- **Simulated demand:** results come from a calibrated simulation, not metered DT data.
  The eMARC calibration fits averages, not the full spread between homes.
- **Baseline shortfalls:** these come from published ESMI averages and an assumed share
  of outages caused by supply shortfall. The minute-level ESMI data, downloadable after
  a form, would let us calibrate each location.
- **Shortfall forecast:** the forecaster shares the statistical shortfall model with the
  simulation, so its deficit forecast is well matched by construction.
- **Feeder model:** the annual power flow is a lumped, balanced feeder. The phase
  currents, imbalance and neutral current shown in the console are simulated, not
  measured. PyPSA only checks the voltage model on the exported days.
- **Operating model:** results depend on the DISCOM keeping the feeder on (regime A).
  HES latency, meter trip timings and protection coordination are unproven.
- **Not modelled:** meter inrush handling is modelled only as a trip delay, and
  household behaviour under the band (switching off heavy appliances) is assumed.
- **Economics:** the NPV is negative, and the scheme never pays back as a DISCOM
  asset. Prices are assumptions with ranges. The DFPO credit does not apply in UP today.
- **Hardware:** the firmware is built and unit-tested. The one-board demonstrator has
  not yet been run on the board, and the control-path bench is pending. The 70% refusal
  and the fail-safe relay are proven in logic, not on a physical pack.
- **Forecasting:** the one-step benchmark uses one French household (UCI) as a proxy.
  The deficit forecast is circular.

## 14. References

- Prayas (Energy Group), electricity load patterns (eMARC): https://energy.prayaspune.org/electricity-load-patterns
- Prayas (Energy Group), ESMI in Uttar Pradesh: https://energy.prayaspune.org/our-work/article-and-blog/esmi-in-uttar-pradesh
- ESMI minute-wise voltage data, Harvard Dataverse: https://doi.org/10.7910/DVN/CLLZZM
- NASA POWER hourly API: https://power.larc.nasa.gov/
- A future in flexible power (Deccan Herald): https://www.deccanherald.com/amp/story/opinion/a-future-in-flexible-power-4073955
- JVVNL automated demand response (Business Standard): https://www.business-standard.com/industry/news/jaipur-discom-first-in-india-to-deploy-adr-for-household-peak-load-control-126062200689_1.html
- Virtual power plants explained: https://resolven.com/blog/virtual-power-plants-explained
- RDSS smart meter installation (Kashmir Life): https://kashmirlife.net/jammu-kashmir-installs-9-71-lakh-smart-meters-under-rdss-64-8-per-cent-of-sanctioned-target-centre-445114/
- Eskom smart meter load limiting: https://www.eskom.co.za/distribution/wp-content/uploads/2024/01/20240129-SMART-METER-BROCHURE-rev2.pdf
- Reguant & Wagner, "Smart Power Limits", NBER w34196: https://www.nber.org/papers/w34196
- Brookings, "Smart grids in India: separating hype from hope" (2014): https://www.brookings.edu/articles/smart-grids-in-india-separating-hype-from-hope/
- Tata Power-DDL community storage (energy-storage.news, 2021): https://www.energy-storage.news/indias-first-grid-connected-community-energy-storage-system-inaugurated-in-delhi/
- ADB / Tata Power-DDL DT-level BESS pilot: https://www.adb.org/news/adb-tata-power-sign-deal-enhance-delhi-s-power-distribution-through-grid-enhancements-and
- JVVNL sodium-ion DT pilot (SolarQuarter, 2026): https://solarquarter.com/2026/10/30/rajasthan-to-pilot-indias-first-sodium-ion-battery-storage-system-in-jaipur-with-global-energy-alliance-support/
- Smart-meter count (Parliament reply): https://www.tndindia.com/indias-smart-meter-population-at-7-24-crore-parliament/amp/
- Northwestern IPR working paper WP-26-07: https://www.ipr.northwestern.edu/documents/working-papers/2026/wp-26-07.pdf
- Inverter ownership study: https://sciforum.net/paper/30778
- Time-series foundation model benchmark: https://arxiv.org/abs/2602.10848
- Second-life EV batteries (WRI India): https://wri-india.org/perspectives/second-charge-unlocking-second-life-potential-ev-batteries
- National grid flexibility programme (RMI): https://rmi.org/insight/envisioning-a-national-grid-flexibility-programme-for-india
- Chronos-2 (Amazon): https://huggingface.co/amazon/chronos-2
- PyPSA: https://pypsa.org/
