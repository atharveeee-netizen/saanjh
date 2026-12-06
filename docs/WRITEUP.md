# SAANJH: essential supply for everyone on the transformer

Schneider Electric Yuva Yodha 2026 · Track: Grid Reliability & Renewable Intermittency

<!-- results:headline:start -->
**Precondition: these results hold only if the DISCOM allocates a supply shortfall per transformer, keeping the 11 kV feeder on (regime A), instead of opening whole 11 kV feeders as is common today.** Essential supply kept during shortfall time (LT-feeder rotation → per-home rotation → SAANJH without its battery → SAANJH): peri-urban low-income DT 59% → 71% → 75% → 98%; mixed urban DT 62% → 74% → 81% → 99.6%. The community battery gives the largest share of the gain (22.5 of 38.5 points and 18.5 of 37.4 points). Under 11 kV feeder opening, today's practice, SAANJH adds +0.0 points on both DTs. Shortfall outages only; fault outages excluded. Mean of 30 runs; SIMULATED. Detail below.
<!-- results:headline:end -->

<!-- results:headline_detail:start -->
Under DT-level allocation (regime A), on the simulated peri-urban low-income DT (250 homes), essential supply was kept during 59% of shortfall time with today's LT-feeder rotation, 71% with per-home rotation at the same smart-meter granularity SAANJH uses, 75% with SAANJH without its community battery and 98% with SAANJH (100 kWh battery): most of the gain comes from the community battery (+22.5 points, against +4.5 from coordination and +11.4 from granularity). Time off supply was 271 → 195 → 165 → 14.2 hours per home per year, counting smart-meter load-limit trips and lockouts as outage (4.17 h of SAANJH's figure; 2.0 trips per affected home per event). With the right-sized 75 kWh battery used in the economics, availability is 96% (30 seeds). Under 11 kV feeder opening (today's practice, every shortfall event) SAANJH adds +0.0 points (9% → 9%): the band cannot act and the battery is locked out when the feeder is dead; homes with their own inverters ride through under every policy, so that is not a SAANJH gain. Economics (base case 75 kWh / 30 kW new LFP, DISCOM-owned, without DFPO since Uttar Pradesh has none): 10-year NPV −Rs 22,07,336, never pays back; each extra kWh served from the grid costs the DISCOM Rs 3.5, so the case is societal: it breaks even at a blended value of lost load of Rs 36/kWh.

Under DT-level allocation (regime A), on the simulated mixed urban DT (200 homes), essential supply was kept during 62% of shortfall time with today's LT-feeder rotation, 74% with per-home rotation at the same smart-meter granularity SAANJH uses, 81% with SAANJH without its community battery and 99.6% with SAANJH (100 kWh battery): most of the gain comes from the community battery (+18.5 points, against +7.4 from coordination and +11.5 from granularity). Time off supply was 67 → 46 → 33 → 0.7 hours per home per year, counting smart-meter load-limit trips and lockouts as outage (0.31 h of SAANJH's figure; 1.6 trips per affected home per event). With the right-sized 50 kWh battery used in the economics, availability is 96% (30 seeds). Under 11 kV feeder opening (today's practice, every shortfall event) SAANJH adds +0.0 points (16% → 16%): the band cannot act and the battery is locked out when the feeder is dead; homes with their own inverters ride through under every policy, so that is not a SAANJH gain. Economics (base case 50 kWh / 20 kW new LFP, DISCOM-owned, without DFPO since Uttar Pradesh has none): 10-year NPV −Rs 17,15,734, never pays back; each extra kWh served from the grid costs the DISCOM Rs 3.5, so the case is societal: it breaks even at a blended value of lost load of Rs 119/kWh.

All outage hours are shortfall outages only: fault outages are excluded (the model attributes deficit_share = 50% of ESMI outage minutes to supply shortfall). Mean of 30 Monte Carlo runs (feeder-opening regime: 10); SIMULATED on inputs calibrated to real data.
<!-- results:headline_detail:end -->

Every result number in this document is produced by code in this repository and
rendered from `simulation/results/results.json` into the generated blocks. Each input is
labelled REAL DATA, CALIBRATED TO REAL DATA or SIMULATED (see
[`DATA_SOURCES.md`](DATA_SOURCES.md)). The annual results are simulated.

The node firmware and the gateway are built and unit-tested. A one-board bench
demonstrator runs the production protocol and safety logic on a RAK4631 over USB. It
passes in loopback on the host but has not yet been run on the board. The control-path
bench (radio link, battery, relay, current sensor) is in progress. The gateway evidence in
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
| 11 kV feeder opening | Regime B: every shortfall event opens the whole 11 kV feeder (share 1.0); the DT is dead and the battery is locked out (anti-islanding). Intermediate shares are a sensitivity row | ASSUMPTION, varied in sensitivity |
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

**Peri-urban low-income DT**: 250 homes on a 100 kVA DT (segment mix Low-income 70%, Middle 25%, Affluent 5%). The LT-feeder baseline is calibrated to ESMI 'other municipal' locations: 27 shortfall outage minutes per evening (target 26.5), 39 per day (target 45.0). Regime: **DT-level allocation**: the DISCOM keeps the 11 kV feeder on and trims supply per transformer (feeder-open share 0%). These results hold only under that operating procedure; today's 11 kV feeder opening is shown below the table.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 59% (58%–60%) | 71% (70%–72%) | 75% (74%–77%) | 98% (97%–98%) |
| Outage hours per home per year (off supply incl. meter trips and lockouts, shortfall only) | 271.4 (257.8–289.3) | 194.8 (185.7–205.8) | 165.0 (156.0–175.8) | 14.2 (10.4–19.2) |
| …of which 11 kV feeder open (same for every policy) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) |
| …of which disconnected at the DT | 271.4 (257.8–289.3) | 194.8 (185.7–205.8) | 119.7 (112.0–128.2) | 10.0 (6.7–13.6) |
| …of which smart-meter load-limit trips and lockouts | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 45.38 (39.72–51.06) | 4.17 (2.79–6.12) |
| Meter trips per affected home per event | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 1.96 (1.91–2.00) | 1.99 (1.88–2.07) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 7.5 (6.3–9.1) | 1.0 (0.7–1.5) |
| Energy not served (kWh/year) | 12,820 (12,192–13,911) | 9,408 (8,961–10,138) | 9,031 (8,282–9,721) | 806 (572–1,106) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 512 (442–585) | 57 (40–74) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 87% | 86% | 87% | 89% |
| Minimum tail-end voltage, simplified model (V) | 220 | 220 | 220 | 219 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.01 | 0.10 | 0.13 |
| SAIFI / SAIDI per home per year (one interruption per spell off supply; SAIDI = outage hours × 60) | 320.9 / 16,282 | 233.9 / 11,689 | 247.8 / 9,903 | 26.0 / 852 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 56% | 69% | 75% | 98% |
| Middle | 65% | 75% | 76% | 98% |
| Affluent | 78% | 84% | 79% | 98% |

Right-sized battery (economics base case): SAANJH with a 75 kWh / 30 kW battery, rerun on the same 30 seeds: availability 96% (95%–96%), outage 29.3 (23.8–34.9) h per home (of which meter trips and lockouts 9.07 (6.49–12.41) h).

Regime **11 kV feeder opening (today's practice)**: every shortfall event opens the whole 11 kV feeder (feeder-open share 1.0), so the DT has no supply, the band cannot act and the community battery is locked out. SAANJH adds nothing (+0): homes with their own inverter keep essential supply under every policy. Mean of 10 seeds.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 9% (7%–11%) | 9% (7%–11%) | 9% (7%–11%) | 9% (7%–11%) |
| Outage hours per home per year (shortfall only) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) | 248.7 (238.0–263.2) |
| Energy not served (kWh/year) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) | 12,115 (11,679–12,757) |

Household-hours of essential supply preserved per year: 58,511 against the LT-feeder baseline, 41,159 against per-home rotation. Flexibility delivered per year: 1.4 MWh of demand flexibility (inverter relays 1.3 MWh, essential band 0.06 MWh, appliances 0.03 MWh) plus 7.9 MWh from the community battery (86 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 35.8 per year.

**Mixed urban DT**: 200 homes on a 100 kVA DT (segment mix Low-income 40%, Middle 45%, Affluent 15%). The LT-feeder baseline is calibrated to ESMI 'megacity' locations: 6 shortfall outage minutes per evening (target 6.0), 11 per day (target 10.5). Regime: **DT-level allocation**: the DISCOM keeps the 11 kV feeder on and trims supply per transformer (feeder-open share 0%). These results hold only under that operating procedure; today's 11 kV feeder opening is shown below the table.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 62% (60%–63%) | 74% (72%–75%) | 81% (79%–83%) | 99.6% (99.3%–99.9%) |
| Outage hours per home per year (off supply incl. meter trips and lockouts, shortfall only) | 66.6 (61.1–75.2) | 46.3 (42.9–50.8) | 33.3 (28.9–36.6) | 0.7 (0.1–1.2) |
| …of which 11 kV feeder open (same for every policy) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) |
| …of which disconnected at the DT | 66.6 (61.1–75.2) | 46.3 (42.9–50.8) | 19.0 (15.7–23.4) | 0.4 (0.1–0.8) |
| …of which smart-meter load-limit trips and lockouts | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 14.33 (12.68–16.13) | 0.31 (0.01–0.62) |
| Meter trips per affected home per event | 0.00 (0.00–0.00) | 0.00 (0.00–0.00) | 1.84 (1.76–1.91) | 1.64 (1.24–2.08) |
| Hours on essential band per home per year | 0.0 (0.0–0.0) | 0.0 (0.0–0.0) | 3.5 (3.0–4.2) | 0.1 (0.0–0.3) |
| Energy not served (kWh/year) | 2,757 (2,523–3,006) | 1,992 (1,825–2,136) | 1,742 (1,582–1,896) | 47 (4–83) |
| Energy curtailed above the band (kWh/year) | 0 (0–0) | 0 (0–0) | 229 (189–269) | 7 (0–16) |
| DT peak loading (dispatch limit 90%; CEA: monitor above 80%, augment above 90%) | 83% | 82% | 83% | 88% |
| Minimum tail-end voltage, simplified model (V) | 220 | 220 | 220 | 220 |
| Fairness of outage hours across homes (Gini, 0 = equal) | 0.00 | 0.02 | 0.17 | 0.45 |
| SAIFI / SAIDI per home per year (one interruption per spell off supply; SAIDI = outage hours × 60) | 79.3 / 3,996 | 56.4 / 2,778 | 58.9 / 1,999 | 2.0 / 43 |

| Essential-supply availability by segment | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Low-income | 55% | 69% | 81% | 99.7% |
| Middle | 63% | 74% | 81% | 99.6% |
| Affluent | 78% | 85% | 82% | 99.6% |

Right-sized battery (economics base case): SAANJH with a 50 kWh / 20 kW battery, rerun on the same 30 seeds: availability 96% (95%–98%), outage 6.6 (4.3–8.0) h per home (of which meter trips and lockouts 3.31 (2.29–4.56) h).

Regime **11 kV feeder opening (today's practice)**: every shortfall event opens the whole 11 kV feeder (feeder-open share 1.0), so the DT has no supply, the band cannot act and the community battery is locked out. SAANJH adds nothing (+0): homes with their own inverter keep essential supply under every policy. Mean of 10 seeds.

| Metric | Today's practice (LT-feeder rotation) | Per-home rotation | SAANJH, no battery | SAANJH |
|---|---:|---:|---:|---:|
| Essential-supply availability in shortfall windows | 16% (14%–19%) | 16% (14%–19%) | 16% (14%–19%) | 16% (14%–19%) |
| Outage hours per home per year (shortfall only) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) | 58.0 (51.9–63.4) |
| Energy not served (kWh/year) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) | 2,484 (2,112–2,792) |

Household-hours of essential supply preserved per year: 10,935 against the LT-feeder baseline, 7,569 against per-home rotation. Flexibility delivered per year: 0.5 MWh of demand flexibility (inverter relays 0.5 MWh, essential band 0.01 MWh, appliances 0.02 MWh) plus 1.6 MWh from the community battery (18 equivalent full cycles). Extra cycles on household inverter batteries (average over homes with an inverter): 9.3 per year.
<!-- results:annual:end -->

![Essential-supply availability by segment](figures/availability_by_segment.svg)

![A shortfall evening on the peri-urban DT](figures/event_day_peri_urban_low_income.svg)

![The Streamlit console rendering the committed reliability bundle](figures/streamlit_reliability.png)

### Sensitivity

<!-- results:sensitivity:start -->
*SIMULATED. Each row changes one input; mean of 10 seeds. Base: DT-level allocation (no 11 kV feeder opening); the feeder-open share row 1.0 is today's practice. Availability = essential-supply availability in shortfall windows. Inputs that cannot change the LT-feeder baseline reuse its main runs.*

| Input | Value | Peri-urban low-income DT: baseline / SAANJH availability, SAANJH outage h, trips per affected home per event | Mixed urban DT: baseline / SAANJH availability, SAANJH outage h, trips per affected home per event |
|---|---|---:|---:|
| Essential band floor (W) | 300 | 59% / 98%, 15.3 h, 1.9 trips/event | 62% / 99.6%, 0.6 h, 1.6 trips/event |
| Essential band floor (W) | 500 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Essential band floor (W) | 1000 | 59% / 98%, 14.5 h, 1.8 trips/event | 62% / 99.7%, 0.5 h, 1.4 trips/event |
| Community battery (kWh) | 0 | 59% / 75%, 164.0 h, 1.9 trips/event | 62% / 81%, 32.7 h, 1.8 trips/event |
| Community battery (kWh) | 25 | 59% / 86%, 96.2 h, 1.9 trips/event | 62% / 92%, 14.6 h, 1.7 trips/event |
| Community battery (kWh) | 50 | 59% / 92%, 55.2 h, 1.9 trips/event | 62% / 96%, 6.4 h, 1.8 trips/event |
| Community battery (kWh) | 75 | 59% / 96%, 29.8 h, 2.0 trips/event | 62% / 99%, 2.3 h, 1.8 trips/event |
| Community battery (kWh) | 100 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Community battery (kWh) | 200 | 59% / 99.9%, 0.5 h, 0.7 trips/event | 62% / 100.0%, 0.0 h, 0.0 trips/event |
| Inverter owners enrolled | 0.0 | 59% / 97%, 19.0 h, 2.0 trips/event | 62% / 99.3%, 1.3 h, 1.9 trips/event |
| Inverter owners enrolled | 0.6 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Inverter owners enrolled | 1.0 | 59% / 98%, 11.9 h, 1.9 trips/event | 62% / 99.8%, 0.3 h, 1.4 trips/event |
| Segment mix | base | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Segment mix | more affluent | 61% / 98%, 18.1 h, 2.0 trips/event | 65% / 99.4%, 1.2 h, 1.9 trips/event |
| Share of outages caused by shortfall | 0.3 | 60% / 99%, 5.6 h, 2.0 trips/event | 62% / 99.6%, 0.5 h, 1.3 trips/event |
| Share of outages caused by shortfall | 0.5 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Share of outages caused by shortfall | 0.7 | 59% / 97%, 29.3 h, 2.0 trips/event | 62% / 99.6%, 1.0 h, 1.8 trips/event |
| Shortfall depth | 15-45% | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Shortfall depth | 25-60% | 46% / 94%, 30.5 h, 2.0 trips/event | 50% / 97%, 3.3 h, 2.0 trips/event |
| Share of shortfall events that open the 11 kV feeder | 0.0 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Share of shortfall events that open the 11 kV feeder | 0.25 | 47% / 76%, 123.1 h, 1.9 trips/event | 51% / 79%, 25.1 h, 1.1 trips/event |
| Share of shortfall events that open the 11 kV feeder | 0.5 | 35% / 54%, 182.5 h, 1.9 trips/event | 41% / 62%, 41.4 h, 0.7 trips/event |
| Share of shortfall events that open the 11 kV feeder | 0.75 | 23% / 33%, 221.3 h, 1.4 trips/event | 30% / 40%, 52.4 h, 0.3 trips/event |
| Share of shortfall events that open the 11 kV feeder | 1.0 | 9% / 9%, 248.7 h, 0.0 trips/event | 16% / 16%, 58.0 h, 0.0 trips/event |
| Meter-trip peak-to-average factor (median) | 1.1 | 59% / 98%, 14.2 h, 1.5 trips/event | 62% / 99.7%, 0.5 h, 1.0 trips/event |
| Meter-trip peak-to-average factor (median) | 1.25 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Meter-trip peak-to-average factor (median) | 1.5 | 59% / 98%, 14.2 h, 2.3 trips/event | 62% / 99.7%, 0.6 h, 1.9 trips/event |
| Homes' self-limiting share of the band [ASSUMPTION] | 0.6 | 59% / 98%, 14.2 h, 1.6 trips/event | 62% / 99.7%, 0.5 h, 1.2 trips/event |
| Homes' self-limiting share of the band [ASSUMPTION] | 0.8 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Homes' self-limiting share of the band [ASSUMPTION] | 0.9 | 59% / 98%, 13.8 h, 2.1 trips/event | 62% / 99.7%, 0.5 h, 1.7 trips/event |
| Meter lockout after N trips in one event [ASSUMPTION] | 1 | 59% / 98%, 13.9 h, 0.9 trips/event | 62% / 99.7%, 0.5 h, 0.8 trips/event |
| Meter lockout after N trips in one event [ASSUMPTION] | 3 | 59% / 98%, 14.1 h, 2.0 trips/event | 62% / 99.7%, 0.5 h, 1.5 trips/event |
| Meter lockout after N trips in one event [ASSUMPTION] | 5 | 59% / 98%, 14.9 h, 2.6 trips/event | 62% / 99.7%, 0.6 h, 1.8 trips/event |

Essential-supply availability by share of feeder-open events, all four policies (LT-feeder → per-home → SAANJH no battery → SAANJH):

| Feeder-open share | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| 0.0 | 59% → 71% → 75% → 98% | 62% → 74% → 81% → 99.7% |
| 0.25 | 47% → 55% → 59% → 76% | 51% → 59% → 65% → 79% |
| 0.5 | 35% → 40% → 43% → 54% | 41% → 48% → 52% → 62% |
| 0.75 | 23% → 26% → 27% → 33% | 30% → 33% → 35% → 40% |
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
| Seasonal naive | 91% | 9% | 12.6 | 4.6 |
| XGBoost quantile | 90% | 10% | 9.1 | 4.6 |
| Chronos-2 (zero-shot) | 90% | 10% | 10.7 | 4.6 |
<!-- results:forecast_accuracy:end -->

The forecast is worth what it changes. The decision it drives is how much battery
energy to keep back for deficits while using the rest to shave the evening peak, the
dearest Time-of-Day block:

<!-- results:forecast_decision:start -->
*SIMULATED. Year-long SAANJH runs, mean of 5 seeds. The community battery shaves the 18:00–22:00 peak but keeps a deficit reserve set by each policy.*

| Reserve policy | Peri-urban low-income DT: availability / outage h / peak shaved (MWh) | Mixed urban DT: availability / outage h / peak shaved (MWh) |
|---|---:|---:|
| full reserve (no peak shaving) | 98.1% / 12.5 h / 0.0 | 99.9% / 0.3 h / 0.0 |
| fixed 25% reserve (no forecast) | 93.9% / 41.6 h / 15.3 | 97.3% / 4.8 h / 18.2 |
| fixed 50% reserve (no forecast) | 96.3% / 25.2 h / 9.3 | 99.1% / 1.6 h / 11.3 |
| fixed 75% reserve (no forecast) | 97.6% / 16.0 h / 3.6 | 99.7% / 0.5 h / 4.6 |
| Seasonal naive P90 reserve | 98.0% / 13.3 h / 3.0 | 96.5% / 6.1 h / 17.9 |
| Seasonal naive P97 reserve | 98.1% / 12.6 h / 0.9 | 99.5% / 1.0 h / 7.9 |
| Seasonal naive P99.5 reserve | 98.1% / 12.6 h / 0.2 | 99.8% / 0.3 h / 1.8 |
| XGBoost quantile P90 reserve | 97.8% / 15.1 h / 4.1 | 95.6% / 7.7 h / 19.2 |
| XGBoost quantile P97 reserve | 98.1% / 12.8 h / 1.3 | 99.2% / 1.4 h / 9.4 |
| XGBoost quantile P99.5 reserve | 98.1% / 12.5 h / 0.2 | 99.8% / 0.3 h / 2.5 |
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
*Computed by simulation/economics_engine.py from config/economics.yaml (base case) and the year-long results under DT-level allocation (the regime in which SAANJH can work; the NPV under today's 11 kV feeder opening is the last row). Per DT, DISCOM-owned. **Base case: a right-sized new LFP battery** (Peri-urban low-income DT 75 kWh / 30 kW new LFP, Mixed urban DT 50 kWh / 20 kW new LFP: the smallest simulated size that keeps essential supply at or above 95%), availability from a rerun of that size on every headline seed. **Primary figures exclude the DFPO credit**: Uttar Pradesh, the modelled state, has no Demand Flexibility Portfolio Obligation; the with-DFPO figures are secondary. Payback counts every replacement (pack only; the PCS at the end of its own life); NPV credits the remaining value of anything bought inside the 10 years.*

| | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Base-case battery | 75 kWh / 30 kW new LFP | 50 kWh / 20 kW new LFP |
| Essential-supply availability with that battery | 96% | 96% |
| Up-front cost (community battery + edge + enrolment) | Rs 14,34,132 | Rs 11,54,970 |
| …of which community battery (pack / PCS / enclosure and civil) | Rs 13,07,500 (Rs 6,67,500 / Rs 2,40,000 / Rs 4,00,000) | Rs 10,05,000 (Rs 4,45,000 / Rs 1,60,000 / Rs 4,00,000) |
| Annual DISCOM benefits without DFPO | Rs 72,522 | Rs 15,447 |
| Annual operating cost | Rs 2,22,907 | Rs 1,28,094 |
| …evening power bought for the extra energy served | Rs 40,492 | Rs 10,513 |
| …compensation to homes capped at the band or tripped [ASSUMPTION rate] | Rs 30,404 | Rs 10,060 |
| …local operator fee [ASSUMPTION Rs 4,500/month] | Rs 54,000 | Rs 54,000 |
| **DISCOM NPV over 10 years, without DFPO (primary)** | **−Rs 22,07,336** | **−Rs 17,15,734** |
| **Payback without DFPO, incl. replacement (primary)** | **does not pay back** | **does not pay back** |
| DISCOM NPV with a DFPO credit (secondary; states with a DFPO) | −Rs 17,64,927 | −Rs 14,20,795 |
| Payback with DFPO | does not pay back | does not pay back |
| Pack replaced every | 12.0 years | 12.0 years |
| DISCOM margin per extra kWh served from the grid in the evening | −Rs 3.5 (tariff Rs 6.5 − purchase Rs 10.0) | −Rs 3.5 (tariff Rs 6.5 − purchase Rs 10.0) |
| Up-front cost to a low-income household | Rs 0 | Rs 0 |
| Net cost per home per month if spread across the DT (no DFPO) | Rs 116 | Rs 112 |
| Cost per household-hour of essential supply preserved | Rs 8 | Rs 29 |
| Same hour from a home inverter the family buys itself | Rs 19 | Rs 77 |
| Up-front cost per kW of flexibility (utility BESS benchmark) | Rs 47,804 (Rs 16,000) | Rs 57,748 (Rs 16,000) |
| Payment to an inverter home per kWh lent (wear + charging loss) | Rs 20.6 (Rs 15.5 + Rs 1.6) | Rs 20.6 (Rs 15.5 + Rs 1.6) |
| Compensation per capped or tripped home per month [ASSUMPTION rates] | Rs 17 | Rs 6 |
| Unserved energy avoided per year (kWh) | 11,157 | 2,376 |
| Societal value of lost load avoided per year at the segment VoLL assumptions (not DISCOM cash) | Rs 3,59,665 | Rs 93,424 |
| **Blended VoLL at which the societal NPV is zero (break-even)** | **Rs 36/kWh** (assumed blended VoLL Rs 32/kWh) | **Rs 119/kWh** (assumed blended VoLL Rs 39/kWh) |
| NPV without DFPO with slab tariffs instead of a flat Rs 6.5 [ASSUMPTION slabs] | −Rs 22,60,324 (marginal tariff Rs 5.73) | −Rs 17,23,861 (marginal tariff Rs 5.94) |
| DISCOM NPV under 11 kV feeder opening, today's practice (no DFPO credit: the battery is locked out in every shortfall event) | −Rs 18,77,276 | −Rs 15,88,271 |

Under feeder opening the NPV is no worse than under DT-level allocation only because SAANJH then serves no extra energy, so it loses nothing on the tariff gap; it also removes no outage minutes (+0 availability), so there is no societal benefit to set against the cost.

**The case is societal, not commercial.** Each extra kWh served from the grid in the evening is bought at Rs 10.0 and sold at Rs 6.5: it LOWERS DISCOM cash by Rs 3.5. A kWh from the community battery earns Rs 2.4 over its solar-hours charging cost, which does not pay for the battery. The case for SAANJH is societal (value of lost load), not commercial. SAANJH therefore never pays back to the DISCOM on energy sales; it is worth doing where the value of the outage minutes it removes (VoLL) exceeds the break-even above.

**Battery options** (same simulation; primary NPV without DFPO, with-DFPO NPV in brackets):

| Option | Peri-urban low-income DT | Mixed urban DT |
|---|---:|---:|
| Right-sized new LFP pack (base case) | 75 kWh / 30 kW: capex Rs 14,34,132, NPV −Rs 22,07,336 (−Rs 17,64,927), payback does not pay back, availability 96% | 50 kWh / 20 kW: capex Rs 11,54,970, NPV −Rs 17,15,734 (−Rs 14,20,795), payback does not pay back, availability 96% |
| New LFP pack, 100 kWh (simulated size) | 100 kWh / 40 kW: capex Rs 17,36,632, NPV −Rs 24,23,128 (−Rs 18,33,250), payback does not pay back, availability 98% | 100 kWh / 40 kW: capex Rs 17,59,970, NPV −Rs 22,99,513 (−Rs 17,09,634), payback does not pay back, availability 99.6% |
| Second-life EV pack, 100 kWh | 100 kWh / 40 kW: capex Rs 15,30,632, NPV −Rs 23,70,309 (−Rs 17,80,430), payback does not pay back, availability 98% | 100 kWh / 40 kW: capex Rs 15,53,970, NPV −Rs 22,46,693 (−Rs 16,56,815), payback does not pay back, availability 99.6% |

Right-sizing rule: smallest simulated size with SAANJH availability >= 95% under DT-level allocation (feeder-open share 0) in the sensitivity sweep; the chosen size was then rerun on every headline seed (Peri-urban low-income DT: right-sized rerun on all 30 headline seeds (annual.right_sized); Mixed urban DT: right-sized rerun on all 30 headline seeds (annual.right_sized)). The availability simulation in the results tables keeps the 100 kWh pack.

Peri-urban low-income DT: if the 100 kWh new LFP battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (XGBoost quantile P90 reserve), its NPV without DFPO becomes −Rs 22,74,576 (with DFPO −Rs 16,84,698).

Mixed urban DT: if the 100 kWh new LFP battery also shaves the evening peak, using the reserve policy that shaves most while keeping availability within 0.5 points of a fully reserved battery (Seasonal naive P97 reserve), its NPV without DFPO becomes −Rs 20,13,314 (with DFPO −Rs 14,23,436).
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
- `#/fleet`: the transformer list, and the SLDC/ALDC instruction intake that splits a MW cut into per-DT caps, with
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
review. 93 Playwright tests, including axe accessibility checks, cover the console.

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
- command expiry, a power limit, or 180 s without an authenticated gateway frame.

The node refuses to discharge at or below **70.0% estimated SoC** (OCV + coulomb
counting), and the gateway independently refuses to send such a command. The opt-out is
stored in flash.

**Radio and protocol (v2).** LoRa point-to-point at 865.0625 MHz, SF9, 125 kHz, 14 dBm.
Frames are header | payload | 4-byte HMAC-SHA256 MAC | CRC-16:
- telemetry 23 B, every 60 s;
- command 21 B;
- ACK 18 B.

Commands carry a sequence number checked against an anti-replay window. Replays are
refused with `ACK_REFUSED_REPLAY`. Golden frames are byte-identical in Python and C++.
India's 865–868 MHz exemption (G.S.R. 853(E), 2021) sets a power limit and a duty
cycle. At 14 dBm with no adaptive power control, the node and the gateway are each
held to ≤ 1% airtime (planned to 0.9%): telemetry every 60 s, gateway keepalives every
45 s (62 s with three active nodes), at most four discharging nodes per gateway, and a
node heartbeat timeout of 180 s. See [`HARDWARE.md`](HARDWARE.md).

**Gateway.** A Raspberry Pi CM4 with an SX1262 HAT, or a second RAK4631 as a USB bridge,
runs the Python service:
- applies the reserve and opt-out rules;
- records telemetry and commands to CSV and SQLite;
- sends cancels and returns nodes to grid on a crash or SIGTERM;
- refuses to run live without a network key (`SAANJH_LORA_KEY`) unless `--insecure-dev`.

`--mode replay` drives the same packet path with a Python node model. It is a seeded
software replay with no hardware.

**What is verified.**
- **Firmware.** The node images and the `bench1` image build. 95 native C++ tests pass:
  CRC and golden frames, SHA-256 and HMAC vectors, anti-replay, the 70.0% boundary,
  opt-out, expiry, heartbeat, power limit, plausibility, coulomb counting, OCV and the
  battery-temperature interlock.
- **Seeded software replay.** A six-hour, three-node replay (seed 7, 2% loss) receives
  1,053 of 1,080 telemetry frames (97.5%). All 19 commands are delivered and
  acknowledged; 18 are accepted and 1 is refused (node 102 had just opted out). The mean
  latency is 150.6 ms (p95 231.9 ms). The minimum SoC is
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
  not yet been run on the board, and the control-path bench is in progress. The 70% refusal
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
