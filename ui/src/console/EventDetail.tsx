import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, EventHousehold } from "../data/api";
import { useEvent, useEventAction } from "../data/hooks";
import { eventBlocks, eventEndLabel, eventLifecycle, LIFECYCLE_STEPS, mvPendingReexport } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { downloadCsv } from "../design/csv";
import { ErrorState, Panel, Reading, Skeleton, StatusBadge, Stepper } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button, Dialog, TextField, useToast } from "../design/primitives";
import { Table } from "../design/Table";
import { TimeSeriesChart } from "../design/TimeSeriesChart";
import { ModifyPlanDialog } from "./ModifyPlanDialog";

const STATE_WORD: Record<string, string> = { banded: "Essential band", shed: "Disconnected", tripped: "Meter tripped", normal: "Full supply" };

function EventHouseholds({ dtId, id }: { dtId: string; id: string }) {
  const q = useQuery({ queryKey: ["event-households", dtId, id], queryFn: () => api.eventHouseholds(dtId, id) });
  const rows = q.data;
  if (!rows || !rows.length) return null; // Older bundles have no per-event household file: hide the panel.
  const cols: (keyof EventHousehold)[] = ["consumer_no", "home_id", "phase", "lt_feeder", "segment", "state", "minutes_banded", "minutes_shed", "minutes_tripped", "reconnect_time"];
  return (
    <Panel title={`Households affected (${rows.length})`} actions={
      <Button size="sm" icon={<Download size={14} />} onClick={() => downloadCsv(`${id}-households.csv`, cols, rows)}>Export CSV</Button>}>
      <p className="px-4 pt-3 text-xs text-muted">Consumer numbers are synthetic (simulation), not real DISCOM accounts.</p>
      <Table caption={`Households affected by ${id}`} data={rows} density="compact" maxHeight={360}
        columns={[
          { header: "Consumer no.", accessorKey: "consumer_no" },
          { header: "Phase", accessorKey: "phase" },
          { header: "LT feeder", accessorKey: "lt_feeder", cell: (c) => `LT-${c.getValue()}` },
          { header: "State", accessorKey: "state", cell: (c) => STATE_WORD[c.getValue() as string] ?? String(c.getValue()) },
          { header: "Banded (min)", accessorKey: "minutes_banded", meta: { align: "right" } },
          { header: "Off (min)", accessorKey: "minutes_shed", meta: { align: "right" } },
          { header: "Tripped (min)", accessorKey: "minutes_tripped", meta: { align: "right" } },
          { header: "Reconnected", accessorKey: "reconnect_time", cell: (c) => (c.getValue() as string | null) ?? "–" },
        ]} />
    </Panel>
  );
}

export default function EventDetail() {
  const { id = "" } = useParams();
  const { dt, days, date: replayDate, block } = useReplay();
  const nav = useNavigate();
  const toast = useToast();
  const [modify, setModify] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [reason, setReason] = useState("");
  const q = useEvent(id);
  const ev = q.data;
  const hasDay = !!ev && days.some((d) => d.date === ev.date);
  const dayQ = useQuery({ queryKey: ["day", dt?.id, ev?.date], queryFn: () => api.day(dt!.id, ev!.date), enabled: hasDay && !!dt });
  const act = useEventAction();
  const run = (kind: "approve" | "cancel") => {
    if (!dt || !ev) return;
    act.mutate({ dtId: dt.id, ev, kind, body: kind === "cancel" ? { note: reason } : {} }, {
      onSuccess: () => {
        toast(kind === "approve" ? { title: "Plan approved", body: `${id} will run as planned.` }
          : { title: "Event cancelled", body: `${id} will not be dispatched. Normal supply rules apply.`, tone: "warn" });
        setCancelOpen(false);
      },
      onError: (e: Error) => toast({ title: "Action failed", body: e.message, tone: "alarm" }),
    });
  };

  const chart = useMemo(() => {
    const d = dayQ.data;
    if (!d || !ev) return null;
    const { start, end } = eventBlocks(ev);
    const from = Math.max(0, start - 8), to = Math.min(d.blocks.length - 1, end + 8);
    const bl = d.blocks.slice(from, to + 1);
    return {
      series: [
        { key: "base", label: "Baseline: DT load after shedding", values: bl.map((b) => b.baseline_net_kw), color: "--series-baseline", width: 2 },
        { key: "net", label: "SAANJH: DT load", values: bl.map((b) => b.net_kw), color: "--series-net", width: 2 },
        { key: "alloc", label: "Supply allocation", values: bl.map((b) => b.allocation_kw), color: "--ink", width: 1.5, step: true },
        { key: "batt", label: "Community battery", values: bl.map((b) => Math.max(0, b.battery_kw)), color: "--series-battery", width: 1.5, fill: true },
      ],
      windows: [{ from: start, to: end, label: "Shortfall" }],
      offset: bl[0]?.t ?? from,
    };
  }, [dayQ.data, ev]);

  if (q.error) return <ErrorState title="Event did not load" body={(q.error as Error).message} />;
  if (!ev || !dt) return <Skeleton className="h-96" />;

  const lc = eventLifecycle(ev, replayDate, block);
  const hours = ev.duration_min / 60;
  const pending = mvPendingReexport(ev);

  return (
    <div className="flex flex-col gap-4" data-testid="event-detail" data-status={lc.label}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Button variant="quiet" size="sm" icon={<ArrowLeft size={14} />} onClick={() => nav("/events")}>All events</Button>
          <h1 className="mt-1 text-lg">{ev.id}</h1>
          <p className="text-sm text-muted">{dt.name} · {fmtDate(ev.date)} · {ev.start}–{eventEndLabel(ev)} IST · {ev.duration_min} min</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={lc.tone} label={lc.label} />
          <Button variant="primary" disabled={!lc.canAct || ev.status === "approved"} loading={act.isPending && act.variables?.kind === "approve"}
            onClick={() => run("approve")}>{ev.status === "approved" ? "Plan approved" : "Approve plan"}</Button>
          <Button variant="secondary" disabled={!lc.canAct} onClick={() => setModify(true)}>Modify plan</Button>
          <Button variant="destructive" disabled={!lc.canAct} onClick={() => setCancelOpen(true)}>Cancel event</Button>
        </div>
      </div>
      {!lc.canAct && ev.status !== "cancelled" && <p className="text-sm text-muted">This event has already been dispatched, so its plan can no longer be changed.</p>}
      {ev.approved_by && <p className="text-sm text-muted">Approved by <b className="text-ink">{ev.approved_by}</b>.</p>}
      {ev.feeder_open && (
        <ErrorState title="Feeder open (11 kV), battery locked out"
          body="The whole 11 kV feeder was opened at the substation. The transformer had no supply, the community battery was locked out by anti-islanding, and essential bands could not help." />
      )}

      <Panel><div className="p-4"><Stepper steps={LIFECYCLE_STEPS} current={lc.step} /></div></Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title={ev.modification ? "Plan (modified, see log)" : "Plan"}>
          <dl className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-2 p-4 text-base">
            <dt className="text-muted">Gap at its peak</dt><dd className="num m-0 text-right font-semibold">{fmt.kw(ev.peak_gap_kw)}</dd>
            <dt className="text-muted">{ev.modification?.battery_reserve_kwh != null ? "Community battery energy kept (modified)" : "Community battery energy"}</dt>
            <dd className="num m-0 text-right font-semibold">{fmt.kwh(ev.plan.battery_kwh)}</dd>
            <dt className="text-muted">Inverter relays, average</dt><dd className="num m-0 text-right font-semibold">{fmt.kw(ev.plan.relay_kwh / Math.max(hours, 0.25))}</dd>
            <dt className="text-muted">Appliance deferral, average</dt><dd className="num m-0 text-right font-semibold">{fmt.kw(ev.plan.appliance_kwh / Math.max(hours, 0.25))}</dd>
            <dt className="text-muted">Essential band</dt><dd className="num m-0 text-right font-semibold">{ev.plan.lowest_band_w ? `${fmt.watts(ev.plan.lowest_band_w)}, up to ${ev.plan.homes_banded_max} homes` : "Not needed"}</dd>
            {ev.modification?.band_floor_w != null && (<>
              <dt className="text-muted">Lowest band allowed (modified)</dt><dd className="num m-0 text-right font-semibold">{fmt.watts(ev.modification.band_floor_w)}</dd>
            </>)}
            <dt className="text-muted">Critical-load homes</dt><dd className="num m-0 text-right font-semibold">Keep 1,000 W band</dd>
            <dt className="text-muted">Disconnections</dt>
            <dd className="m-0 text-right"><StatusBadge status={ev.plan.homes_shed_max ? "warn" : "ok"} label={ev.plan.homes_shed_max ? `Up to ${ev.plan.homes_shed_max} homes, rotated` : "None"} /></dd>
          </dl>
        </Panel>
        <Panel title={lc.past ? "Measurement and verification" : "Projected outcome (simulated, not yet measured)"}>
          {!lc.past && <p className="px-4 pt-3 text-xs text-muted" data-testid="mv-projected">This event has not run yet at the replay time. These figures are the simulation's projection; measured M&amp;V replaces them after the event.</p>}
          {pending && <p className="px-4 pt-3 text-xs text-warn">This event ends at midnight. Its M&amp;V figures come from an export with a known midnight bug; re-run the export to correct them.</p>}
          <div className="grid grid-cols-2 gap-4 p-4">
            <Reading label="Essential supply, SAANJH" value={fmt.pct(ev.mv.essential_supply_pct)} status={ev.mv.essential_supply_pct >= 99 ? "ok" : "warn"} />
            <Reading label="Essential supply, baseline" value={fmt.pct(ev.mv.baseline_essential_supply_pct)} />
            <Reading label={lc.past ? "Household outage time avoided" : "Household outage time avoided (projected)"} value={fmt.hours(ev.mv.outage_minutes_avoided / 60)} />
            <Reading label="Deficit energy" value={fmt.kwh(ev.mv.deficit_kwh)} />
            <Reading label="Served from community battery" value={fmt.kwh(ev.mv.battery_kwh)} />
            <Reading label="Counted toward DFPO" value={fmt.kwh(ev.mv.dfpo_kwh)} delta="relays + appliances + band" />
            {ev.mv.meter_trip_home_minutes != null && <Reading label="Meter trips (home-hours)" value={fmt.num1(ev.mv.meter_trip_home_minutes / 60)} unit="h" />}
          </div>
        </Panel>
      </div>

      {chart ? (
        <Panel title="Baseline against actual">
          <div className="p-4" data-testid="event-chart">
            <TimeSeriesChart series={chart.series} windows={chart.windows} offset={chart.offset} yLabel="Power" height={240}
              summary={`During ${ev.id} (${ev.start}–${eventEndLabel(ev)} IST), baseline load shedding pulled the DT load below the allocation while SAANJH held it at the allocation and kept homes on.`} />
          </div>
        </Panel>
      ) : (
        <Panel title="Baseline against actual">
          <div className="grid gap-3 p-4 sm:grid-cols-2">
            {[["Baseline: household outage time", ev.mv.baseline_outage_home_minutes / 60, "var(--series-baseline)"],
              ["SAANJH: household outage time", ev.mv.saanjh_outage_home_minutes / 60, "var(--series-net)"]].map(([label, v, c]) => (
              <div key={label as string} className="flex flex-col gap-1">
                <span className="text-sm text-muted">{label as string}</span>
                <span className="flex items-center gap-2">
                  <span className="h-3 rounded-[2px]" style={{ background: c as string, width: `${Math.max(2, ((v as number) / Math.max(1, ev.mv.baseline_outage_home_minutes / 60)) * 100)}%` }} />
                  <span className="num whitespace-nowrap font-semibold">{fmt.hours(v as number)}</span>
                </span>
              </div>
            ))}
            <p className="text-xs text-muted sm:col-span-2">Per-block chart available for the replay days listed on the Overview.</p>
          </div>
        </Panel>
      )}

      <EventHouseholds dtId={dt.id} id={ev.id} />

      <Panel title="Decision log">
        <ol className="divide-y divide-[var(--rule)]" data-testid="decision-log">
          {ev.decision_log.map((l, i) => (
            <li key={i} className="grid gap-1 px-4 py-3 sm:grid-cols-[150px_200px_1fr]">
              <span className="num text-sm font-semibold">{l.time}</span>
              <span className="text-sm text-muted">{l.by}</span>
              <span className="text-sm">{l.text}</span>
            </li>
          ))}
        </ol>
      </Panel>

      <ModifyPlanDialog open={modify} onOpenChange={setModify} event={ev} />
      <Dialog open={cancelOpen} onOpenChange={setCancelOpen} title={`Cancel ${ev.id}?`}
        description="The gateway will not dispatch this plan. If the shortfall happens, the DISCOM's own load shedding applies."
        footer={<>
          <Button variant="secondary" onClick={() => setCancelOpen(false)}>Keep event</Button>
          <Button variant="destructive" loading={act.isPending && act.variables?.kind === "cancel"} onClick={() => run("cancel")}>Cancel event</Button>
        </>}>
        <TextField id="cancel-reason" label="Reason (recorded in the log)" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Feeder under maintenance" />
      </Dialog>
    </div>
  );
}
