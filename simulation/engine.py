"""Year-long DT simulation for a scenario under a baseline policy or SAANJH.

Policies:
    baseline            today's practice: whole LT feeders of the DT shed in rotation
    baseline_per_home   per-home rotation through smart meters (SAANJH's granularity,
                        none of its flexibility)
    saanjh              the SAANJH dispatcher (run with cb_override capacity 0 for
                        "SAANJH without the community battery")

During an 11 kV feeder-open event (a share of shortfall events, see simulation/deficit.py)
every policy loses the whole DT: nothing is dispatched and the community battery is locked
out (anti-islanding); inverter homes ride through on their own batteries.

Phase 2 (config ``islanding.enabled``, off by default): with a battery, SAANJH instead
isolates the DT from the dead feeder and runs its LT side as an island. Supply from the
grid is zero, homes are held at the essential band, the battery follows the load exactly
(there is nowhere to export to), and homes it cannot carry are rotated. Every event pays
two changeovers of dark time, counted as outage. See docs/ISLANDING.md.

IS 16444 meter behaviour: while an essential band is active, a home whose highest
sustained demand exceeds its band trips and reconnects after a delay; after reconnecting
it trips again if it is still over the band (a fresh peak-to-average draw), and after
``lockout_after_trips`` trips in one event the meter stays open until the event ends
(config essential_band.meter_trip). Trip and lockout time are outage: they count in
outage_hours_per_home, SAIDI and lost essential supply.

Disconnection rotation (baselines and SAANJH's last resort) runs in slots of
grid.rotation_slot_min: a unit switched off stays off for up to one slot while the cut
lasts. An interruption is counted once per contiguous spell off supply per home.

Both policies see identical inputs for a given seed: the same homes, the same appliance
use (generated per day from seeded streams), the same weather and the same supply
allocation. Per-block physics:

    home grid draw = appliance demand - rooftop PV - battery-served load
                     - deferred appliance load + rebound + inverter recharge
    (shed homes draw nothing; their PV trips off; inverters carry backed-up circuits)
    DT net load    = sum of home draws - community battery discharge + its charging

Energy balance per home and block (tested):
    desired = served from grid/PV + served from own battery + deferred
              + curtailed by the band + unserved while disconnected
"""
import json
import os
import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from simulation.config import load_config, repo_path
from simulation.deficit import (ShortfallModel, calibrate_shortfall, day_seed,
                                per_home_rotation, rotational_shedding)
from simulation.dispatcher import Decision, DeficitDispatcher
from simulation.fleet import HomeFleet
from simulation.mechanisms.appliance_flex import ApplianceFlexFleet
from simulation.mechanisms.community_battery import CommunityBattery
from simulation.mechanisms.essential_band import EssentialBand
from simulation.mechanisms.inverter_relay import InverterFleet
from simulation.voltage import linear_tail_voltage
from simulation.weather import Weather

COOLING = ("fans", "cooler", "ac", "ac_day")
CALIBRATION_CACHE = repo_path("simulation", "results", "allocation_calibration.json")
POLICIES = ("baseline", "baseline_per_home", "saanjh")
STATE_NORMAL, STATE_BANDED, STATE_SHED, STATE_TRIPPED, STATE_LOCKED = 0, 1, 2, 3, 4
_CAL_MEMO = {}


def save_calibrations(entries):
    """Merge per-seed calibrations (computed in worker processes) into the cache file."""
    if not entries:
        return
    cache = {}
    if os.path.exists(CALIBRATION_CACHE):
        with open(CALIBRATION_CACHE, "r", encoding="utf-8") as f:
            cache = json.load(f)
    cache.update(entries)
    cache = dict(sorted(cache.items()))
    tmp = CALIBRATION_CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=1)
    os.replace(tmp, CALIBRATION_CACHE)


def _phase_feeder(fleet, draw, banded, shed):
    """Per-phase load and per-LT-feeder load and counts for one block (recorded days only)."""
    ph = np.bincount(fleet.phase, weights=draw, minlength=3)
    k = fleet.n_lt_feeders
    fkw = np.bincount(fleet.feeder, weights=draw, minlength=k)
    fb = np.bincount(fleet.feeder, weights=banded.astype(float), minlength=k)
    fs = np.bincount(fleet.feeder, weights=shed.astype(float), minlength=k)
    out = {"phase_r_kw": float(ph[0]), "phase_y_kw": float(ph[1]), "phase_b_kw": float(ph[2])}
    for i in range(k):
        out[f"feeder_{i + 1}_kw"] = float(fkw[i])
        out[f"feeder_{i + 1}_banded"] = int(fb[i])
        out[f"feeder_{i + 1}_shed"] = int(fs[i])
    return out


def _clock(hour, end=False):
    """HH:MM for a block start. ``end=True`` marks an end time: an end that falls on the
    day boundary (hour 0 of the next day) is shown as "24:00", never "00:00"."""
    if end and hour % 24 == 0:
        return "24:00"
    return f"{int(hour):02d}:{int(round((hour % 1) * 60)):02d}"


def _close_event(event):
    event.pop("sig")
    tripped = event.pop("_tripped")
    event["homes_tripped"] = int(tripped.sum())
    event["trips_per_tripped_home"] = (event["meter_trips"] / event["homes_tripped"]
                                       if event["homes_tripped"] else 0.0)


@dataclass
class RunResult:
    scenario: str
    policy: str
    seed: int
    timeseries: pd.DataFrame
    homes: pd.DataFrame
    log: list
    ledger: dict
    calibration: dict
    actions: pd.DataFrame = None
    home_states: dict = None


class Scenario:
    """Everything that is identical across policies for one scenario and seed."""

    def __init__(self, name, seed=0, cfg=None, overrides=None, n_days=None, weather=None):
        self.cfg = cfg or load_config(overrides)
        self.name = name
        self.sc = self.cfg["scenarios"][name]
        self.seed = seed
        self.step_h = self.cfg["simulation"]["step_min"] / 60
        self.steps = int(round(24 / self.step_h))
        site = self.cfg["site"]
        self.weather = weather or Weather(site["name"], site["year"], self.steps, seed=seed,
                                          perturb=self.cfg["simulation"].get("weather_perturbation"))
        self.dates = self.weather.dates[: n_days or len(self.weather.dates)]
        self.pv_max = float(self.weather.q["pv_kw_per_kwp"].max())
        rng = np.random.default_rng(zlib.crc32(f"{name}/{seed}/fleet".encode()))
        self.fleet = HomeFleet(self.cfg, self.sc, rng, self.cfg["grid"]["lt_feeders"])
        self.rating_kw = self.sc.get("transformer_kva", self.cfg["transformer"]["rating_kva"]) \
            * self.cfg["electrical"]["power_factor"]
        self.dt_limit_kw = self.rating_kw * self.cfg["transformer"]["dispatch_target_pct"] / 100
        self.slot_blocks = max(1, int(round(self.cfg["grid"].get("rotation_slot_min", 15)
                                            / self.cfg["simulation"]["step_min"])))
        self.calibration = self._allocation()

    def day_inputs(self, day_index):
        date = self.dates[day_index]
        info = self.weather.days.loc[date]
        mult = {}
        if info["day_type"] == "heatwave":
            m = self.cfg["dispatch"]["heatwave_cooling_multiplier"]
            mult = {a: m for a in COOLING}
        rng = np.random.default_rng(day_seed(self.seed, day_index, "load"))
        loads = self.fleet.generate_day(rng, self.steps, self.step_h, info["season"], mult)
        pvk, temp = self.weather.day(date)
        return date, info, loads, pvk, temp

    def _unmanaged_feeder_matrix(self):
        k = self.fleet.n_lt_feeders
        cols = []
        for d in range(len(self.dates)):
            _, _, loads, pvk, _ = self.day_inputs(d)
            net = loads.total - self.fleet.pv_kwp[:, None] * pvk[None, :]
            cols.append(np.vstack([net[self.fleet.feeder == f].sum(axis=0) for f in range(k)]))
        return np.hstack(cols)

    def _make_model(self, res):
        oc = self.cfg["outage_calibration"]
        depth = tuple(self.sc.get("shortfall_depth", self.cfg["dispatch"].get("shortfall_depth", [0.15, 0.45])))
        return ShortfallModel(res["rate"], res["concentration"], res["d_ref_kw"], oc["duration_mix"],
                              self.cfg["simulation"]["step_min"], depth,
                              self.cfg["grid"].get("feeder_open_share", 0.0))

    def _allocation(self):
        """Calibrate the shortfall model so the LT-feeder baseline reproduces the ESMI
        outage minutes. Calibrated per Monte Carlo seed (each seed has its own fleet,
        weather resample and event draws). Seed 0 is cached in CALIBRATION_CACHE; other
        seeds are cached in memory and merged into the file by run_year.py."""
        cache = {}
        if os.path.exists(CALIBRATION_CACHE):
            with open(CALIBRATION_CACHE, "r", encoding="utf-8") as f:
                cache = json.load(f)
        oc = self.cfg["outage_calibration"]
        cat = oc["categories"][self.sc["esmi_category"]]
        share = oc["deficit_share"]
        depth = self.sc.get("shortfall_depth", self.cfg["dispatch"].get("shortfall_depth"))
        sig = json.dumps([cat, share, oc["duration_mix"], self.sc, self.cfg["segments"], self.cfg["grid"],
                          self.cfg["site"], depth, len(self.dates),
                          self.cfg["simulation"].get("weather_perturbation"), self.seed],
                         sort_keys=True, default=str)
        sig = zlib.crc32(sig.encode())
        key = f"{self.name}:{self.seed}:{sig}"
        hit = cache.get(key) or _CAL_MEMO.get(key)
        if hit is not None and hit.get("signature") == sig:
            self.alloc = self._make_model(hit)
            return hit
        fm = self._unmanaged_feeder_matrix()
        d_ref = float(np.percentile(fm.sum(axis=0), 99))
        solar_days = [self.weather.day(d)[0] / self.pv_max for d in self.dates]
        cloud_days = [float(self.weather.days.loc[d, "cloudiness"]) for d in self.dates]
        hours = np.tile(np.arange(self.steps) * self.step_h, len(self.dates))
        homes_per_feeder = np.bincount(self.fleet.feeder, minlength=self.fleet.n_lt_feeders)
        res = calibrate_shortfall(fm, homes_per_feeder, solar_days, cloud_days, hours,
                                  self.cfg["simulation"]["step_min"],
                                  share * cat["daily_outage_min"], share * cat["evening_outage_min"],
                                  d_ref, oc["duration_mix"], steps_per_day=self.steps, seed=self.seed,
                                  feeder_open_share=self.cfg["grid"].get("feeder_open_share", 0.0),
                                  depth=tuple(depth or (0.15, 0.45)), slot_blocks=self.slot_blocks)
        res.update({"signature": sig, "seed": self.seed, "esmi_category": self.sc["esmi_category"],
                    "deficit_share": share,
                    "feeder_open_share": self.cfg["grid"].get("feeder_open_share", 0.0),
                    "label": "CALIBRATED TO REAL DATA (ESMI Uttar Pradesh published outage minutes)"})
        _CAL_MEMO[key] = res
        self.calibration_key = key
        if self.seed == 0:
            save_calibrations({key: res})
        self.alloc = self._make_model(res)
        return res

    def shortfall_day(self, day_index, loads, pvk):
        """Shortfall events, cut depth, allocation and 11 kV feeder-open mask for one day
        (identical for all policies). A feeder-open block has cut 1.0 and allocation 0."""
        total = (loads.total - self.fleet.pv_kwp[:, None] * pvk[None, :]).sum(axis=0)
        cloud = float(self.weather.days.loc[self.dates[day_index], "cloudiness"])
        events = self.alloc.events(self.seed, day_index, total, pvk / self.pv_max, cloud)
        flags = self.alloc.feeder_open_flags(self.seed, day_index, len(events))
        depth = self.alloc.depth_profile(events, self.steps, flags)
        open_mask = self.alloc.open_profile(events, self.steps, flags)
        return events, depth, self.alloc.allocation(depth, total), open_mask




def run(scenario, policy="saanjh", forecaster=None, cb_override=None, record_days=None,
        comms=None, record_homes=False):
    """Simulate every day of ``scenario`` under ``policy`` (see POLICIES).

    ``forecaster`` (optional) supplies per-day event-energy estimates and battery charge
    targets. ``record_days`` limits the per-block timeseries kept in memory.
    ``record_homes`` also keeps, for recorded days, a per-home state per block (normal /
    banded / shed / tripped) and the trip minutes, used for per-event household lists.

    ``comms`` (optional) models an imperfect LoRa control link:
        {"packet_loss": 0.0-1.0, "node_dropout": 0.0-1.0}
    Packet loss is drawn per node per 15-minute block; node dropout is drawn per node per
    day. Lost packets only affect relay and actuator commands (the essential band is a
    smart-meter load-limit function, not a LoRa command), so the network degrades
    gracefully: a relay node that hears nothing leaves its inverter on grid (normally
    closed), which is the safe state.
    """
    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}; expected one of {POLICIES}")
    cfg, fleet, step_h, T = scenario.cfg, scenario.fleet, scenario.step_h, scenario.steps
    n = fleet.n
    saanjh = policy == "saanjh"
    rng = np.random.default_rng(zlib.crc32(f"{scenario.name}/{scenario.seed}/{policy}/ops".encode()))
    trip_rng = np.random.default_rng(zlib.crc32(f"{scenario.name}/{scenario.seed}/{policy}/trips".encode()))
    win_lo, win_hi = cfg["simulation"].get("reliability_window_h", [17, 19])
    comms = dict(comms) if comms else None
    comms_stats = {"packet_loss": (comms or {}).get("packet_loss", 0.0),
                   "node_dropout": (comms or {}).get("node_dropout", 0.0),
                   "relay_commands": 0, "relay_delivered": 0,
                   "curtail_commands": 0, "curtail_delivered": 0,
                   "node_days_offline": 0}
    comms_rng = (np.random.default_rng(zlib.crc32(
        f"{scenario.name}/{scenario.seed}/{policy}/comms".encode())) if comms else None)

    inv = InverterFleet(cfg["inverter_battery"], fleet.has_inverter)
    flex = band = cb = disp = None
    mt = cfg["essential_band"].get("meter_trip")
    if saanjh:
        mask = fleet.has_actuator & ~fleet.opted_out
        rated = {a: fleet.rated_kw(a) for a in fleet.flex_names("defer")}
        ac_rated = sum((fleet.rated_kw(a) for a in fleet.flex_names("setpoint")), np.zeros(n))
        flex = ApplianceFlexFleet(cfg["appliance_flex"], mask, rated, ac_rated, step_h)
        band = EssentialBand(cfg["essential_band"], fleet.critical)
        cb_cfg = {**cfg["community_battery"], **scenario.sc.get("community_battery", {}), **(cb_override or {})}
        cb = CommunityBattery(cb_cfg) if cb_cfg.get("capacity_kwh", 0) > 0 else None
        disp = DeficitDispatcher(cfg, fleet, inv, flex, band, cb, step_h)
    isl = cfg.get("islanding") or {}
    island_cfg = None
    if saanjh and cb is not None and isl.get("enabled"):
        floor_w = isl["band_w"]
        island_cfg = {"ladder_w": [w for w in band.ladder_w if w > floor_w] + [floor_w],
                      "headroom": isl.get("power_headroom", 0.0)}
    was_island = False
    island_blocks = island_short_blocks = 0
    island_kwh = 0.0

    feeder_cum = np.zeros(fleet.n_lt_feeders)
    home_cum = np.zeros(n)
    acc = {k: np.zeros(n) for k in ("deficit_blocks", "ess_ok_blocks", "shed_blocks", "shed_deficit_blocks",
                                    "banded_blocks", "unserved_kwh", "band_curtailed_kwh", "demand_kwh",
                                    "interruptions", "blocks", "window_blocks", "window_supply_blocks",
                                    "window_ess_ok_blocks", "window_deficit_blocks",
                                    "window_deficit_ess_ok_blocks", "open_blocks", "interruptions_open",
                                    "trip_count", "trip_minutes", "trip_unserved_kwh", "lockout_blocks",
                                    "affected_events", "lockouts", "transfer_minutes")}
    prev_out = np.zeros(n, dtype=bool)        # off supply at the end of the previous block
    feeder_spell = np.zeros(fleet.n_lt_feeders)
    home_spell = np.zeros(n)
    # meter-trip state for the current SAANJH event
    blk_min = 60 * step_h
    trip_n = np.zeros(n, dtype=int)           # trips so far in this event
    locked = np.zeros(n, dtype=bool)          # meter locked out until the event ends
    carry = np.zeros(n)                       # trip downtime spilling into the next block (min)
    banded_ev = np.zeros(n, dtype=bool)       # home was under a band or tripped at some point in this event
    lockout_n = int((mt or {}).get("lockout_after_trips", 0) or 0)
    grace_min = cfg["essential_band"].get("grace_s", 30) / 60.0
    rows, log, action_rows = [], [], []
    home_states = {} if record_homes else None
    event = None
    max_balance_err = 0.0
    band_excess_max = 0.0
    shed_with_slack = 0
    cb_soc_min, cb_soc_max = np.inf, -np.inf
    overload_blocks, peak_loading = 0, 0.0
    v_low = cfg["electrical"]["voltage_nominal_v"] * cfg["electrical"]["voltage_low_limit_pu"]
    min_tail_v, low_v_blocks = np.inf, 0
    arbitrage_kwh = 0.0
    peak_shaved = []
    record = set(range(len(scenario.dates))) if record_days is None else set(record_days)
    no_flags = np.zeros(n, dtype=bool)

    for di in range(len(scenario.dates)):
        date, info, loads, pvk, temp = scenario.day_inputs(di)
        events, depth, alloc, open_mask = scenario.shortfall_day(di, loads, pvk)
        plan = forecaster.plan_day(scenario, di, date) if (forecaster and saanjh) else None
        if comms is not None:
            node_online = comms_rng.random(n) >= comms.get("node_dropout", 0.0)
            comms_stats["node_days_offline"] += int((~node_online).sum())
        else:
            node_online = np.ones(n, dtype=bool)
        if record_homes and di in record:
            home_states[di] = {"state": np.zeros((T, n), dtype=np.int8), "trip_min": np.zeros((T, n)),
                              "trips": np.zeros((T, n), dtype=np.int8)}
        for t in range(T):
            hour = t * step_h
            d = loads.total[:, t]
            bu = loads.backed_up[:, t]
            pv = fleet.pv_kwp * pvk[t]
            unmanaged_gap = float((d - pv).sum() - alloc[t])
            is_open = bool(open_mask[t])
            on_island = is_open and island_cfg is not None
            if on_island and not isl.get("rooftop_pv_on_island"):
                pv = np.zeros(n)
            in_deficit = unmanaged_gap > 0 or is_open

            inv.process_releases(t)
            hold = curtail = no_flags
            control_ok = np.ones(n, dtype=bool)
            lock_shed = no_flags
            if is_open and not on_island:
                # 11 kV feeder open: no supply to the DT, for every policy. Nothing to
                # dispatch; the community battery may not backfeed (anti-islanding).
                feeder_spell[:] = 0
                home_spell[:] = 0
                if disp is not None:
                    disp.spell[:] = 0
                limit = 0.0
                shed = np.ones(n, dtype=bool)
                banded = np.zeros(n, bool)
                limits = None
                dec = None
                if saanjh:
                    inv.cancel_release()
                    dec = Decision(gap_kw=max(float((d - pv).sum()), 1e-3), hold=no_flags, open_relays=no_flags,
                                   curtail=no_flags, banded=banded, shed=shed, cb_kw=0.0,
                                   battery_mode="locked out (feeder open)",
                                   reason="11 kV feeder opened at the substation: no supply to the DT. "
                                          "Smart-meter bands cannot act and the community battery is locked "
                                          "out (anti-islanding); homes with inverters run on their own "
                                          "batteries.")
            elif saanjh:
                limit = 0.0 if on_island else min(alloc[t], scenario.dt_limit_kw)
                ev_need = plan["event_energy_kwh"][t] if plan and plan.get("event_energy_kwh") is not None else None
                target = plan.get("charge_target_soc") if plan else None
                dec = disp.plan(loads, t, hour, limit, pv, temp[t], ev_need, target, plan,
                                offline=locked if locked.any() else None,
                                island=island_cfg if on_island else None)
                if on_island:
                    dec.battery_mode = "islanded (feeder open)"
                    dec.reason = "11 kV feeder open; DT isolated and running on its battery. " + dec.reason
                if dec.gap_kw <= 0 and locked.any():
                    # Locked-out meters reconnect only when the DT can take their load back;
                    # until then they stay off (outage) even though the event has ended.
                    full = disp.plan(loads, t, hour, limit, pv, temp[t], ev_need, target, plan)
                    if full.gap_kw <= 0:
                        dec = full
                        locked[:] = False
                if dec.gap_kw <= 0 and not locked.any() and (trip_n.any() or banded_ev.any()):
                    # event over: trip counters reset
                    acc["affected_events"] += banded_ev
                    trip_n[:] = 0
                    locked[:] = False
                    banded_ev[:] = False
                if comms is not None:
                    link_ok = comms_rng.random(n) >= comms.get("packet_loss", 0.0)
                    control_ok = node_online & link_ok
                if dec.gap_kw > 0:
                    inv.cancel_release()
                    opens = dec.open_relays
                    if comms is not None:
                        comms_stats["relay_commands"] += int(opens.sum())
                        opens = opens & control_ok
                        comms_stats["relay_delivered"] += int(opens.sum())
                    inv.open(np.where(opens)[0])
                else:
                    inv.schedule_release(t, rng)
                lock_shed = locked.copy()
                shed = dec.shed | lock_shed
                hold, curtail = dec.hold, dec.curtail
                banded = dec.banded
                limits = band.limits_kw(dec.band_level_w) if dec.band_level_w else None
            else:
                limit = alloc[t]
                draw0 = d - pv + inv.expected_recharge_kw(step_h)
                if policy == "baseline":
                    feeder_kw = np.bincount(fleet.feeder, weights=draw0, minlength=fleet.n_lt_feeders)
                    shed_f = rotational_shedding(feeder_kw, alloc[t], feeder_cum, feeder_spell,
                                                 scenario.slot_blocks)
                    shed = shed_f[fleet.feeder]
                else:
                    shed = per_home_rotation(draw0, alloc[t], home_cum, fleet.critical, home_spell,
                                             scenario.slot_blocks)
                banded = np.zeros(n, bool)
                limits = None
                dec = None

            grid_on = ~shed
            served_batt = inv.discharge(t, bu, step_h, grid_on)
            if flex is not None:
                curtail_ok = curtail & grid_on
                if comms is not None:
                    comms_stats["curtail_commands"] += int(curtail_ok.sum())
                    curtail_ok = curtail_ok & control_ok
                    comms_stats["curtail_delivered"] += int(curtail_ok.sum())
                red, reb = flex.step(loads, t, curtail_ok, hold | shed, rng)
            else:
                red = reb = np.zeros(n)
            pv_on = np.where(grid_on, pv, 0.0)
            draw_pre = np.where(grid_on, d - served_batt - red + reb - pv_on, 0.0)
            # Downtime of a trip in the previous block that runs into this one.
            trip_min = np.where(grid_on, np.minimum(carry, blk_min), 0.0)
            carry = np.where(grid_on, np.maximum(carry - blk_min, 0.0), 0.0)
            new_trips = np.zeros(n, dtype=int)
            if limits is not None:
                banded_ev |= banded & grid_on
                # Households above the band are notified and keep their mean at
                # target_share x band; the meter enforces the band by tripping.
                tgt = limits * (mt["target_share"] if mt else 1.0)
                capped = np.where(banded, np.minimum(draw_pre, tgt), draw_pre)
                if mt:
                    cursor = trip_min.copy()  # minutes into the block at which the home is on supply
                    for _ in range(8):
                        live = grid_on & (cursor < blk_min - 1e-9)
                        if not live.any():
                            break
                        par = trip_rng.lognormal(np.log(mt["peak_to_average_median"]),
                                                 mt["peak_to_average_sigma"], n)
                        over = live & (np.maximum(capped, 0.0) * par > limits + 1e-9)
                        cursor = np.where(live & ~over, blk_min, cursor)
                        if not over.any():
                            break
                        trip_n += over
                        new_trips += over
                        lock = over & (lockout_n > 0) & (trip_n >= lockout_n)
                        delay = mt["reconnect_delay_min"] + trip_rng.uniform(0, mt["reconnect_stagger_min"], n)
                        down = np.where(lock, blk_min - cursor, delay)
                        trip_min = trip_min + np.where(over, np.minimum(down, blk_min - cursor), 0.0)
                        carry = np.where(over & ~lock, np.maximum(cursor + down - blk_min, 0.0), carry)
                        locked |= lock
                        acc["lockouts"] += lock
                        cursor = np.where(over, cursor + down + grace_min, cursor)
            else:
                capped = draw_pre
            trip_min = np.minimum(trip_min, blk_min)
            tripped = trip_min > 0
            banded_ev |= new_trips > 0
            band_cut = draw_pre - capped
            trip_frac = trip_min / (60 * step_h)
            trip_cut = np.maximum(capped, 0.0) * trip_frac
            served_grid = capped - trip_cut
            cap_room = np.where(banded, (limits if limits is not None else 0) - capped, np.inf)
            rech = inv.recharge(step_h, grid_on, cap_room)
            draw = served_grid + rech

            # Island changeovers: homes without an inverter are dark for both transfers.
            xfer_frac = np.zeros(n)
            if on_island and not was_island:
                xfer_frac = np.where(grid_on & ~fleet.has_inverter,
                                     min(1.0, 2 * isl.get("transfer_min", 0.0) / blk_min), 0.0)
            xfer_cut = np.maximum(served_grid, 0.0) * xfer_frac
            if xfer_cut.any():
                served_grid = served_grid - xfer_cut
                draw = served_grid + rech
            was_island = on_island

            cb_kw = 0.0
            if on_island:
                # The island must balance: drop homes the battery cannot carry, then let the
                # battery follow the load. It never delivers more than the load (no export).
                cap = min(cb.max_discharge_kw(step_h, temp[t]),
                          cb.power_limit_kw(temp[t]) * (1.0 - island_cfg["headroom"]))
                excess = float(draw.sum()) - cap
                if excess > 1e-9:
                    cand = np.where(grid_on & (draw > 0))[0]
                    order = cand[np.lexsort((-draw[cand], disp.cum_shed[cand], fleet.critical[cand]))]
                    k = int(np.searchsorted(np.cumsum(draw[order]), excess - 1e-9)) + 1
                    extra = order[:k]
                    shed = shed.copy()
                    shed[extra] = True
                    grid_on = ~shed
                    draw[extra] = 0.0
                    xfer_cut[extra] = 0.0
                    xfer_frac[extra] = 0.0
                cb_kw = cb.discharge(max(0.0, float(draw.sum())), step_h, temp[t])
                island_blocks += 1
                island_short_blocks += bool(shed.any())
                island_kwh += cb_kw * step_h
            elif cb is not None and not is_open:
                if dec.cb_kw > 0:
                    cb_kw = cb.discharge(dec.cb_kw, step_h, temp[t])
                elif dec.cb_kw < 0:
                    cb_kw = -cb.charge(-dec.cb_kw, step_h, temp[t], plan.get("charge_target_soc") if plan else None)
                if cb_kw > 0 and dec.gap_kw <= 0:
                    arbitrage_kwh += cb_kw * step_h
                    if dec.peak_before_kw is not None:
                        peak_shaved.append(dec.peak_before_kw)
            net = float(draw.sum() - cb_kw)

            if saanjh and not is_open and net > limit + 1e-6:
                excess = net - limit
                cand = np.where(grid_on & (draw > 0))[0]
                order = cand[np.lexsort((-draw[cand], disp.cum_shed[cand], fleet.critical[cand]))]
                k = int(np.searchsorted(np.cumsum(draw[order]), excess - 1e-9)) + 1
                extra = order[:k]
                shed = shed.copy()
                shed[extra] = True
                grid_on = ~shed
                net -= draw[extra].sum()
                draw[extra] = 0.0
                log.append({"date": str(date), "time": _clock(hour), "kind": "correction", "excess_kw": excess,
                            "gap_est": dec.gap_kw, "band": dec.band_level_w, "n_shed": int(dec.shed.sum()),
                            "text": f"Realised load exceeded the limit by {excess:.1f} kW; disconnected "
                                    f"{len(extra)} more homes."})

            loading = abs(net) / scenario.rating_kw * 100
            overload_blocks += loading > 100
            peak_loading = max(peak_loading, loading)
            tail_v = float(linear_tail_voltage(net, cfg)) if not is_open else np.nan
            if not is_open:
                min_tail_v = min(min_tail_v, tail_v)
                low_v_blocks += tail_v < v_low
            if saanjh:
                if not is_open or on_island:
                    disp.cum_shed += shed
                    disp.spell = np.where(shed & ~lock_shed, disp.spell + 1, 0)
                if limits is not None and (banded & grid_on).any():
                    band_excess_max = max(band_excess_max, float((draw - limits)[banded & grid_on].max()))
                if dec.shed.any() and not is_open:  # (an island has its own balance step)
                    lowest = dec.band_level_w == band.ladder_w[-1]
                    cb_full = cb is None or dec.cb_kw >= dec.covered.get("battery_max_kw", 0.0) - 1e-6
                    shed_with_slack += int(not (lowest and cb_full))
                if cb is not None:
                    cb_soc_min, cb_soc_max = min(cb_soc_min, cb.soc), max(cb_soc_max, cb.soc)

            unserved = np.where(shed, np.maximum(0.0, d - served_batt), 0.0)
            acc["demand_kwh"] += d * step_h
            acc["unserved_kwh"] += (unserved + trip_cut + xfer_cut) * step_h
            acc["transfer_minutes"] += xfer_frac * blk_min
            acc["trip_unserved_kwh"] += trip_cut * step_h
            acc["band_curtailed_kwh"] += band_cut * step_h
            acc["shed_blocks"] += shed
            acc["lockout_blocks"] += lock_shed
            acc["banded_blocks"] += banded & grid_on
            acc["blocks"] += 1
            # one interruption per contiguous spell off supply: a disconnection that
            # continues a trip, a lockout or an earlier disconnection is not a new one
            onset = (shed | (xfer_frac > 0)) & ~prev_out
            acc["interruptions"] += onset
            if is_open:
                acc["open_blocks"] += shed & ~lock_shed  # every home, unless islanded
                acc["interruptions_open"] += onset
            acc["trip_count"] += new_trips
            acc["trip_minutes"] += trip_min
            prev_out = shed | locked | (carry > 0)
            ess_now = (grid_on | (fleet.has_inverter & (served_batt >= 0.99 * bu))).astype(float)
            # A meter trip is lost essential supply, except where an inverter carries the
            # backed-up circuits through the few minutes until reconnection.
            ess_now -= np.where(tripped & ~fleet.has_inverter, trip_frac, 0.0)
            ess_now = np.maximum(ess_now - xfer_frac, 0.0)
            if win_lo <= hour < win_hi:
                acc["window_blocks"] += 1
                acc["window_supply_blocks"] += grid_on
                acc["window_ess_ok_blocks"] += ess_now
                if in_deficit:
                    acc["window_deficit_blocks"] += 1
                    acc["window_deficit_ess_ok_blocks"] += ess_now
            if in_deficit:
                acc["deficit_blocks"] += 1
                acc["ess_ok_blocks"] += ess_now
                acc["shed_deficit_blocks"] += shed

            lhs = d + np.where(grid_on, reb, 0.0)
            rhs = np.where(grid_on, served_grid + trip_cut + xfer_cut + pv_on + served_batt + red + band_cut,
                           served_batt + unserved)
            rhs = np.where(shed & (draw == 0) & grid_on, lhs, rhs)
            max_balance_err = max(max_balance_err, float(np.abs(lhs - rhs).max()))
            assert (band_cut >= -1e-9).all() and (unserved >= -1e-9).all()
            assert (served_batt <= bu + 1e-9).all()

            if record_homes and di in record:
                st = np.where(lock_shed, STATE_LOCKED, np.where(shed, STATE_SHED, np.where(
                    tripped, STATE_TRIPPED, np.where(banded & grid_on, STATE_BANDED, STATE_NORMAL))))
                home_states[di]["state"][t] = st
                home_states[di]["trip_min"][t] = np.where(lock_shed, blk_min, trip_min)
                home_states[di]["trips"][t] = new_trips

            if saanjh:
                active = dec.gap_kw > 0
                sig = (dec.band_level_w, bool(shed.any()), dec.battery_mode, is_open) if active else None
                if active and event is None:
                    event = {"id": f"EV-{scenario.name[:3].upper()}-{date:%m%d}-{t:02d}", "date": str(date),
                             "day": di, "start_step": t,
                             "start": _clock(hour), "entries": [], "peak_gap_kw": 0.0, "blocks": 0,
                             "homes_banded_max": 0, "homes_shed_max": 0, "homes_tripped_max": 0,
                             "homes_locked_out_max": 0, "homes_tripped": 0, "battery_kwh": 0.0,
                             "relay_kwh": 0.0, "appliance_kwh": 0.0, "lowest_band_w": None,
                             "feeder_open": False, "feeder_open_blocks": 0,
                             "meter_trip_home_minutes": 0.0, "meter_lockout_home_minutes": 0.0,
                             "meter_trips": 0, "_tripped": np.zeros(n, dtype=bool), "sig": None}
                if active:
                    event["blocks"] += 1
                    event["peak_gap_kw"] = max(event["peak_gap_kw"], dec.gap_kw)
                    event["homes_banded_max"] = max(event["homes_banded_max"], int(banded.sum()))
                    event["homes_shed_max"] = max(event["homes_shed_max"], int((shed & ~lock_shed).sum()))
                    event["homes_tripped_max"] = max(event["homes_tripped_max"], int((tripped | lock_shed).sum()))
                    event["homes_locked_out_max"] = max(event["homes_locked_out_max"], int(lock_shed.sum()))
                    event["_tripped"] |= tripped | lock_shed
                    event["battery_kwh"] += max(cb_kw, 0) * step_h
                    event["relay_kwh"] += float(served_batt[grid_on].sum()) * step_h
                    event["appliance_kwh"] += float(red.sum()) * step_h
                    event["feeder_open"] = event["feeder_open"] or is_open
                    event["feeder_open_blocks"] += int(is_open)
                    event["meter_trip_home_minutes"] += float(trip_min.sum() + lock_shed.sum() * blk_min)
                    event["meter_lockout_home_minutes"] += float(lock_shed.sum() * blk_min)
                    event["meter_trips"] += int(new_trips.sum())
                    if dec.band_level_w and (event["lowest_band_w"] is None or dec.band_level_w < event["lowest_band_w"]):
                        event["lowest_band_w"] = dec.band_level_w
                    if sig != event["sig"]:
                        event["entries"].append({"time": _clock(hour), "text": dec.reason, "block": di * T + t,
                                                  "feeder_open": bool(is_open)})
                        event["sig"] = sig
                elif event is not None:
                    event["end"] = _clock(hour, end=True)
                    _close_event(event)
                    log.append({"kind": "event", **event})
                    event = None

            if saanjh and di in record:
                action_rows.append({
                    "date": str(date), "day": di, "step": t, "hour": hour,
                    "gap_kw": float(dec.gap_kw), "limit_kw": float(limit),
                    "band_level_w": dec.band_level_w, "battery_mode": dec.battery_mode,
                    "n_banded": int((banded & grid_on).sum()), "n_shed": int(shed.sum()),
                    "relay_open": int(dec.open_relays.sum()), "n_curtailed": int(curtail.sum()),
                    "cb_kw": float(dec.cb_kw), "relay_kw": float(served_batt[grid_on].sum()),
                    "appliance_reduction_kw": float(red.sum()), "rebound_kw": float(reb.sum()),
                    "delivered_kw": float(served_batt[grid_on].sum() + red.sum() + max(cb_kw, 0.0)),
                    "net_kw": net, "reason": dec.reason, "feeder_open": is_open,
                    "meter_trips": int(new_trips.sum()), "homes_tripped": int(tripped.sum()),
                    "homes_locked_out": int(lock_shed.sum()),
                })

            if di in record:
                rows.append({
                    "day": di, "date": str(date), "step": t, "hour": hour,
                    "day_type": info["day_type"], "season": info["season"],
                    "demand_kw": float(d.sum()), "pv_kw": float(pv.sum()), "allocation_kw": float(alloc[t]),
                    "limit_kw": float(min(limit, 1e6)), "unmanaged_gap_kw": max(unmanaged_gap, -1e6),
                    "gap_kw": float(dec.gap_kw) if dec is not None else max(unmanaged_gap, -1e6),
                    "cut_fraction": float(depth[t]), "feeder_open": is_open,
                    "net_kw": net, "battery_kw": cb_kw, "battery_soc": cb.soc if cb else np.nan,
                    "relay_kw": float(served_batt[grid_on].sum()), "outage_backup_kw": float(served_batt[shed].sum()),
                    "appliance_reduction_kw": float(red.sum()), "rebound_kw": float(reb.sum()),
                    "recharge_kw": float(rech.sum()), "band_level_w": dec.band_level_w if dec else np.nan,
                    "homes_banded": int((banded & grid_on).sum()), "homes_shed": int(shed.sum()),
                    "meter_trips": int(new_trips.sum()), "homes_tripped": int(tripped.sum()),
                    "homes_locked_out": int(lock_shed.sum()), "meter_trip_minutes": float(trip_min.sum()),
                    "band_curtailed_kw": float(band_cut.sum()), "unserved_kw": float(unserved.sum() + trip_cut.sum()),
                    "loading_pct": abs(net) / scenario.rating_kw * 100, "tail_voltage_est_v": tail_v,
                    **_phase_feeder(fleet, draw, banded & grid_on, shed),
                    "feeder_kw": np.round(np.bincount(fleet.feeder, weights=draw, minlength=fleet.n_lt_feeders), 2).tolist(),
                    "feeder_banded": np.bincount(fleet.feeder, weights=(banded & grid_on), minlength=fleet.n_lt_feeders).astype(int).tolist(),
                    "feeder_shed": np.bincount(fleet.feeder, weights=shed, minlength=fleet.n_lt_feeders).astype(int).tolist(),
                })
        if cb is not None:
            cb.apply_fade()
        if event is not None and di == len(scenario.dates) - 1:
            event["end"] = "24:00"
            _close_event(event)
            log.append({"kind": "event", **event})
            event = None

    homes = pd.DataFrame({
        "home_id": [f"HH-{i + 1:04d}" for i in range(n)],
        "segment": fleet.segment, "lt_feeder": fleet.feeder + 1,
        "phase": np.array(list("RYB"))[fleet.phase],
        "has_inverter": fleet.has_inverter, "relay_enrolled": fleet.relay_enrolled,
        "has_pv": fleet.has_pv, "has_actuator": fleet.has_actuator,
        "critical": fleet.critical, "opted_out": fleet.opted_out,
        **acc,
        "relay_kwh": inv.relay_kwh, "outage_backup_kwh": inv.outage_kwh,
        "battery_cycles": inv.cell_out_kwh / inv.capacity_kwh,
        "relay_cycles": inv.relay_kwh / inv.eta / inv.capacity_kwh,
        "appliance_deferred_kwh": flex.deferred_kwh if flex else 0.0,
        "ac_avoided_kwh": flex.ac_avoided_kwh if flex else 0.0,
    })
    ledger = {
        "max_energy_balance_error_kw": max_balance_err,
        "band_excess_max_kw": band_excess_max,
        "shed_blocks_with_unused_steps": shed_with_slack,
        "community_battery_soc_range": [cb_soc_min, cb_soc_max] if cb is not None else None,
        "corrections": sum(1 for e in log if e.get("kind") == "correction"),
        "overload_blocks": int(overload_blocks),
        "peak_loading_pct": float(peak_loading),
        "min_tail_voltage_v": float(min_tail_v),
        "low_voltage_blocks": int(low_v_blocks),
        "inverter": {
            "relay_kwh": float(inv.relay_kwh.sum()), "outage_backup_kwh": float(inv.outage_kwh.sum()),
            "recharge_kwh": float(inv.ac_recharge_kwh.sum()),
            "losses_kwh": float((inv.cell_out_kwh - inv.ac_delivered_kwh + inv.ac_recharge_kwh - inv.cell_in_kwh).sum()),
            "min_soc_on_relay": float(inv.min_soc_relay[fleet.has_inverter].min()) if fleet.has_inverter.any() else None,
            "sum_inverter_kw": float(fleet.has_inverter.sum() * inv.inverter_kw),
        },
        "comms": comms_stats if comms is not None else None,
    }
    if island_cfg is not None:
        ledger["islanding"] = {"hours": island_blocks * step_h, "battery_kwh": island_kwh,
                               "hours_with_rotation": island_short_blocks * step_h}
    if flex is not None:
        ledger["appliance"] = {
            "deferred_kwh": float(flex.deferred_kwh.sum()), "rebound_kwh": float(flex.rebound_kwh.sum()),
            "ac_avoided_kwh": float(flex.ac_avoided_kwh.sum()), "ac_rebound_kwh": float(flex.ac_rebound_kwh.sum()),
            "pending_kwh_at_end": float(flex.pending_kwh()),
        }
    if cb is not None:
        ledger["community_battery"] = {
            "peak_shaving_kwh": arbitrage_kwh,
            "discharged_kwh": cb.discharged_kwh, "charged_kwh": cb.charged_kwh,
            "equivalent_full_cycles": cb.efc, "capacity_kwh_end": cb.capacity_kwh,
            "nameplate_kwh": cb.nameplate_kwh, "soc_end": cb.soc, "fade_loss_kwh": cb.fade_loss_kwh,
            "losses_kwh": (cb.cell_out_kwh - cb.discharged_kwh) + (cb.charged_kwh - cb.cell_in_kwh),
        }
    return RunResult(scenario.name, policy, scenario.seed, pd.DataFrame(rows), homes, log, ledger,
                     scenario.calibration, pd.DataFrame(action_rows), home_states)
