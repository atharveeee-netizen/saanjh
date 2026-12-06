# Pilot protocol

**Status:** protocol for the first field pilot, not a completed trial
**Version:** 1.0, 3 December 2026
**Sponsor:** SAANJH project team
**Proposed host:** one DISCOM sub-division in Uttar Pradesh, with a matched control DT
**Safety scope:** the field pilot uses a certified battery energy storage system and a
licensed installer. The <=12 V bench prototype in this repository is not the field
installation.

## 1. Purpose

The simulation says that an essential-supply layer on a distribution transformer (DT) can
raise essential-supply availability on a peri-urban low-income DT, if the DISCOM keeps the
11 kV feeder on and trims per DT (see the README results block and
[`OPERATIONS.md`](OPERATIONS.md#8-operating-model-from-sldc-instruction-to-per-dt-caps)). The pilot exists to test whether that result survives contact with real households,
real meters, real batteries and real DISCOM operations.

The pilot is deliberately small. It is a **feasibility and effect-size study**, not a
definitive trial. It is designed to answer four questions:

1. **Does the service work?** Do homes keep essentials on during real shortfall events?
2. **Is it safe and operable?** Can a local operator run it without a control room?
3. **Is it fair?** Do low-income homes benefit at least as much as other segments?
4. **Is it affordable?** What does it cost per household-hour of essential supply?

## 2. Hypotheses

| ID | Hypothesis | Primary or secondary |
|---|---|---|
| H1 | Essential-supply availability during deficit windows is at least 10 percentage points higher on the treatment DT than on the matched control DT | Primary |
| H2 | SAIDI and unserved energy are lower on the treatment DT | Secondary |
| H3 | Low-income homes gain at least as many percentage points as middle and affluent homes | Secondary (equity) |
| H4 | Reserve breaches are zero and command success is at least 95% | Secondary (safety and reliability) |
| H5 | Household acceptance is at least 80% and opt-out is at most 10% | Secondary (acceptance) |
| H6 | Cost per household-hour of essential supply is within 1.5x the modelled range | Secondary (economics) |

H1 is the confirmatory endpoint. The others are descriptive or supportive. The pilot is
not powered to detect small effects; it is powered to detect a large, operationally
meaningful difference and to estimate the variance for Stage B.

## 3. Design

### 3.1 Stage A: feasibility (the proposed pilot)

Stage A is funded in two tranches with go/no-go gates (section 12). Tranche 1 tests the
band without a battery; the battery is bought only if tranche 1 passes and the measured
re-baseline shows that a battery is worth having.

* **One treatment DT** with the full SAANJH service (battery from tranche 2 only).
* **One matched control DT** under normal rotational shedding.
* **Four-week baseline** before installation.
* **Twelve-week intervention** during the shortfall season.
* **Four-week analysis and reporting** after the intervention.

The treatment and control DTs are matched on:

* transformer rating (kVA) and number of homes;
* segment mix (low-income / middle / affluent);
* baseline outage minutes and evening shortfall minutes;
* feeder and sub-division;
* smart-meter penetration and meter model;
* presence of inverter homes;
* battery siting feasibility.

### 3.2 Stage B: scale-up (conditional)

If Stage A meets the go criteria in section 12, Stage B expands to **at least four
treatment and four control DTs** in a stepped-wedge design over six months. Stage B is
powered for the primary endpoint and for subgroup analysis. Stage A is not.

### 3.3 Why not randomise households within one DT?

The intervention is at the DT level: the community battery and the gateway serve the whole
DT. Randomising households within a DT would contaminate the control group through the
shared battery and the shared feeder. A matched-pair DT design is the smallest credible
unit of assignment. Stage B uses a stepped wedge to add power without denying service
permanently.

### 3.4 Blinding

Households cannot be blinded to a battery and a meter band. The analysis can be blinded:
the analyst receives DT codes A and B without treatment labels, and the primary endpoint
is computed from meter data before the labels are revealed. The field team does not see
the interim treatment effect.

## 4. Site selection

### 4.1 DT eligibility

| Criterion | Target | Why |
|---|---|---|
| Transformer rating | 100-250 kVA | Large enough to matter, small enough for one battery |
| Homes on DT | 150-300 | Enough for a cluster-level estimate |
| Low-income share | at least 50% | The equity objective |
| Smart-meter penetration | at least 80% of homes | The essential band depends on the meter |
| Meter load-limit capability | confirmed with the DISCOM | A meter that cannot hold a profile cannot deliver the floor |
| Baseline shortfall | at least three events per week in season | Enough events to measure |
| Feeder stability | no planned reconfiguration during the pilot | Avoids confounding |
| Battery site | secure, ventilated, accessible, flood-safe | Safety and maintenance |
| Sub-division capacity | named SDO and lineman | Operations |
| Control match | a credible neighbouring DT | Counterfactual |

### 4.2 Household eligibility

* All homes on the treatment DT are eligible for the essential band.
* A home may opt out at any time, for any reason, without penalty.
* A home with an inverter may separately consent to a relay node. Relay participation is
  not a condition of receiving the essential band.
* A home with a medical critical load is flagged in a critical-load register and is
  prioritised in the band and in restoration.
* Renters are eligible. The team does not require the owner's consent for the essential
  band, but does require the occupant's consent for any installed equipment.
* Homes with rooftop PV are eligible; the battery and the relay logic must not export or
  island without approval.

### 4.3 Exclusion

* A DT with an imminent feeder reconfiguration, transformer replacement or long planned
  outage.
* A DT with a metering model that cannot hold a load-limit profile.
* A site where the battery cannot be installed safely.
* A household that declines consent.

## 5. Consent

Consent is a process, not a signature.

1. **Language.** The consent script is available in Hindi and the local language. It is
   read aloud.
2. **Comprehension.** The operator asks three check questions: what the band does, what
   the battery does, and how to opt out.
3. **Separate choices.** The household chooses separately:
   * the essential band;
   * a relay on its inverter (if any);
   * participation in the survey;
   * permission to use anonymised data for research.
4. **No coercion.** The household is told that refusing or opting out does not affect its
   existing supply, billing or eligibility for other schemes.
5. **Recording.** The operator records consent in the local operator app, with a
   timestamp, language and (if the household agrees) an audio recording.
6. **Withdrawal.** The household can withdraw by button, SMS, USSD, phone call or in
   person. Withdrawal takes effect at the next control cycle and is logged.
7. **Data.** The privacy notice explains what is collected, why, how long it is kept, who
   can see it, and how to complain. It follows the DPDP Act 2023 principles in section 11.

## 6. Intervention

### 6.1 What the treatment DT receives

1. **Essential-band load limiting** through the existing smart meters. The default band is
   500 W, with 750 W and 1,000 W steps. The band is a floor, not a target: a home can use
   less.
2. **A community battery** at the DT (tranche 2 only), sized from the forecast and the
   measured shortfall history. Stage A specifies the **right-sized new-LFP pack** from the
   economics results (`economics.scenarios.<dt>.battery_options`, the right-sized new-LFP
   option; see [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md)), not the 100 kWh nominal design
   the simulation uses as its reference. It has a certified BMS, thermal protection,
   anti-islanding lockout and CEA Chapter XA compliance. The size is re-checked against the
   tranche-1 re-baseline before the order is placed.
3. **A DT gateway** with the dispatch, safety, logging and OpenADR adapter.
4. **Relay nodes** at inverter homes that consent. The relay's normally-closed contact is
   the grid path.
5. **A local operator** from the community, trained on consent, first-line checks,
   complaints and the safety checklist.
6. **Household communication** by WhatsApp, SMS, voice and USSD, in the household's
   language.

### 6.2 What the control DT receives

Normal rotational shedding and the existing meter configuration. No battery, no gateway,
no SAANJH band. The control DT may receive the DISCOM's standard consumer communication.

### 6.3 What is deliberately not in Stage A

* No appliance-level automation beyond the meter band and the inverter relay.
* No peer-to-peer trading.
* No EV charging control.
* No dynamic tariff.
* No export to the grid.
* No replacement of the DISCOM's ADMS/DERMS. The gateway publishes OpenADR signals to the
  DISCOM; it does not control the feeder.

## 7. Endpoints

### 7.1 Primary endpoint

**Essential-supply availability during deficit windows**, per home, measured as:

```
essential-ok minutes / deficit minutes
```

where a deficit minute is a minute in which the home's grid supply is below its demand,
and an essential-ok minute is a deficit minute in which the home's essential load is
served. The primary analysis is the difference between treatment and control, adjusted
for baseline.

Measurement sources:

* smart-meter 15-minute load and disconnect events;
* a reference voltage monitor at 20 homes per DT (ESMI-style), to catch outages the meter
  does not report;
* the gateway log for the treatment DT;
* the DISCOM's outage log for both DTs.

### 7.2 Secondary endpoints

| Endpoint | Definition | Source |
|---|---|---|
| SAIDI | Hours per home fully disconnected | Meter and voltage monitor |
| SAIFI | Disconnection episodes per home | Meter and voltage monitor |
| Unserved energy | kWh not delivered while disconnected | Meter and gateway |
| Brownout hours | Hours on the essential band | Meter and gateway |
| Reserve breaches | SoC below 70% while discharging | Gateway and BMS |
| Command success | ACKed commands / commands sent | Gateway |
| Telemetry success | Frames received / frames sent | Gateway |
| Mean and p95 latency | Send-to-ACK time | Gateway |
| Complaints | Count and time to close, by category | Operator log |
| Household satisfaction | 5-point scale, by segment | Survey |
| Opt-out | Share of homes that withdraw | Operator log |
| Cost per household-hour | Total cost / essential household-hours preserved | Finance and gateway |
| Battery health | Capacity, cycles, temperature | BMS |
| Diesel or inverter use | Litres or kWh, if any | Survey and logs |

### 7.3 Exploratory endpoints

* Availability by segment, gender of household head, renter/owner and presence of an
  inverter.
* Load shifting after the band is announced.
* Rebound after the event.
* Willingness to pay (for a future tariff design, not for this pilot).
* Gender differences in message receipt and complaint resolution.
* Operator time per home per month.

## 8. Measurement and data sources

| Data | Frequency | Owner | Retention |
|---|---|---|---|
| Smart-meter load and disconnect events | 15 min | DISCOM | Per DISCOM policy; anonymised extract for analysis |
| DT meter | 15 min | DISCOM | Same |
| Gateway telemetry, commands, ACKs | 60 s telemetry; commands and ACKs per event | SAANJH operator | 12 months raw, aggregates longer |
| Voltage monitors | 1 min | SAANJH | 12 months |
| Battery BMS | 1 min | Battery supplier | 12 months |
| Household survey | Baseline, mid, end | SAANJH evaluation | 24 months, anonymised |
| Complaints | Event-driven | Local operator | 24 months |
| Costs | Monthly | SAANJH finance | 7 years |
| Consent records | Event-driven | SAANJH operator | As long as service plus 3 years |

Data quality checks:

* completeness by DT and day;
* meter clock drift;
* duplicate and missing blocks;
* voltage monitor calibration;
* gateway clock sync;
* reconciliation of gateway energy with meter energy.

## 9. Sample size and power

Stage A is not powered for a small effect. With one treatment and one control DT, the
effective sample size for the cluster-level comparison is two. The pilot can detect a
large difference (for example, 20 percentage points) and estimate the variance, but it
cannot reliably detect a 5-point difference.

Stage B is sized from the Stage A variance. A simple planning rule:

```
n_DTs per arm ≈ 16 * sigma^2 / delta^2
```

where `sigma` is the between-DT standard deviation of the endpoint and `delta` is the
target difference. With `sigma = 10` points and `delta = 10` points, the rule gives about
16 DTs per arm; with `sigma = 5` and `delta = 10`, about 4 per arm. Stage B uses at least
four per arm and adds DTs if the observed variance is higher.

This is a planning rule, not a substitute for a statistician's power calculation on the
baseline data.

## 10. Analysis plan

### 10.1 Primary analysis

Intention-to-treat at the DT level. The primary model is a difference-in-differences
regression:

```
Y_it = alpha + beta * Treatment_i + gamma * Post_t
       + delta * (Treatment_i * Post_t) + X_it * theta + e_it
```

where `Y_it` is essential-supply availability for home `i` in period `t`, `Treatment_i`
is the DT assignment, `Post_t` is the intervention period, and `X_it` includes baseline
outage minutes, segment, household size and weather. Standard errors are clustered at the
DT level. With one DT per arm, the cluster-robust standard error is not reliable; the
Stage A estimate is descriptive and the confidence interval is reported with that caveat.

### 10.2 Secondary analyses

* Mixed-effects model with random intercepts for DT and home.
* Kaplan-Meier curve for time to restoration.
* Logistic regression for opt-out and complaint incidence.
* Cost analysis from the DISCOM and societal perspectives, with the VoLL reported
  separately.
* Equity analysis: availability by segment, Gini, max/median, share affected.

### 10.3 Missing data and sensitivity

* Report data completeness by DT and week.
* Multiple imputation for missing meter blocks, with a complete-case sensitivity analysis.
* Exclude the first two weeks after installation as a settling period, and report the
  result with and without it.
* Repeat the analysis with the voltage-monitor sample only, to check meter-reported
  outages.

### 10.4 Multiple comparisons

H1 is confirmatory. The secondary endpoints are supportive. For the secondary family, use
Holm-Bonferroni or report false-discovery-rate-adjusted q-values. Do not describe a
secondary result as "significant" without the adjustment.

### 10.5 Pre-registration

The protocol, primary endpoint, analysis plan and go/no-go criteria are registered with
the host institution before the first household is enrolled. Any change is dated and
reported.

## 11. Safety and ethics

### 11.1 Electrical safety

* The field battery is a certified ESS with a BMS, thermal protection, isolation and
  earthing. It is installed by a licensed electrician under the DISCOM's approval.
* The relay on an inverter's mains input is installed by a licensed electrician. The
  SAANJH team does not perform mains work.
* The <=12 V bench prototype is not installed in a consumer's wiring.
* The site has surge protection, a fire extinguisher, a warning label and a lock.
* The battery is not installed in a flood-prone or living space.
* The gateway and nodes are in an enclosure with ingress protection appropriate to the
  site.

### 11.2 Safety monitoring

* A safety officer is named before installation.
* Serious incidents are reported to the DISCOM and the ethics committee within 24 hours.
* The gateway logs every command and ACK; the BMS log is retained.
* The reserve is 70% SoC. The node and the gateway both enforce it.
* A command expiry returns the relay to grid.
* A loss of communication returns the relay to grid.

### 11.3 Ethics

* Institutional ethics review before enrolment.
* Informed consent in the household's language.
* No payment for consent; a modest inconvenience payment for survey time is allowed if
  the ethics committee approves.
* The control DT is not denied an existing service; it continues under the DISCOM's
  normal operations.
* The pilot does not disconnect a home for non-payment beyond the DISCOM's existing rules.
* A grievance route and a named ombudsperson are published.

## 12. Go/no-go criteria

### 12.1 Tranche 1: band only, no battery (about ₹10–15 lakh)

Tranche 1 pays for meter integration, the DT gateway, relay nodes at consenting inverter
homes, the local operator, household communication and the four-week baseline. It buys
no battery. Tranche 2 is released only if **every** gate below is met:

| Gate | Go criterion | Evidence |
|---|---|---|
| Head-end push | The HES/AMISP pushes the essential-band profile to **at least 200 meters** on the treatment DT with **end-to-end latency under 15 minutes** (instruction entered to last meter confirmed), in repeated trials | HES command and acknowledgement logs, timed |
| Regulatory | A **SERC pilot order** (or equivalent written approval) that permits meter-based load limiting of paying consumers on the pilot DT | The order |
| M&V acceptance | The DISCOM and the SERC accept the measurement and verification method in sections 7–10 (endpoints, baseline, control DT, analysis plan) in writing | Signed note or order |
| Safety | Zero serious electrical incidents in tranche 1; all near-misses investigated | Incident log |

### 12.2 Tranche 2: the battery

Tranche 2 buys and installs the community battery. It proceeds only if:

| Gate | Go criterion | Evidence |
|---|---|---|
| Need | A **measured four-week re-baseline** on the treatment DT shows that evening outages there are driven by supply shortfall (not faults), at a level where a battery changes the outcome | Meter interval data, DISCOM outage log, analysis note |
| Price | A **firm quote for the right-sized new-LFP pack (section 6.1) that meets both caps**: (a) **pack at most ₹8,900 per kWh** (cells, modules and BMS; the `lfp_new_pack_per_kwh` base in `config/economics.yaml`), and (b) **all-in installed cost at most ₹13.1 lakh for the 75 kWh / 30 kW pack** (peri-urban DT; ₹10.05 lakh for the 50 kWh / 20 kW mixed-urban pack), about ₹17,400 per kWh including PCS, enclosure, fire safety, installation and commissioning. These are the model's base case (`economics.scenarios.<dt>.reliability_only.capex.community_battery`), at which the 10-year NPV is already negative (−₹22.1 lakh peri-urban, −₹17.2 lakh mixed urban, without DFPO). Each ₹1,000 per kWh above ₹8,900 on the pack lowers the peri-urban NPV by about ₹79,000 (−₹23.3 lakh at ₹10,500 per kWh); each ₹1 lakh of installed cost above the cap lowers it by about ₹0.9–1.1 lakh, depending on the item (tornado in [`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md#what-moves-the-discoms-numbers-most)) | Written, itemised quotation (pack, PCS, enclosure and fire safety, installation) |
| Size | The pack size is re-checked against the re-baseline; the order is for the right-sized pack from the economics results unless the re-baseline points to a different size | Sizing note |

If a tranche-1 gate fails, the pilot stops before any battery is bought, and the result is
published.

### 12.3 Stage A to Stage B

Stage A proceeds to Stage B only if all of the following hold:

| Area | Criterion |
|---|---|
| Safety | Zero serious electrical or fire incidents; all near-misses investigated |
| Technical | Command success at least 95%; reserve breaches zero; data completeness at least 90% |
| Service | Essential-supply availability at least 10 points higher than control, after baseline adjustment |
| Equity | Low-income gain at least as large as the affluent gain, in percentage points |
| Acceptance | At least 80% satisfied; opt-out at most 10% |
| Economics | Cost per household-hour within 1.5x the modelled range |
| Governance | DISCOM sign-off; data-sharing agreement; ethics approval for Stage B |

If a criterion fails, the team pauses, publishes the result, and redesigns. A failed
criterion is a finding, not a reason to change the endpoint.

## 13. Timeline

| Phase | Duration | Key activities |
|---|---|---|
| Approvals and site selection | 6-8 weeks | DISCOM NOC, SERC pilot order, ethics, site survey, metering check, HES push trial on ≥ 200 meters, battery quotation (order only after the tranche-2 gates) |
| Baseline | 4 weeks | Meter data, voltage monitors, household survey, control matching |
| Installation | 2 weeks | Battery, gateway, relay nodes, operator training, safety checklist |
| Intervention | 12 weeks | Operations, weekly data quality review, monthly report |
| Analysis | 4 weeks | Clean data, pre-registered analysis, draft report |
| Dissemination | 4 weeks | Final report, policy brief, open data, Stage B decision |

Total: about 7 months from approval to final report. The intervention itself is one
shortfall season.

## 14. Budget categories

The pilot budget is not a quotation. It has the following categories:

| Category | What it covers |
|---|---|
| Community battery (tranche 2) | Right-sized new-LFP pack (section 6.1), certified BMS, PCS, enclosure, installation, Chapter XA compliance; bought only after the tranche-2 gates |
| Gateway and nodes | DT gateway, 20-30 relay nodes, sensors, enclosures |
| Meter integration | DISCOM head-end work, load-limit profile, data extract |
| Installation | Licensed electrician, civil works, earthing, surge protection |
| Monitoring | Voltage monitors, communications, data platform |
| Household engagement | Consent, local operator, SMS/USSD, meetings |
| Evaluation | Survey, data cleaning, statistician, report |
| Safety and insurance | Fire safety, insurance, spare parts |
| Contingency | 10-15% |

The unit economics in `docs/OWNERSHIP_MODEL.md` give the order of magnitude. The pilot
should publish actual costs, not the model.

## 15. Governance and roles

| Role | Responsibility |
|---|---|
| DISCOM SDO | Site access, meter profile, outage log, operational approval |
| SAANJH project lead | Protocol, budget, partner management |
| Safety officer | Electrical safety, incident reporting, checklist |
| Local operator | Consent, enrolment, first-line checks, complaints |
| Data manager | Data quality, privacy, retention, extracts |
| Statistician | Pre-registration, analysis, confidence intervals |
| Ethics committee | Consent, risk, vulnerable households |
| Community representative | Household voice, grievance, battery siting |

## 16. Data protection

The pilot follows the DPDP Act 2023 principles:

* **Lawful purpose and consent.** The household knows what is collected and why.
* **Data minimisation.** The gateway stores node ID, SoC, load and commands, not appliance
  level data. The survey collects only what the evaluation needs.
* **Purpose limitation.** Data is used for the pilot, safety and the agreed evaluation.
* **Retention.** Raw gateway data 12 months; survey data 24 months anonymised; consent
  records for the service plus 3 years; financial records 7 years.
* **Access control.** Role-based access; no household-level data in the public release.
* **Anonymisation.** Public data is aggregated to the DT level; household IDs are
  replaced.
* **Grievance.** A named data protection contact and a response timeline.
* **Breach notification.** Notify the DISCOM and affected households without undue delay.

## 17. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| DISCOM approval delayed | High | High | Start with a letter of intent; use an existing RDSS site; keep the bench demo ready |
| Meter cannot hold a load-limit profile | Medium | High | Test the profile on **at least 200 meters** of the treatment DT, through the HES, before enrolment (the tranche-1 gate); have a fallback relay/actuator plan |
| Battery siting rejected | Medium | High | Survey three sites; use a containerised certified unit; community consultation |
| Households refuse the band | Medium | Medium | Co-design the band; start at 1,000 W; explain the opt-out; measure acceptance |
| Inverter owners refuse the relay | Medium | Medium | Pay above wear; make it optional; show the reserve and opt-out |
| Data quality poor | Medium | High | Weekly completeness review; voltage monitors; backup logging |
| Theft or vandalism | Low | Medium | Secure enclosure; community ownership; insurance |
| Cyber incident | Low | High | Network isolation; no inbound ports; HMAC-authenticated radio frames (not encrypted) with a key-rotation plan; incident plan |
| Staff turnover | Medium | Medium | Train two operators; document the runbook |
| Seasonality | High | Medium | Baseline in the same season; use a control DT; report weather |
| Compensation delays | Medium | Medium | Pre-fund the first quarter; publish the payment schedule |
| Evaluation bias | Medium | Medium | Pre-register; blinded analysis; independent statistician |

## 18. Deliverables

1. Registered protocol and consent forms.
2. Data dictionary and data-sharing agreement.
3. Safety plan and incident log.
4. Weekly data-quality dashboard.
5. Interim report at week 6.
6. Final report with the pre-registered analysis.
7. Cost report with actuals.
8. Policy brief for the state commission and DISCOM.
9. Anonymised DT-level dataset and code.
10. Stage B decision memo.

## 19. What the pilot will not prove

* It will not prove the system works in every Indian state.
* It will not prove a positive DISCOM NPV; the base case is negative.
* It will not prove cyber-security; that needs a separate review.
* It will not prove the forecast is production-grade; the forecast is a supporting input.
* It will not prove the hardware is certified; the field system uses certified components
  from partners.
* It will not prove causality beyond the matched-pair design; Stage B is needed for that.

## 20. References

* `docs/EVIDENCE_INDEX.md` - what the simulation and bench evidence support.
* `docs/RELIABILITY_METRICS.md` - endpoint definitions.
* `docs/EQUITY.md` - equity metrics and safeguards.
* `docs/POLICY_ALIGNMENT.md` - regulatory context.
* `docs/OWNERSHIP_MODEL.md` - cost model.
* `docs/HARDWARE.md` - bench prototype and safety scope.
* `docs/LIMITATIONS.md` - honest limits.
* DPDP Act 2023: https://www.meity.gov.in/
* CEA Distribution Code: https://cea.nic.in/
* RDSS: https://rdss.gov.in/
