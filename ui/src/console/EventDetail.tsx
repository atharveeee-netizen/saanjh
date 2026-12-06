import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download, Link2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { AlreadyDoneError, api, DEvent, EventHousehold } from "../data/api";
import { useEvent, useEventAction, useOperatorName } from "../data/hooks";
import { dtFromEventId, toHouseholdId } from "../data/ids";
import { AUTO_RUN_NOTE, BLOCKS_PER_DAY, eventBlocks, eventEndLabel, eventLifecycle, LIFECYCLE_STEPS, mvPendingReexport } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { downloadCsv } from "../design/csv";
import { ErrorState, Panel, Reading, Skeleton, StatusBadge, Stepper } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button, Dialog, TextField, useToast } from "../design/primitives";
import { Table } from "../design/Table";
import { TimeSeriesChart } from "../design/TimeSeriesChart";
import { ModifyPlanDialog } from "./ModifyPlanDialog";
import { NameGate } from "./NameGate";

const STATE_WORD: Record<string, string> = { banded: "Essential band", shed: "Disconnected", tripped: "Meter tripped", normal: "Full supply" };

/** A home was affected if it was banded, disconnected or tripped at any point in the event. */
export const isAffected = (h: EventHousehold) =>
  h.state !== "normal" || h.minutes_banded > 0 || h.minutes_shed > 0 || h.minutes_tripped > 0;

function useEventHouseholds(dtId: string, id: string) {
  return useQuery({ queryKey: ["event-households", dtId, id], queryFn: () => api.eventHouseholds(dtId, id), enabled: !!dtId && !!id });
}

/**
 * "N of M homes … the other K kept full supply". M is the transformer's homes (dts.json), not the length of the
 * exported list: the list can hold only the homes the event touched.
 */
export function householdsSummary(affected: number, listed: number, dtHomes: number | undefined) {
  const total = Math.max(dtHomes ?? 0, listed, affected);
  if (affected === 0) return `No home on this transformer was banded, disconnected or tripped; all ${total} kept full supply.`;
  return `${affected} of ${total} homes on this transformer were banded, disconnected or tripped; the other ${total - affected} kept full supply.`;
}

function EventHouseholds({ dtId, ev, dtHomes }: { dtId: string; ev: DEvent; dtHomes: number }) {
  const q = useEventHouseholds(dtId, ev.id);
  if (q.isLoading) return <Skeleton className="h-32" />;
  const rows = q.data;
  if (!rows || ev.households_exported === false) {
    return (
      <Panel title="Households">
        <p className="p-4 text-sm text-muted" data-testid="households-not-exported">
          Household list not exported for this event. The export writes per-home lists for the replay days only; the event totals above still apply.
        </p>
      </Panel>
    );
  }
  const affected = rows.filter(isAffected).map((h) => ({ ...h, household_id: h.household_ref ?? toHouseholdId(h.home_id) }));
  const cols: (keyof (typeof affected)[number] & string)[] = ["consumer_no", "household_id", "home_id", "phase", "lt_feeder", "segment", "state",
    "minutes_banded", "minutes_shed", "minutes_tripped", "reconnect_time"];
  return (
    <Panel title={`Households affected (${affected.length})`} actions={affected.length > 0 &&
      <Button size="sm" icon={<Download size={14} />} onClick={() => downloadCsv(`${ev.id}-households.csv`, cols, affected)}>Export CSV</Button>}>
      <p className="px-4 pt-3 text-xs text-muted" data-testid="households-summary">
        {householdsSummary(affected.length, rows.length, dtHomes)}{" "}
        Consumer numbers are synthetic (simulation), not real DISCOM accounts.
      </p>
      {affected.length ? (
        <Table caption={`Households affected by ${ev.id}`} data={affected} density="compact" maxHeight={360}
          columns={[
            { header: "Consumer no.", accessorKey: "consumer_no" },
            { header: "Home", accessorKey: "household_id" },
            { header: "Phase", accessorKey: "phase" },
            { header: "LT feeder", accessorKey: "lt_feeder", cell: (c) => `LT-${c.getValue()}` },
            { header: "State", accessorKey: "state", cell: (c) => STATE_WORD[c.getValue() as string] ?? String(c.getValue()) },
            { header: "Banded (min)", accessorKey: "minutes_banded", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
            { header: "Off (min)", accessorKey: "minutes_shed", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
            { header: "Tripped (min)", accessorKey: "minutes_tripped", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
            { header: "Reconnected", accessorKey: "reconnect_time", cell: (c) => (c.getValue() as string | null) ?? "–" },
          ]} />
      ) : <p className="p-4 text-sm">No home was banded, disconnected or tripped.</p>}
    </Panel>
  );
}

/**
 * Disconnections = homes rotated off + homes whose meter tripped under the band. A trip is a full outage for
 * that home until the meter reconnects, so it counts. Uses plan.homes_tripped_max when the export has it,
 * else the per-home list.
 */
function disconnections(ev: DEvent, homes: EventHousehold[] | null | undefined) {
  const shed = ev.plan.homes_shed_max;
  if (typeof ev.plan.homes_tripped_max === "number") return { shed, tripped: ev.plan.homes_tripped_max, known: true };
  if (homes) return { shed, tripped: homes.filter((h) => h.state === "tripped" || h.minutes_tripped > 0).length, known: true, fromList: true };
  return { shed, tripped: 0, known: !(ev.mv.meter_trip_home_minutes && ev.mv.meter_trip_home_minutes > 0) };
}

/**
 * After a battery-reserve modification: the battery can serve at most the new reserve, and essential supply moves
 * proportionally toward the baseline for the share of battery energy lost. A rough estimate, labelled as such;
 * null when the reserve was not lowered below what the original plan served.
 */
export function batteryEstimate(ev: DEvent) {
  const reserve = ev.modification?.battery_reserve_kwh;
  if (reserve == null || !(ev.mv.battery_kwh > 0) || reserve >= ev.mv.battery_kwh) return null;
  const battery_kwh = Math.max(0, reserve);
  const lostShare = (ev.mv.battery_kwh - battery_kwh) / ev.mv.battery_kwh;
  const gain = Math.max(0, ev.mv.essential_supply_pct - ev.mv.baseline_essential_supply_pct);
  return { battery_kwh, essential_pct: ev.mv.essential_supply_pct - gain * lostShare };
}

function dayOfYear(date: string) {
  return Math.round((Date.parse(`${date}T00:00:00Z`) - Date.parse(`${date.slice(0, 4)}-01-01T00:00:00Z`)) / 86_400_000);
}

export default function EventDetail() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const { dt, dts, setDtId, days, date: replayDate, block } = useReplay();
  const operator = useOperatorName();
  const nav = useNavigate();
  const toast = useToast();
  const [modify, setModify] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [reason, setReason] = useState("");

  // The transformer comes from the link (?dt=DT-0187) or the event ID itself (EV-0187-…), so a shared
  // link opens on the right DT whatever this browser last looked at.
  const wantDt = params.get("dt") ?? dtFromEventId(id);
  const dtKnown = !!wantDt && dts.some((d) => d.id === wantDt);
  useEffect(() => { if (dtKnown && dt && dt.id !== wantDt) setDtId(wantDt!); }, [dtKnown, wantDt, dt, setDtId]);
  const switching = dtKnown && dt?.id !== wantDt;

  const q = useEvent(switching ? "" : id);
  const ev = q.data;
  const hasDay = !!ev && days.some((d) => d.date === ev.date);
  const dayQ = useQuery({ queryKey: ["day", dt?.id, ev?.date], queryFn: () => api.day(dt!.id, ev!.date), enabled: hasDay && !!dt && !switching });
  const homesQ = useEventHouseholds(dt?.id ?? "", ev?.id ?? "");
  const act = useEventAction();
  const run = (kind: "approve" | "cancel") => {
    if (!dt || !ev) return;
    act.mutate({ dtId: dt.id, ev, kind, body: kind === "cancel" ? { note: reason } : {} }, {
      onSuccess: () => {
        toast(kind === "approve" ? { title: "Plan approved", body: `${id} will run as planned.` }
          : { title: "Event cancelled", body: `${id} will not be dispatched. Normal supply rules apply.`, tone: "warn" });
        setCancelOpen(false);
      },
      onError: (e: Error) => toast(e instanceof AlreadyDoneError ? { title: "Already approved", body: e.message, tone: "warn" }
        : { title: "Action failed", body: e.message, tone: "alarm" }),
    });
  };
  const copyLink = async () => {
    if (!dt) return;
    const url = `${window.location.origin}${window.location.pathname}#/events/${encodeURIComponent(id)}?dt=${encodeURIComponent(dt.id)}`;
    try {
      await navigator.clipboard.writeText(url);
      toast({ title: "Link copied", body: url });
    } catch {
      toast({ title: "Copy this link", body: url, tone: "warn" });
    }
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
  if (wantDt && dts.length && !dtKnown) return <ErrorState title="Transformer not in this data bundle" body={`${wantDt} (from the link) is not one of the transformers in this bundle.`} />;
  if (!ev || !dt || switching) return <Skeleton className="h-96" />;

  const lc = eventLifecycle(ev, replayDate, block);
  const hours = ev.duration_min / 60;
  const pending = mvPendingReexport(ev);
  const off = disconnections(ev, homesQ.data);
  const mvEst = batteryEstimate(ev);
  const offTotal = off.shed + off.tripped;
  const approved = ev.status === "approved";
  // Gateway log lines for an event that has not reached them on the replay clock are the plan, not history.
  const nowAbs = replayDate ? dayOfYear(replayDate) * BLOCKS_PER_DAY + block : Number.POSITIVE_INFINITY;
  const evStartAbs = dayOfYear(ev.date) * BLOCKS_PER_DAY + eventBlocks(ev).start;
  const isPlanned = (l: DEvent["decision_log"][number] & { block?: number }) =>
    l.kind === "automatic" && (typeof l.block === "number" ? l.block >= nowAbs : evStartAbs > nowAbs);
  const plannedSteps = ev.decision_log.filter(isPlanned);
  const history = ev.decision_log.filter((l) => !isPlanned(l));

  return (
    <div className="flex flex-col gap-4" data-testid="event-detail" data-status={lc.label} data-dt={dt.id}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Button variant="quiet" size="sm" icon={<ArrowLeft size={14} />} onClick={() => nav("/events")}>All events</Button>
          <h1 className="mt-1 text-lg">{ev.id}</h1>
          <p className="text-sm text-muted">{dt.name} · {fmtDate(ev.date)} · {ev.start}–{eventEndLabel(ev)} IST · {ev.duration_min} min</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={lc.tone} label={lc.label} />
          <Button variant="quiet" size="sm" icon={<Link2 size={14} />} onClick={copyLink}>Copy link</Button>
          <Button variant="primary" disabled={!lc.canAct || approved || !operator} loading={act.isPending && act.variables?.kind === "approve"}
            onClick={() => run("approve")}>{approved ? "Plan approved" : "Approve plan"}</Button>
          <Button variant="secondary" disabled={!lc.canAct || !operator} onClick={() => setModify(true)}>Modify plan</Button>
          <Button variant="destructive" disabled={!lc.canAct || !operator} onClick={() => setCancelOpen(true)}>Cancel event</Button>
        </div>
      </div>
      {lc.canAct && <NameGate />}
      {!lc.canAct && ev.status !== "cancelled" && <p className="text-sm text-muted">This event has already been dispatched, so its plan can no longer be changed.</p>}
      {lc.autoRun && <p className="text-sm font-semibold text-warn" data-testid="auto-run">{AUTO_RUN_NOTE}.</p>}
      {ev.approved_by && <p className="text-sm text-muted">Approved by <b className="text-ink">{ev.approved_by}</b>{ev.approved_at ? ` at ${ev.approved_at}` : ""}.</p>}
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
            {ev.modification?.dt_cap_kw != null && (<>
              <dt className="text-muted">DT import cap (SLDC/ALDC{ev.modification.sldc_ref ? ` ${ev.modification.sldc_ref}` : ""})</dt>
              <dd className="num m-0 text-right font-semibold" data-testid="plan-dt-cap">{fmt.kw(ev.modification.dt_cap_kw)}</dd>
              <dt className="text-muted">Homes off under the cap (SLDC intake estimate)</dt>
              <dd className="m-0 text-right" data-testid="plan-sldc-homes-off" data-count={ev.modification.sldc_homes_off_est ?? ""}>
                {ev.modification.sldc_homes_off_est == null ? <span className="text-sm text-muted">Not estimated</span>
                  : <StatusBadge status={ev.modification.sldc_homes_off_est > 0 ? "alarm" : "ok"}
                    label={ev.modification.sldc_homes_off_est > 0 ? `About ${ev.modification.sldc_homes_off_est} homes` : "None (cap holds)"} />}
              </dd>
            </>)}
            <dt className="text-muted">Critical-load homes</dt><dd className="num m-0 text-right font-semibold">Keep 1,000 W band</dd>
            <dt className="text-muted">Disconnections</dt>
            <dd className="m-0 text-right" data-testid="plan-disconnections" data-count={offTotal}>
              <StatusBadge status={offTotal || !off.known ? "warn" : "ok"}
                label={offTotal ? `Up to ${offTotal} homes` : off.known ? "None" : "Meter trips (count not exported)"} />
              {offTotal > 0 && (
                <span className="block text-xs text-muted">
                  {off.shed} rotated off · {off.tripped} meter trip{off.tripped === 1 ? "" : "s"}{off.fromList ? " (from the household list)" : ""}
                </span>
              )}
            </dd>
          </dl>
        </Panel>
        <Panel title={lc.past ? "Measurement and verification" : "Projected outcome (simulated, not yet measured)"}>
          {!lc.past && <p className="px-4 pt-3 text-xs text-muted" data-testid="mv-projected">This event has not run yet at the replay time. These figures are the simulation's projection; measured M&amp;V replaces them after the event.</p>}
          {ev.modification && (
            <p className="mx-4 mt-3 rounded-ctl border border-l-4 border-rule border-l-warn px-3 py-2 text-sm" data-testid="mv-not-recalculated">
              {ev.modification.dt_cap_kw != null ? (<>
                <b>Projection not recalculated for this cap</b> ({fmt.kw(ev.modification.dt_cap_kw)}{ev.modification.sldc_ref ? `, SLDC/ALDC ${ev.modification.sldc_ref}` : ""}).{" "}
                <span data-testid="mv-sldc-homes-off">{ev.modification.sldc_homes_off_est
                  ? `The SLDC intake estimates about ${ev.modification.sldc_homes_off_est} homes off at this transformer under the cap; the figures below do not include them.`
                  : "The SLDC intake estimates the cap holds with every home on its band."}</span>{" "}
              </>) : "Projection not recalculated after modification. "}
              {mvEst ? "Battery figures below are re-estimated for the new reserve (marked estimate); the rest are for the original plan." : "These figures are for the original plan."}
              {" "}The gateway re-plans with the modified limits at dispatch.
            </p>
          )}
          {pending && <p className="px-4 pt-3 text-xs text-warn">This event ends at midnight. Its M&amp;V figures come from an export with a known midnight bug; re-run the export to correct them.</p>}
          <div className="grid grid-cols-2 gap-4 p-4">
            {mvEst
              ? <Reading label="Essential supply, SAANJH (estimate after modification)" value={fmt.pct(mvEst.essential_pct)} status={mvEst.essential_pct >= 99 ? "ok" : "warn"}
                  delta={`Original plan ${fmt.pct(ev.mv.essential_supply_pct)}`} />
              : <Reading label="Essential supply, SAANJH" value={fmt.pct(ev.mv.essential_supply_pct)} status={ev.mv.essential_supply_pct >= 99 ? "ok" : "warn"} />}
            <Reading label="Essential supply, baseline" value={fmt.pct(ev.mv.baseline_essential_supply_pct)} />
            <Reading label={lc.past ? "Household outage time avoided" : "Household outage time avoided (projected)"} value={fmt.hours(ev.mv.outage_minutes_avoided / 60)} />
            <Reading label="Deficit energy" value={fmt.kwh(ev.mv.deficit_kwh)} />
            {mvEst
              ? <Reading label="Served from community battery (estimate after modification)" value={fmt.kwh(mvEst.battery_kwh)} delta={`Original plan ${fmt.kwh(ev.mv.battery_kwh)}`} />
              : <Reading label="Served from community battery" value={fmt.kwh(ev.mv.battery_kwh)} />}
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

      <EventHouseholds dtId={dt.id} ev={ev} dtHomes={dt.homes} />

      {plannedSteps.length > 0 && (
        <Panel title="Planned steps (not yet executed)">
          <p className="px-4 pt-3 text-xs text-muted">What the gateway will do at dispatch if the plan stands. These have not happened at the replay time.</p>
          <ol className="divide-y divide-[var(--rule)]" data-testid="planned-steps">
            {plannedSteps.map((l, i) => (
              <li key={i} className="grid gap-1 px-4 py-3 sm:grid-cols-[150px_200px_1fr]">
                <span className="num text-sm font-semibold">{l.time} (planned)</span>
                <span className="text-sm text-muted">{l.by}</span>
                <span className="text-sm">{l.text}</span>
              </li>
            ))}
          </ol>
        </Panel>
      )}

      <Panel title="Decision log">
        {history.length ? (
          <ol className="divide-y divide-[var(--rule)]" data-testid="decision-log">
            {history.map((l, i) => (
              <li key={i} className="grid gap-1 px-4 py-3 sm:grid-cols-[150px_200px_1fr]">
                <span className="num text-sm font-semibold">{l.time}</span>
                <span className="text-sm text-muted">{l.by}</span>
                <span className="text-sm">{l.text}</span>
              </li>
            ))}
          </ol>
        ) : <p className="p-4 text-sm text-muted" data-testid="decision-log">Nothing logged yet.</p>}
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
