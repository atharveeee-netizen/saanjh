# SAANJH: essential supply for everyone on the transformer

Schneider Electric Yuva Yodha 2026 · Track: Grid Reliability & Renewable Intermittency

<!-- results:headline:start -->
**These results hold only if the DISCOM allocates a supply shortfall per transformer (keeping the 11 kV feeder on) instead of opening whole 11 kV feeders, as is common today.** Under that DT-level allocation, on the simulated peri-urban low-income DT (250 homes), essential supply was kept during 59% of shortfall time with today's LT-feeder rotation, 71% with per-home rotation at the same smart-meter granularity SAANJH uses, 75% with SAANJH without its community battery and 98% with SAANJH: most of the gain comes from the community battery (+23 points, against +4 from coordination and +11 from granularity). Full disconnection was 274 → 197 → 163 → 14.0 hours per home per year; smart-meter trips added 0.53 h. Under 11 kV feeder opening (today's practice) SAANJH's gain is +0.0 points (9% → 9%): the band cannot act and the battery is locked out when the feeder is dead, so only homes with their own inverters keep essential supply, under every policy. Under that DT-level allocation, on the simulated mixed urban DT (200 homes), essential supply was kept during 62% of shortfall time with today's LT-feeder rotation, 73% with per-home rotation at the same smart-meter granularity SAANJH uses, 81% with SAANJH without its community battery and 100% with SAANJH: most of the gain comes from the community battery (+18 points, against +8 from coordination and +12 from granularity). Full disconnection was 69 → 47 → 32 → 0.8 hours per home per year; smart-meter trips added 0.06 h. Under 11 kV feeder opening (today's practice) SAANJH's gain is +0.0 points (16% → 16%): the band cannot act and the battery is locked out when the feeder is dead, so only homes with their own inverters keep essential supply, under every policy. All outage hours are shortfall outages only: fault outages are excluded (the model attributes deficit_share = 50% of ESMI outage minutes to supply shortfall). Mean of 30 Monte Carlo runs (feeder-opening regime: 10); SIMULATED on inputs calibrated to real data.
<!-- results:headline:end -->

Every number in this document is produced by code in this repository and rendered from
`simulation/results/results.json`. Each input is labelled REAL DATA, CALIBRATED TO REAL
DATA or SIMULATED (see `docs/DATA_SOURCES.md`). The annual results are simulated. The
Prototype Phase also includes a ≤12 V bench prototype — RAK4631 nodes, a relay, a
LiFePO4 pack and a CM4/SX1262 gateway — whose firmware and gateway logic are built and
tested, but which has not yet been validated on physical hardware. The replay evidence
in `gateway/data/` is seeded and labelled as such; there are no live radio measurements
in this submission.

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
2. **Community battery.** A second-life EV battery pack at the DT, charged in solar
   hours, carries the gap for everyone, including homes with no storage of their own.
3. **Household flexibility, where it exists.** Inverter homes can lend part of their
   battery. A normally-closed relay on the inverter's mains input puts its backed-up
   circuits on battery, never below 70% charge, so the family's own backup is untouched.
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

## 3. Why it suits Indian distribution grids

- **It builds on what DISCOMs are already installing.** About 5.53 crore consumer smart
  meters and 18.5 lakh DT meters were installed under RDSS by 30 June 2026. The band
  needs no new hardware in most homes.
- **It earns regulatory credit.** Maharashtra, Karnataka and Rajasthan now place
  demand-flexibility obligations on DISCOMs. Flexibility delivered at the DT counts
  toward them, and Rajasthan's draft rules open an aggregator route and require open
  protocols (OpenADR, IEEE 2030.5).
- **It runs locally.** The gateway at the DT keeps running the approved plan if the
  backhaul fails, and every actuator fails toward normal supply.
- **It reaches people without apps.** Households hear from SAANJH by WhatsApp, SMS or a
  voice call in Hindi, Marathi or English, and a paid local operator from the community
  handles enrolment and questions.
- **It works with Time-of-Day tariffs.** Charging the battery in solar hours is cheapest
  under the ToD tariffs that come with smart meters.
- **It has precedent.** Eskom limits smart-meter customers to 10 A before resorting to
  load shedding, and recent work from Northwestern University (with NBER) argues that
  power limits beat rolling blackouts on welfare.

## 4. Key assumptions

| Assumption | Value | Label |
|---|---|---|
| Household load shapes | Calibrated so a typical home draws 100–150 W at night and 200–250 W at 21:00 outside summer, AC homes about 600 W and water-heater homes about 500 W at peak | CALIBRATED TO REAL DATA (Prayas eMARC) |
| Weather and PV | Lucknow, 2023, hourly irradiance and temperature | REAL DATA (NASA POWER) |
| Baseline outages | Shortfall outages = 50% of ESMI evening outage minutes for the location type | CALIBRATED TO REAL DATA; the 50% is an ASSUMPTION varied 30–70% |
| Shortfall depth | 15–45% of load during an event | ASSUMPTION (25–60% tested) |
| Inverter ownership | Low-income 2%, middle 20%, affluent 50%; 60% of owners enrol | ASSUMPTION, consistent with the IIT Madras finding |
| Community battery | 100 kWh / 40 kW second-life LFP, 85% round-trip, 10–90% usable | ASSUMPTION (0–200 kWh tested) |
| Inverter battery | 1.8 kWh lead-acid, 80% round-trip, reserve 70% | ASSUMPTION |
| Baseline policy | Rotational shedding of whole LT feeders (finer than common 11 kV feeder shedding, so not a strawman) | SIMULATED |

## 5. Architecture

![System architecture: energy, data and money flows](architecture/system_architecture.svg)

The gateway at the DT runs dispatch locally; the cloud forecasts, plans, verifies and
settles. The diagrams of one deficit event, the failure modes, the data model and the
money flows are in `docs/architecture/`.

![Sequence of one deficit event](architecture/deficit_event_sequence.svg)

## 6. Reliability results against a defined baseline

**Baseline:** what DISCOMs do today, rotational shedding of whole LT feeders until the
DT's demand fits its allocation. Homes with inverters fall back on their own batteries.
**Headline metric:** essential-supply availability during deficit windows, the share of
shortfall time in which a home's essentials were powered (by the grid within its band,
or by its own inverter). Both policies see identical homes, appliance use, weather and
shortfalls in each run.

<!-- results:annual:start -->
*SIMULATED on inputs CALIBRATED TO REAL DATA (see docs/DATA_SOURCES.md). Mean over 30 Monte Carlo seeds, 365 days at 15-minute resolution, weather for Lucknow 2023 (seed 0; other seeds resample its days within each month); P10–P90 across seeds in brackets. Shortfall-driven outages only (deficit_share of ESMI outage minutes); fault outages are not modelled. Calibration: per seed: each seed's fleet, weather and event draws are calibrated to ESMI.*

**Peri-urban low-income DT**: 250 homes on a 100 kVA DT (segment mix Low-income 70%, Middle 25%, Affluent 5%). The LT-feeder baseline is calibrated to ESMI 'other municipal' locations: 27 shortfall outage minutes per evening (target 26.5), 39 per day (target 45.0). Regime: **DT-level allocation**: the DISCOM keeps the 11 kV feeder on and trims supply per transformer (feeder-open share 0%). These results hold only under that operating procedure; today's 11 kV feeder opening is shown below the table.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 59% (58%–60%) | 71% (70%–71%) | 75% (73%–76%) | 98% (97%–98%) |
| Outage hours per home per year (full disconnection, shortfall only) | 273.6 (259.4–290.2) | 197.0 (187.4–208.8) | 163.3 (152.2–173.5) | 14.0 (10.2–18.4) |
| …of which 11 kV feeder open (same for every policy) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) |
| …of which disconnected at the DT | 273.6 (259.4–290.2) | 197.0 (187.4–208.8) | 163.3 (152.2–173.5) | 14.0 (10.2–18.4) |
| Smart-meter load-limit trip hours per home per year | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 3.96 (3.61–4.37) | 0.53 (0.39–0.71) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 11.9 (9.4–14.5) | 1.5 (1.0–2.2) |
| Energy not served (kWh/year) | 13,013 (12,235–14,111) | 9,664 (9,185–10,392) | 8,413 (7,857–9,193) | 719 (513–985) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 653 (507–790) | 79 (52–116) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 87% | 86% | 87% | 89% |
| Minimum tail-end voltage, simplified model (V) | 220 | 220 | 220 | 219 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.01 | 0.01 | 0.02 |
| SAIFI / SAIDI per home per year (interruptions / minutes, incl. meter trips) | 884.6 / 16,416 | 774.0 / 11,822 | 685.4 / 10,033 | 60.6 / 871 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 56% | 68% | 73% | 98% |
| Middle | 65% | 75% | 78% | 98% |
| Affluent | 77% | 84% | 85% | 99% |

Regime **11 kV feeder opening (today's practice)**: every shortfall event opens the whole 11 kV feeder, so the DT has no supply, the band cannot act and the community battery is locked out; only homes with their own inverter keep essential supply. Mean of 10 seeds.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 9% (7%–11%) | 9% (7%–11%) | 9% (7%–11%) | 9% (7%–11%) |
| Outage hours per home per year (shortfall only) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) |
| Energy not served (kWh/year) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) |

Household-hours of essential supply preserved per year: 58,916 against the LT-feeder baseline, 41,562 against per-home rotation. Flexibility delivered per year: 1.4 MWh of demand flexibility (inverter relays 1.3 MWh, essential band 0.08 MWh, appliances 0.03 MWh) plus 7.9 MWh from the community battery (86 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 35.8 per year.

**Mixed urban DT**: 200 homes on a 100 kVA DT (segment mix Low-income 40%, Middle 45%, Affluent 15%). The LT-feeder baseline is calibrated to ESMI 'megacity' locations: 6 shortfall outage minutes per evening (target 6.0), 11 per day (target 10.5). Regime: **DT-level allocation**: the DISCOM keeps the 11 kV feeder on and trims supply per transformer (feeder-open share 0%). These results hold only under that operating procedure; today's 11 kV feeder opening is shown below the table.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 62% (60%–63%) | 73% (72%–75%) | 81% (79%–84%) | 100% (99%–100%) |
| Outage hours per home per year (full disconnection, shortfall only) | 68.5 (62.4–78.0) | 47.2 (43.5–52.4) | 31.6 (27.4–36.2) | 0.8 (0.1–1.2) |
| …of which 11 kV feeder open (same for every policy) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) |
| …of which disconnected at the DT | 68.5 (62.4–78.0) | 47.2 (43.5–52.4) | 31.6 (27.4–36.2) | 0.8 (0.1–1.2) |
| Smart-meter load-limit trip hours per home per year | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 1.48 (1.21–1.76) | 0.06 (0.02–0.12) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 6.1 (4.9–7.5) | 0.2 (0.0–0.4) |
| Energy not served (kWh/year) | 2,867 (2,631–3,134) | 2,106 (1,973–2,238) | 1,535 (1,412–1,691) | 43 (5–71) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 331 (248–414) | 9 (1–17) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 83% | 82% | 83% | 88% |
| Minimum tail-end voltage, simplified model (V) | 220 | 220 | 220 | 220 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.02 | 0.02 | 0.12 |
| SAIFI / SAIDI per home per year (interruptions / minutes, incl. meter trips) | 204.7 / 4,113 | 182.3 / 2,831 | 139.0 / 1,984 | 3.6 / 49 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 55% | 68% | 78% | 99% |
| Middle | 63% | 74% | 82% | 100% |
| Affluent | 77% | 84% | 88% | 100% |

Regime **11 kV feeder opening (today's practice)**: every shortfall event opens the whole 11 kV feeder, so the DT has no supply, the band cannot act and the community battery is locked out; only homes with their own inverter keep essential supply. Mean of 10 seeds.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 16% (14%–19%) | 16% (14%–19%) | 16% (14%–19%) | 16% (14%–19%) |
| Outage hours per home per year (shortfall only) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) |
| Energy not served (kWh/year) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) |

Household-hours of essential supply preserved per year: 11,240 against the LT-feeder baseline, 7,692 against per-home rotation. Flexibility delivered per year: 0.5 MWh of demand flexibility (inverter relays 0.5 MWh, essential band 0.01 MWh, appliances 0.02 MWh) plus 1.7 MWh from the community battery (18 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 9.3 per year.
<!-- results:annual:end -->

![Essential-supply availability by segment](figures/availability_by_segment.svg)

![A shortfall evening on the peri-urban DT](figures/event_day_peri_urban_low_income.svg)

![The Streamlit console rendering the committed reliability bundle](figures/streamlit_reliability.png)

### Sensitivity

<!-- results:sensitivity:start -->
*SIMULATED. Each row changes one input; mean of 10 seeds. Base: DT-level allocation (no 11 kV feeder opening); the feeder-open share row 1.0 is today's practice. Availability = essential-supply availability in shortfall windows. Inputs that cannot change the LT-feeder baseline reuse its main runs.*

| Input | Value | Peri-urban low-income DT: baseline / SAANJH availability, SAANJH outage h | Mixed urban DT: baseline / SAANJH availability, SAANJH outage h |
|---|---|---:|---:|
| Essential band floor (W) | 300 | 59% / 98%, 11.0 h | 62% / 100%, 0.4 h |
| Essential band floor (W) | 500 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Essential band floor (W) | 1000 | 59% / 98%, 14.9 h | 62% / 100%, 0.7 h |
| Community battery (kWh) | 0 | 59% / 75%, 161.9 h | 62% / 82%, 31.5 h |
| Community battery (kWh) | 25 | 59% / 85%, 96.0 h | 62% / 92%, 13.2 h |
| Community battery (kWh) | 50 | 59% / 92%, 53.8 h | 62% / 96%, 5.8 h |
| Community battery (kWh) | 75 | 59% / 95%, 28.9 h | 62% / 99%, 2.4 h |
| Community battery (kWh) | 100 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Community battery (kWh) | 200 | 59% / 100%, 0.5 h | 62% / 100%, 0.0 h |
| Inverter owners enrolled | 0.0 | 59% / 97%, 18.9 h | 62% / 99%, 1.4 h |
| Inverter owners enrolled | 0.6 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Inverter owners enrolled | 1.0 | 59% / 98%, 11.6 h | 62% / 100%, 0.4 h |
| Segment mix | base | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Segment mix | more affluent | 60% / 98%, 17.0 h | 64% / 99%, 1.0 h |
| Share of outages caused by shortfall | 0.3 | 59% / 99%, 5.5 h | 61% / 100%, 0.5 h |
| Share of outages caused by shortfall | 0.5 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Share of outages caused by shortfall | 0.7 | 59% / 97%, 29.4 h | 62% / 100%, 0.9 h |
| Shortfall depth | 15-45% | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Shortfall depth | 25-60% | 46% / 94%, 30.2 h | 50% / 97%, 3.1 h |
| Share of shortfall events that open the 11 kV feeder | 0.0 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Share of shortfall events that open the 11 kV feeder | 0.25 | 46% / 76%, 123.7 h | 50% / 78%, 27.4 h |
| Share of shortfall events that open the 11 kV feeder | 0.5 | 34% / 55%, 181.5 h | 41% / 61%, 40.6 h |
| Share of shortfall events that open the 11 kV feeder | 0.75 | 22% / 33%, 221.7 h | 29% / 40%, 52.4 h |
| Share of shortfall events that open the 11 kV feeder | 1.0 | 9% / 9%, 248.7 h | 16% / 16%, 58.0 h |
| Meter-trip peak-to-average factor (median) | 1.1 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Meter-trip peak-to-average factor (median) | 1.25 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |
| Meter-trip peak-to-average factor (median) | 1.5 | 59% / 98%, 13.9 h | 62% / 100%, 0.7 h |

Essential-supply availability by share of feeder-open events, all four policies (LT-feeder → per-home → SAANJH no battery → SAANJH):

| Feeder-open share | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| 0.0 | 59% → 71% → 75% → 98% | 62% → 74% → 82% → 100% |
| 0.25 | 46% → 55% → 59% → 76% | 50% → 59% → 64% → 78% |
| 0.5 | 34% → 40% → 43% → 55% | 41% → 47% → 52% → 61% |
| 0.75 | 22% → 26% → 27% → 33% | 29% → 33% → 35% → 40% |
| 1.0 | 9% → 9% → 9% → 9% | 16% → 16% → 16% → 16% |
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
| Seasonal naive | 87% | 13% | 59.8 | 22.9 |
| XGBoost quantile | 84% | 16% | 54.0 | 22.9 |
| Chronos-2 (zero-shot) | 85% | 15% | 57.9 | 22.9 |

**Mixed urban DT**

| Model | MASE | MAE (kW) | Pinball loss (kW) | P10–P90 coverage |
|---|---:|---:|---:|---:|
| Seasonal naive | 1.01 | 1.6 | 0.60 | 53% |
| Weekly naive | 1.60 | 2.5 | 1.26 | – |
| XGBoost quantile | 1.37 | 2.2 | 0.74 | 68% |
| Chronos-2 (zero-shot) | 0.83 | 1.3 | 0.45 | 69% |

| Evening deficit-energy forecast from | P10–P90 coverage | Days above P90 | Mean P90 (kWh) | Mean realised (kWh) |
|---|---:|---:|---:|---:|
| Seasonal naive | 91% | 9% | 12.9 | 4.7 |
| XGBoost quantile | 90% | 10% | 9.5 | 4.7 |
| Chronos-2 (zero-shot) | 90% | 10% | 10.9 | 4.7 |
<!-- results:forecast_accuracy:end -->

The forecast is worth what it changes. The decision it drives is how much battery
energy to keep back for deficits while using the rest to shave the evening peak, the
dearest Time-of-Day block:

<!-- results:forecast_decision:start -->
*SIMULATED. Year-long SAANJH runs, mean of 5 seeds. The community battery shaves the 18:00–22:00 peak but keeps a deficit reserve set by each policy.*

| Reserve policy | Peri-urban low-income DT: availability / outage h / peak shaved (MWh) | Mixed urban DT: availability / outage h / peak shaved (MWh) |
|---|---:|---:|
| full reserve (no peak shaving) | 98.1% / 12.3 h / 0.0 | 99.7% / 0.6 h / 0.0 |
| fixed 25% reserve (no forecast) | 93.6% / 40.6 h / 15.3 | 97.3% / 4.6 h / 18.2 |
| fixed 50% reserve (no forecast) | 96.3% / 23.8 h / 9.3 | 98.9% / 1.9 h / 11.3 |
| fixed 75% reserve (no forecast) | 97.6% / 15.7 h / 3.6 | 99.5% / 0.9 h / 4.5 |
| Seasonal naive P90 reserve | 98.0% / 13.2 h / 2.9 | 96.4% / 6.4 h / 17.8 |
| Seasonal naive P97 reserve | 98.1% / 12.4 h / 0.9 | 99.3% / 1.3 h / 7.9 |
| Seasonal naive P99.5 reserve | 98.1% / 12.3 h / 0.2 | 99.6% / 0.7 h / 1.8 |
| XGBoost quantile P90 reserve | 97.7% / 14.8 h / 4.1 | 95.6% / 7.8 h / 19.1 |
| XGBoost quantile P97 reserve | 98.1% / 12.6 h / 1.3 | 99.0% / 1.7 h / 9.4 |
| XGBoost quantile P99.5 reserve | 98.1% / 12.3 h / 0.2 | 99.6% / 0.7 h / 2.6 |
<!-- results:forecast_decision:end -->

Details and limitations: `ai_forecasting/README.md`.

## 8. Ownership, operations and unit economics

<!-- results:economics:start -->
*Computed by simulation/economics_engine.py from config/economics.yaml (base case) and the year-long results under DT-level allocation (the regime in which SAANJH can work; the NPV under today's 11 kV feeder opening is the last row). Per DT, DISCOM-owned model, simulated 100 kWh second-life battery. Payback counts every battery replacement; NPV credits the replacement battery's remaining value at year 10. Uttar Pradesh (the modelled state) has no Demand Flexibility Portfolio Obligation, so the NPV without the DFPO credit is the relevant one there.*

| | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Up-front cost (community battery + edge) | Rs 14,04,232 | Rs 14,30,070 |
| …of which community battery | Rs 12,90,000 | Rs 12,90,000 |
| Annual DISCOM benefits | Rs 1,75,913 | Rs 1,14,354 |
| …of which DFPO credit | Rs 96,000 | Rs 96,000 |
| Annual operating cost | Rs 2,06,434 | Rs 1,27,286 |
| …evening power bought for the extra energy served | Rs 43,497 | Rs 11,611 |
| …compensation to homes capped at the band or tripped [ASSUMPTION rate] | Rs 7,412 | Rs 729 |
| DISCOM NPV over 10 years | −Rs 18,20,553 | −Rs 17,38,315 |
| DISCOM NPV without the DFPO credit | −Rs 24,10,431 | −Rs 23,28,193 |
| Payback including battery replacement | does not pay back | does not pay back |
| Battery replaced every | 8.0 years | 8.0 years |
| Up-front cost to a low-income household | Rs 0 | Rs 0 |
| Net cost per home per month if spread across the DT | Rs 97 | Rs 116 |
| Cost per household-hour of essential supply preserved | Rs 8 | Rs 35 |
| Same hour from a home inverter the family buys itself | Rs 19 | Rs 75 |
| Up-front cost per kW of flexibility (utility BESS benchmark) | Rs 35,106 (Rs 16,000) | Rs 35,752 (Rs 16,000) |
| Payment to an inverter home per kWh lent (wear + charging loss) | Rs 20.6 (Rs 15.5 + Rs 1.6) | Rs 20.6 (Rs 15.5 + Rs 1.6) |
| Societal value of lost load avoided per year (not DISCOM cash) | Rs 3,77,953 | Rs 1,17,594 |
| DISCOM NPV under 11 kV feeder opening, today's practice (with / without DFPO) | −Rs 16,34,972 / −Rs 22,24,850 | −Rs 16,68,704 / −Rs 22,58,583 |

**Battery options** (same simulation; new LFP lasts longer and, at current prices, costs little more than a repurposed pack):

| Option | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Second-life pack (base) | 100 kWh / 40 kW: capex Rs 14,04,232, NPV −Rs 18,20,553 (no DFPO −Rs 24,10,431), payback does not pay back, availability 98% | 100 kWh / 40 kW: capex Rs 14,30,070, NPV −Rs 17,38,315 (no DFPO −Rs 23,28,193), payback does not pay back, availability 100% |
| New LFP pack, same size | 100 kWh / 40 kW: capex Rs 15,34,232, NPV −Rs 16,46,502 (no DFPO −Rs 22,36,381), payback does not pay back, availability 98% | 100 kWh / 40 kW: capex Rs 15,60,070, NPV −Rs 15,64,264 (no DFPO −Rs 21,54,143), payback does not pay back, availability 100% |
| Right-sized new LFP pack | 75 kWh / 30 kW: capex Rs 12,79,232, NPV −Rs 15,90,197 (no DFPO −Rs 20,32,606), payback does not pay back, availability 95% (simulated size on the same 10 seeds: 98%) | 50 kWh / 20 kW: capex Rs 10,50,070, NPV −Rs 13,59,300 (no DFPO −Rs 16,54,239), payback does not pay back, availability 96% (simulated size on the same 10 seeds: 100%) |

Right-sizing rule: smallest simulated size with SAANJH availability >= 95% under DT-level allocation (feeder-open share 0); its economics use the sensitivity runs.

Peri-urban low-income DT: if the community battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (XGBoost quantile P90 reserve), the DISCOM NPV becomes −Rs 16,73,062 and the net cost per home Rs 89 per month.

Mixed urban DT: if the community battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (Seasonal naive P97 reserve), the DISCOM NPV becomes −Rs 14,52,330 and the net cost per home Rs 96 per month.
<!-- results:economics:end -->

Low-income households pay nothing up front and nothing monthly. Homes that lend an
inverter battery are paid more per kWh than the battery wear and charging losses cost
them. The full comparison of DISCOM-owned, community-owned and aggregator-owned models,
with O&M responsibilities and the inputs that move the numbers most, is in
`docs/OWNERSHIP_MODEL.md`. We recommend DISCOM-owned assets operated by a paid local
operator from the community: it has the lowest cost of capital, and the flexibility
credit stays with the party that carries the obligation.

## 9. Design artefacts

The operator console, local operator app, household messages and service blueprint are
in `ui/`. They include:

- the DT overview with a live single-line diagram, forecast and plan approval;
- the event view with its decision log and measurement and verification against the
  baseline;
- the household table;
- the monthly reliability and flexibility report;
- the local operator's field app in English, Hindi and Marathi;
- the WhatsApp, SMS and voice flows with SMS length checks;
- the household status page;
- the service blueprint (`docs/SERVICE_BLUEPRINT.md`).

![Operator console overview](figures/ui_overview.png)

![Event list with measurement and verification](figures/ui_events.png)

![Forecast screen](figures/ui_forecast.png)

![Local operator app](figures/ui_operator.png)

![Household messages with SMS length checks](figures/ui_messages.png)

## 10. How this differs from existing programmes

| Programme or standard | Who takes part | Mechanism | Reported outcome | What SAANJH adds |
|---|---|---|---|---|
| **JVVNL Jaipur ADR** (Business Standard, 22 Jun 2026) | ~2,000 air-conditioned homes (~1 MW expected) | Raise AC setpoint by 1 °C during peak events | Utility-scale residential ADR pilot | Protects essential loads for **every** home on the DT, including homes without ACs or inverters |
| **BSES Yamuna ADR** (Delhi) | Participating residential & commercial consumers | Automated control of enrolled loads at peak | Automated load control (no single % claimed without primary evaluation source) | Adds a guaranteed 500–1,000 W essential-supply floor and shared community storage |
| **BRPL Kilokari / Perinjanam BESS** | Distribution feeders / community microgrids | Utility or community battery storage | Peak management and local resilience | Pairs second-life DT storage with smart-meter banding and OpenADR 2.0b dispatch |
| **Eskom smart-meter load limiting** (South Africa) | Smart-metered residential consumers | Power limit (60 A → 10 A) before load shedding | Limits replace full blackouts for metered homes | Adds a DT community battery, inverter reserve sharing, and fairness tracking |
| **Peer-to-peer trading (India Energy Stack)** | Prosumers with rooftop PV | Energy traded between prosumers | Price-based local balancing | Covers non-prosumer low-income renters with zero upfront hardware |
| **SAANJH (this project)** | Every home on a 100 kVA DT | Smart-meter essential band + shared second-life BESS + fail-safe inverter relays | **Simulated:** 59% → 98% essential availability on peri-urban DT (30 seeds); control path logic-tested | Universal DT coverage, equity metrics (Gini, segment gain), fail-safe 70% reserve, and honest evidence boundaries |

SAANJH complements rather than replaces ADMS/DERMS and utility DR programmes: AC setpoint control is one of its appliance-flex options, and DT-level OpenADR 2.0b reports feed the DISCOM's demand-flexibility portfolio obligation. See [`docs/RELATED_WORK.md`](RELATED_WORK.md) for the full 17-entry comparison matrix.

## 11. Pilot plan

One DT for three months, with a cooperating sub-division:

1. **Month 1:** enable load limiting on the DT's smart meters; install the gateway and
   a community battery; enrol households with consent; fit relays in the few inverter
   homes that want them.
2. **Months 2–3:** run SAANJH during real shortfall orders. A neighbouring DT under
   normal rotational shedding serves as the control.
3. **What we measure:** outage minutes and essential-supply minutes per home (meter
   data, plus ESMI-style voltage monitors at a sample of homes); battery cycles and
   temperature; complaints; household satisfaction by segment.
4. **What we need from the DISCOM:** head-end access for load limits, the DT meter
   feed, shortfall schedules in advance, a site for the battery, and a named
   sub-division engineer.

## 12. Hardware prototype: RAK4631 node and CM4 gateway

The prototype closes the control path that the simulation assumes. It is a ≤12 V DC
bench, with no mains wiring: a 12 V adapter plays the grid, a 4S LiFePO4 pack plays the
home battery, and a 12 V dummy load plays the backed-up circuits.

**Node.** A RAK4631 (nRF52840 + SX1262) on a RAK5005-O base measures battery voltage and
current through an INA226, drives a relay through an IRLZ44N MOSFET, and exposes a
push-button opt-out. The relay's **normally-closed contact is the grid path**; the battery
is on the normally-open contact. Reset, firmware fault, missing sensor, opt-out, command
expiry or a dead radio all de-energise the coil and return the load to grid. The node
refuses a discharge command at or below **70.0% SoC**, and the gateway independently
refuses to transmit one. The opt-out survives a power cycle because it is stored in
flash. Three node images (101, 102, 103) build from the same source with different IDs.

**Radio and protocol.** LoRa point-to-point at 865.0625 MHz, SF9, 125 kHz, coding rate
4/5, sync word 0x1424, 14 dBm. Frames carry a 6-byte header (magic, version, type, node
ID) and CRC-16/CCITT-FALSE: 19 B telemetry every 10 s, 17 B command and 14 B ACK. The
same golden frames are tested in Python and C++. A duplicate command is acknowledged
but does not extend its deadline, and the duration is clamped before it is accepted.

**Gateway.** A Raspberry Pi CM4 with a Waveshare SX1262 HAT runs the Python service. It
keeps a node registry, applies the reserve and opt-out rules in `gateway/safety.py`,
and records every telemetry frame and command to CSV and SQLite for the Streamlit
console. The SPI backend prefers LoRaRF-Python and falls back to the in-tree SX1262
register driver. For demonstrations without radios, `--mode replay` drives the same
command path over a 154 kW feeder profile with a fixed 2% packet loss. While live, the
service rewrites `live_summary.json` every 10 s, so the console can show an in-progress
session and a crashed run still leaves the last snapshot instead of nothing.

**What is verified.** All three firmware images link at 14,328 B RAM (5.8%) and 121,740 B
flash (14.9%). Thirty-four native C++ tests cover the CRC check value and golden frames,
bad-magic/CRC/short-frame rejection, the exact 70.0% boundary, opt-out refusal, expiry,
duplicates, coulomb counting and OCV interpolation. A six-hour, three-node replay sends
6,480 telemetry frames and receives 6,343 (**97.89%**), delivers 11 of 11 commands
(**100.0%**), acknowledges with a mean latency of **139.9 ms** (p95 **203.2 ms**), and
holds the SoC floor at **70.0%** with zero reserve breaches. All seven bench checks are
also evaluated mathematically and with software models in
`gateway/data/simulated_bench_report.json` (`scripts/simulate_bench.py`), explicitly
labelled as simulated rather than physical bench measurements.

**What is not verified.** No node has been assembled or measured on a bench yet, so
`gateway/data/live_summary.json` does not exist and `docs/HARDWARE.md` retains
`BENCH-PENDING` physical columns alongside the simulated verification column. Every committed gateway number is simulated or a seeded replay, not a live radio measurement. The replay also commands at most about 1.1 kW against a 154 kW feeder, so it
exercises the control path, not the system benefit. Wiring, pin maps, the radio
configuration and the seven-step bench checklist are in `docs/HARDWARE.md`; the BOM and
the five-minute demo script are in `docs/BOM.md` and `docs/DEMO.md`.

## 13. Limitations and what we would validate next

- **Simulated demand:** results come from a calibrated simulation, not metered DT data.
  The eMARC calibration fits averages, not the full spread between homes.
- **Baseline shortfalls:** these come from published ESMI averages and an assumed share
  of outages caused by supply shortfall. The minute-level ESMI data, downloadable after
  a form, would let us calibrate each location.
- **Shortfall forecast:** the forecaster shares the statistical shortfall model with the
  simulation, so its deficit forecast is well matched by construction.
- **Feeder model:** the power-flow model is a lumped, balanced feeder, and phase
  imbalance is not modelled.
- **Not modelled:** meter inrush handling is modelled only as a trip delay, and
  household behaviour under the band (switching off heavy appliances) is assumed.
- **Economics:** the economics use assumed prices with ranges. Second-life battery cost
  and degradation are the largest uncertainties.
- **Hardware:** the bench prototype is specified, built in firmware and tested in native
  code, but not assembled or measured. There is no live radio evidence and no bench
  evidence table. The 70% refusal and fail-safe relay are proven in logic, not on a
  physical pack. `docs/HARDWARE.md` lists the checks and the evidence still missing.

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
- Northwestern IPR working paper WP-26-07: https://www.ipr.northwestern.edu/documents/working-papers/2026/wp-26-07.pdf
- Inverter ownership study: https://sciforum.net/paper/30778
- Time-series foundation model benchmark: https://arxiv.org/abs/2602.10848
- Second-life EV batteries (WRI India): https://wri-india.org/perspectives/second-charge-unlocking-second-life-potential-ev-batteries
- National grid flexibility programme (RMI): https://rmi.org/insight/envisioning-a-national-grid-flexibility-programme-for-india
- Chronos-2 (Amazon): https://huggingface.co/amazon/chronos-2
- PyPSA: https://pypsa.org/
