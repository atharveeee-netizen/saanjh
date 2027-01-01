import { RotateCcw, ZapOff } from "lucide-react";
import { Fragment, useCallback, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlreadyDoneError, Block, DEvent, DT, SYNC_HINT } from "../data/api";
import { useEventAction, useEvents, useHouseholds, useOperatorName } from "../data/hooks";
import { eventBlocks, eventEndLabel, eventLifecycle } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { blockAlarms, IMBALANCE_ALARM_PCT, loadingLimits, loadingStatus, neutralLimitA, NEUTRAL_ALARM_PCT_OF_RATED, powerFactor } from "../data/thresholds";
import { NameGate } from "./NameGate";
import { EmptyState, ErrorState, Panel, PhaseReading, Reading, Skeleton, StatusBadge } from "../design/data";
import { blockTime, fmt, fmtDate } from "../design/format";
import { Button, Drawer, useToast } from "../design/primitives";
import { Table } from "../design/Table";
import { RefLine, TimeSeriesChart } from "../design/TimeSeriesChart";
import { ModifyPlanDialog } from "./ModifyPlanDialog";
import { eventWindows, ReplayControls } from "./ReplayControls";
import { SingleLineDiagram, SldElement } from "./SingleLineDiagram";

/**
 * The event the operator should act on next: one running now, or the next one later today.
 * Uses event blocks (end may be 96 = midnight), never a parsed "00:00".
 */
export function nextEvent(events: DEvent[], date: string | undefined, block: number) {
  return events.filter((e) => e.date === date)
    .map((e) => ({ e, ...eventBlocks(e) }))
    .sort((a, b) => a.start - b.start)
    .find((x) => x.end > block)?.e;
}

/**
 * "Expected disconnections" from the event's own projection: homes rotated off plus homes whose smart meter
 * trips under the band (a trip is a full outage for that home until it reconnects).
 */
export function expectedDisconnections(ev: DEvent) {
  const shed = ev.plan.homes_shed_max ?? 0;
  const tripped = ev.plan.homes_tripped_max ?? 0;
  const total = shed + tripped;
  if (!total) {
    return ev.mv.meter_trip_home_minutes ? "Meter trips projected (count not in this data bundle)" : "None projected for this event";
  }
  const parts = [shed ? `${shed} rotated off` : null, tripped ? `${tripped} meter trip${tripped === 1 ? "" : "s"}` : null].filter(Boolean);
  return `Up to ${total} homes (${parts.join(", ")}), simulated for this event`;
}

function planSteps(fc: { step: string; detail: string }[] | null, ev: DEvent) {
  const steps = (fc ?? []).map((s) => (/disconnection/i.test(s.step) ? { step: s.step, detail: expectedDisconnections(ev) } : s));
  const m = ev.modification;
  if (!m) return steps;
  return steps.map((s) => {
    if (/reserve/i.test(s.step) && m.battery_reserve_kwh != null) return { step: s.step, detail: `${fmt.int(m.battery_reserve_kwh)} kWh (modified by the operator)` };
    if (/band/i.test(s.step) && m.band_floor_w != null) return { step: s.step, detail: `${s.detail}; lowest band allowed ${fmt.watts(m.band_floor_w)} (modified)` };
    return s;
  }).concat(m.dt_cap_kw != null
    ? [{ step: "DT import cap (SLDC/ALDC)", detail: `${fmt.kw(m.dt_cap_kw)}${m.sldc_ref ? `, instruction ${m.sldc_ref}` : ""} (awaiting approval). `
      + (m.sldc_homes_off_est ? `SLDC estimate: about ${m.sldc_homes_off_est} homes off under this cap. ` : m.sldc_homes_off_est === 0 ? "SLDC estimate: the cap holds with every home on its band. " : "")
      + "Projection not recalculated for this cap." }]
    : []);
}

function NextWindow({ events }: { events: DEvent[] }) {
  const { dt, day, block, date } = useReplay();
  const toast = useToast();
  const nav = useNavigate();
  const act = useEventAction();
  const operator = useOperatorName();
  const [modify, setModify] = useState(false);
  const next = nextEvent(events, day?.date, block);
  if (!day || !dt) return <Skeleton className="h-64" />;
  const fc = day.forecast;
  if (!next) {
    return (
      <Panel title="Next deficit window">
        <div className="p-4">
          <EmptyState title="No shortfall expected for the rest of this day"
            body={fc.evening_deficit_kwh ? `Forecast evening deficit: P90 ${fmt.kwh(fc.evening_deficit_kwh["0.9"])}. The community battery stays charged for the next window.` : "Choose another replay day to see a shortfall event."} />
        </div>
      </Panel>
    );
  }
  const lc = eventLifecycle(next, date, block);
  const win = day.blocks.filter((b) => b.event_id === next.id);
  // P50 of the gap is 0 whenever a shortfall is forecast in less than half the samples, so show
  // the chance of a shortfall and the expected gap instead (older bundles fall back to P50).
  const prob = Math.max(0, ...win.map((b) => b.deficit_prob ?? 0));
  const hasProb = win.some((b) => b.deficit_prob != null);
  const mean = Math.max(0, ...win.map((b) => b.deficit_mean_kw ?? b.deficit_p50_kw ?? 0));
  const p90 = Math.max(0, ...win.map((b) => b.deficit_p90_kw ?? 0));
  const canApprove = lc.canAct && next.status !== "approved" && !!operator;
  const approve = () => act.mutate({ dtId: dt.id, ev: next, kind: "approve" }, {
    onSuccess: () => toast({ title: "Plan approved", body: `${next.id} will run as planned.` }),
    onError: (e: Error) => toast(e instanceof AlreadyDoneError ? { title: "Already approved", body: e.message, tone: "warn" }
      : { title: "Could not approve the plan", body: e.message, tone: "alarm" }),
  });
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "a" && canApprove && !(e.target as HTMLElement).closest("input,textarea")) { e.preventDefault(); approve(); }
  };
  return (
    <div onKeyDown={onKey} tabIndex={-1} className="outline-none" data-testid="next-window" data-event-id={next.id}>
    <Panel title="Next deficit window" actions={<StatusBadge status={lc.tone} label={lc.label} />}>
      <div className="flex flex-col gap-4 p-4">
        <div>
          <p className="num text-xl font-semibold">{next.start}–{eventEndLabel(next)} IST</p>
          <p className="text-sm text-muted">{fmtDate(next.date)} · {next.id}</p>
        </div>
        {next.feeder_open && <FeederOpenNote />}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {hasProb
            ? <Reading label="Shortfall chance (forecast)" value={fmt.num1(prob * 100)} unit="%" />
            : <Reading label="Gap, forecast P50" value={fmt.num1(mean)} unit="kW" />}
          <Reading label="Gap, forecast mean" value={fmt.num1(mean)} unit="kW" />
          <Reading label="Gap, forecast P90" value={fmt.num1(p90)} unit="kW" />
          <Reading label="Gap, measured peak" value={fmt.num1(next.peak_gap_kw)} unit="kW" />
        </div>
        <div>
          <h3 className="mb-2 text-sm font-semibold">{next.modification ? "Plan, as modified" : "Recommended plan"}</h3>
          <ol className="flex flex-col gap-2">
            {planSteps(fc.plan, next).map((s, i) => (
              <li key={i} data-step={s.step} className="grid grid-cols-[20px_1fr] gap-2 text-sm">
                <span className="num text-muted">{i + 1}.</span>
                <span><b className="font-semibold">{s.step}</b><br /><span className="text-muted">{s.detail}</span></span>
              </li>
            ))}
          </ol>
        </div>
        {next.approved_by && <p className="text-sm text-muted">Approved by <b className="text-ink">{next.approved_by}</b>{next.approved_at ? ` at ${next.approved_at}` : ""}.</p>}
        {lc.canAct && <NameGate />}
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" loading={act.isPending} disabled={!canApprove} onClick={approve}
            data-shortcut="approve">{next.status === "approved" ? "Plan approved" : "Approve plan"}</Button>
          <Button variant="secondary" disabled={!lc.canAct || !operator} onClick={() => setModify(true)}>Modify</Button>
          <Button variant="quiet" onClick={() => nav(`/events/${next.id}`)}>Open event</Button>
        </div>
        {!lc.canAct && next.status !== "cancelled" && <p className="text-sm text-muted">This event is already running, so its plan can no longer be changed.</p>}
        <ModifyPlanDialog open={modify} onOpenChange={setModify} event={next} />
        <p className="text-xs text-muted">Press <kbd className="font-cond">a</kbd> while this panel has focus to approve.</p>
      </div>
    </Panel>
    </div>
  );
}

function FeederOpenNote() {
  return (
    <div role="status" className="flex items-start gap-2 rounded-ctl border border-l-4 border-rule border-l-alarm bg-raised px-3 py-2 text-sm">
      <ZapOff size={16} aria-hidden className="mt-0.5 shrink-0 text-alarm" />
      <span><b>Feeder open (11 kV), battery locked out.</b> The substation opened the whole feeder, so this transformer has no supply.
        Anti-islanding rules stop the community battery from carrying the homes, and essential bands do nothing until the feeder closes.</span>
    </div>
  );
}

function ElementDrawer({ el, onClose, b }: { el: SldElement | null; onClose: () => void; b: Block }) {
  const { dt } = useReplay();
  if (!el || !dt) return null;
  const titles: Record<string, string> = {
    incomer: `${dt.feeder_11kv} incomer`, dt: `${dt.id} transformer`, battery: "Community battery",
    gateway: "SAANJH gateway", feeder: `LT feeder ${el.kind === "feeder" ? el.index + 1 : ""}`,
  };
  const rows: [string, string][] =
    el.kind === "incomer" ? [["Supply limit", b.allocation_kw != null ? fmt.kw(b.allocation_kw) : "No limit"], ["Cut ordered", fmt.pct(b.cut_pct)], ["Breaker", b.feeder_open ? "Open (feeder off)" : "Closed"]]
    : el.kind === "dt" ? [["Loading", fmt.pct(b.loading_pct)], ["Net load", fmt.kw(b.net_kw)], ["Demand before PV", fmt.kw(b.demand_kw)], ["Rooftop PV", fmt.kw(b.pv_kw)], ["Tail-end voltage", fmt.volts(b.tail_voltage_v)],
        ["R / Y / B current, DT secondary", b.phase_a?.map((a) => fmt.amps(a)).join(" / ") ?? "n/a"],
        ...(b.imbalance_pct != null ? [["Phase imbalance", fmt.pct(b.imbalance_pct)] as [string, string]] : []),
        ...(b.neutral_a != null ? [["Neutral current", fmt.amps(b.neutral_a)] as [string, string]] : [])]
    : el.kind === "battery" ? [["State of charge", fmt.pct(b.battery_soc_pct)], ["Power", b.feeder_open ? "Locked out (feeder open)" : b.battery_kw >= 0 ? `${fmt.kw(b.battery_kw)} out` : `${fmt.kw(-b.battery_kw)} in`]]
    : el.kind === "gateway" ? [["Backhaul", "Connected"], ["Plan", b.event_id ? `Running ${b.event_id}` : "Standby"], ["Inverter relays carrying", fmt.kw(b.relay_kw)], ["Appliances deferred", fmt.kw(b.appliance_kw)]]
    : [["Load", fmt.kw((b.feeder_kw ?? [])[el.index])], ["Homes on band", String((b.feeder_banded ?? [])[el.index] ?? 0)], ["Homes disconnected", String((b.feeder_shed ?? [])[el.index] ?? 0)]];
  return (
    <Drawer open onOpenChange={(o) => !o && onClose()} title={titles[el.kind]} subtitle={`Readings at ${b.time} IST (simulated)`}>
      <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 text-base">
        {rows.map(([k, v]) => (
          <Fragment key={k}><dt className="text-muted">{k}</dt><dd className="num m-0 text-right font-semibold">{v}</dd></Fragment>
        ))}
      </dl>
    </Drawer>
  );
}

/**
 * DT alarms at the replay time, and how many blocks of the day breached each limit. Loading is on a kVA
 * basis at the stated power factor; the imbalance and neutral limits are labelled assumptions.
 */
function Alarms({ dt, b, blocks }: { dt: DT; b: Block; blocks: Block[] }) {
  const now = blockAlarms(b, dt);
  const day = { loading: 0, imbalance: 0, neutral: 0 };
  for (const x of blocks) for (const a of blockAlarms(x, dt)) day[a.key]++;
  const lim = loadingLimits(dt);
  const pf = powerFactor(dt);
  return (
    <Panel title={`Alarms at ${b.time} IST`} actions={<StatusBadge status={now.some((a) => a.status === "alarm") ? "alarm" : now.length ? "warn" : "ok"} label={now.length ? `${now.length} active` : "None active"} />}>
      <div className="flex flex-col gap-3 p-4" data-testid="alarms">
        {now.length ? (
          <ul className="flex flex-col gap-1">
            {now.map((a) => <li key={a.key} data-alarm={a.key}><StatusBadge status={a.status} label={a.text} /></li>)}
          </ul>
        ) : <p className="text-sm">No loading, imbalance or neutral alarm in this block.</p>}
        <p className="text-sm text-muted">
          Blocks of this day in alarm: loading {day.loading}, imbalance {day.imbalance}, neutral {day.neutral} (of {blocks.length}).
        </p>
        <p className="text-xs text-muted">
          Loading: CEA practice, monitor above {lim.monitor}% and plan augmentation above {lim.augment}% of rated kVA; kW converted to kVA at a
          power factor of {pf} (stated assumption). Imbalance above {IMBALANCE_ALARM_PCT}% and neutral current above {NEUTRAL_ALARM_PCT_OF_RATED}% of rated
          phase current ({Math.round(neutralLimitA(dt.rating_kva))} A for {fmt.int(dt.rating_kva)} kVA) are SAANJH assumptions, not CEA figures.
          {b.imbalance_pct == null && " This data bundle has no imbalance or neutral readings, so only loading is checked."}
        </p>
      </div>
    </Panel>
  );
}

function refLinesFor(dt: DT): RefLine[] {
  const lim = loadingLimits(dt);
  return [
    { value: lim.kw(lim.monitor), label: `${lim.monitor}% loading: monitor (CEA)`, tone: "warn" },
    { value: lim.kw(lim.augment), label: `${lim.augment}% loading: augment (CEA)`, tone: "alarm" },
    { value: lim.kw(lim.dispatch), label: `Dispatch limit: ${lim.dispatch}% of ${fmt.int(dt.rating_kva)} kVA ≈ ${fmt.int(lim.kw(lim.dispatch))} kW` },
  ];
}

export default function Overview() {
  const { dt, day, block, dayLoading, dayError, staleMeter } = useReplay();
  const nav = useNavigate();
  const [sel, setSel] = useState<SldElement | null>(null);
  const [zoom, setZoom] = useState<[number, number] | null>(null);
  const evQ = useEvents();
  const hhQ = useHouseholds();

  // Series depend on the day and zoom only; a replay step changes `now`, which just redraws.
  const chart = useMemo(() => {
    if (!day) return null;
    const bl = zoom ? day.blocks.slice(zoom[0], zoom[1] + 1) : day.blocks;
    return {
      offset: bl[0]?.t ?? 0,
      series: [
        { key: "demand", label: "Net demand (after rooftop PV)", values: bl.map((b) => b.demand_kw - b.pv_kw), color: "--ink-faint", width: 1.5, dash: [3, 3] },
        { key: "pv", label: "Rooftop PV", values: bl.map((b) => b.pv_kw), color: "--series-pv", width: 1.5 },
        { key: "alloc", label: "Supply allocation", values: bl.map((b) => b.allocation_kw), color: "--ink", width: 1.5, step: true },
        { key: "net", label: "DT load", values: bl.map((b) => b.net_kw), color: "--series-net", width: 2 },
      ],
      band: { lo: bl.map((b) => b.forecast_p10_kw), hi: bl.map((b) => b.forecast_p90_kw), label: "Forecast P10–P90" },
      windows: eventWindows(bl),
    };
  }, [day, zoom]);
  const refLines = useMemo(() => (dt ? refLinesFor(dt) : []), [dt]);
  const onBrush = useCallback((a: number, z: number) => setZoom([a, z]), []);

  if (dayError) return <ErrorState title="Replay data did not load" body={`${dayError.message} ${dayError.message.includes("sync_ui_data") ? "" : SYNC_HINT}`} />;
  if (dayLoading || !day || !dt) {
    return (
      <div className="grid gap-4 xl:grid-cols-[2fr_1fr]" aria-busy="true">
        <Skeleton className="h-[420px]" /><Skeleton className="h-[420px]" />
        <Skeleton className="h-72 xl:col-span-2" /><Skeleton className="h-24 xl:col-span-2" />
      </div>
    );
  }
  const b = day.blocks[block] ?? day.blocks[0];
  if (!b) return <Skeleton className="h-96" />;
  // Events and homes load separately from the day. Until they arrive, show a placeholder: an empty list
  // would read as "No shortfall expected" and "0 homes", which is wrong.
  const evReady = evQ.data != null;
  const hhReady = hhQ.data != null;
  const homesTotal = day.homes;
  const ls = loadingStatus(b.loading_pct, dt);
  const vLow = (b.tail_voltage_v ?? 230) < 216.2;
  const logRows = (evQ.data ?? []).filter((e) => e.date === day.date)
    .flatMap((e) => e.decision_log.map((l) => ({ ...l, event: e.id, status: e.status })));
  const summary = `DT load, supply allocation and forecast for ${fmtDate(day.date)}. Peak DT load ${fmt.kw(Math.max(...day.blocks.map((x) => x.net_kw)))}; `
    + `${eventWindows(day.blocks).length} shortfall window(s).`;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg">{dt.name}</h1>
          <p className="text-sm text-muted">{dt.location_label} · {dt.homes} homes · {dt.feeder_11kv} · {day.label}</p>
        </div>
      </div>
      <ReplayControls />
      {staleMeter && (
        <ErrorState title="Meter data delayed" body={`Meter data for ${dt.id} hasn't arrived since ${blockTime(Math.max(0, block - 1))} IST. Showing the last known state; the gateway keeps running the approved plan.`} />
      )}
      {b.feeder_open && <FeederOpenNote />}

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <Panel title="Single-line diagram" actions={<StatusBadge status={ls.status} label={ls.word} />}>
          <div className="p-3">
            {hhReady ? <SingleLineDiagram dt={dt} block={b} homes={hhQ.data!} onSelect={setSel} />
              : hhQ.error ? <ErrorState title="Homes did not load" body={`${(hhQ.error as Error).message} ${SYNC_HINT}`} />
              : <div aria-busy="true" data-testid="diagram-loading"><Skeleton className="h-[420px]" /></div>}
          </div>
        </Panel>
        {evReady ? <NextWindow events={evQ.data!} />
          : evQ.error ? <ErrorState title="Shortfall events did not load" body={`${(evQ.error as Error).message} ${SYNC_HINT}`} />
          : <div aria-busy="true" data-testid="next-window-loading"><Skeleton className="h-[420px]" /></div>}
      </div>

      <Panel title="Today, 24 hours" actions={zoom && <Button size="sm" variant="quiet" icon={<RotateCcw size={14} />} onClick={() => setZoom(null)}>Reset zoom</Button>}>
        <div className="p-4" data-testid="overview-chart">
          {chart && <TimeSeriesChart {...chart} now={block} refLines={refLines}
            yLabel="Power" summary={summary} onBrush={onBrush} />}
          <p className="mt-1 text-xs text-muted">Drag across the chart to zoom. Select a time on the slider above to move the replay.</p>
        </div>
      </Panel>

      <Panel title="Readings">
        <div className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-6">
          <Reading label="DT loading" value={fmt.int(b.loading_pct)} unit="%" status={ls.status} delta={ls.word} />
          <div className="flex flex-col gap-1">
            <PhaseReading label="Phase current, DT secondary" values={b.phase_a} unit="A" />
            {(b.imbalance_pct != null || b.neutral_a != null) && (
              <span className="text-xs text-muted">
                {b.imbalance_pct != null && <>Imbalance <b className="num text-ink">{fmt.pct(b.imbalance_pct)}</b></>}
                {b.imbalance_pct != null && b.neutral_a != null && " · "}
                {b.neutral_a != null && <>Neutral <b className="num text-ink">{fmt.amps(b.neutral_a)}</b></>}
              </span>
            )}
          </div>
          <Reading label="Tail-end voltage" value={fmt.int(b.tail_voltage_v)} unit="V" status={vLow ? "warn" : "ok"} />
          <Reading label="Community battery" value={fmt.int(b.battery_soc_pct)} unit="%"
            delta={b.feeder_open ? "Locked out (feeder open)" : b.battery_kw > 0.05 ? `${fmt.kw(b.battery_kw)} out` : b.battery_kw < -0.05 ? `${fmt.kw(-b.battery_kw)} in` : "Idle"} />
          <Reading label="Homes on essential band" value={`${b.homes_banded} of ${homesTotal}`}
            delta={b.meter_trips ? `${b.meter_trips} meter trips this block` : undefined} />
          <Reading label="Homes disconnected" value={b.homes_shed} status={b.homes_shed ? "alarm" : "ok"}
            delta={`Baseline today: ${b.baseline_homes_shed}`} />
        </div>
      </Panel>

      <Alarms dt={dt} b={b} blocks={day.blocks} />

      <Panel title="Event log" actions={<Button size="sm" variant="quiet" onClick={() => nav("/events")}>All events</Button>}>
        {logRows.length ? (
          <Table caption="Decisions logged today" data={logRows} density="compact" maxHeight={300}
            onRowClick={(r) => nav(`/events/${r.event}`)}
            columns={[
              { header: "Time", accessorKey: "time" },
              { header: "Event", accessorKey: "event" },
              { header: "Action", accessorKey: "text", cell: (c) => <span className="whitespace-normal">{c.getValue() as string}</span> },
              { header: "Outcome", accessorKey: "status", cell: (c) => <StatusBadge status={c.getValue() === "cancelled" ? "offline" : c.getValue() === "modified" ? "warn" : "ok"} label={String(c.getValue()).replace(/^./, (x) => x.toUpperCase())} /> },
              { header: "By", accessorKey: "by" },
            ]} />
        ) : <div className="p-4"><EmptyState title="Nothing logged yet today" body="Decisions appear here as soon as the gateway or an operator acts." /></div>}
      </Panel>
      <ElementDrawer el={sel} onClose={() => setSel(null)} b={b} />
    </div>
  );
}
