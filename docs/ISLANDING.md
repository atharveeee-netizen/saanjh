# Phase 2: keeping the transformer alive when the 11 kV feeder is opened

**Status:** simulation study, added in January 2027, **after** the December 2026 submission. It is not part of the
submitted results, which stay as they were. Nothing here has been built or tested on hardware.

## The question

The submitted results say it plainly: when the substation opens the whole 11 kV feeder, which is today's usual way
to shed load, SAANJH adds nothing. The battery has to lock out, so that it cannot energise a line that crews believe
is dead. What if the transformer could first be cut off from that dead line, and then run on its own battery?

<!-- finale:islanding_headline:start -->
With every shortfall delivered as an 11 kV feeder opening, and a 100 kWh / 40 kW battery (SIMULATED, mean of 10 seeds): Peri-urban low-income DT: 9% with the battery locked out, 56% as an island; Mixed urban DT: 16% with the battery locked out, 68% as an island.
<!-- finale:islanding_headline:end -->

So islanding turns "no help" into "partial help". It does not match the result with the feeder kept on, because the
battery must then carry the whole load instead of only the gap.

## How it would work

1. The DISCOM opens the 11 kV feeder for load shedding and says so through the console. A fault or maintenance outage
   never starts an island.
2. An interlocked isolator between the transformer and the LT busbar opens. The 11 kV side stays dead and visibly
   isolated, and can be padlocked.
3. A grid-forming battery inverter picks up the LT busbar. A battery that can only follow the grid cannot do this.
4. Homes are held at the 500 W essential band. If the battery still cannot carry everyone, homes take turns.
5. When the feeder returns, supply is broken briefly, the isolator closes, and the battery goes back to normal duty.

The DISCOM still gets its full load relief, because the island draws nothing from the grid. The battery recharges later.

## Results

<!-- finale:islanding_table:start -->
**Peri-urban low-income DT**, 10 seeds (P10 to P90 in brackets):

| Case | Essential supply kept in shortfall time | Hours without supply per home per year | Interruptions per home per year |
|---|---:|---:|---:|
| Battery locked out (as submitted) | 8.9% (7.1 to 10.8) | 249 | 122 |
| Islanding, 75 kWh / 30 kW | 44.5% (43.4 to 45.9) | 151 | 215 |
| Islanding, 100 kWh / 40 kW | 55.7% (54.1 to 57.3) | 121 | 205 |
| Islanding, 100 kWh / 60 kW | 58.7% (56.8 to 60.6) | 112 | 201 |
| Islanding, 150 kWh / 60 kW | 73.0% (71.1 to 74.7) | 74 | 187 |
| Islanding, 100 kWh / 40 kW, 250 W band | 50.8% (48.7 to 52.2) | 133 | 307 |
| Half the events open the feeder, battery locked out | 54.4% (50.0 to 58.7) | 182 | 92 |
| Half the events open the feeder, islanding, 100 kWh / 40 kW | 77.0% (74.9 to 78.6) | 92 | 156 |

**Mixed urban DT**, 10 seeds (P10 to P90 in brackets):

| Case | Essential supply kept in shortfall time | Hours without supply per home per year | Interruptions per home per year |
|---|---:|---:|---:|
| Battery locked out (as submitted) | 16.4% (14.0 to 19.0) | 58 | 30 |
| Islanding, 75 kWh / 30 kW | 56.5% (52.0 to 61.7) | 30 | 51 |
| Islanding, 100 kWh / 40 kW | 67.8% (61.4 to 73.9) | 22 | 48 |
| Islanding, 100 kWh / 60 kW | 70.9% (64.0 to 78.7) | 20 | 48 |
| Islanding, 150 kWh / 60 kW | 81.0% (75.7 to 84.2) | 13 | 46 |
| Islanding, 100 kWh / 40 kW, 250 W band | 55.2% (51.5 to 59.2) | 30 | 76 |
| Half the events open the feeder, battery locked out | 61.6% (53.5 to 69.6) | 41 | 22 |
| Half the events open the feeder, islanding, 100 kWh / 40 kW | 84.9% (79.9 to 88.2) | 16 | 35 |
<!-- finale:islanding_table:end -->

**Read the last column too.** An island that runs out of power rotates homes, so people see more interruptions, each
one shorter. Total time without supply falls while the number of interruptions rises. We report both.

**What moves the result.** Battery energy matters most: 150 kWh does better than adding power to 100 kWh. A tighter 250 W
band does worse, because homes go over it and their meters keep tripping.

## Cost

<!-- finale:islanding_cost:start -->
| DT and battery | Up-front cost, battery and islanding kit | Cost per household-hour kept | Same, kit at its low and high cost |
|---|---:|---:|---:|
| Peri-urban low-income DT, 75 kWh / 30 kW | Rs 1,634,132 | Rs 17 | Rs 17 to Rs 18 |
| Peri-urban low-income DT, 100 kWh / 40 kW | Rs 1,936,632 | Rs 15 | Rs 15 to Rs 16 |
| Peri-urban low-income DT, 100 kWh / 60 kW | Rs 2,096,632 | Rs 16 | Rs 15 to Rs 16 |
| Peri-urban low-income DT, 150 kWh / 60 kW | Rs 2,541,632 | Rs 14 | Rs 14 to Rs 15 |
| Peri-urban low-income DT, 100 kWh / 40 kW, 250 W band | Rs 1,936,632 | Rs 25 | Rs 25 to Rs 26 |
| Mixed urban DT, 75 kWh / 30 kW | Rs 1,657,470 | Rs 74 | Rs 72 to Rs 80 |
| Mixed urban DT, 100 kWh / 40 kW | Rs 1,959,970 | Rs 67 | Rs 65 to Rs 72 |
| Mixed urban DT, 100 kWh / 60 kW | Rs 2,119,970 | Rs 68 | Rs 66 to Rs 72 |
| Mixed urban DT, 150 kWh / 60 kW | Rs 2,564,970 | Rs 68 | Rs 66 to Rs 71 |
| Mixed urban DT, 100 kWh / 40 kW, 250 W band | Rs 1,959,970 | Rs 98 | Rs 95 to Rs 104 |

Kit cost is an assumption: Rs 100,000 / Rs 200,000 / Rs 400,000 (low / base / high). For comparison, an hour from a home inverter costs Rs 19 (peri-urban) and Rs 77 (mixed urban) in the submitted economics. Homes lose supply for a similar number of hours under both regimes, so the comparison is fair but approximate.
<!-- finale:islanding_cost:end -->

## What the model assumes

| Assumption | Value | Why |
|---|---|---|
| Every shortfall opens the feeder | share 1.0 (two cases use 0.5) | The worst case for SAANJH, and the same as regime B in the submission |
| Dark time per changeover | 2 minutes, twice per event, counted as outage for homes without an inverter | Break-before-make. No field data |
| Inverter power kept free | 10% | Motor starting and phase imbalance. The model itself is balanced |
| Rooftop solar during the island | off | Conservative: avoids the battery having to absorb a surplus |
| Battery round trip, temperature limits and reserve | as in the submission | Same battery model |
| Smart-meter bands during the island | work as in the submission | The head-end must reach the meters, or the band must already be stored in them. **Unproven** |

The same homes, weather and outages are used as in the submitted feeder-opening runs, and the locked-out case
reproduces the submitted figure. `tests/test_islanding.py` checks that, and that the island balances, never exports,
and keeps the battery and inverter reserves.

## What must be settled before anyone builds it

1. **Protection.** A battery inverter supplies little more than its rated current into a fault, so LT fuses sized for the
   transformer may not blow. The island needs its own protection settings, studied by a licensed engineer.
2. **Earthing.** With the isolator open, the island needs its own neutral-to-earth connection.
3. **Line-crew safety.** The isolator needs a visible break, an interlock that cannot be bypassed in software, and a lock.
   The DISCOM must add it to its permit-to-work procedure.
4. **Permission.** CEA's connectivity rules require grid-tied sources to stop when the line is dead. We found no Indian rule
   that clearly allows a planned LT island during load shedding, so this needs a written position from the DISCOM and the
   state commission.
5. **Imbalance.** Homes are single-phase. A 40 kW inverter gives about 13 kW per phase, and one heavy phase can trip it.
   The study does not model this.
6. **Islanding-kit price.** The kit cost above is an assumption with no quotation behind it.

Until the first four are settled, SAANJH's honest position is unchanged: it needs the 11 kV feeder kept on.

## Reproduce

```bash
python -m simulation.islanding_study      # both DTs, 10 seeds; writes simulation/results/islanding.json
python scripts/render_finale.py           # puts the numbers into this page
pytest tests/test_islanding.py
```

The switch is `islanding.enabled` in [`config/saanjh.yaml`](../config/saanjh.yaml). It is `false` by default.
