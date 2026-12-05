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
| Renters | Eligible for the band and the battery; no roof, ownership or investment needed. Rooftop-solar subsidies (PM Surya Ghar) require a home with a suitable roof owned by the applicant, so they do not reach renters ([myScheme](https://www.myscheme.gov.in/schemes/pmsgmb); [The Wire](https://m.thewire.in/article/energy/rooftop-solar-scheme-access)) | Enrolment by meter |
| Women and girls | Lights, fans, phone charging and a safer evening at home; messages in the local language | Service blueprint; household messages |
| Elderly and medically vulnerable | Critical-load register; priority in the band and restoration | Pilot protocol, critical-load register |
| Children | Lighting for study; refrigeration for food and medicine | Essential band definition |
| Home-based workers | A floor for sewing machines, phones and small tools within the band | Essential band; pilot survey |
| Small shops on the DT | The same band, where the meter and wiring support it | Pilot extension; not in Stage A default |
| Inverter owners | Payment above battery wear and charging loss | `config/economics.yaml`; ownership model |
| Capped households | A modelled payment per hour held at the band and per meter trip | `band_compensation_per_home_hour`, `meter_trip_compensation_per_trip` in `config/economics.yaml` |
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
| Compensation for capped homes | DISCOM | Households (they are paid) |
| Evaluation | Project budget or grant | Households |

The DISCOM NPV is negative and the scheme never pays back as a DISCOM asset. That is a
policy choice: the state is buying reliability and equity, not a merchant return. The
project reports the cost per household-hour of essential supply (see the README results
block) so that a regulator can compare it with alternatives.

## 4. Evidence from the committed results

All numbers are SIMULATED (30 seeds) and are rendered from `simulation/results/results.json`.
They are not copied here, so they cannot go stale.

### 4.1 Availability by segment

The segment table (low-income, middle, affluent, for every policy) is the generated
`results:annual` block in [`WRITEUP.md`](WRITEUP.md#6-reliability-results-against-a-defined-baseline).
The source is `annual.scenarios.<dt>.<policy>.by_segment`.

What to look for:

1. **The baseline is already unequal.** Low-income homes have lower essential
   availability under rotation, because few of them own an inverter.
2. **Who bears the band.** Banded hours fall mostly on homes with load above the band,
   which are mostly better-off homes.
3. **Feeder-open hours hit everyone equally.** No DT-level scheme changes them.

### 4.2 The Gini rises: disclosure

Under today's practice every home on a rotated feeder is cut, so outage hours are spread
almost equally and the Gini is close to zero. SAANJH removes most outage hours, but the
hours that remain fall on fewer homes: those tripped by their meter, or those disconnected
singly as a last resort. So **the Gini of outage hours rises even as the total falls.**

In the DT-level allocation regime (feeder kept on), the Gini of outage hours goes from
{{TBD:regimeA.peri_urban_low_income.baseline.fairness_outage_gini}} under today's practice
to {{TBD:regimeA.peri_urban_low_income.saanjh.fairness_outage_gini}} under SAANJH on the
peri-urban DT, and from {{TBD:regimeA.mixed_urban.baseline.fairness_outage_gini}} to
{{TBD:regimeA.mixed_urban.saanjh.fairness_outage_gini}} on the mixed urban DT. The share of
homes with any outage falls from
{{TBD:regimeA.peri_urban_low_income.baseline.share_of_homes_with_outage}} to
{{TBD:regimeA.peri_urban_low_income.saanjh.share_of_homes_with_outage}} (peri-urban).
When 11 kV feeder-open events are included, those shared hours dominate and the Gini stays
near zero for every policy.

We report both facts. A regulator may prefer a different rule for allocating the
residual outages, and the simulation can test one (for example, rotating last-resort
disconnections across homes).

### 4.3 Low-income routes

`simulation/results/low_income.json` compares inverter relays only, the shared battery
only, and both, across adoption levels. Inverter relays are cheap but cannot carry a
low-income DT, because few homes own inverters. The shared battery is the route that
reaches near-full essential supply. The equity case therefore depends on a shared asset,
not on means-tested household equipment. For costs, use the NPV figures in
[`OWNERSHIP_MODEL.md`](OWNERSHIP_MODEL.md). The simple-payback column in older drafts
ignored battery replacement and has been withdrawn.

## 5. Safeguards

### Consent script

The local operator reads this aloud in the household's language before enrolment. It is
built into the operator app (`#/operator`, "Consent"), in English, Hindi and Marathi, and
the operator must tick "read aloud" before the enrolment is saved. English text:

1. "SAANJH keeps essential power (fans, lights, fridge, phone) on in your home during
   load-shedding."
2. "During load-shedding your home may be limited to 500 watts. Using more can trip the
   meter for 5 minutes."
3. "If you have an inverter, a little of its battery may be used during load-shedding; it
   never goes below 70% and you earn credits."
4. "Your information is used only for this service."
5. "You can leave at any time by sending STOP or through USSD. Do you agree?"

The Hindi and Marathi versions were reviewed by Claude. A native-speaker review is still
required before any pilot.

The script says plainly that the meter can trip. After the UP prepaid-meter protests
(see [`POLICY_ALIGNMENT.md`](POLICY_ALIGNMENT.md#215-uttar-pradesh-the-prepaid-smart-meter-rollback)),
a household that is surprised by a trip is a household lost.

### No income labelling at enrolment

The enrolment form asks only for the meter number, whether the home has an inverter, any
critical load and the consent. It does **not** ask the operator to label a household, or
its neighbours, as "low-income" or "well-off". Segment results in this repository come
from the simulation's assumed fleet, not from labels on real people. A pilot that needs
income data should collect it in a separate, consented, anonymised survey.

### Band choice for homes without an inverter

Most low-income homes have no inverter, so for them "opt out" cannot mean "don't use my
battery". Their choices are:

* **Stay in (default):** the essential band during an event, stepping down from 1,000 W
  to 750 W to 500 W only as far as needed.
* **B750:** ask for the 750 W band. In a deep shortfall the gateway may still lower it to
  500 W.
* **STOP:** leave the band. During load-shedding the home may then be fully disconnected
  instead. The household is told this before the opt-out takes effect.
* **START:** rejoin.

These are in the SMS flow (`#/household/messages`) and on the status page
(`#/household/status`).

### Compensation for capped homes

A home held at the band, or tripped by its meter, bears a real cost even without an
inverter. The economics include a payment per capped hour and per trip
(`band_compensation_per_home_hour`, `meter_trip_compensation_per_trip` in
`config/economics.yaml`). These are modelled cost lines with assumed rates, not an
approved tariff. The SERC approval for load limiting should set them.

### Consent and opt-out

* Consent is read aloud in the household's language.
* The household chooses separately: the band, the relay, the survey and research use.
* Opt-out is available by button, SMS, USSD, phone or in person.
* Opt-out takes effect at the next control cycle and is logged.
* No penalty, no loss of existing supply, no effect on other schemes.

### Critical-load register

A household with a medical or mobility critical load is flagged. The register is used for
the band, for restoration priority and for the local operator's visit list. It is not used
for marketing or billing.

### Local-language and low-literacy channels

* Hindi and the local language; English as a fallback.
* Voice calls for households that cannot read.
* SMS and USSD for feature phones.
* A paper enrolment slip.
* Large text and high contrast in the operator app.

### Local operator

The local operator is recruited from the community (RWA, self-help group or a local
electrician). The operator is paid, trained and auditable. Two existing models fit:

* **Vidyut Sakhi (Uttar Pradesh):** women from SHGs collecting electricity bills door to
  door for a commission. More than 30,000 women were onboarded by FY25 and over 16,000
  are reported active ([CEEW](https://www.ceew.in/publications/women-empowerment-in-rural-up-lessons-from-vidyut-sakhis);
  [Free Press Journal](https://www.freepressjournal.in/uttar-pradesh/ups-16000-vidyut-sakhis-collect-153-crore-electricity-bills-earn-454-crore-through-commissions)).
* **DAY-NRLM SHG enterprises**, with Kudumbashree (Kerala's State Rural Livelihoods
  Mission and a DAY-NRLM National Resource Organisation) as the enterprise-support model
  ([Kudumbashree](https://www.kudumbashree.org/pages/68)).

The SAANJH operator should not collect money from households. Keeping enrolment separate
from bill collection avoids linking the band to payment status. The operator does not decide who
gets the battery; the DT does. The operator's log is visible to the DISCOM.

### Grievance

* A named local operator and a phone number.
* A USSD/SMS complaint route.
* A response timeline (for example, 24 hours for a safety issue, 7 days for a billing or
  service issue).
* A monthly complaint report by category and segment.
* An ombudsperson for unresolved complaints.

### Data minimisation

The gateway stores node ID, SoC, load and commands, not appliance-level data. The survey
collects only what the evaluation needs. Public data is aggregated to the DT level. The
household can ask what is stored and request correction.

### No new disconnection penalty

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
* **The economics are simulated.** The NPV is negative; a grant or a regulated fee changes
  who pays. Compensation rates for capped homes are assumptions.
* **The text is not yet native-reviewed.** Hindi and Marathi need a native-speaker review.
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
* `docs/OPERATIONS.md` - the operating model, including meter trips.
* `simulation/results/results.json` - segment availability and Gini.
