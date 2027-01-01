import type { Finale } from "../pages/homeFigures";
export interface DT {
  id: string; name: string; location_label: string; rating_kva: number; homes: number;
  homes_by_segment: Record<string, number>; lt_feeders: number; feeder_11kv: string;
  circle: string; division: string; subdivision: string; scenario: string; label: string;
  // Added by the remediation export (CONTRACT.md). Absent in older bundles.
  battery_usable_kwh?: number; battery_power_kw?: number; dispatch_loading_limit_pct?: number;
  cea_monitor_pct?: number; cea_augment_pct?: number;
}
export interface Block {
  t: number; time: string; demand_kw: number; pv_kw: number; allocation_kw: number | null; cut_pct: number;
  net_kw: number; baseline_net_kw: number; loading_pct: number; phase_a: [number, number, number];
  tail_voltage_v: number | null; baseline_tail_voltage_v: number | null; battery_kw: number;
  battery_soc_pct: number | null; relay_kw: number; appliance_kw: number; recharge_kw: number; rebound_kw: number;
  band_level_w: number | null; homes_banded: number; homes_shed: number; baseline_homes_shed: number;
  feeder_kw?: number[]; feeder_banded?: number[]; feeder_shed?: number[];
  event_id: string | null; forecast_p10_kw: number | null; forecast_p50_kw: number | null;
  forecast_p90_kw: number | null; deficit_p50_kw: number | null; deficit_p90_kw: number | null;
  deficit_mean_kw?: number | null; deficit_prob?: number | null; measured_gap_kw?: number | null;
  // CONTRACT.md additions (optional until the WS-B export lands).
  imbalance_pct?: number; neutral_a?: number; feeder_open?: boolean; meter_trips?: number;
  phase_a_gross?: [number, number, number];
}
export interface Day {
  dt_id: string; date: string; day_type: string; season: string; homes: number; label: string; blocks: Block[];
  forecast: { model: string | null; available: boolean; evening_deficit_kwh: Record<string, number> | null;
    plan: { step: string; detail: string }[] | null };
}
export interface DayInfo { date: string; day_type: string; season: string; deficit_kwh: number; featured: boolean; events: string[]; featured_event?: string | null }
export interface LogEntry { time: string; by: string; kind: "automatic" | "operator"; text: string }
export interface PlanModification {
  battery_reserve_kwh?: number; band_floor_w?: number; note?: string;
  /** DT import cap from an SLDC/ALDC instruction (Transformers → instruction intake). */
  dt_cap_kw?: number; sldc_ref?: string;
  /** The intake's estimate of homes disconnected at this DT under the cap (0 when the cap holds). */
  sldc_homes_off_est?: number;
}
export interface DEvent {
  id: string; dt_id: string; date: string; start: string; end: string; duration_min: number;
  status: string; peak_gap_kw: number;
  start_block?: number; end_block?: number; feeder_open?: boolean;
  plan: { battery_kwh: number; relay_kwh: number; appliance_kwh: number; lowest_band_w: number | null;
    homes_banded_max: number; homes_shed_max: number;
    /** Homes whose smart meter tripped under the band at the worst block (FR-B export; absent in older bundles). */
    homes_tripped_max?: number };
  mv: { baseline_outage_home_minutes: number; saanjh_outage_home_minutes: number; outage_minutes_avoided: number;
    deficit_kwh: number; battery_kwh: number; dfpo_kwh: number; essential_supply_pct: number;
    baseline_essential_supply_pct: number; meter_trip_home_minutes?: number };
  decision_log: LogEntry[];
  /** Operator modification applied in this browser (static mode) or by the API. */
  modification?: PlanModification;
  approved_by?: string;
  /** Replay-clock time of the approval in this browser (static mode). */
  approved_at?: string;
  /** False when the export did not write event_households/<id>.json for this event (FR-B). */
  households_exported?: boolean;
  /** "seed0_replay" | "mean_30_seeds" (FR-B). */
  basis?: string;
}
export interface EventHousehold {
  home_id: string; consumer_no: string; phase: string; lt_feeder: number; segment: string;
  state: string; minutes_banded: number; minutes_shed: number; minutes_tripped: number; reconnect_time: string | null;
  /** The households.json id of the same home, when the export provides it. */
  household_ref?: string;
}
export interface Household {
  id: string; segment: string; lt_feeder: number; phase: string; enrolment: string; flexibility: string;
  has_inverter: boolean; has_pv: boolean; critical: boolean; band_w: number; outage_hours_year: number;
  baseline_outage_hours_year: number; banded_hours_year: number; curtailment_minutes_year: number;
  battery_kwh_lent_year: number; credits_year_rs: number;
  consent: { recorded: boolean; method: string; language: string; label: string };
  profile?: number[]; profile_date?: string;
}
export interface ReliabilityBlock {
  saifi: number; saidi_min: number; caidi_min: number;
  by_lt_feeder?: { feeder: number | string; saifi: number; saidi_min: number }[];
  planned_min?: number; unplanned_min?: number; label?: string;
}
export interface Report {
  dt_id: string; year: number; label: string;
  months: { month: number; deficit_hours: number; baseline_outage_hours_per_home: number;
    saanjh_outage_hours_per_home: number; banded_home_hours: number; demand_flexibility_kwh: number;
    community_battery_kwh: number }[];
  reliability_indices?: unknown;
  basis?: string;
  /** Year totals of the monthly columns (newer exports). */
  months_total?: Record<string, number>;
}

export interface RollupCase {
  homes: number; saifi: number; saidi_min: number; caidi_min: number; outage_hours_per_home: number;
  customer_interruptions: number; customer_minutes: number; energy_not_served_kwh: number; essential_supply_availability: number;
}
export interface RollupDt {
  dt_id: string; feeder_11kv: string; equipped: boolean; basis?: string; homes: number;
  baseline: RollupCase; saanjh: RollupCase;
  /** What-if for a DT without a SAANJH gateway; never summed into a feeder or sub-division figure. */
  saanjh_if_equipped?: RollupCase;
}
export interface Rollup {
  label: string; regime: string; basis: string; note?: string; equipped_note?: string; cases?: Record<string, string>;
  dts?: RollupDt[];
  by_feeder_11kv: { feeder_11kv: string; dt_ids: string[]; equipped_dt_ids?: string[]; homes: number; baseline: RollupCase; saanjh: RollupCase }[];
  subdivision: { name: string; dt_ids: string[]; equipped_dt_ids?: string[]; feeders: string[]; homes: number; baseline: RollupCase; saanjh: RollupCase };
}

export const SYNC_HINT = "Run python scripts/sync_ui_data.py from the repository root to rebuild ui/public/data.";

// ---------------------------------------------------------------- light runtime validation at the boundary
type Guard<T> = (x: unknown) => x is T;
const isObj = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);
const isNum = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const isStr = (x: unknown): x is string => typeof x === "string";
/** Absent, null or a finite number. A string or NaN in a numeric field is a broken export. */
const optNum = (x: unknown) => x === undefined || x === null || isNum(x);

export const guards = {
  dt: ((x: unknown) => isObj(x) && isStr(x.id) && isNum(x.rating_kva) && x.rating_kva > 0 && isNum(x.homes)
    && optNum(x.battery_usable_kwh) && optNum(x.battery_power_kw) && optNum(x.dispatch_loading_limit_pct)
    && optNum(x.cea_monitor_pct) && optNum(x.cea_augment_pct)) as Guard<DT>,
  dayInfo: ((x: unknown) => isObj(x) && isStr(x.date) && Array.isArray(x.events)) as Guard<DayInfo>,
  day: ((x: unknown) => isObj(x) && isStr(x.date) && Array.isArray(x.blocks) && isObj(x.forecast)
    && (x.blocks as unknown[]).every((b) => isObj(b) && isNum(b.t) && isNum(b.net_kw) && isNum(b.loading_pct)
      && Array.isArray(b.phase_a) && (b.phase_a as unknown[]).every(isNum) && optNum(b.imbalance_pct) && optNum(b.neutral_a)
      && optNum(b.meter_trips))) as Guard<Day>,
  event: ((x: unknown) => isObj(x) && isStr(x.id) && isStr(x.date) && isStr(x.start) && isStr(x.end)
    && isNum(x.duration_min) && isNum(x.peak_gap_kw) && optNum(x.start_block) && optNum(x.end_block)
    && isObj(x.plan) && isNum(x.plan.battery_kwh) && isNum(x.plan.homes_banded_max) && isNum(x.plan.homes_shed_max)
    && optNum(x.plan.homes_tripped_max) && optNum(x.plan.lowest_band_w)
    && isObj(x.mv) && isNum(x.mv.essential_supply_pct) && isNum(x.mv.outage_minutes_avoided) && optNum(x.mv.meter_trip_home_minutes)
    && Array.isArray(x.decision_log)) as Guard<DEvent>,
  household: ((x: unknown) => isObj(x) && isStr(x.id) && isNum(x.lt_feeder) && isObj(x.consent)) as Guard<Household>,
  report: ((x: unknown) => isObj(x) && Array.isArray(x.months)) as Guard<Report>,
  eventHousehold: ((x: unknown) => isObj(x) && isStr(x.home_id) && isStr(x.state)) as Guard<EventHousehold>,
  any: ((x: unknown) => isObj(x)) as Guard<Record<string, any>>,
};
function check<T>(path: string, data: unknown, guard: Guard<T>): T {
  if (!guard(data)) throw new Error(`${path} has an unexpected shape. ${SYNC_HINT}`);
  return data;
}
function checkList<T>(path: string, data: unknown, guard: Guard<T>): T[] {
  if (!Array.isArray(data) || !data.every(guard)) throw new Error(`${path} has an unexpected shape. ${SYNC_HINT}`);
  return data as T[];
}

function normalizeApiUrl(raw: string | undefined | null): string | null {
  const s = (raw || "").trim().replace(/\/+$/, "");
  if (!s) return null;
  if (/^https?:\/\//i.test(s) || s.startsWith("/")) return s;
  return null;
}

export const API: string | null = (() => {
  try {
    return normalizeApiUrl(localStorage.getItem("saanjh.api")) || normalizeApiUrl(import.meta.env.VITE_API_URL as string);
  } catch {
    return normalizeApiUrl(import.meta.env.VITE_API_URL as string);
  }
})();
export const mode = API ? "api" : "static";

const cache = new Map<string, Promise<unknown>>();
function staticJson(path: string): Promise<unknown> {
  if (!cache.has(path)) {
    const p = fetch(`./data/${path}`).then(async (r) => {
      if (!r.ok) throw new Error(`Could not load ${path} (HTTP ${r.status}). ${SYNC_HINT}`);
      try { return await r.json(); } catch { throw new Error(`${path} is not valid JSON. ${SYNC_HINT}`); }
    });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return cache.get(path)!;
}
/** Like staticJson, but resolves to null if the file is absent (optional files from newer exports). */
async function optionalStaticJson(path: string): Promise<unknown | null> {
  try {
    const r = await fetch(`./data/${path}`);
    if (!r.ok || !(r.headers.get("content-type") ?? "").includes("json")) return null;
    return await r.json();
  } catch { return null; }
}
/** Bearer token for the write API (Settings → API token). Never bundled; kept in this browser only. */
export function apiHeaders(): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  try { const t = localStorage.getItem("saanjh.api_token"); if (t) h.Authorization = `Bearer ${t}`; } catch { /* storage unavailable */ }
  return h;
}
async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}${path}`, { ...init, headers: { ...apiHeaders(), ...(init?.headers as Record<string, string> | undefined) } });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Request failed (HTTP ${r.status}).`);
  return r.json();
}
export { apiJson };

// ---------------------------------------------------------------- operator actions (static mode, this browser)
const ACT_KEY = "saanjh.actions.v1";
export type ActionKind = "approve" | "modify" | "cancel";
type Action = { status: string; log: LogEntry; mods?: PlanModification; by?: string };
type ActionStore = Record<string, Action[]>;
/**
 * Always read from storage: another tab may have written since this one loaded. Writes are
 * read-modify-write (see act), so two tabs never overwrite each other's approvals.
 */
function loadActions(): ActionStore {
  try { return JSON.parse(localStorage.getItem(ACT_KEY) || "{}"); } catch { return memoryActions; }
}
let memoryActions: ActionStore = {};
function saveActions(a: ActionStore) {
  memoryActions = a;
  try { localStorage.setItem(ACT_KEY, JSON.stringify(a)); } catch { /* storage unavailable: keep in memory */ }
}
export function resetActions() { saveActions({}); }
/** Calls back when another tab changes the stored operator actions (the `storage` event). */
export function onActionsChangedElsewhere(cb: () => void) {
  const h = (e: StorageEvent) => { if (e.key === ACT_KEY || e.key === null) cb(); };
  window.addEventListener("storage", h);
  return () => window.removeEventListener("storage", h);
}

/** Raised when an approval is asked for twice; carries who approved it and when. */
export class AlreadyDoneError extends Error {
  constructor(message: string) { super(message); this.name = "AlreadyDoneError"; }
}

function withActions(ev: DEvent, store: ActionStore = loadActions()): DEvent {
  const a = store[ev.id] || [];
  if (!a.length) return ev;
  let mods: PlanModification | undefined;
  let approvedBy: string | undefined;
  let approvedAt: string | undefined;
  for (const x of a) {
    if (x.mods) mods = { ...mods, ...x.mods };
    if (x.status === "approved") { approvedBy = x.by; approvedAt = x.log.time; }
    if (x.status === "modified") { approvedBy = undefined; approvedAt = undefined; }
  }
  const plan = { ...ev.plan };
  if (mods?.battery_reserve_kwh != null) plan.battery_kwh = mods.battery_reserve_kwh;
  if (mods?.band_floor_w != null && plan.lowest_band_w != null) plan.lowest_band_w = Math.max(plan.lowest_band_w, mods.band_floor_w);
  return {
    ...ev, plan, modification: mods, approved_by: approvedBy, approved_at: approvedAt,
    status: a[a.length - 1].status, decision_log: [...ev.decision_log, ...a.map((x) => x.log)],
  };
}

export interface ActContext { by: string; time: string }

const ensureEvents = (dt: string) => staticJson(`dt_${dt}/events.json`).then((d) => checkList(`dt_${dt}/events.json`, d, guards.event));

export const api = {
  /** 11 kV feeder and sub-division roll-up (newer exports only; bundled data only, the API has no route for it). */
  rollup: () => (API ? Promise.resolve(null) : optionalStaticJson("rollup.json")) as Promise<Rollup | null>,
  meta: () => (API ? apiJson<Record<string, any>>("/api/meta") : staticJson("meta.json").then((d) => check("meta.json", d, guards.any))),
  /** Post-submission studies and the guided demo (static in both modes; null if the bundle has none). */
  finale: () => optionalStaticJson("finale.json").then((d) => (d && guards.any(d) && isObj(d.demo) && isObj(d.islanding) ? d : null)) as Promise<Finale | null>,
  dts: () => (API ? apiJson<DT[]>("/api/dts") : staticJson("dts.json").then((d) => checkList("dts.json", d, guards.dt))),
  days: (dt: string) => (API ? apiJson<DayInfo[]>(`/api/dts/${dt}/days`)
    : staticJson(`dt_${dt}/days.json`).then((d) => checkList(`dt_${dt}/days.json`, d, guards.dayInfo))),
  day: async (dt: string, date: string): Promise<Day> => {
    if (API) {
      const ts = await apiJson<any>(`/api/dts/${dt}/timeseries?date=${date}`);
      const fc = await apiJson<any>(`/api/dts/${dt}/forecast?date=${date}`);
      const dts = await api.dts();
      const homes = dts.find((d) => d.id === dt)?.homes ?? ts.homes ?? 0;
      return { ...ts, homes, season: "", forecast: fc };
    }
    const p = `dt_${dt}/day_${date}.json`;
    return check(p, await staticJson(p), guards.day);
  },
  events: async (dt: string): Promise<DEvent[]> => {
    if (API) return apiJson<DEvent[]>(`/api/events?dt_id=${dt}&limit=1000`);
    const store = loadActions();
    return (await ensureEvents(dt)).map((e) => withActions(e, store));
  },
  event: async (dt: string, id: string): Promise<DEvent> => {
    if (API) return apiJson<DEvent>(`/api/events/${id}`);
    const ev = (await ensureEvents(dt)).find((e) => e.id === id);
    if (!ev) throw new Error(`Event ${id} was not found for ${dt}.`);
    return withActions(ev);
  },
  /** Per-event household list. Resolves to null when the export did not produce it. */
  eventHouseholds: async (dt: string, id: string): Promise<EventHousehold[] | null> => {
    if (API) return null;
    const d = await optionalStaticJson(`dt_${dt}/event_households/${id}.json`);
    return Array.isArray(d) && d.every(guards.eventHousehold) ? d : null;
  },
  act: async (dt: string, id: string, kind: ActionKind, body: PlanModification = {}, ctx: ActContext): Promise<DEvent> => {
    if (API) return apiJson<DEvent>(`/api/events/${id}/${kind}`, { method: "POST", body: JSON.stringify({ ...body, by: ctx.by }) });
    if (!ctx.by.trim()) throw new Error("Set your operator name in Settings before acting on a plan.");
    // Read-modify-write against the stored actions, so an approval made in another tab is seen here.
    const base = (await ensureEvents(dt)).find((e) => e.id === id);
    if (!base) throw new Error(`Event ${id} was not found for ${dt}.`);
    const store = loadActions();
    const ev = withActions(base, store);
    if (ev.status === "cancelled") throw new Error(`Event ${id} is cancelled; it can no longer be changed.`);
    if (kind === "approve" && ev.status === "approved") {
      throw new AlreadyDoneError(`Already approved by ${ev.approved_by ?? "another operator"} at ${ev.approved_at ?? "an earlier time"}.`);
    }
    const note = body.note ? ` ${body.note}` : "";
    const text = kind === "approve" ? `Plan approved by ${ctx.by}.${note}`
      : kind === "cancel" ? `Event cancelled by ${ctx.by}.${note}`
      : `Plan modified by ${ctx.by}, awaiting approval: ${[body.battery_reserve_kwh != null && `battery reserve set to ${body.battery_reserve_kwh} kWh`,
          body.band_floor_w != null && `lowest band set to ${body.band_floor_w} W`,
          body.dt_cap_kw != null && `DT import capped at ${body.dt_cap_kw} kW${body.sldc_ref ? ` (SLDC/ALDC instruction ${body.sldc_ref})` : ""}`,
        ].filter(Boolean).join(", ") || "no changes"}.${note}`;
    const status = kind === "cancel" ? "cancelled" : kind === "modify" ? "modified" : "approved";
    const mods = kind === "modify"
      ? Object.fromEntries(Object.entries({ battery_reserve_kwh: body.battery_reserve_kwh, band_floor_w: body.band_floor_w, dt_cap_kw: body.dt_cap_kw, sldc_ref: body.sldc_ref,
        sldc_homes_off_est: body.dt_cap_kw != null ? body.sldc_homes_off_est : undefined })
        .filter(([, v]) => v != null)) as PlanModification
      : undefined;
    (store[id] ||= []).push({ status, mods, by: ctx.by, log: { time: ctx.time, by: ctx.by, kind: "operator", text } });
    saveActions(store);
    return withActions(base, store);
  },
  households: (dt: string) => (API ? apiJson<Household[]>(`/api/households?dt_id=${dt}`)
    : staticJson(`dt_${dt}/households.json`).then((d) => checkList(`dt_${dt}/households.json`, d, guards.household))),
  household: async (dt: string, id: string): Promise<Household> => {
    if (API) return apiJson<Household>(`/api/households/${id}`);
    const [rows, prof] = await Promise.all([api.households(dt),
      staticJson(`dt_${dt}/household_profiles.json`).then((d) => check(`dt_${dt}/household_profiles.json`, d, guards.any))]);
    const h = rows.find((r) => r.id === id);
    if (!h) throw new Error(`Household ${id} was not found.`);
    return { ...h, profile: prof.homes?.[id], profile_date: prof.date };
  },
  bandByBlock: (dt: string) => API
    ? apiJson<{ band_w_by_block: (number | null)[] }>(`/api/dts/${dt}/band`).then((p) => p.band_w_by_block)
    : staticJson(`dt_${dt}/household_profiles.json`).then((p) => (check(`dt_${dt}/household_profiles.json`, p, guards.any).band_w_by_block ?? []) as (number | null)[]),
  report: (dt: string) => (API ? apiJson<Report>(`/api/reports/monthly?dt_id=${dt}`)
    : staticJson(`dt_${dt}/reports.json`).then((d) => check(`dt_${dt}/reports.json`, d, guards.report))),
  protocol: () => (API ? apiJson<Record<string, any>>("/api/protocol/samples") : staticJson("protocol_samples.json").then((d) => check("protocol_samples.json", d, guards.any))),
  fleet: () => (API ? apiJson<unknown>("/api/fleet") : staticJson("fleet.json")),
};

export function pickEvent(events: DEvent[], date: string | null | undefined): DEvent | undefined {
  const day = events.filter((e) => e.date === date);
  return day.find((e) => e.start >= "17:00") ?? day[0];
}
