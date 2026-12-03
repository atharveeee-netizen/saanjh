# Equity

**Purpose:** state who benefits, who pays, who decides, and what could go wrong. Equity is
a design constraint in SAANJH, not a communication layer added at the end.

## 1. What equity means here

SAANJH uses five working principles:

1. **Equal essential supply, not equal energy.** Every home gets a reliable floor for
   lights, fans, a fridge and phone charging. A home with an air-conditioner may use more
   energy when the grid is available; it does not get a higher floor during a shortfall.
2. **No upfront cost for low-income homes.** The community battery, gateway and meter
   band are funded by the DISCOM, a state programme, CSR or a community loan. A low-income
   household pays nothing up front and nothing monthly.
3. **Voice and consent.** The household hears the offer in its own language, can ask
   questions, can refuse, and can opt out at any time without penalty.
4. **Fair residual burden.** When outages remain, the project reports who bears them. It
   does not hide a rise in the Gini behind a fall in the average.
5. **Access without a smartphone.** SMS, voice and USSD are first-class channels, not
   afterthoughts.

## 2. Who benefits

| Group | How they benefit | Evidence or design choice |
|---|---|---|
| Low-income homes | Essential supply during shortfalls; no upfront cost | `low_income.json`; `results.json` by segment |
| Renters | Eligible for the band; no owner investment required | Pilot protocol, household eligibility |
| Women and girls | Lights, fans, phone charging and a safer evening at home; messages in the local language | Service blueprint; household messages |
| Elderly and medically vulnerable | Critical-load register; priority in the band and restoration | Pilot protocol, critical-load register |
| Children | Lighting for study; refrigeration for food and medicine | Essential band definition |
| Home-based workers | A floor for sewing machines, phones and small tools within the band | Essential band; pilot survey |
| Small shops on the DT | The same band, where the meter and wiring support it | Pilot extension; not in Stage A default |
| Inverter owners | Payment above battery wear and charging loss | `config/economics.yaml`; ownership model |
| The DISCOM | Reliability improvement, flexibility toward its obligation, lower unserved energy | `results.json`; `docs/OWNERSHIP_MODEL.md` |
| The feeder | Lower peak loading and fewer full disconnections | `results.json`; `overload.json` |

The benefit is not limited to the poor. A reliable DT helps every home and the DISCOM. The
equity question is whether the poor are included on fair terms, not whether they are the
only beneficiaries.

## 3. Who pays

| Cost | Who pays | Who does not pay |
|---|---|---|
| Community battery | DISCOM, state programme, CSR or community loan | Low-income households |
| Gateway and relay nodes | DISCOM or the asset owner | Low-income households |
| Meter load-limit integration | DISCOM (existing RDSS meter programme) | Households |
| Installation and safety | Asset owner | Households |
| Local operator | DISCOM or the asset owner | Households |
| Inverter compensation | DISCOM or the flexibility buyer | Households (they are paid) |
| Evaluation | Project budget or grant | Households |

The base-case DISCOM NPV is negative. That is a policy choice: the state is buying
reliability and equity, not a merchant return. The project reports the cost per
household-hour of essential supply (Rs 9 on the peri-urban DT and Rs 35 on the mixed urban
DT in the base case) so a regulator can compare it with alternatives.

## 4. Evidence from the committed results

### 4.1 Availability by segment

Source: `simulation/results/results.json` -> `annual`, 30 seeds.

**Peri-urban low-income DT** (250 homes; 70% low-income, 25% middle, 5% affluent)

| Segment | Baseline availability | SAANJH availability | Gain (points) | SAANJH outage hours/home/year | SAANJH banded hours/home/year |
|---|---:|---:|---:|---:|---:|
| Low-income | 56.2% | 98.0% | +41.9 | 10.84 | 0.19 |
| Middle | 64.7% | 98.4% | +33.8 | 10.79 | 2.23 |
| Affluent | 77.6% | 99.0% | +21.4 | 10.70 | 10.43 |

**Mixed urban DT** (200 homes; 40% low-income, 45% middle, 15% affluent)

| Segment | Baseline availability | SAANJH availability | Gain (points) | SAANJH outage hours/home/year | SAANJH banded hours/home/year |
|---|---:|---:|---:|---:|---:|
| Low-income | 54.6% | 99.6% | +45.0 | 0.70 | 0.02 |
| Middle | 62.5% | 99.6% | +37.1 | 0.74 | 0.17 |
| Affluent | 77.2% | 99.8% | +22.6 | 0.82 | 0.79 |

Two findings matter:

1. **The baseline is already unequal.** Low-income homes had lower essential availability
   under rotational shedding because they are less likely to own an inverter battery. The
   average hides this; the segment table shows it.
2. **SAANJH narrows the gap.** Low-income homes gain the most in percentage points. The
   residual outage hours are close across segments. Affluent homes bear more banded hours,
   because they have more load above the essential band. That is progressive.

### 4.2 The Gini trade-off

| Scenario | Gini of outage hours, baseline | Gini, SAANJH | Share of homes with any outage, baseline | Share, SAANJH |
|---|---:|---:|---:|---:|
| Peri-urban low-income | 0.0002 | 0.0163 | 100% | 98.7% |
| Mixed urban | 0.0006 | 0.1675 | 100% | 88.0% |

The Gini rises because the baseline disconnects everyone equally, while SAANJH leaves a
small residual outage concentrated on fewer homes. The absolute burden falls sharply:
240.3 -> 10.8 hours per home on the peri-urban DT, and 78.0 -> 0.7 hours on the mixed urban
DT. The project reports both facts. A regulator may prefer a different residual allocation
rule; the simulation can test one.

### 4.3 Low-income adoption and cost

Source: `simulation/results/low_income.json`.

| Route | Adoption | Essential availability | Capex (Rs) | Cost per home (Rs) | Simple payback (years) |
|---|---:|---:|---:|---:|---:|
| Inverter relays only | 0% | 73.2% | 72,420 | 290 | 2.4 |
| Inverter relays only | 100% | 79.4% | 134,920 | 540 | 2.5 |
| Shared 100 kWh battery | 0% | 97.95% | 16,82,420 | 6,730 | 10.7 |
| Shared 100 kWh battery | 100% | 98.97% | 17,44,920 | 6,980 | 11.0 |

The inverter-only route is cheap and pays back quickly, but it cannot carry a low-income
DT: even at 100% adoption it reaches only 79.4% availability. The community battery is the
route that reaches 98%. The equity case therefore depends on a shared asset, not on
means-tested household equipment.

## 5. Safeguards

### 5.1 Consent and opt-out

* Consent is read aloud in the household's language.
* The household chooses separately: the band, the relay, the survey and research use.
* Opt-out is available by button, SMS, USSD, phone or in person.
* Opt-out takes effect at the next control cycle and is logged.
* No penalty, no loss of existing supply, no effect on other schemes.

### 5.2 Critical-load register

A household with a medical or mobility critical load is flagged. The register is used for
the band, for restoration priority and for the local operator's visit list. It is not used
for marketing or billing.

### 5.3 Local-language and low-literacy channels

* Hindi and the local language; English as a fallback.
* Voice calls for households that cannot read.
* SMS and USSD for feature phones.
* A paper enrolment slip.
* Large text and high contrast in the operator app.

### 5.4 Local operator

The local operator is recruited from the community (RWA, self-help group or a local
electrician). The operator is paid, trained and auditable. The operator does not decide who
gets the battery; the DT does. The operator's log is visible to the DISCOM.

### 5.5 Grievance

* A named local operator and a phone number.
* A USSD/SMS complaint route.
* A response timeline (for example, 24 hours for a safety issue, 7 days for a billing or
  service issue).
* A monthly complaint report by category and segment.
* An ombudsperson for unresolved complaints.

### 5.6 Data minimisation

The gateway stores node ID, SoC, load and commands, not appliance-level data. The survey
collects only what the evaluation needs. Public data is aggregated to the DT level. The
household can ask what is stored and request correction.

### 5.7 No new disconnection penalty

Participation does not create a new reason to disconnect a home. The DISCOM's existing
non-payment rules continue to apply. A household that opts out is not penalised.

## 6. Risks to equity

| Risk | How it could happen | Mitigation |
|---|---|---|
| Elite capture | The battery is sited near better-off homes; the operator favours them | Community siting, transparent queue, DT-level service, audit |
| Operator bias | The operator enrols friends first or ignores complaints | Paid role, training, visible log, rotation, grievance |
| Gender data gap | The survey talks only to the male head of household | Interview women separately; report by gender; safe channels |
| Renter exclusion | The owner is asked for consent and refuses | Occupant consent for the band; owner consent only for installed equipment |
| Informal-connection exclusion | Homes without a meter are left out | Work with the DISCOM on regularisation; do not pretend the band covers unmetered homes |
| Digital exclusion | The service assumes a smartphone | SMS, voice, USSD, paper slip |
| Privacy harm | Load data reveals absence, illness or work patterns | Minimise, aggregate, restrict access, retention limit |
| Compensation delay | Inverter owners wait for payment | Pre-fund the first quarter; publish the schedule; pay monthly |
| Technology bias | The battery serves the homes with the best wiring | Survey wiring; include a wiring fix in the pilot budget |
| Residual-outage concentration | A few homes bear most of the remaining outages | Report Gini and max/median; test a rotation rule |
| Cost shifting | The poor pay through a tariff or a community loan they cannot service | No upfront cost; grant or DISCOM finance; publish the cash flows |

## 7. Design choices that protect equity

1. **The battery is at the DT, not in a rich cluster.** It serves every home on the DT.
2. **The meter band is universal.** It does not depend on inverter ownership.
3. **Inverter participation is optional and paid.** No household is forced to lend.
4. **The local operator is from the community.** The role is paid and auditable.
5. **The queue is transparent.** Enrolment and installation are logged.
6. **The band starts at 1,000 W and steps down.** A household is not cut to 500 W on day
   one.
7. **The critical-load register is separate from billing.**
8. **The public dataset is aggregated.** Household-level data is not released.
9. **The pilot reports a negative or null result.** A failed equity criterion is a
   finding, not a reason to change the endpoint.

## 8. What the pilot measures

| Metric | Why |
|---|---|
| Essential availability by segment | Did low-income homes gain as much? |
| SAIDI and SAIFI by segment | Is the absolute burden lower? |
| Gini, max, median and share affected | Is the residual burden fair? |
| Banded hours by segment | Who bears the curtailment? |
| Opt-out by segment | Is participation fair? |
| Complaints by category and segment | Are some homes ignored? |
| Time to restoration | Is the worst-served home fixed? |
| Satisfaction by segment and gender | Does the service feel fair? |
| Inverter compensation paid on time | Are contributors treated fairly? |
| Critical-load register coverage | Are vulnerable homes protected? |
| USSD/SMS usage | Are non-smartphone homes reached? |

The pilot should pre-register the equity analysis and report it even if the result is
unflattering.

## 9. Limitations

* **The segment split is a model assumption.** The peri-urban DT is 70% low-income; the
  mixed urban DT is 40%. A real DT will differ.
* **The survey is not yet run.** Household behaviour and willingness to accept are
  assumed, not measured.
* **The Gini is one summary.** It does not capture who is in the worst-served tail.
* **The model does not include caste, religion, gender or disability.** The pilot should,
  with consent and aggregation.
* **The economics are indicative.** The base-case NPV is negative; a grant or a regulated
  fee changes the distribution of who pays.
* **The pilot is not powered for small equity effects.** Stage B is needed for subgroup
  inference.

## 10. Related documents

* `docs/RELIABILITY_METRICS.md` - definitions of Gini, max/median and availability.
* `docs/EVIDENCE_INDEX.md` - claim-to-file map.
* `docs/PILOT_PROTOCOL.md` - consent, endpoints and governance.
* `docs/POLICY_ALIGNMENT.md` - consumer rights and data protection.
* `docs/OWNERSHIP_MODEL.md` - who pays.
* `docs/SERVICE_BLUEPRINT.md` - the household and operator journey.
* `simulation/results/low_income.json` - adoption curves.
* `simulation/results/results.json` - segment availability and Gini.
