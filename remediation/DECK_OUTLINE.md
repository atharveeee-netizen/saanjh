# SAANJH: judge deck and video outline

**Audience:** Schneider Electric Yuva Yodha 2026 judges, Grid Reliability & Renewable Intermittency track.
**Format:** about 12 slides; a 5-minute talk of roughly 25 s per slide plus a demo; PPTX and PDF.

**Rules:**
- Every number comes from `simulation/results/results.json`, `gateway/data/replay_summary.json` or the test counts, filled in at build time. No hand-typed figures.
- Every claim carries its evidence label: SIMULATED, TESTED, SEEDED REPLAY, LOOPBACK or BENCH: control path in progress.

## Story (one message per slide)
1. **Title.** SAANJH: keep every home's essentials on when the grid runs short. Team, track, a one-line promise.
2. **Problem.** Evening shortfalls → rotational shedding cuts whole feeders → homes lose everything, lights and fans included. Big stat: baseline outage hours per home per year (regime A LT-feeder baseline), with ESMI calibration. Visual: a dark/light house strip.
3. **Insight.** Smart meters are already being installed (RDSS count). A meter can *limit* a home's load instead of cutting it. Share the shortfall instead of rotating darkness. Prior art credited: Eskom load limiting, Reguant & Wagner, Brookings 2014.
4. **How it works.** Four mechanisms on one DT: essential band 1000→750→500 W, community battery, inverter relay above a 70% floor, appliance deferral. Simple diagram (reuse docs/architecture/system_architecture.png or redraw as shapes).
5. **The precondition (honest framing).** Today, SLDC orders lead to whole 11 kV feeders being opened, the DT goes dark and nothing local helps (regime B: all policies ≈ the same). SAANJH needs "keep the feeder on, trim per DT" through the meter head-end. That is the ask to DISCOMs and regulators.
6. **Results (regime A, 30 seeds).** Bar chart of essential-supply availability for four policies: LT-feeder baseline → per-home rotation → SAANJH without battery → SAANJH, for both DTs. Callout: most of the gain comes from the community battery. Footnote: shortfall outages only; meter trips counted.
7. **Fairness.** Low-income homes first: outage hours by segment, Gini disclosure, compensation for capped homes, USSD/SMS in Hindi and Marathi, band opt-out and a 750 W choice.
8. **Product.** Screenshots of the operator console (SLD, chart with CEA bands), the event approval with a named operator, SLDC intake, and the per-event household CSV. A phone-frame screenshot of the offline SHG app.
9. **Engineering trust.** Protocol v2: HMAC plus anti-replay; fail-safe relay (normally-closed contact = grid); watchdog; heartbeat; 70% reserve. Test counts: pytest N, firmware native N, e2e N, all in CI. One-board bench demo 7/7 (loopback), with hardware flashing pending.
10. **Economics (honest).** DISCOM NPV negative; payback never as a DISCOM asset. Right-sized new LFP beats second-life. A public-good case: value of lost load avoided per year, against cost. Ask: pilot grant, not equity.
11. **Pilot plan.** 3 milestones:
    - an AMISP band push to ≥200 meters (latency);
    - 4-week re-baselining plus a battery quote;
    - SERC/DISCOM M&V acceptance.
    Also the hardware bench build and a DISCOM letter.
12. **Close.** One line: "Share the shortfall, not the darkness." Plus a repo link and a QR code (optional).

**Speaker notes on every slide:** the voiceover text for that slide.

## Video (about 5 min): footage scenes from scratchpad/record/out
| # | Scene | Voiceover gist | Effects |
|---|---|---|---|
| 0 | Title card (deck slide 1) | Problem in 15 s | Fade in |
| 1 | Overview | DT-0423, the SLD, the shortfall window, CEA bands | Zoom on SLD, then chart tooltip |
| 2 | Event review | Modify ≠ approve, named approval, decision log | Highlight the status chip and the log row |
| 3 | SLDC intake | MW order → per-DT caps; feeder-open lockout | Zoom on the allocation table |
| 4 | Households | Per-event list, CSV export | Lower-third "consumer numbers are synthetic" |
| 5 | Reports | SAIFI/SAIDI, baseline vs SAANJH | Zoom on the summary row |
| 6 | What-if | Transparent energy balance | Slider highlight |
| 7 | Household channels | USSD Hindi, STOP consequence, SMS segments | Picture-in-picture phone frame |
| 8 | SHG offline app | Offline → queue → sync | Side-by-side with a "network: offline" badge |
| 9 | Terminal | 7/7 safety checks (loopback) | Typewriter; label "LOOPBACK (no hardware)" |
| 10 | Results slide | 4-policy chart, the precondition | Build bars one by one |
| 11 | Close | The ask | Fade out |
