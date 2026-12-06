"""Supply-shortfall model and the baseline load-shedding policy.

When regional supply cannot meet demand (typically as solar ramps down into the evening
peak, on hot high-demand days and on cloudy days), the grid operator orders DISCOMs to
cut load. We model these as shortfall EVENTS. During an event the DT must cut a fraction
s of the load it would otherwise draw:

    allocation A_t = (1 - s_t) x unmanaged DT demand_t        (no cap outside events)

Event generation per day (seeded, identical for every policy):
* count ~ Poisson(rate x stress_day), with
  stress_day = (day's peak residual demand / D_ref)^2 x (1 + cloudiness_day)
  so hot, high-demand days and cloudy days see more shortfalls  [ASSUMPTION: form]
* start time weighted by (residual demand_t / its daily max)^p, where
  residual = demand - SOLAR_SHARE x D_ref x solar availability (NASA POWER, REAL DATA)
* duration drawn from the ESMI outage-duration mix (REAL DATA, published): 30% under 1 h,
  33% 1-3 h, 37% over 3 h (capped at 5 h  [ASSUMPTION])
* depth s ~ Uniform(DEPTH_MIN, DEPTH_MAX)  [ASSUMPTION, varied in sensitivity runs]

``rate`` and ``p`` are calibrated so the BASELINE policy reproduces deficit_share x the
published ESMI evening (17:00-23:00) outage minutes exactly and comes as close as
possible to the all-day figure. Labelled CALIBRATED TO REAL DATA.

11 kV FEEDER-OPEN events. A share ``feeder_open_share`` of shortfall events (drawn per
event from a separate seeded stream, identical for every policy) is delivered the way
Indian DISCOMs usually shed load: the whole 11 kV feeder is opened at the substation. The
DT then has no supply at all (cut fraction 1.0): the smart-meter band does nothing, the
community battery is locked out by anti-islanding, and only homes with their own inverters
keep their backed-up circuits. The other events are DT-level cuts. The share is not
measured, so results are reported for two regimes: share 0 (DT-level allocation, SAANJH's
precondition, headline) and share 1 (11 kV feeder opening, today's practice); see
config grid.regimes.

Two baselines are reported, so the comparison is honest about granularity:

* "Today's practice (LT-feeder rotation)" (``baseline``): during a DT-level cut, whole LT
  feeders of the DT are disconnected in rotation (least cumulative shedding first) until
  the remaining demand fits the allocation. Every home on a shed feeder loses all supply;
  homes with inverters fall back on their own batteries. This is still finer than opening
  the whole 11 kV feeder, but it is COARSER than SAANJH, which acts home by home through
  smart meters: part of SAANJH's gain over this baseline comes from granularity alone.
* "Per-home rotation" (``baseline_per_home``): the same smart-meter granularity as SAANJH
  (disconnect individual homes, least cumulative outage first, critical homes last) but
  none of SAANJH's flexibility (no relays, appliance deferral, bands or battery). The gap
  between this baseline and SAANJH is what the coordination and the battery add.

The outage calibration targets the LT-feeder baseline, because ESMI measures today's
practice.
"""
import zlib

import numpy as np

SOLAR_SHARE = 0.3
DEPTH_MIN, DEPTH_MAX = 0.15, 0.45
MAX_EVENT_MIN = 300
NO_LIMIT = 1e9


def day_seed(seed, day_index, stream):
    return zlib.crc32(f"{seed}/{day_index}/{stream}".encode())


class ShortfallModel:
    def __init__(self, rate, concentration, d_ref_kw, duration_mix, step_min=15,
                 depth=(DEPTH_MIN, DEPTH_MAX), feeder_open_share=0.0):
        self.feeder_open_share = float(feeder_open_share or 0.0)
        self.rate = rate
        self.p = concentration
        self.d_ref_kw = d_ref_kw
        self.duration_mix = duration_mix
        self.step_min = step_min
        self.depth = depth

    def stress(self, demand_kw, solar_idx, cloudiness):
        residual = demand_kw - SOLAR_SHARE * self.d_ref_kw * solar_idx
        return (max(residual.max(), 0) / self.d_ref_kw) ** 2 * (1 + cloudiness), residual

    def events(self, seed, day_index, demand_kw, solar_idx, cloudiness):
        """Return a list of (start_step, n_steps, depth) for one day."""
        rng = np.random.default_rng(day_seed(seed, day_index, "shortfall"))
        stress, residual = self.stress(demand_kw, solar_idx, cloudiness)
        n = rng.poisson(self.rate * stress)
        if n == 0:
            return []
        w = np.clip(residual / max(residual.max(), 1e-9), 0, None) ** self.p
        w = w / w.sum() if w.sum() > 0 else np.full(len(w), 1 / len(w))
        mix = self.duration_mix
        out = []
        for _ in range(n):
            start = int(rng.choice(len(w), p=w))
            u = rng.random()
            if u < mix["under_1h"]:
                minutes = rng.uniform(15, 60)
            elif u < mix["under_1h"] + mix["one_to_3h"]:
                minutes = rng.uniform(60, 180)
            else:
                minutes = rng.uniform(180, MAX_EVENT_MIN)
            steps = max(1, int(round(minutes / self.step_min)))
            out.append((start, steps, float(rng.uniform(*self.depth))))
        return out

    def feeder_open_flags(self, seed, day_index, n_events):
        """Which of the day's events open the whole 11 kV feeder (separate seeded stream,
        so the event times, durations and depths are unchanged by this option)."""
        if n_events == 0 or self.feeder_open_share <= 0:
            return np.zeros(n_events, dtype=bool)
        rng = np.random.default_rng(day_seed(seed, day_index, "feeder_open"))
        return rng.random(n_events) < self.feeder_open_share

    def depth_profile(self, events, steps, open_flags=None):
        """Cut fraction per block; overlapping events take the deeper cut. A feeder-open
        event is a cut of 1.0 (no supply). Events that run past midnight are truncated (the
        next day's events are drawn separately)."""
        s = np.zeros(steps)
        for i, (start, n, depth) in enumerate(events):
            d = 1.0 if open_flags is not None and open_flags[i] else depth
            s[start:start + n] = np.maximum(s[start:start + n], d)
        return s

    def open_profile(self, events, steps, open_flags):
        """Boolean per block: the 11 kV feeder is open."""
        m = np.zeros(steps, dtype=bool)
        for i, (start, n, _) in enumerate(events):
            if open_flags[i]:
                m[start:start + n] = True
        return m

    def allocation(self, depth, demand_kw):
        return np.where(depth > 0, (1 - depth) * demand_kw, NO_LIMIT)


def rotation_order(kw, cum_shed, spell=None, slot_blocks=1, critical=None):
    """Order in which units (LT feeders or homes) are switched off for one block.

    Units already off for fewer than ``slot_blocks`` consecutive blocks come first (a
    rotation slot is not cut short while the shortfall lasts); then the others, least
    cumulative disconnection first and largest load first among equals; units that have
    just completed a full slot go last. Critical homes go after every other home."""
    idx = np.arange(len(kw))
    sp = np.zeros(len(kw)) if spell is None else np.asarray(spell)
    keep = (sp > 0) & (sp < slot_blocks)
    done = sp >= slot_blocks
    tier = np.where(keep, 0, np.where(done, 2, 1))
    crit = np.zeros(len(kw)) if critical is None else np.asarray(critical, dtype=float)
    return idx[np.lexsort((-np.asarray(kw), np.asarray(cum_shed), tier, crit))]


def _update_spell(spell, shed):
    if spell is not None:
        spell[:] = np.where(shed, spell + 1, 0)


def rotational_shedding(feeder_kw, allocation_kw, cum_shed, spell=None, slot_blocks=1):
    """Baseline decision for one block.

    feeder_kw: demand per LT feeder; cum_shed: cumulative shed blocks per feeder
    (updated in place); spell: consecutive blocks each feeder has been off (updated in
    place; None = no rotation slot). Returns a boolean mask of shed feeders."""
    shed = np.zeros(len(feeder_kw), dtype=bool)
    remaining = feeder_kw.sum()
    if remaining <= allocation_kw:
        _update_spell(spell, shed)
        return shed
    for f in rotation_order(feeder_kw, cum_shed, spell, slot_blocks):
        if remaining <= allocation_kw:
            break
        shed[f] = True
        remaining -= feeder_kw[f]
    cum_shed += shed
    _update_spell(spell, shed)
    return shed


def per_home_rotation(draw_kw, allocation_kw, cum_shed, critical=None, spell=None, slot_blocks=1):
    """Per-home baseline for one block: disconnect individual homes (see rotation_order)
    until the remaining draw fits the allocation. ``cum_shed`` and ``spell`` are updated
    in place."""
    n = len(draw_kw)
    shed = np.zeros(n, dtype=bool)
    excess = float(draw_kw.sum() - allocation_kw)
    if excess <= 0:
        _update_spell(spell, shed)
        return shed
    cand = np.where(draw_kw > 0)[0]
    crit = None if critical is None else np.asarray(critical)[cand]
    sp = None if spell is None else np.asarray(spell)[cand]
    order = cand[rotation_order(draw_kw[cand], cum_shed[cand], sp, slot_blocks, crit)]
    cum = np.cumsum(draw_kw[order])
    k = min(int(np.searchsorted(cum, excess - 1e-9)) + 1, len(order))
    shed[order[:k]] = True
    cum_shed += shed
    _update_spell(spell, shed)
    return shed


def baseline_outage_minutes(feeder_matrix, homes_per_feeder, depth, hours, step_min,
                            evening=(17, 23), slot_blocks=1):
    """Mean outage minutes per home per day (all day, evening window). A cut of 1.0 is
    an open 11 kV feeder: every home is out."""
    k, T = feeder_matrix.shape
    cum = np.zeros(k)
    spell = np.zeros(k)
    total = feeder_matrix.sum(axis=0)
    shed_homes = np.zeros(T)
    prev = -2
    for t in np.where(depth > 0)[0]:
        if t != prev + 1:
            spell[:] = 0  # no cut in between: every feeder is back on
        prev = t
        if depth[t] >= 1.0:
            shed_homes[t] = homes_per_feeder.sum()
            spell[:] = 0
            continue
        mask = rotational_shedding(feeder_matrix[:, t], (1 - depth[t]) * total[t], cum, spell, slot_blocks)
        shed_homes[t] = homes_per_feeder[mask].sum()
    n = homes_per_feeder.sum()
    days = T * step_min / 1440
    per_home = shed_homes / n * step_min
    ev = (hours >= evening[0]) & (hours < evening[1])
    return per_home.sum() / days, per_home[ev].sum() / days


def calibrate_shortfall(feeder_matrix, homes_per_feeder, solar_idx_days, cloudiness_days,
                        hours, step_min, target_daily, target_evening, d_ref_kw,
                        duration_mix, steps_per_day=96, seed=0, feeder_open_share=0.0,
                        depth=(DEPTH_MIN, DEPTH_MAX), slot_blocks=1):
    """Find (rate, p): bisect ``rate`` to hit the evening target for each p on a grid,
    keep the p whose all-day minutes are closest to the daily target."""
    days = feeder_matrix.shape[1] // steps_per_day
    total = feeder_matrix.sum(axis=0)

    def depth_series(rate, p):
        m = ShortfallModel(rate, p, d_ref_kw, duration_mix, step_min, depth, feeder_open_share)
        out = []
        for d in range(days):
            sl = slice(d * steps_per_day, (d + 1) * steps_per_day)
            ev = m.events(seed, d, total[sl], solar_idx_days[d], cloudiness_days[d])
            out.append(m.depth_profile(ev, steps_per_day, m.feeder_open_flags(seed, d, len(ev))))
        return np.concatenate(out)

    best = None
    for p in (0.0, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0):
        lo, hi = 0.0, 8.0
        for _ in range(22):
            mid = (lo + hi) / 2
            _, evening = baseline_outage_minutes(feeder_matrix, homes_per_feeder,
                                                 depth_series(mid, p), hours, step_min,
                                                 slot_blocks=slot_blocks)
            if evening > target_evening:
                hi = mid
            else:
                lo = mid
        rate = (lo + hi) / 2
        daily, evening = baseline_outage_minutes(feeder_matrix, homes_per_feeder,
                                                 depth_series(rate, p), hours, step_min,
                                                 slot_blocks=slot_blocks)
        err = abs(daily - target_daily)
        if best is None or err < best["daily_error"]:
            best = {"rate": float(rate), "concentration": float(p),
                    "daily_minutes": float(daily), "evening_minutes": float(evening),
                    "daily_error": float(err)}
    best.update({"target_daily_minutes": float(target_daily),
                 "target_evening_minutes": float(target_evening), "d_ref_kw": float(d_ref_kw)})
    return best
