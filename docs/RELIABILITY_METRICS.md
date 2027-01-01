# Reliability metrics

**Purpose:** define every reliability and equity metric used in the submission, show
where it is computed, and state the caveats. Reviewers should be able to compare SAANJH
with a DISCOM reliability report without re-deriving the definitions.

## 1. Reporting principles

1. **Customer-weighted, not load-weighted.** A home is one customer. A large home does
   not count more than a small home.
2. **Sustained interruptions, not momentary events.** The simulation uses 15-minute
   blocks. A block without supply is a sustained interruption. Momentary events below
   one block are not modelled.
3. **Deficit windows are separated from all-hours availability.** A system can look
   excellent over all hours because most hours have no shortfall. The headline uses
   deficit blocks only. Both numbers are reported.
4. **Essential supply is not total supply.** A home on a 500 W essential band is served
   for essential purposes even if its air-conditioner is curtailed. The metric says what
   it measures.
5. **Averages are not enough.** Every headline is accompanied by a distribution (P10,
   P90, Gini, max, median, share affected) where the data allow.
6. **Label the source.** SIMULATED, TESTED, SEEDED REPLAY or BENCH: control path in progress. A metric is
   only as good as its evidence.

## 2. Core utility metrics

Let `N` be the number of homes, `B` the number of 15-minute blocks in the period, and
`step_h = 0.25` hours.

| Metric | Definition | Unit | Repository implementation |
|---|---|---|---|
| **SAIDI** | Mean hours per home in which the home is fully disconnected: `mean(shed_blocks) * step_h` | hours/home/year | `simulation/metrics.py`, `reliability_metrics()` |
| **SAIFI** | Mean number of disconnection episodes per home: `sum(interruptions) / N` | interruptions/home/year | same |
| **CAIDI** | `SAIDI / SAIFI`; undefined when SAIFI is zero | hours/interruption | same |
| **ASAI** | Share of block-time with any supply at the meter: `(1 - sum(shed_blocks) / sum(blocks)) * 100` | % | same |
| **Supply availability** | Same as ASAI in this repository; reported separately for clarity | % | same |
| **Brownout hours** | Mean hours per home connected but held at an essential band below demand: `mean(banded_blocks) * step_h` | hours/home/year | same |
| **Unserved energy** | Demand not delivered while fully disconnected, including battery-limited backup: `sum(unserved_kwh)` | kWh/year | same |
| **Energy curtailed above the band** | Energy the home wanted but did not get because of the essential band | kWh/year | same |
| **Energy not delivered** | `unserved + curtailed` | kWh/year | same |
| **DT peak loading** | Maximum transformer loading in the period: `max(loading_pct)` | % of rating | `simulation/engine.py` ledger |
| **DT overload hours** | Blocks above the transformer rating: `overload_blocks * step_h` | hours/year | same |

### 2.1 Why SAIDI and SAIFI are "style" metrics

The simulation computes SAIDI-style and SAIFI-style indices from per-home block ledgers,
not from a utility outage-management system. They follow the standard definitions but
should be read as model outputs, not as regulatory filings. A real DISCOM would compute
them from meter events and a customer register, with planned and unplanned outages
separated.

## 3. SAANJH-specific metrics

### 3.1 Essential-supply availability

```
essential_supply_availability =
    sum over homes of ess_ok_blocks
    ---------------------------------
    sum over homes of deficit_blocks
```

A **deficit block** is a 15-minute block in which the home's grid supply is short of its
demand. An **essential-ok block** is a deficit block in which the home's essential load
was served, either from the grid within the band, from its own battery, or from the
community battery.

This is the headline metric. It answers: *when the shortfall happens, how often does the
home keep its essentials?* It is not the same as total energy served, and it is not the
same as all-hours availability.

### 3.2 Window availability

The 17:00-19:00 window is the reporting window from the brief. Two variants are reported:

* `window_essential_availability_pct`: essential-ok blocks divided by **all** blocks in
  the window, including blocks with no shortfall.
* `window_deficit_essential_availability_pct`: essential-ok blocks divided by **deficit**
  blocks in the window. This is the comparable event figure.

The first variant is close to 100% for both baseline and SAANJH because most window blocks
have no shortfall. It is useful for regulatory reporting but misleading as a treatment
effect. The second variant is the one to compare with the headline.

### 3.3 Essential household-hours preserved

```
essential_household_hours = sum(ess_ok_blocks) * 0.25
```

This is an absolute volume: how many home-hours of essential supply were preserved. It is
useful for cost-per-household-hour and for comparing DTs of different sizes.

### 3.4 Banded hours per home

```
banded_hours_per_home = mean(banded_blocks) * 0.25
```

A home is **banded** when it is connected but its demand is capped at the essential band.
This is not an outage. It is the intended service level. The metric shows how often the
band is active.

### 3.5 Reserve breach

A reserve breach is a block in which a battery's state of charge falls below the 70.0%
reserve while it is discharging. The gateway and the node both enforce the reserve, so a
breach indicates a bug or a measurement fault, not a normal operating state. The target is
zero. The replay reports zero.

### 3.6 Command and telemetry success

| Metric | Definition | Replay value |
|---|---|---|
| Telemetry success | `telemetry_received / telemetry_sent * 100` | 97.5% (1,053 / 1,080) |
| Command delivery | `commands_delivered / commands_sent * 100` | 100.0% (19 / 19) |
| Command ACK | `acks_received / commands_sent * 100` | 100.0% (19 / 19) |
| Mean command latency | Mean time from send to ACK | 150.6 ms |
| p95 command latency | 95th percentile send-to-ACK time | 231.9 ms |

Replay values are from `gateway/data/replay_summary.json` (seed 7, 2% loss): a seeded
software replay with no hardware. In replay these are seeded draws. In live mode they are measured from the radio. The two
are never mixed in one summary. See `gateway/data/replay_summary.json` and
`docs/LIMITATIONS.md`.

### 3.7 Fairness metrics

For a per-home burden vector `v` (for example, outage hours per home):

| Metric | Definition | Interpretation |
|---|---|---|
| **Gini** | `(2 * sum(i * v_sorted_i) - (n + 1) * sum(v)) / (n * sum(v))`, with `i = 1..n` | 0 = equal burden; 1 = all burden on one home |
| **Max** | Maximum burden | Worst-served home |
| **Median** | Median burden | Typical home |
| **Max / median** | `max / median`, undefined when median is zero | How many times worse the worst home is than the typical home |
| **Share affected** | Share of homes with `v > 0` | How many homes bear any burden |

The repository also reports the Gini of **total curtailment hours** (outage plus banded
hours), which captures the burden of being on a band even when not disconnected.

## 4. Worked example from committed results

Source: `simulation/results/results.json` → `annual`, 30 seeds, 365 days. The values are
not copied here, so that they cannot go stale. They are rendered into the generated
`results:annual` block of [`WRITEUP.md`](WRITEUP.md#6-reliability-results-against-a-defined-baseline)
for four policies: today's practice, per-home rotation, SAANJH without battery, and SAANJH.

| Metric | Key in `annual.scenarios.<dt>.<policy>` |
|---|---|
| Essential-supply availability (deficit blocks) | `essential_supply_availability` |
| SAIDI (hours/home/year), of which 11 kV feeder open | `outage_hours_per_home`, `feeder_open_hours_per_home` |
| Meter-trip hours/home/year | `meter_trip_hours_per_home` |
| SAIFI / SAIDI / CAIDI (IEEE 1366) | `reliability_indices` |
| Banded hours/home/year | `banded_hours_per_home` |
| Energy not served (kWh/year) | `energy_not_served_kwh` |
| DT peak loading | `dt_peak_loading_pct` (dispatch limit 90%; CEA 80% / 90%) |
| Gini of outage hours | `fairness_outage_gini` |
| Share of homes with any outage | `share_of_homes_with_outage` |

The console's `#/reports` screen shows SAIFI, SAIDI and CAIDI per LT feeder from the
exported data bundle.

### 4.1 Reading the Gini rise

The baseline Gini is near zero because rotational shedding disconnects everyone equally.
SAANJH reduces total outage hours, but the residual outages (last-resort disconnections
and meter trips) are concentrated on a smaller share of homes. When 11 kV feeder-open
events are included, those shared hours dominate, and the Gini stays near zero for every
policy. The Gini therefore rises even though the
absolute burden falls. This is a real trade-off:

* **Absolute equity:** the worst-served home is much better off in hours.
* **Relative equity:** the remaining burden is less evenly spread.

The project reports both. A regulator may prefer a different residual allocation rule; the
simulation can test it. The important point is that the project does not claim a lower
Gini when the data show a higher one.

## 5. Mapping to regulatory reporting

| Regulatory concept | SAANJH metric | Caveat |
|---|---|---|
| SAIDI / SAIFI in a state reliability regulation | `saidi_hours_per_home`, `saifi_interruptions_per_home` | Model output, not a utility filing; planned outages not separated |
| CEA Distribution Code voltage limits | `tail_voltage_v`, low-voltage minutes in `results.json` | Lumped balanced feeder; phase imbalance is a separate analysis |
| Consumer Rights Rules (reliability and grievance) | complaints, restoration time, local operator log | Pilot must collect these; the simulation does not |
| Demand-flexibility obligation | kW, kWh, response time, availability | DFPO value is a policy assumption, not an observed price |
| Energy not served | `energy_not_served_kwh` | Unserved while disconnected; band curtailment reported separately |
| AT&C loss reduction | not claimed | SAANJH is not a loss-reduction programme; any loss effect is incidental (estimate below) |

**Technical losses, estimated (added January 2027, after the submission).** The challenge brief mentions technical losses,
so we checked. SAANJH does **not** reduce them. They rise slightly, because homes receive more energy:

<!-- finale:losses:start -->
| | Today's rotation | SAANJH |
|---|---:|---:|
| Peri-urban low-income DT: transformer copper and LT line loss, kWh a year | 8,232 | 8,934 |
| Peri-urban low-income DT: same, share of energy drawn | 2.88% | 2.99% |
| Mixed urban DT: transformer copper and LT line loss, kWh a year | 7,858 | 7,984 |
| Mixed urban DT: same, share of energy drawn | 2.82% | 2.83% |
<!-- finale:losses:end -->

The estimate covers only current-related (I²R) loss in the transformer windings and the lumped LT line. It assumes 1.5 kW of
copper loss at full load, and the simplified line resistance used elsewhere probably overstates line loss. SIMULATED;
reproduce with `python -m simulation.footprint`.

## 6. Caveats

* **Simulation, not field data.** The annual results are simulated on calibrated inputs.
  The calibration fits averages, not the full spread between homes.
* **15-minute resolution.** Sub-15-minute interruptions and momentary voltage sags are
  not modelled.
* **Balanced feeder.** The annual power flow is a lumped, balanced three-phase
  equivalent. Phase imbalance is a separate single-hour analysis.
* **Behaviour is assumed.** The model assumes households accept the essential band and do
  not add unmodelled load. The pilot must test this.
* **Meter behaviour is assumed.** The essential band is assumed to survive a radio
  outage. That is a meter function, not a SAANJH function.
* **Replay is seeded.** The replay latency and packet loss are draws from configured
  values, not radio measurements.
* **Customer-weighted.** A home is one customer. A large home with an air-conditioner
  does not count more than a small home, even though its load is larger.
* **No planned-outage separation.** The model does not distinguish planned from
  unplanned outages. A utility report would.

## 7. Verification commands

```bash
# Contracts and headline consistency
python -m simulation.contracts
pytest tests/test_results_consistency.py -q

# Docs match the annual bundle
python scripts/render_results.py --check

# Replay counters and reserve
python -m gateway.service --mode replay --nodes 3 --hours 6 \
  --duration-min 45 --packet-loss 0.02
pytest tests/test_gateway_replay.py tests/test_gateway_safety.py -q

# Native reserve and protocol tests
cd firmware/rak4631_node
pio test -e native
```

## 8. Illustrative UI what-if formula

The interactive calculator in `ui/src/console/WhatIf.tsx` displays an explicit **illustrative
energy balance** (not a replacement for the 30-seed simulation):

```
E_ess           = N_homes * (band_W / 1000) * 0.5 * T_shortfall
E_gap           = 0.35 * E_ess
E_cb            = C_cb * 0.80 * 0.85
E_inv           = round(N_homes * 0.09 * adoption) * (1.8 * 0.30 * 0.80)
E_unserved      = max(0, E_gap - (E_cb + E_inv))
Served_fraction = (E_ess - E_unserved) / E_ess
```

Here `0.5` is the evening coincidence factor, `0.35` is the shortfall depth midpoint, `0.80`
and `0.85` are the community battery usable DoD and round-trip efficiency, and
`1.8 * 0.30 * 0.80` kWh is the energy available per enrolled household inverter above the
70.0% reserve. For full annual figures, always quote `simulation/results/results.json` and
`simulation/results/low_income.json`.

## 9. Related documents

* `docs/EVIDENCE_INDEX.md` - claim-to-file map.
* `docs/LIMITATIONS.md` - what the metrics do not prove.
* `docs/EQUITY.md` - the equity interpretation.
* `docs/METHODOLOGY.md` - modelling rationale.
* `simulation/metrics.py` - the implementation.
* `simulation/results/results.json` - the annual bundle.
* `gateway/data/replay_summary.json` - the seeded replay.
