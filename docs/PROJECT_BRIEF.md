# SAANJH project brief (source of truth for all work in this repo)

> This is the Round 1 brief. The Prototype Phase additionally required a worked
> hardware prototype, which is now included as firmware and gateway software
> with a bench checklist in `docs/HARDWARE.md`. The "no hardware" line below is
> the original Round 1 expectation, not the current deliverable.

## The hackathon
Schneider Electric Yuva Yodha 2026, track "Grid Reliability & Renewable Intermittency".
The solution must:
- keep electricity dependable when renewable supply falls below demand,
- be deployable and operable at neighbourhood / distribution-transformer level,
- be genuinely affordable for low-income urban and peri-urban communities,
- give the DISCOM data, forecasts or demand-response signals.
Required deliverables: solution write-up, architecture diagram (energy, data and money
flows), design artefacts (UX, service design, data/model design), optional software
prototype, a measurable reliability improvement against a defined baseline (outage hours
or supply availability during intermittency windows), and an ownership / O&M model with
unit economics for low-income communities. No hardware build is expected.

## What SAANJH is
An essential-supply layer for a distribution transformer (DT). During renewable-deficit
windows, every home on the DT keeps its essential loads (lights, fans, fridge, phone
charging) running, instead of the whole feeder being load-shed. It combines:
1. Essential-band load limiting through the smart meters DISCOMs are already installing
   (cap each home at a configurable essential power band instead of disconnecting it).
2. A shared community battery at the DT for homes that own no storage (new LFP and
   second-life EV packs are compared; new LFP comes out better over the asset's life).
3. Flexibility from homes that can offer it: inverter batteries (via a relay on the
   inverter's mains input that puts the inverter in backup mode) and deferrable appliances
   (only where an actuator such as a smart plug or contactor is installed).
4. A probabilistic deficit forecast that tells the operator when to pre-charge the
   community battery and when to schedule flexibility.
5. DISCOM-facing signals and reports over OpenADR 2.0b. Flexibility could count toward a
   Demand Flexibility Portfolio Obligation where one exists. UP, the modelled state, has
   none, and whether a DT battery counts is unconfirmed.

SAANJH only helps if the DISCOM keeps the 11 kV feeder on and trims load per DT through
the meter head-end, instead of opening the whole feeder (see `docs/OPERATIONS.md`).

## Facts we rely on (from 2026 research; cite these, never inflate them)
- Demand-flexibility obligations (see `docs/POLICY_ALIGNMENT.md` for sources):
  - Rajasthan finalised its DF/DSM regulations in April 2026: 0.25% of the previous
    year's peak in FY 2026-27, rising to 2% in FY 2029-30, with ₹0.20 crore per MW above
    target.
  - Karnataka notified its regulations in March 2026.
  - Maharashtra's 2024 regulations are still a draft (3% in year 1, rising to 7% by year
    5, as proposed).
  - Uttar Pradesh has none that we found.
- Existing Indian DR pilots target participating affluent/commercial loads: JVVNL Jaipur raises AC setpoints by 1 °C
  for ~2,000 homes (~1 MW expected); BSES Yamuna runs automated demand response for enrolled
  consumers in Delhi (earlier drafts cited a 17–20% figure that lacked a primary source in this
  repository and has been removed). SAANJH is different: it protects essential supply for everyone.
- About 5.5–5.7 crore smart meters were installed under RDSS by mid-2026 (7.24 crore
  smart meters nationally on 30 June 2026, per a Parliament reply), against about 20
  crore sanctioned. AMISPs own and run the meters and head-ends under DBFOOT/TOTEX
  contracts, so bulk band pushes need a change request. UP withdrew mandatory prepaid
  mode in May 2026 after protests. Time-of-Day tariffs
  apply once a consumer has a smart meter (solar hours 10–20% cheaper, peak 10–20% dearer).
- Load limiting instead of blackouts has precedent:
  - Eskom (South Africa) limits smart-meter customers, for example from 60 A to 10 A,
    instead of lower-stage load-shedding.
  - Reguant & Wagner, "Smart Power Limits" (NBER w34196), argue that power limits beat
    rolling blackouts on welfare.
  - Brookings India proposed a guaranteed minimum supply instead of load-shedding in 2014.
- DT-level batteries already exist in India: Tata Power-DDL's community battery (2021) and
  its ADB-funded DT-level pilot, and JVVNL's DT-level sodium-ion pilot (2026). Tata
  Power-DDL has used OpenADR 2.0b since 2015. See `docs/RELATED_WORK.md`.
- Load limiting is not a disconnection ground under the Electricity Act, so it needs SERC
  approval. DT batteries fall under the CEA BESS safety regulations (Chapter XA).
- Inverter ownership is low: an IIT Madras study of six states found only 4–5% of
  households own inverters, concentrated among affluent households. Urban ownership is
  higher but nowhere near 70%. Never claim 70%.
- Typical Indian household load (Prayas eMARC smart-meter data): night 100–150 W, evening
  peak around 9 pm of 200–250 W per household in non-summer months; AC-owning homes about
  600 W and water-heater homes about 500 W at their peaks.
- Real outage data: Prayas ESMI provides minute-wise voltage data for a few hundred
  locations across India (watchyourpower.org, Harvard Dataverse). Treat voltage < 130 V
  as an outage minute.
- Time-series foundation models (Chronos-2, Moirai-2, TimesFM) forecast zero-shot. A Feb
  2026 benchmark found the best reach ~47% lower error than seasonal-naive day-ahead, and
  Chronos-2 gave well-calibrated prediction intervals.
- Second-life EV batteries are commercial in India (e.g. Lohum, Nunam). Treat cost as a
  range (assume 40–70% of new LFP pack cost) and run sensitivity on it. The economics
  engine compares them with new LFP.

## Reference URLs
- https://www.deccanherald.com/amp/story/opinion/a-future-in-flexible-power-4073955
- https://www.business-standard.com/industry/news/jaipur-discom-first-in-india-to-deploy-adr-for-household-peak-load-control-126062200689_1.html
- https://resolven.com/blog/virtual-power-plants-explained
- https://kashmirlife.net/jammu-kashmir-installs-9-71-lakh-smart-meters-under-rdss-64-8-per-cent-of-sanctioned-target-centre-445114/
- https://www.eskom.co.za/distribution/wp-content/uploads/2024/01/20240129-SMART-METER-BROCHURE-rev2.pdf
- https://www.ipr.northwestern.edu/documents/working-papers/2026/wp-26-07.pdf
- https://sciforum.net/paper/30778
- https://energy.prayaspune.org/electricity-load-patterns
- https://energy.prayaspune.org/our-work/article-and-blog/esmi-in-uttar-pradesh
- https://arxiv.org/abs/2602.10848
- https://wri-india.org/perspectives/second-charge-unlocking-second-life-potential-ev-batteries
- https://rmi.org/insight/envisioning-a-national-grid-flexibility-programme-for-india

## Ground rules for every change
1. Never invent data or results. Every number shown in the README, write-up or UI must be
   produced by code in this repo and read from a results file. No hardcoded result numbers
   in docs or UI.
2. Label everything as REAL DATA, CALIBRATED TO REAL DATA, or SIMULATED.
3. Physical sanity always holds: delivered battery power never exceeds the sum of inverter
   ratings; energy is conserved (discharge, recharge and losses all accounted for);
   recharging adds load to the feeder; deferred load comes back later (rebound).
4. Round displayed numbers to sensible precision (kW to 1 decimal, % to whole numbers).
5. Keep changes small and reviewable. Run tests after each change. Summarise what changed.
6. If something can't be done (no internet, missing package), say so, implement a clearly
   labelled fallback, and leave a TODO. Never silently fake it.
