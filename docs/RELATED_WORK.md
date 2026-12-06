# Related work and what SAANJH adds

**Status:** desk review, updated 5 December 2026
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

## 2. Closest prior art

These are the programmes and papers closest to SAANJH. Each already does one part of
what SAANJH does. Read this section before claiming that anything is new.

| Prior art | What it is | Overlap with SAANJH | Source |
|---|---|---|---|
| **Tata Power-DDL community energy storage, 2021** | A 150 kW / 528 kWh lithium-ion community storage system at Rani Bagh, Delhi, built with Nexcharge and described as India's first grid-connected community storage system. It charges off-peak and discharges at peak. | A shared battery in a Delhi distribution network serving a neighbourhood. This is SAANJH's community battery. | Secondary: [energy-storage.news, March 2021](https://www.energy-storage.news/indias-first-grid-connected-community-energy-storage-system-inaugurated-in-delhi/); [pv magazine India, April 2021](https://www.pv-magazine-india.com/2021/04/01/india-gets-first-community-energy-storage-connected-to-grid) |
| **Tata Power-DDL / ADB 10 MWh DT-level storage pilot** | In April 2023 ADB agreed to finance Tata Power-DDL, including a USD 2 million grant toward a 10 MWh battery pilot at the distribution-transformer level. The pilot is a proof of concept for a further 50 MWh. We found no public report confirming that it has been commissioned. | DT-level batteries in an Indian DISCOM, with multilateral finance. Putting the battery at the DT is not new. | Primary: [ADB news release](https://www.adb.org/news/adb-tata-power-sign-deal-enhance-delhi-s-power-distribution-through-grid-enhancements-and); secondary: [energy-storage.news](https://www.energy-storage.news/asian-development-bank-pledges-grant-funding-for-tata-power-delhi-distribution-battery-storage-pilot) |
| **Tata Power-DDL OpenADR 2.0b automated DR with Honeywell, since 2015** | Automated demand response for commercial and industrial buildings in north Delhi using Honeywell's OpenADR 2.0b system. Lawrence Berkeley National Laboratory documented it. | An Indian DISCOM already dispatches demand response over OpenADR 2.0b. SAANJH's OpenADR adapter follows existing practice. | Primary: LBNL, [Poojary et al., "Open Automated Demand Response: Industry Value to Indian Utilities and Knowledge from the Deployment"](https://escholarship.org/content/qt9cw576tw/qt9cw576tw.pdf); [LBNL, "Findings from an Advanced Demand Response Smart Grid Project to Improve Electricity Reliability in India"](https://eta-publications.lbl.gov/publications/findings-advanced-demand-response) |
| **AutoGrid at Tata Power-DDL, 2021** | A behavioural demand response pilot with about 4,000 smart-meter homes in north Delhi on AutoGrid's platform. Homes were paid for voluntary peak reduction. Later phases covered automated AC control and DER integration. | Residential smart-meter DR in India on a commercial flexibility platform. | Secondary: [Construction World, July 2021](https://www.constructionworld.in/energy-infrastructure/power-and-renewable-energy/tata-power-ddl-partners-with-autogrid-for-ai-based-management-system-/28198); vendor: [Tata Power, Mumbai expansion](https://www.tatapower.com/news-and-media/media-releases/tata-power-joins-hands-with-autogrid-to-expand-ai-enabled-smart-energy-management-system-in-mumbai) |
| **JVVNL DT-level sodium-ion battery pilot, 2026** | Jaipur Vidyut Vitran Nigam and the Global Energy Alliance for People and Planet issued an RfP for a 250 kW / 250 kWh sodium-ion battery at the distribution-transformer level in Jaipur. JVVNL separately tendered 2 MW / 4 MWh of decentralised DT-level storage (20 units of 100 kW / 200 kWh). | DT-sized batteries procured by an Indian DISCOM in 2026, close to SAANJH's modelled battery size. | Secondary: [SolarQuarter, 30 October 2026](https://solarquarter.com/2026/10/30/rajasthan-to-pilot-indias-first-sodium-ion-battery-storage-system-in-jaipur-with-global-energy-alliance-support/); [SolarQuarter, 19 August 2026 (2 MW / 4 MWh tender)](https://solarquarter.com/2026/08/19/jvvnl-floats-tender-for-2-mw-4-mwh-distributed-bess-pilot-project-in-rajasthan/) |
| **BRPL / IndiGrid Kilokari BESS** | A 20 MW / 40 MWh standalone battery at BSES Rajdhani's **33/11 kV Kilokari substation**. DERC approved it as a regulated storage service, and it was commissioned in 2025. It sits at the substation, not at the feeder or the DT. | Shows a regulated route for DISCOM storage in India. It sits two voltage levels above SAANJH's DT battery. | Secondary: [pv magazine India, May 2024 (DERC approval)](https://pv-magazine-india.com/2024/05/08/indias-first-utility-scale-standalone-battery-energy-storage-project-receives-regulatory-approval); [energy-storage.news (commissioning)](https://www.energy-storage.news/indigrid-completes-indias-first-regulated-utility-bess-project-energy-vault-tech-licensed-for-local-manufacturing) |
| **Brookings India, "Smart grids in India: separating hype from hope" (Tongia, 2014)** | Argues that Indian smart grids should start from Indian problems and price points. It asks whether, instead of load-shedding, all consumers could be guaranteed a minimum supply of roughly 100–200 W, with a surcharge for more. Smart grids are the enabling infrastructure. | SAANJH's core idea, a guaranteed essential band instead of a blackout, was proposed for India in 2014. | Primary: [Brookings, 29 May 2014](https://www.brookings.edu/articles/smart-grids-in-india-separating-hype-from-hope/) (mirror: [CSEP](https://csep.org/blog/smart-grids-in-india-separating-hype-from-hope/)) |
| **Reguant & Wagner, "Smart Power Limits" (NBER w34196, 2025)** | Economic analysis of capping household consumption through smart meters during shortages, instead of rolling blackouts. It finds that power limits can save as much as large blackouts, even when the limits are generous, and that they affect fewer households. | The welfare case for SAANJH's essential band. SAANJH's simulation is an engineering version of the same mechanism. | Primary (working paper): [NBER w34196](https://www.nber.org/papers/w34196) |
| **Eskom load limiting** | In South Africa, smart-meter customers are load-limited (for example from 60 A to 10 A) instead of load-shed in the lower load-shedding stages. The limit resets afterwards. Customers have to cut their own load, or the meter trips. | A national utility already runs "cap instead of cut". It also shows the trip-and-reconnect behaviour that SAANJH now models. | Primary: [Eskom load limiting project](https://www.eskom.co.za/distribution/load-limiting/); [Eskom smart meter brochure](https://www.eskom.co.za/distribution/wp-content/uploads/2024/01/20240129-SMART-METER-BROCHURE-rev2.pdf); [Eskom FAQs](https://www.eskom.co.za/distribution/residential-load-management-faqs/) |

## 3. Wider comparison

| Programme or product | Where | Mechanism | What SAANJH learns | Source quality |
|---|---|---|---|---|
| **JVVNL Jaipur automated demand response** | Jaipur, 2026 | About 2,000 air-conditioned homes; AC setpoint raised by 1 °C during peaks | Residential flexibility can be bought at scale. But it targets affluent AC loads and peak reduction, not essential supply. | Secondary: Business Standard, 22 June 2026 |
| **BSES Yamuna automated demand response** | Delhi | Automated control of participating loads during peak events | Delhi has appetite for automated DR. We have not verified a comparable peak-reduction figure (section 6). | Secondary and press; verify |
| **Perinjanam community battery** | Kerala | Community-scale battery | Community ownership is feasible. | Press; verify |
| **SparkMeter, SteamaCo** | Africa, Asia | Smart metering, prepaid billing and load limiting for weak grids | Remote monitoring and load limiting are mature products. | Vendor |
| **Husk Power, Okra Solar** | India, Africa, Asia | Mini-grids and mesh grids | Community-scale operation and store-and-forward backhaul work. SAANJH targets homes already on a DISCOM feeder. | Vendor |
| **OpenEMS, FlexMeasures, EMHASS, OpenEnergyMonitor** | Open source | Energy management, forecasting, monitoring | Forecasting and scheduling are commodities. Reuse open building blocks. | Open source |
| **OpenADR 2.0b** | Standard | Demand-response signals from VTN to VEN | Use a standard signal to the DISCOM. | Primary: OpenADR Alliance / IEC 62746-10-1 |
| **Uplight; Schneider Electric ADMS / DERMS** | International | Customer engagement; utility operations and DER management | SAANJH should feed the DISCOM's ADMS/DERMS, not replace it. | Vendor |
| **SAANJH (this project)** | Simulated Indian DT; firmware plus a one-board bench demonstrator | Per-DT allocation of an SLDC/ALDC shortfall through the meter head-end, a community battery, optional inverter relays and a probabilistic forecast | Simulated results only. See the generated tables in the [README](../README.md) and [`LIMITATIONS.md`](LIMITATIONS.md). | This repository |

## 4. What is new, honestly

None of the parts is new. All of the following already exist:
- a shared battery at a Delhi DT (Tata Power-DDL, 2021);
- DT-level battery pilots (Tata Power-DDL/ADB, JVVNL);
- OpenADR dispatch in an Indian DISCOM (Tata Power-DDL with Honeywell, 2015);
- residential smart-meter DR (AutoGrid at Tata Power-DDL);
- "cap instead of cut" at national scale (Eskom);
- the guaranteed-minimum-supply proposal for India (Brookings, 2014) and its welfare economics (Reguant & Wagner).

What SAANJH adds is narrower:

1. **The integration.** SAANJH is one DT-level controller that:
   - takes an SLDC/ALDC MW instruction;
   - allocates it per transformer instead of opening the 11 kV feeder;
   - enforces the allocation through the meter head-end as an essential band;
   - fills the gap with a community battery and optional inverter relays.

   Each step is specified and simulated in this repository, and some are implemented.
2. **The equity guarantee as a design constraint.** The dispatcher protects an essential
   band for every home, including homes with no inverter, no smartphone and no ability to
   pay. Fairness (Gini, worst-off homes, availability by segment) is reported next to the
   totals, including where it gets worse.
3. **Honest evidence labels.** Every number is labelled SIMULATED, TESTED, SEEDED
   SOFTWARE REPLAY or BENCH: control path in progress.

### 4.1 Design properties

* **Essential supply, not peak shaving.** Most Indian residential DR pays affluent homes
  to cut peak demand. SAANJH asks whether every home can keep its essentials on during a
  shortfall.
* **Universal coverage on the DT.** The community battery covers homes that cannot lend
  storage. Inverter relays are optional.
* **The edge fails to grid.** The relay's normally-closed contact is the grid path. A dead
  node, a reset, a missing sensor, an opt-out or an expired command all return the load to
  grid. The firmware enforces the 70% reserve on an estimated SoC (OCV + coulomb counting),
  and the gateway checks it again.
* **Open interfaces.** OpenADR 2.0b to the DISCOM, DLMS/COSEM for meters, and an OpenAPI
  schema for the gateway API.

### 4.2 What SAANJH does not claim

* **Not the first ADR programme, DT battery, community battery, VPP or load-limiting
  scheme.** See section 2.
* **Not the first to propose a guaranteed minimum supply.** Brookings India proposed it
  in 2014.
* **Not field-proven.** The system benefit is simulated on calibrated inputs. The control
  path is unit-tested and runs on a one-board bench demonstrator. The full bench (radio
  link, battery, relay, current sensor) is in progress.
* **Not a cost-saving promise.** As a DISCOM asset the scheme has a negative NPV and never
  pays back. It is argued as a public-good reliability service; see
  [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md).
* **Not a replacement for utility planning.** It is a DT-level layer under the DISCOM's
  ADMS/DERMS.

## 5. Where SAANJH fits

| Layer | Existing practice | SAANJH's role |
|---|---|---|
| Peak demand | JVVNL/BSES ADR, TOU tariffs | Optional peak shaving from the community battery, after the reserve is protected |
| Distribution storage | Tata Power-DDL community and DT-level pilots, JVVNL DT pilots; BRPL Kilokari at 33/11 kV | Specifies how the battery serves essential supply and who pays |
| Metering and load limiting | RDSS smart meters, Eskom load limiting, the Brookings 2014 proposal | Uses the meter's essential band as the universal floor |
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

Closest prior art (section 2):

* energy-storage.news, Tata Power-DDL community storage, March 2021:
  https://www.energy-storage.news/indias-first-grid-connected-community-energy-storage-system-inaugurated-in-delhi/
* ADB, Tata Power-DDL financing and DT-level BESS pilot, April 2023:
  https://www.adb.org/news/adb-tata-power-sign-deal-enhance-delhi-s-power-distribution-through-grid-enhancements-and
* LBNL / eScholarship, OpenADR deployment at Tata Power-DDL:
  https://escholarship.org/content/qt9cw576tw/qt9cw576tw.pdf
* Construction World, Tata Power-DDL and AutoGrid, July 2021:
  https://www.constructionworld.in/energy-infrastructure/power-and-renewable-energy/tata-power-ddl-partners-with-autogrid-for-ai-based-management-system-/28198
* SolarQuarter, JVVNL sodium-ion DT pilot, October 2026:
  https://solarquarter.com/2026/10/30/rajasthan-to-pilot-indias-first-sodium-ion-battery-storage-system-in-jaipur-with-global-energy-alliance-support/
* pv magazine India, Kilokari BESS regulatory approval, May 2024:
  https://pv-magazine-india.com/2024/05/08/indias-first-utility-scale-standalone-battery-energy-storage-project-receives-regulatory-approval
* Brookings, "Smart grids in India: separating hype from hope", 2014:
  https://www.brookings.edu/articles/smart-grids-in-india-separating-hype-from-hope/
* Reguant & Wagner, "Smart Power Limits", NBER w34196:
  https://www.nber.org/papers/w34196
* Eskom load limiting: https://www.eskom.co.za/distribution/load-limiting/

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

* `docs/LIMITATIONS.md` - what is simulated, tested and still on the control-path bench.
* `docs/EVIDENCE_INDEX.md` - claim-to-file map.
* `docs/RELIABILITY_METRICS.md` - metric definitions.
* `simulation/results/results.json` - annual 30-seed results.
* `gateway/data/replay_summary.json` - seeded replay evidence.
