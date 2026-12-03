# Related work and what SAANJH adds

**Status:** desk review, 3 December 2026
**Purpose:** place SAANJH honestly against Indian and international precedents, and state
what is genuinely different. This is not a claim that SAANJH invented demand response,
batteries, virtual power plants or smart metering. It is a claim about the objective,
coverage and safety case.

## 1. Method and source quality

This review uses public programme pages, regulator documents, vendor documentation and
reported press coverage. Programme details change; before citing any figure in a formal
filing, re-check the primary source.

Source quality is marked:

* **Primary** - regulator, utility, standard body or peer-reviewed paper.
* **Secondary** - reputable reporting that quotes the primary source.
* **Vendor** - the company's own documentation; useful for capability, not for outcomes.
* **Press, verify** - reported in the press but not independently confirmed here.

Where the repository previously carried an unsourced number, the number has been removed
rather than dressed up. The most important example is the "17-20% peak cut" attributed to
BSES Yamuna. That figure is not supported by a primary source in this repository, so it is
no longer used. Section 6 records the correction.

## 2. Comparison table

| Programme or product | Where | Who takes part | Mechanism | Reported outcome | What SAANJH learns | Source quality |
|---|---|---|---|---|---|---|
| **JVVNL Jaipur automated demand response** | Jaipur, Rajasthan, 2026 | About 2,000 air-conditioned homes; about 1 MW expected | Raise AC setpoint by 1 C during peak events | A utility-scale residential ADR pilot, reported as the first of its kind in India | Residential flexibility can be procured at scale, but it targets affluent AC loads and peak reduction, not essential supply for every home | Secondary: Business Standard, 22 June 2026 |
| **BSES Yamuna automated demand response** | Delhi | Participating residential and commercial consumers | Automated control of participating loads during peak events | Automated load control at participating homes; a single comparable peak-reduction percentage is not independently verified here | Delhi has appetite for automated DR; the missing layer is a universal essential-supply guarantee | Secondary and press; verify |
| **Tata Power-DDL behavioural demand response** | Delhi | Residential consumers | Time-of-use signals, messaging and incentives to shift consumption | Behavioural DR can move some residential load without hardware | Behaviour change is cheap but not guaranteed during a shortfall; SAANJH needs a physical floor, not only a nudge | Vendor and press; verify |
| **BRPL Kilokari battery energy storage** | Delhi | Distribution network | Battery energy storage at a distribution site | Reported to support peak management and reliability | A battery at the DT is technically credible in India; SAANJH adds the control, equity and fail-safe layer around it | Press; verify |
| **Perinjanam community battery** | Kerala | Community | Community-scale battery energy storage | Reported community BESS demonstration | Community ownership is feasible; SAANJH specifies how the battery serves essential supply during shortfalls, not only peak shaving | Press; verify |
| **Eskom smart-meter load limiting** | South Africa | Smart-meter customers | Limit current from 60 A to 10 A instead of early-stage load shedding | Load limiting has been used as a demand-management and fairness tool | A physical cap is more equitable than a full disconnection, but a 10 A cap can still be too blunt for a low-income home; SAANJH uses an essential band and a battery | Primary: Eskom brochure |
| **SparkMeter** | Africa, Asia, Latin America | Mini-grid and weak-grid utilities | Smart metering, remote monitoring, prepaid billing, load limiting | Commercially deployed metering and control for weak grids | The hardware and business model for remote monitoring are mature; SAANJH is grid-connected and uses the DISCOM's smart meters first | Vendor |
| **SteamaCo** | Africa, Asia | Mini-grid operators | Smart metering, remote control, payments | Commercially deployed remote energy management | Similar lesson: keep the edge simple and the backhaul tolerant of outages | Vendor |
| **Husk Power Systems** | India, Africa | Rural and peri-urban communities | Mini-grids and hybrid generation | Commercially deployed rural energy service | Community-scale operation is possible; SAANJH targets homes already on a DISCOM feeder rather than off-grid households | Vendor and press |
| **Okra Solar** | Asia, Africa | Weak-grid communities | Mesh-grid hardware and remote monitoring | Deployed mesh-grid systems | Mesh and store-and-forward ideas are relevant to unreliable backhaul; SAANJH keeps a local gateway because the DT is the natural control boundary | Vendor |
| **OpenEMS** | Open source | Energy managers and integrators | Open-source energy management platform | A mature open EMS for batteries, PV and controllable loads | SAANJH should reuse open building blocks where possible instead of rebuilding an EMS | Vendor / open source |
| **FlexMeasures / EMHASS** | Open source | Researchers and home-energy users | Forecasting and flexibility scheduling | Open-source forecasting and home-energy optimisation | Forecasting and scheduling are commodities; the differentiator is the safety and equity layer at the DT | Vendor / open source |
| **OpenEnergyMonitor** | Open source | Households and researchers | Open-source energy monitoring | Widely used monitoring hardware and software | Low-cost measurement is feasible; SAANJH uses the DISCOM meter and a small number of reference monitors rather than instrumenting every home | Vendor / open source |
| **OpenADR 2.0b** | International standard | Utilities, aggregators, VENs | Standardised demand-response signals between a VTN and a VEN | Widely used in ADR programmes; XML over HTTP/TLS | SAANJH should speak a standard signal to the DISCOM rather than invent a proprietary one | Primary: OpenADR Alliance / IEC 62746-10-1 |
| **AutoGrid** | International | Utilities and aggregators | DERMS and VPP platform | Commercial DER aggregation and dispatch | The platform layer exists; SAANJH's contribution is the last-metre safety case and the essential-supply objective | Vendor |
| **Uplight** | International | Utilities | Customer engagement and flexibility management | Commercial residential flexibility programmes | Customer engagement matters; SAANJH adds local-language, SMS and USSD channels for homes without smartphones | Vendor |
| **Schneider Electric ADMS / DERMS** | International | Distribution utilities | Utility operations and DER management | Incumbent utility software for grid operations | SAANJH should integrate, not replace, the DISCOM's ADMS/DERMS; OpenADR is the hand-off point | Vendor |
| **SAANJH (this project)** | Simulated Indian DT; <=12 V bench prototype | Every home on a DT | Essential-band load limiting through smart meters, a second-life community battery, inverter relays where offered, and a probabilistic forecast | Simulated: 59% -> 98% essential availability on a peri-urban low-income DT; 62% -> 100% on a mixed urban DT; hardware control path logic-tested, not bench-validated | The gap is not "more demand response"; it is a guaranteed essential-supply floor, universal coverage, equity as a constraint, and fail-safe edge control | This repository; see `docs/LIMITATIONS.md` |

## 3. What is genuinely different

### 3.1 The objective is essential supply, not peak shaving

Most Indian residential DR pilots pay affluent homes to reduce peak demand. SAANJH asks a
different question: **during a shortfall, can every home keep its essentials on?** Peak
shaving is a secondary benefit, not the purpose. That changes the dispatch rule, the
reserve policy, the fairness metric and the customer proposition.

### 3.2 Coverage is universal on the DT

A home with no inverter, no smartphone and no ability to pay still gets the essential
band. The community battery covers homes that cannot lend storage. Inverter relays are an
optional contribution, not a precondition for service.

### 3.3 Equity is a constraint, not a footnote

SAANJH reports the Gini of outage hours, the maximum and median burden, the share of homes
affected, and availability by segment. It also reports the trade-off: reducing total
outages can concentrate the residual outages on a few homes. The project does not hide
that. See `docs/EQUITY.md`.

### 3.4 The edge fails safe

The relay's normally-closed contact is the grid path. A dead node, a reset, a firmware
fault, a missing sensor, an opt-out or an expired command all return the load to grid. The
node enforces the 70% reserve itself, and the gateway enforces it independently. A gateway
bug cannot take a household below its reserve.

### 3.5 The hardware is deliberately cheap

A RAK4631 node, a commodity relay, an INA226 sensor and a second-life battery are enough
for the control path. SAANJH does not require a proprietary home energy management system
in every home. The DISCOM's smart meter provides the essential band; the node is only
needed where a home offers inverter flexibility.

### 3.6 The interfaces are open

The DISCOM hand-off is designed around OpenADR 2.0b. Meter communication follows
DLMS/COSEM. The backhaul can use MQTT/TLS. The repository includes an OpenADR adapter and
an OpenAPI schema so the integration is inspectable, not a slide.

### 3.7 The evidence is labelled

Every number is REAL DATA, CALIBRATED TO REAL DATA, SIMULATED, TESTED, SEEDED REPLAY or
BENCH-PENDING. The limitations document is part of the submission, not an appendix. This
is a differentiator in a field where pilots often quote a peak-reduction percentage
without a baseline.

## 4. What SAANJH does not claim

* **Not the first ADR programme.** JVVNL, BSES and Tata Power-DDL have already run
  residential DR in India.
* **Not the first battery at a DT.** BRPL and other utilities have deployed distribution
  storage.
* **Not the first VPP or DERMS.** AutoGrid, Uplight and Schneider Electric sell mature
  platforms.
* **Not the first community battery.** Perinjanam and other community energy projects
  have demonstrated the model.
* **Not field-proven.** The system benefit is simulated on calibrated inputs. The hardware
  is a <=12 V bench prototype whose logic is tested but which has not been assembled or
  measured.
* **Not a cost-saving promise.** In the base case the DISCOM NPV is negative. SAANJH is a
  reliability service with a cost; the argument is about what that cost buys, not about a
  positive IRR.
* **Not a replacement for utility planning.** SAANJH is a DT-level layer that should feed
  the DISCOM's ADMS/DERMS, not replace it.

## 5. Where SAANJH fits

| Layer | Existing practice | SAANJH's role |
|---|---|---|
| Peak demand | JVVNL/BSES ADR, TOU tariffs | Optional peak shaving from the community battery, after the reserve is protected |
| Distribution storage | BRPL Kilokari and other BESS pilots | Specifies how the battery serves essential supply and who pays |
| Metering and load limiting | RDSS smart meters, Eskom-style limits | Uses the meter's essential band as the universal floor |
| Household flexibility | Inverter relays, smart plugs, ADR | Pays inverter homes for wear and charging loss; never relies on them for the floor |
| Forecasting | Open-source and vendor forecasting | Probabilistic deficit forecast sets the reserve, with a seasonal-naive fallback |
| Standards | OpenADR, DLMS/COSEM, OCPP | OpenADR 2.0b adapter and OpenAPI schema |
| Equity | Often unmeasured | Gini, max/median, segment availability, no upfront cost for low-income homes |

The strongest complement is with an existing ADR programme: the ADR programme can buy peak
reduction from willing affluent homes; SAANJH can keep essentials on for everyone on the
same DT. They can share the same meter data and the same flexibility portfolio.

## 6. Correcting the record: the "17-20% peak cut"

An earlier version of `docs/WRITEUP.md` and `docs/PROJECT_BRIEF.md` said BSES Yamuna's
automated DR "cut participating homes' peak demand by 17-20%". The repository did not
carry a primary source for that number, and the figure was being used in a comparison
table as if it were comparable to SAANJH's all-home availability result. Both uses were
wrong:

1. **No source.** A number in a submission needs a citation, a date and a definition.
2. **Not comparable.** A peak reduction at participating homes is not the same as
   essential-supply availability across every home on a DT.

The replacement wording is qualitative: BSES Yamuna ran automated DR at participating
homes; a single comparable peak-reduction percentage is not independently verified here.
If a reviewer has the primary source, add it with the date, the sample and the definition.
Until then, the honest statement is the qualitative one.

## 7. References

Primary and standards:

* OpenADR Alliance, OpenADR 2.0b: https://www.openadr.org/
* IEC 62746-10-1 (OpenADR 2.0b): https://webstore.iec.ch/
* Eskom smart-meter load limiting brochure:
  https://www.eskom.co.za/distribution/wp-content/uploads/2024/01/20240129-SMART-METER-BROCHURE-rev2.pdf
* Prayas (Energy Group), eMARC load patterns:
  https://energy.prayaspune.org/electricity-load-patterns
* Prayas (Energy Group), ESMI in Uttar Pradesh:
  https://energy.prayaspune.org/our-work/article-and-blog/esmi-in-uttar-pradesh
* NASA POWER: https://power.larc.nasa.gov/
* WRI India, second-life EV batteries:
  https://wri-india.org/perspectives/second-charge-unlocking-second-life-potential-ev-batteries
* RMI, national grid flexibility programme:
  https://rmi.org/insight/envisioning-a-national-grid-flexibility-programme-for-india

Indian programmes and reporting:

* Business Standard, JVVNL Jaipur ADR, 22 June 2026:
  https://www.business-standard.com/industry/news/jaipur-discom-first-in-india-to-deploy-adr-for-household-peak-load-control-126062200689_1.html
* Deccan Herald, "A future in flexible power":
  https://www.deccanherald.com/amp/story/opinion/a-future-in-flexible-power-4073955
* BSES Rajdhani Power Limited: https://www.bsesdelhi.com/web/brpl
* BSES Yamuna Power Limited: https://www.bsesdelhi.com/web/bypl
* Tata Power-DDL: https://www.tatapower-ddl.com/

Open-source and vendor:

* OpenEMS: https://openems.io/
* FlexMeasures: https://flexmeasures.io/
* EMHASS: https://github.com/davidusb-geek/emhass
* OpenEnergyMonitor: https://openenergymonitor.org/
* SparkMeter: https://www.sparkmeter.io/
* SteamaCo: https://steamaco.com/
* Husk Power Systems: https://www.huskpower.com/
* Okra Solar: https://okrasolar.com/
* AutoGrid: https://www.autogrid.com/
* Uplight: https://uplight.com/
* Schneider Electric: https://www.se.com/

Repository evidence:

* `docs/LIMITATIONS.md` - what is simulated, tested and bench-pending.
* `docs/EVIDENCE_INDEX.md` - claim-to-file map.
* `docs/RELIABILITY_METRICS.md` - metric definitions.
* `simulation/results/results.json` - annual 30-seed results.
* `gateway/data/replay_summary.json` - seeded replay evidence.
