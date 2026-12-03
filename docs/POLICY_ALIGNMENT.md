# Policy alignment

**Status:** desk review, 3 December 2026
**Purpose:** show how SAANJH fits India's electricity framework, what regulatory
accommodations it needs, and where the gaps are. This is not legal advice. Before a pilot,
the host DISCOM and the state commission must confirm every point.

## 1. Executive summary

SAANJH aligns with four existing policy directions:

1. **Reliability and consumer rights.** It turns a whole-feeder disconnect into an
   essential-supply band, and it measures SAIDI, SAIFI and unserved energy per home.
2. **Smart metering under RDSS.** It uses the meter's load-limit function instead of
   requiring a new meter in every home.
3. **Demand flexibility.** It aggregates the community battery, inverter relays and the
   essential band, and can report the result to a DISCOM's demand-flexibility portfolio
   obligation through OpenADR 2.0b.
4. **Data protection and consumer consent.** It minimises data, uses local-language
   consent, and gives households an opt-out and a grievance route.

It needs four accommodations:

* allow a DT-level essential-supply service and a community battery in the DISCOM's asset
  base or a regulated availability contract;
* approve a meter load-limit profile and the data access needed to verify service;
* allow compensation to inverter households for battery wear and charging loss;
* recognise the flexibility toward the state's demand-flexibility obligation, with a
  transparent measurement and verification method.

## 2. The Indian electricity framework

### 2.1 Electricity Act 2003

The Act consolidates generation, transmission, distribution, trading and consumer
protection. Distribution licensees have a duty to supply and are regulated by the State
Electricity Regulatory Commission (SERC). Tariffs, performance standards and consumer
rights are set through SERC regulations and the Electricity (Rights of Consumers) Rules,
2020.

**Implication for SAANJH:** a DT-level service that changes how supply is delivered during
a shortfall must be authorised by the distribution licensee and consistent with the
SERC's supply code and performance standards. It is not a private arrangement between a
household and a vendor.

### 2.2 National Electricity Policy and Tariff Policy

The National Electricity Policy and the Tariff Policy set direction on access, reliability,
loss reduction, renewable integration and tariff design. The Tariff Policy has been
amended repeatedly to promote smart metering, demand response and renewable integration.

**Implication:** SAANJH should be framed as a reliability and demand-flexibility service,
not as a new retail tariff. Any payment to a household for flexibility should be a
pass-through or a regulated incentive, not an unlicensed sale of electricity.

### 2.3 Revamped Distribution Sector Scheme (RDSS)

RDSS supports distribution loss reduction, smart metering and financial sustainability. It
is the main funding route for the smart meters SAANJH depends on.

**Implication:** SAANJH should ride the RDSS meter rollout. The meter's load-limit
capability, profile management and data access are the critical dependencies. A DT with
meters that cannot hold a profile is not ready for the service.

### 2.4 Smart Meter National Programme

The programme targets a national smart-meter rollout. The repository's project brief
records about 5.53 crore consumer smart meters and about 18.5 lakh DT meters installed as
of 30 June 2026, against a larger sanctioned target. Those figures are a snapshot; verify
them against the latest RDSS dashboard before citing them in a filing.

**Implication:** the addressable base is large but uneven. A pilot should select a DT with
high meter penetration and a meter model that supports load limiting.

### 2.5 Demand-flexibility obligations

Several states have introduced demand-flexibility or demand-response obligations on
DISCOMs:

| State | Published direction | Status |
|---|---|---|
| Maharashtra | 2024 framework; initial target reported at 1.5% of peak load | Verify with MERC |
| Karnataka | Framework reported in October 2025 | Verify with KERC |
| Rajasthan | February 2026 framework; target reported at 0.25% of peak; draft regulations create an aggregator registration route and name open protocols including OpenADR, IEEE 2030.5 and OCPP | Verify with RERC |
| Uttar Pradesh | No published DER aggregation framework identified in this desk review | Verify with UPERC |
| Delhi | Automated DR pilots; no published DFPO identified in this desk review | Verify with DERC |
| Tamil Nadu | No published DFPO identified in this desk review | Verify with TNERC |
| Kerala | Community battery pilots; no published DFPO identified in this desk review | Verify with KSERC |

The table is a starting point, not a legal opinion. State rules change. The pilot host
must confirm the current regulation, the eligible technologies, the measurement method
and the compensation route.

**Implication:** SAANJH's OpenADR adapter is the right interface for a state that names
OpenADR. For a state that names IEEE 2030.5, the adapter can be extended; the project
deliberately does not claim IEEE 2030.5 support today. See section 6.

### 2.6 Time-of-Day tariffs

The project brief records that ToD tariffs apply once a consumer has a smart meter, with
solar hours 10-20% cheaper and peak hours 10-20% dearer. The exact slabs are set by the
SERC and change by state and year.

**Implication:** ToD is a price signal. SAANJH is a reliability service. The two can
coexist: ToD can shape routine consumption, while SAANJH protects essentials during a
shortfall. SAANJH should not rely on ToD alone, because a price signal does not guarantee
that a low-income home keeps its lights on.

### 2.7 CEA Distribution Code and voltage limits

The repository's configuration uses a 230 V nominal LV supply and a 0.94 pu lower limit
(about 216 V), citing the CEA Distribution Code and IS 12360. The exact limit depends on
the applicable code and the state's supply code.

**Implication:** the pilot's voltage monitors and the power-flow model should use the
host state's limit. A "brownout" is not the same as a full outage; both matter to a home.

### 2.8 Electricity (Rights of Consumers) Rules, 2020

The Rules set expectations for reliable supply, metering, billing, grievance redress and
service standards. They are a natural home for an essential-supply guarantee.

**Implication:** SAANJH should be described as a service that helps the licensee meet its
existing reliability and consumer-rights obligations, not as a parallel supply
arrangement. The household's existing rights, including the right to complain and the
right to a remedy, are not reduced by participating.

### 2.9 Digital Personal Data Protection Act 2023

The DPDP Act 2023 establishes consent, purpose limitation, data minimisation, storage
limitation, accuracy, security and grievance redress. It applies to digital personal data,
including meter and household data.

**Implication:** the gateway should store the minimum needed for control and safety. The
pilot's privacy notice, consent record, retention schedule and access control must be
designed before enrolment. See section 7.

### 2.10 Cyber-security

The CEA has published cyber-security guidance for the power sector, and the National
Critical Information Infrastructure Protection Centre (NCIIPC) has a role for critical
infrastructure. A production SAANJH deployment would be part of the DISCOM's attack
surface.

**Implication:** the current prototype has CRC integrity and exploratory HMAC/anti-replay
primitives, not a production authentication and key-management design. A production pilot
needs a security review, per-node keys, signed firmware, TLS backhaul and incident
response. See `docs/SECURITY.md`.

## 3. How SAANJH aligns

| Policy objective | SAANJH contribution | Evidence |
|---|---|---|
| Reliability | Essential supply during shortfalls; SAIDI/SAIFI/ENS reporting | `simulation/results/results.json`, `docs/RELIABILITY_METRICS.md` |
| Renewable integration | Probabilistic deficit forecast; battery reserve; demand flexibility | `ai_forecasting/`, `simulation/results/results.json` |
| Smart metering | Uses the RDSS meter's load-limit function; no new meter per home | `docs/METHODOLOGY.md` |
| Loss reduction | Not a loss-reduction programme; any loss effect is incidental and not claimed | `docs/LIMITATIONS.md` |
| Consumer rights | Consent, opt-out, grievance, local language, USSD/SMS | `docs/EQUITY.md`, `docs/SERVICE_BLUEPRINT.md` |
| Demand flexibility | Aggregates battery, relays and band; OpenADR 2.0b adapter | `gateway/openadr.py` (Tier 2) |
| Data protection | Data minimisation, retention, access control, anonymisation | `docs/SECURITY.md`, `docs/PILOT_PROTOCOL.md` |
| Interoperability | OpenADR 2.0b, DLMS/COSEM, OCPP, MQTT/TLS | section 6 |
| Equity | No upfront cost for low-income; Gini and segment reporting | `docs/EQUITY.md` |

## 4. Regulatory asks

### 4.1 Allow the service and the asset

The commission should allow the DISCOM to:

* offer an essential-supply service on a DT;
* own or contract a community battery and a DT gateway;
* recover the cost through the asset base, a regulated availability fee, or a
  ring-fenced reliability budget.

Without one of these routes, the base-case economics do not close. The DISCOM NPV is
negative in the base case; the argument is about the reliability value, not a positive
merchant return.

### 4.2 Approve the meter profile and data access

The DISCOM should:

* confirm that the selected meter model can hold an essential-band profile through a
  communication outage;
* approve the profile, the fallback and the audit trail;
* provide the 15-minute load and disconnect data needed for measurement and verification;
* define who can change the profile and how the change is logged.

### 4.3 Allow household compensation

A household that lends an inverter battery should be paid above battery wear and charging
loss. The payment should be:

* transparent (a rate per kWh and a monthly statement);
* not a tariff for the sale of electricity;
* not a disincentive to enrol;
* auditable.

The base-case compensation is about Rs 20.6 per kWh lent (wear plus charging loss), from
`config/economics.yaml`. The pilot should test willingness to accept and the actual wear.

### 4.4 Recognise flexibility toward the obligation

The state's demand-flexibility obligation needs a measurement and verification method.
SAANJH can provide:

* baseline and actual load at the DT;
* the flexibility delivered by the battery, the band and the relays;
* the response time and availability;
* the reserve and the safety constraints;
* an OpenADR event and report trail.

The method should count only verified flexibility, not nameplate capacity. A battery that
is reserved for a shortfall is not the same as a battery that is available for peak
shaving.

## 5. What the pilot must prove to regulators

1. The meter profile holds through a communication outage.
2. The reserve is enforced at the node and the gateway.
3. The relay returns to grid on fault, reset, opt-out and expiry.
4. Households understand the band and can opt out.
5. Low-income homes benefit at least as much as other segments.
6. The cost per household-hour is within the modelled range.
7. The data needed for measurement and verification is available and accurate.
8. A cyber-security review has been completed for the field design.
9. The battery installation meets the DISCOM's safety and fire requirements.
10. The grievance route works and complaints are closed within the published time.

## 6. Standards map

| Standard | What it covers | SAANJH status |
|---|---|---|
| **OpenADR 2.0b** (IEC 62746-10-1) | Demand-response signals between a VTN and a VEN | Adapter implemented in Tier 2; XML over HTTP/TLS; not yet certified |
| **IEEE 2030.5** | Smart-energy profile for DER communication | Not implemented; a possible future adapter; not adopted in this submission |
| **DLMS/COSEM** (IS 15959 series) | Meter data model and communication | Assumed for the DISCOM meter; the pilot must confirm the meter's profile support |
| **OCPP 1.6 / 2.0.1** | EV charging point communication | Not used in Stage A; a future extension for EV charging |
| **IEC 61850** | Substation automation | Not used at the DT gateway; relevant if the DISCOM integrates at the substation |
| **MQTT / TLS** | Lightweight backhaul | Candidate for the gateway-to-cloud link; TLS and mutual authentication required |
| **IEC 62443** | Industrial automation and control systems security | Reference for the production security architecture |
| **NIST Cybersecurity Framework** | Identify, protect, detect, respond, recover | Reference for the security programme |
| **DPDP Act 2023** | Digital personal data protection | Design requirement for consent, minimisation, retention and grievance |
| **IS 12360 / CEA Distribution Code** | LV nominal voltage and limits | Used in the simulation; confirm the state limit |

SAANJH deliberately implements OpenADR 2.0b and not IEEE 2030.5. The project brief records
that Rajasthan's draft rules name both; a state that requires IEEE 2030.5 would need an
additional adapter. Claiming both without code would be dishonest.

## 7. Data protection and consumer protection

### 7.1 Data protection

| Principle | Implementation |
|---|---|
| Lawful purpose | The service purpose is stated before consent |
| Consent | Local-language consent, separate choices for band, relay, survey and research |
| Minimisation | Node ID, SoC, load, commands; no appliance-level data in the gateway |
| Purpose limitation | Data used for control, safety, evaluation and settlement only |
| Retention | Raw gateway 12 months; survey 24 months anonymised; consent service plus 3 years |
| Access control | Role-based access; no household-level data in public releases |
| Security | Network isolation, TLS backhaul, HMAC roadmap, audit log |
| Grievance | Named data protection contact and response timeline |
| Breach | Notify the DISCOM and affected households without undue delay |

### 7.2 Consumer protection

* No upfront cost to a low-income household.
* No new disconnection penalty for participating.
* Opt-out by button, SMS, USSD, phone or in person.
* A critical-load register for medical needs.
* A local-language explanation and a comprehension check.
* A named local operator and a grievance route.
* A monthly statement for inverter households.
* The household's existing consumer rights are not reduced.

### 7.3 Accessibility

* SMS and USSD for feature phones.
* Voice calls for households that cannot read.
* Hindi and the local language; English as a fallback.
* Large text and high contrast in the operator app.
* A paper enrolment slip for households without a smartphone.

## 8. Gaps and risks

| Gap | Why it matters | Mitigation |
|---|---|---|
| No explicit essential-supply obligation | A DISCOM may not have a legal duty to provide a band | Frame as a reliability service under existing consumer-rights and performance standards |
| DFPO rules vary and some are draft | The flexibility revenue may not be bankable | Use a conservative value; do not count it as certain |
| Smart-meter penetration is uneven | The band depends on the meter | Select a high-penetration DT; fallback to a relay/actuator |
| Meter load-limit capability varies | Some meters cannot hold a profile | Test before enrolment; publish the compatible models |
| Battery ownership is unresolved | Capex and safety responsibility | Use a DISCOM-owned or community-owned model with a clear contract |
| Compensation to households is not standard | Inverter owners may refuse | Pay above wear; publish the rate; test willingness to accept |
| Privacy and cyber security | A production system is part of the DISCOM's attack surface | DPDP design, security review, per-node keys, signed firmware |
| Interoperability | A state may require a different protocol | OpenADR first; add IEEE 2030.5 only if required |
| No standard measurement and verification method | Flexibility may not be accepted | Publish the baseline, the counterfactual and the data |
| Political economy | A battery at a DT may be captured by better-off homes | Community siting, transparent queue, equity metrics |

## 9. What success looks like

A successful policy outcome is not "SAANJH is approved everywhere". It is:

1. one DISCOM agrees to a time-bound pilot with a published protocol;
2. the state commission confirms that the service is consistent with the supply code and
   consumer rights;
3. the meter profile and data access are approved;
4. the flexibility is counted toward the obligation with a transparent method;
5. the pilot publishes its results, including a negative or null result;
6. the regulator can decide whether to scale, modify or stop.

## 10. References

* Electricity Act 2003: https://cercind.gov.in/
* Electricity (Rights of Consumers) Rules, 2020: https://powermin.gov.in/
* National Tariff Policy: https://powermin.gov.in/
* RDSS: https://rdss.gov.in/
* CEA Distribution Code: https://cea.nic.in/
* DPDP Act 2023: https://www.meity.gov.in/
* OpenADR Alliance: https://www.openadr.org/
* IEC 62746-10-1: https://webstore.iec.ch/
* IEEE 2030.5: https://standards.ieee.org/
* OCPP: https://www.openchargealliance.org/
* IEC 61850: https://webstore.iec.ch/
* IEC 62443: https://webstore.iec.ch/
* NIST Cybersecurity Framework: https://www.nist.gov/cyberframework
* MERC: https://www.merc.gov.in/
* KERC: https://kerc.karnataka.gov.in/
* RERC: https://rerc.rajasthan.gov.in/
* UPERC: https://www.uperc.org/
* DERC: https://www.derc.gov.in/
* TNERC: https://www.tnerc.gov.in/
* KSERC: https://www.kseb.in/
* `docs/PILOT_PROTOCOL.md` - the pilot design.
* `docs/EQUITY.md` - equity safeguards.
* `docs/SECURITY.md` - security and data protection.
* `docs/RELATED_WORK.md` - prior art.
