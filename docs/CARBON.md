# Carbon Accounting Boundary and Method

**Status:** methodology specification, 3 December 2026  
**Purpose:** define the exact system boundary, formulas, and measurement requirements for any future emissions claim.  

> **No fabricated carbon result:** SAANJH **does not claim a net CO₂ reduction figure in this submission**. Neither marginal grid emission factors nor household diesel/kerosene displacement were measured or simulated in `simulation/results/results.json`. Making up an annual "tonnes of CO₂ saved" headline without metered data would violate the repository's ground rules.

## 0. A simulated range (added January 2027, after the submission)

The submission made no carbon claim, and this section does not make one either. It answers a fair question from
judges: could emissions go up? **Yes.** Against homes that simply sit in the dark, they do, because those homes now
receive electricity they did not get before. Against other ways of giving homes the same supply, SAANJH is a little
cleaner than home inverters, and cleaner than diesel sets only if the grid is at its average mix.

<!-- finale:carbon_range:start -->
| Compared with | Peri-urban low-income DT, 75 kWh | Mixed urban DT, 50 kWh |
|---|---:|---:|
| Extra energy served to homes, MWh a year | 11.2 | 2.4 |
| Extra energy drawn from the grid, MWh a year | 12.4 | 2.6 |
| **Homes sitting in the dark (today)**, midday solar would have been switched off | +3.2 t | +0.8 t |
| Same, average grid mix | +8.9 t | +1.9 t |
| Same, coal-heavy marginal mix | +12.1 t | +2.5 t |
| **Homes buying their own inverters** for the same energy, average to coal-heavy mix | -1.2 t to -1.6 t | -0.3 t to -0.4 t |
| **Small diesel sets** for the same energy, average to coal-heavy mix | -3.1 t to +2.1 t | -0.7 t to +0.4 t |
| Making the battery, per year of a 10-year life | +0.5 t to +0.8 t | +0.3 t to +0.5 t |
| Share of the extra energy that must replace diesel to break even | 74% to 121% | 72% to 117% |

Tonnes of CO2 per transformer per year; + means emissions rise, - means they fall. SIMULATED, mean of 3 seeds, right-sized battery, DT-level allocation.
<!-- finale:carbon_range:end -->

How to read it:

* **Average grid mix:** 0.716 kg of CO2 per kWh, including renewables. **Coal-heavy marginal mix:** 0.971, the stations that
  follow load. Both are for 2022-23, from Tables S-1 and S-2 of the
  [CEA CO2 Baseline Database user guide, version 19](https://cea.nic.in/wp-content/uploads/baseline/2024/01/User_Guide__Version_19.0.pdf).
  Newer versions exist; check them before quoting. Transmission and distribution losses upstream of the transformer are not added.
* **Diesel sets** are an assumption: the IPCC default of 74,100 kg of CO2 per TJ of fuel, and 20 to 30% efficiency. Nobody has
  surveyed how many homes or shops here run one. A break-even share above 100% means diesel savings cannot cover the rise.
* **Making the battery:** 61 to 106 kg of CO2e per kWh of capacity, from Emilsson and Dahllöf, IVL Swedish Environmental
  Research Institute, 2019 (vehicle batteries). It is not specific to LFP cells.

The lever that makes SAANJH cleaner is the charging window. The more midday solar would otherwise be switched off, the
closer the result moves to the best case. Reproduce with `python -m simulation.footprint`.

## 1. Why carbon accounting is non-trivial for batteries

A community battery does not generate zero-emission electricity; it **shifts energy across hours and loses part of it in conversion** (`round_trip_efficiency = 0.85` in `config/saanjh.yaml`). Whether net grid emissions fall or rise depends on:
1. the **marginal emission factor** of the grid during solar charging hours ($09{:}00\text{–}16{:}00$) versus evening discharge hours ($17{:}00\text{–}23{:}00$);
2. the **round-trip conversion loss** of both the community BESS and household lead-acid inverters ($\eta_{\text{inv}} = 0.80$);
3. the **avoided backup fuel** (if any) when households keep essential grid/battery power instead of running small petrol/diesel generators or kerosene lamps;
4. the **allocated embodied emissions** of repurposing a second-life EV pack versus building a virgin pack or extending inverter battery wear.

In a solar-curtailed daytime grid where midday charging absorbs surplus PV and evening discharge displaces coal/gas peakers or diesel gensets, net emissions decrease. In a coal-heavy grid without midday solar surplus, battery round-trip losses can make net operational emissions **zero or slightly positive**. Only measurement resolves the sign.

## 2. System boundary and functional unit

* **System boundary (operational):** Distribution transformer LV bus, community BESS (PCS + BMS + thermal auxiliaries), enrolled household inverter batteries (incremental charging losses due to SAANJH cycling), and displaced backup generators within the DT service area.
* **System boundary (embodied):** Repurposing transport, cell grading, new BMS/enclosure, and end-of-life recycling, allocated over remaining useful life; excludes upstream EV first-life manufacturing burden (cut-off allocation rule) unless sensitivity uses economic allocation.
* **Functional unit:** `kg CO₂e per MWh of essential supply delivered` (and `kg CO₂e per household-hour of essential supply preserved`).

## 3. Formal accounting equations

Let $t \in \{1 \dots T\}$ index 15-minute intervals over a reporting year ($\Delta t = 0.25\text{ h}$):

### 3.1 Operational emissions balance

$$\Delta E_{\text{op}} = \underbrace{\sum_{t} P_{\text{dis,cb}}(t)\,\Delta t \cdot EF_{\text{marg}}(t) + \sum_{t} \Delta E_{\text{inv,dis}}(t) \cdot EF_{\text{marg}}(t) + E_{\text{diesel,avoided}} \cdot EF_{\text{diesel}}}_{\text{Displaced evening emissions}} - \underbrace{\left(\sum_{t} P_{\text{chg,cb}}(t)\,\Delta t \cdot EF_{\text{chg}}(t) + \sum_{t} \Delta E_{\text{inv,rech}}(t) \cdot EF_{\text{rech}}(t)\right)}_{\text{Charging + round-trip loss emissions}}$$

Where:
* $P_{\text{chg,cb}}(t)$ and $P_{\text{dis,cb}}(t)$ are metered AC-side charge and discharge powers (kW) at the community battery PCS, already embedding inverter and cell round-trip efficiency ($\eta_{\text{cb}} \approx 0.85$ in simulation, plus auxiliary cooling power).
* $\Delta E_{\text{inv,rech}}(t)$ is the extra grid recharge drawn by household inverters after SAANJH relay dispatch, reflecting lead-acid round-trip efficiency ($\eta_{\text{inv}} \approx 0.80$).
* $EF_{\text{marg}}(t)$ ($\text{kg CO}_2\text{e/kWh}$) is the time-varying **operating margin emission factor** of the regional grid during deficit/discharge windows (e.g., CEA $\text{CO}_2$ Baseline Database / Grid-India (Grid Controller of India Ltd, formerly POSOCO, renamed November 2022; [Power Line](https://powerline.net.in/2022/11/15/posoco-is-now-grid-controller-of-india-limited/)) 15-minute marginal stack, **not** an annual average grid factor).
* $EF_{\text{chg}}(t)$ is the marginal emission factor during the solar charging window ($09{:}00\text{–}16{:}00$), accounting for any rooftop PV surplus absorbed locally behind the DT meter ($EF = 0$ for otherwise-curtailed local PV).
* $E_{\text{diesel,avoided}}$ is the verified displaced kWh from small DG sets or commercial shop backups during evening shortfalls, multiplied by $EF_{\text{diesel}}$ (typically ~0.8–1.2 $\text{kg CO}_2\text{e/kWh}$ depending on genset loading; must be surveyed, not assumed).

### 3.2 Rebound-neutral deferral term

Deferred appliances (`water_heater`, `water_pump`, `ac_setpoint`) shift load rather than destroying it (rebound accounted in `simulation/mechanisms/`). Their net carbon delta is:

$$\Delta E_{\text{defer}} = \sum_{t} \left(P_{\text{curtailed}}(t) - P_{\text{rebound}}(t)\right) \Delta t \cdot EF_{\text{marg}}(t)$$

Note: if deferred energy rebounds during off-peak hours with a lower marginal emission factor than the evening peak, $\Delta E_{\text{defer}} > 0$; if rebound matches the same thermal margin, $\Delta E_{\text{defer}} \approx 0$.

### 3.3 Second-life embodied carbon allocation

Using the **cut-off / residual-life allocation** for repurposed EV packs:

$$C_{\text{emb,annual}} = \frac{C_{\text{repurpose}} + C_{\text{bms+encl}} + f_{\text{alloc}} \cdot C_{\text{pack,original}}}{\min\left(L_{\text{cal}}, \frac{EFC_{\text{rem}}}{EFC_{\text{annual}}}\right)}$$

Where:
* $C_{\text{repurpose}}$ covers pack teardown, capacity grading, and transport;
* $C_{\text{bms+encl}}$ covers the new BMS, PCS, cabling, and fire-safety enclosure;
* $f_{\text{alloc}} = 0$ under pure cut-off (treating retired EV modules as zero-burden waste input), or $f_{\text{alloc}} \in [0.15, 0.30]$ under economic/capacity-fade sensitivity;
* $L_{\text{cal}} = 8\text{ years}$ (base assumption in `config/economics.yaml`), and $EFC_{\text{rem}}$ is the cycle budget before reaching the `battery_end_of_life_capacity` (60% of starting capacity).

For household lead-acid inverters, extra cycling (`31.8` extra cycles/year in the annual peri-urban simulation) shortens replacement intervals slightly; that marginal replacement share is priced in `config/economics.yaml` and must be included symmetrically on the carbon ledger.

## 4. What the pilot must measure before any carbon claim is published

Before quoting any $\text{CO}_2$ savings figure in a future report or tariff filing, Stage A (`docs/PILOT_PROTOCOL.md`) must record:

| Measurement | Source | Why required |
|---|---|---|
| 15-min PCS AC kWh in & out (plus cooling fan auxiliary kWh) | Community BESS revenue-grade meter | Measures real field round-trip efficiency including thermal load and standby draw |
| Rooftop PV export at the DT meter during $09{:}00\text{–}16{:}00$ | DT smart meter (bi-directional) | Separates zero-carbon local PV charging from grid-drawn coal/thermal charging |
| Time-resolved regional marginal fuel mix | Grid-India (formerly POSOCO) / SLDC 15-min dispatch & CEA emission database | Replaces flat annual averages (which distort peak-vs-solar differentials) |
| Baseline backup fuel survey (DG / inverter / kerosene) | Baseline & endline household + shop surveys (`PILOT_PROTOCOL.md`) | Avoids assuming diesel displacement where households simply sat in the dark |
| Measured household inverter recharge energy & cycle count | Node INA226 + smart meter interval diff | Quantifies real lead-acid charging loss and incremental replacement wear |

## 5. Related documents

* [`docs/DATA_SOURCES.md`](DATA_SOURCES.md) — data labels and sources.
* [`docs/PILOT_PROTOCOL.md`](PILOT_PROTOCOL.md) — measurement plan for Stage A pilot.
* [`config/saanjh.yaml`](../config/saanjh.yaml) & [`config/economics.yaml`](../config/economics.yaml) — efficiency, fade, and lifetime parameters.
