import { useQueryClient } from "@tanstack/react-query";
import { Download, Send } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../data/api";
import type { FleetRow } from "../data/fleet";
import { replayStamp, useOperatorName } from "../data/hooks";
import { overlapsWindow, pendingOf } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { powerFactor } from "../data/thresholds";
import { downloadCsv } from "../design/csv";
import { Panel, StatusBadge } from "../design/data";
import { blockTime, fmt } from "../design/format";
import { Button, Checkbox, Select, TextField, useToast } from "../design/primitives";
import { Table } from "../design/Table";
import { NameGate } from "./NameGate";
import { allocateCut, BANDED_DIVERSITY, capsCsv, ESSENTIAL_BAND_W, SldcDt, SldcInstruction, toMinutes } from "./sldc";
import { appendSldcLog, useSldcLog } from "./sldcLog";

/**
 * SLDC/ALDC instruction intake: "reduce feeder X by Y MW from–to" → a kW cap per SAANJH transformer on that
 * feeder, checked against each DT's essential floor and battery. Decision support: "Apply caps" only creates
 * modifications awaiting approval on the pending plans; nothing is dispatched from here.
 */
export function SldcIntake({ rows }: { rows: FleetRow[] }) {
  const { dt, dts, day, date, block } = useReplay();
  const qc = useQueryClient();
  const toast = useToast();
  const operator = useOperatorName();
  const log = useSldcLog();
  const feeders = useMemo(() => [...new Set([...dts.map((d) => d.feeder_11kv), ...rows.map((r) => r.feeder_11kv)].filter((f): f is string => !!f))].sort(), [dts, rows]);
  const [feeder, setFeeder] = useState(dt?.feeder_11kv ?? feeders[0] ?? "");
  const [ref, setRef] = useState("");
  const [received, setReceived] = useState(() => blockTime(block));
  const [mw, setMw] = useState("0.03");
  const [from, setFrom] = useState("19:00");
  const [to, setTo] = useState("22:00");
  const [feederOpen, setFeederOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const sldcDts: SldcDt[] = useMemo(() => rows.map((r) => {
    const d = dts.find((x) => x.id === r.dt_id) as (typeof dts)[number] & { battery_capacity_kwh?: number } | undefined;
    const fromB = toMinutes(from);
    const soc = d && dt && d.id === dt.id && day && fromB != null ? day.blocks[Math.floor(fromB / 15)]?.battery_soc_pct ?? null : null;
    return {
      dt_id: r.dt_id, rating_kva: r.rating_kva, homes: r.homes, feeder: r.feeder_11kv ?? d?.feeder_11kv ?? null,
      gateway: r.drillable && !!d, forecast_p50: r.forecast_p50,
      battery_usable_kwh: d?.battery_usable_kwh ?? (d ? 80 : undefined), battery_power_kw: d?.battery_power_kw ?? (d ? 40 : undefined),
      battery_capacity_kwh: d?.battery_capacity_kwh, soc_pct: soc,
    };
  }), [rows, dts, dt, day, from]);
  const pf = powerFactor(dt);
  const mwNum = mw.trim() === "" ? NaN : Number(mw);
  const ins: SldcInstruction = { ref: ref.trim(), received, feeder, mw: mwNum, from, to, feederOpen, pf };
  const out = useMemo(() => allocateCut(sldcDts, ins), [sldcDts, feeder, mwNum, from, to, feederOpen, pf]); // eslint-disable-line react-hooks/exhaustive-deps
  const res = out.ok ? out : null;
  const refMissing = !ins.ref;
  // Only flag the empty reference once the operator has left the field or tried to log/apply.
  const [refTouched, setRefTouched] = useState(false);
  // Caps below a DT's essential floor disconnect homes: Apply needs an explicit acknowledgement of that
  // allocation. Any change to the split (MW, window, feeder) clears it.
  const offRows = res && !res.feederOpen ? res.rows.filter((r) => r.homes_off > 0) : [];
  const ackKey = res ? `${feeder}|${mwNum}|${from}|${to}|${offRows.map((r) => `${r.dt_id}:${r.homes_off}`).join(",")}` : "";
  const [ack, setAck] = useState(false);
  useEffect(() => setAck(false), [ackKey]);
  const needsAck = offRows.length > 0;
  const unmet = res && !res.feederOpen && res.unmet_kw > 0.05 ? res.unmet_kw : 0;

  const apply = async () => {
    if (refMissing) setRefTouched(true);
    if (!res || res.feederOpen || refMissing || !operator || (needsAck && !ack)) return;
    setBusy(true);
    const applied: string[] = [], noPlan: string[] = [];
    const fromM = toMinutes(from)!;
    const durM = Math.round(res.window_h * 60);
    try {
      for (const r of res.rows) {
        const pend = pendingOf(await api.events(r.dt_id), date, block).filter((e) => overlapsWindow(e, fromM, durM));
        if (!pend.length) { noPlan.push(r.dt_id); continue; }
        for (const ev of pend) {
          await api.act(r.dt_id, ev.id, "modify", {
            dt_cap_kw: Math.round(r.cap_kw * 10) / 10, sldc_ref: ins.ref, sldc_homes_off_est: r.homes_off,
            note: `From SLDC/ALDC instruction ${ins.ref} (received ${received} IST): reduce ${feeder} by ${mw} MW, ${from}-${to} IST.`
              + (r.homes_off > 0 ? ` Cap is below the essential floor: SLDC estimate about ${r.homes_off} homes off at ${r.dt_id} (accepted by ${operator}).` : "")
              + (unmet > 0 ? ` ${fmt.num1(unmet)} of ${fmt.num1(res.requested_kw)} kW not met by SAANJH caps (manual cut or feeder open needed).` : ""),
          }, { by: operator, time: replayStamp(date, block) });
          applied.push(ev.id);
        }
      }
      appendSldcLog({ ref: ins.ref, received, feeder, mw: mwNum, from, to, feeder_open: false, logged_at: replayStamp(date, block), logged_by: operator, applied, no_plan: noPlan });
      toast({ title: applied.length ? `Caps added to ${applied.length} pending plan${applied.length === 1 ? "" : "s"}` : "No pending plan in the window",
        body: `${applied.length ? `Awaiting approval: ${applied.join(", ")}.` : ""}${noPlan.length ? ` No pending plan for ${noPlan.join(", ")}.` : ""}`, tone: "warn" });
    } catch (e) {
      toast({ title: "Applying caps stopped", body: (e as Error).message, tone: "alarm" });
    } finally {
      setBusy(false);
      qc.invalidateQueries({ queryKey: ["events"] });
      qc.invalidateQueries({ queryKey: ["event"] });
    }
  };
  const logOnly = () => {
    if (refMissing) setRefTouched(true);
    if (refMissing || !res) return;
    appendSldcLog({ ref: ins.ref, received, feeder, mw: mwNum, from, to, feeder_open: feederOpen, logged_at: replayStamp(date, block), logged_by: operator || "Operator not set", applied: [], no_plan: [] });
    toast({ title: "Instruction logged", body: `${ins.ref}: ${feeder}, ${mw} MW, ${from}-${to} IST.` });
  };

  return (
    <Panel id="sldc" title="SLDC / ALDC instruction intake" actions={<StatusBadge status="warn" label="Decision support, not dispatch" />}>
      <div className="flex flex-col gap-4 p-4">
        <p className="max-w-prose text-sm text-muted">
          Enter the load-relief instruction as received. SAANJH looks up the transformers on that 11 kV feeder (dts.json), splits the cut across
          the ones with a SAANJH gateway, and checks each cap against the DT's essential floor and battery. Transformers without a gateway cannot
          hold a cap and stay on while the feeder is on, so their share is not met here: any residual needs a manual cut or opening the feeder.
          "Apply caps" adds the cap to each DT's pending plan as a modification awaiting approval.
        </p>
        <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => e.preventDefault()}>
          <TextField id="sldc-ref" label="Instruction reference" value={ref} onChange={(e) => setRef(e.target.value)} onBlur={() => setRefTouched(true)} placeholder="e.g. ALDC/LKO/2023/0412"
            error={refMissing && refTouched ? "Required to log or apply." : undefined}
            hint={refMissing && !refTouched ? "Required before the caps can be logged or applied." : undefined} />
          <TextField id="sldc-received" label="Received at (IST)" type="time" value={received} onChange={(e) => setReceived(e.target.value)} />
          <Select id="sldc-feeder" label="11 kV feeder" value={feeder} onValueChange={setFeeder}
            options={feeders.map((f) => ({ value: f, label: f }))} />
          <TextField id="sldc-mw" label="Reduce by (MW)" type="number" step="0.01" min={0} inputMode="decimal" value={mw}
            onChange={(e) => setMw(e.target.value)} error={Number.isFinite(mwNum) && mwNum >= 0 ? undefined : "Enter MW (0 or more)."} />
          <TextField id="sldc-from" label="From (IST)" type="time" value={from} onChange={(e) => setFrom(e.target.value)} />
          <TextField id="sldc-to" label="To (IST)" type="time" value={to} onChange={(e) => setTo(e.target.value)} />
          <div className="flex items-end pb-2">
            <Checkbox id="sldc-open" label="Whole feeder open" checked={feederOpen} onCheckedChange={setFeederOpen} />
          </div>
        </form>
        {!out.ok && <p role="alert" className="text-sm text-alarm">{out.error}</p>}
        {res && (
          <>
            {res.feederOpen ? (
              <div role="status" className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm" data-testid="sldc-open-summary">
                <b>Whole feeder open: every transformer on {feeder} goes to 0 kW and community batteries are locked out.</b> That disconnects all
                {" "}{fmt.int(res.homes_off)} homes and {fmt.num1(res.open_kw)} kW of forecast load at {String(res.peak_hour).padStart(2, "0")}:00, against the
                {" "}{fmt.num1(res.requested_kw)} kW requested. Anti-islanding rules forbid the batteries from carrying the homes and essential bands do
                nothing. Ask the SLDC/ALDC whether the same MW can be met by per-transformer caps instead (untick "Whole feeder open" to see them).
              </div>
            ) : res.homes_off > 0 ? (
              <div role="alert" className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm" data-testid="sldc-floor-warning">
                <b>Cap below essential floor → disconnections.</b> The cut is {fmt.num1(res.requested_kw)} kW but the transformers can give only
                {" "}{fmt.num1(res.headroom_kw)} kW with every home on its band and the battery helping. About <b>{fmt.int(res.homes_off)} homes</b> would be
                disconnected (rotated) to hold the caps.
              </div>
            ) : null}
            {unmet > 0 && (
              <div role="alert" className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm" data-testid="sldc-unmet" data-unmet-kw={unmet.toFixed(3)}>
                <b>{fmt.num1(unmet)} of {fmt.num1(res.requested_kw)} kW could not be met by SAANJH caps; it needs a manual cut or opening the feeder.</b>
                {!res.feasible && <> The SAANJH transformers on {feeder} forecast only {fmt.num1(res.combined_peak_kw)} kW at their combined peak
                  ({String(res.peak_hour).padStart(2, "0")}:00), so even caps of 0 kW leave this residual.</>}
                {res.noGateway.length > 0 && <> Transformers without SAANJH on this feeder ({res.noGateway.map((r) => r.dt_id).join(", ")}) are not capped; their share is part of the residual.</>}
              </div>
            )}
            {res.rows.length > 0 ? (
              <div data-testid="sldc-result" data-total-cut-kw={res.total_cut_kw.toFixed(3)} data-requested-kw={res.requested_kw.toFixed(3)} data-homes-off={res.homes_off}>
                <Table caption="Per-transformer caps for the SLDC instruction" data={res.rows} density="compact" maxHeight={360}
                  columns={[
                    { header: "DT", accessorKey: "dt_id" },
                    { header: "Forecast P50", accessorKey: "forecast_kw", meta: { align: "right" }, cell: (c) => fmt.kw(c.getValue() as number) },
                    { header: "Share of cut", accessorKey: "cut_kw", meta: { align: "right" }, cell: (c) => <span data-cut-kw={(c.getValue() as number).toFixed(3)}>{fmt.kw(c.getValue() as number)}</span> },
                    { header: "Cap for the gateway", accessorKey: "cap_kw", meta: { align: "right" }, cell: (c) => <b>{fmt.kw(c.getValue() as number)}</b> },
                    { header: "Cap, % of rated kVA", accessorKey: "cap_pct_rating", meta: { align: "right" }, cell: (c) => fmt.pct(c.getValue() as number) },
                    { header: "Essential floor", accessorKey: "essential_floor_kw", meta: { align: "right" }, cell: (c) => fmt.kw(c.getValue() as number) },
                    { header: "Battery can hold", accessorKey: "battery_kw", meta: { align: "right" }, cell: (c) => fmt.kw(c.getValue() as number) },
                    { header: "Holds?", accessorKey: "homes_off", cell: (c) => {
                      const r = c.row.original;
                      return r.holds ? <StatusBadge status="ok" label="Yes, no disconnections" />
                        : <span data-testid={`sldc-off-${r.dt_id}`}><StatusBadge status="alarm" label={`Below floor: ~${r.homes_off} homes off`} /></span>;
                    } },
                  ]} />
              </div>
            ) : <p className="text-sm" data-testid="sldc-result" data-total-cut-kw="0.000" data-requested-kw={res.requested_kw.toFixed(3)}>No transformer with a SAANJH gateway is on {feeder}.</p>}
            {(res.noGateway.length > 0 || res.unmapped.length > 0) && (
              <ul className="flex flex-col gap-1 text-sm" data-testid="sldc-no-gateway">
                {res.noGateway.map((r) => <li key={r.dt_id}><b>{r.dt_id}</b>: {res.feederOpen ? "no SAANJH: off with the feeder" : "No SAANJH: share not capped (counts toward the unmet residual)"} ({fmt.kw(r.forecast_kw)} forecast).</li>)}
                {res.unmapped.length > 0 && <li className="text-muted">Not included, feeder not recorded in this bundle: {res.unmapped.join(", ")}.</li>}
              </ul>
            )}
            <p className="text-xs text-muted">
              Window {from}–{to} IST ({fmt.num1(res.window_h)} h; minutes count). Feasibility uses the combined peak hour of the window. Essential floor
              = homes × {ESSENTIAL_BAND_W} W × {BANDED_DIVERSITY} average draw on the band [assumption]. Battery = what it can hold for the whole window
              (rated power, and energy above 10% SoC; SoC at the window start from the replay day where known, else full). kW → kVA at a power
              factor of {res.pf} [assumption, as in config/saanjh.yaml].
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span data-testid="sldc-summary">
                {res.feederOpen
                  ? <>Feeder open: all of {fmt.num1(res.open_kw)} kW forecast load off (instruction asked for {fmt.num1(res.requested_kw)} kW) · {feeder}</>
                  : <>Total cut <b className="num">{fmt.num1(res.total_cut_kw)} kW</b> of {fmt.num1(res.requested_kw)} kW requested{unmet > 0 ? <>; <b>{fmt.num1(unmet)} kW unmet</b></> : null} · {feeder}</>}
              </span>
              <span className="flex flex-wrap gap-2">
                <Button size="sm" icon={<Download size={14} />} onClick={() => { const c = capsCsv(res, ins); downloadCsv(`sldc-${feeder}-${from.replace(":", "")}.csv`, c.header, c.rows); }}>Export caps (CSV)</Button>
                <Button size="sm" variant="secondary" disabled={refMissing} onClick={logOnly}>Log instruction</Button>
                <Button size="sm" variant="primary" icon={<Send size={14} />} loading={busy}
                  disabled={refMissing || !operator || res.feederOpen || !res.rows.length || (needsAck && !ack)} onClick={apply}>Apply caps to pending plans</Button>
              </span>
            </div>
            {needsAck && (
              <div className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm" data-testid="sldc-ack">
                <Checkbox id="sldc-ack" checked={ack} onCheckedChange={setAck}
                  label={`I accept about ${fmt.int(offRows.reduce((s, r) => s + r.homes_off, 0))} homes off at ${offRows.map((r) => `${r.dt_id} (~${r.homes_off})`).join(", ")}`} />
                <p className="mt-1 text-xs text-muted">These caps are below the essential floor. Apply stays disabled until you accept the disconnections; your name is recorded with the cap.</p>
              </div>
            )}
            <NameGate action="apply caps to pending plans" />
          </>
        )}
        <div>
          <h3 className="mb-2 text-sm font-semibold">Instruction log (this browser)</h3>
          {log.length ? (
            <ol className="flex flex-col divide-y divide-[var(--rule)] rounded-ctl border border-rule text-sm" data-testid="sldc-log">
              {[...log].reverse().map((l, i) => (
                <li key={i} className="grid gap-1 px-3 py-2 sm:grid-cols-[180px_1fr]">
                  <span><b>{l.ref}</b><br /><span className="text-xs text-muted">received {l.received} IST · logged {l.logged_at} by {l.logged_by}</span></span>
                  <span>
                    {l.feeder}: reduce {l.mw} MW, {l.from}–{l.to} IST{l.feeder_open ? " (whole feeder open)" : ""}.{" "}
                    {l.applied.length ? `Caps awaiting approval on ${l.applied.join(", ")}.` : "Logged only."}
                    {l.no_plan.length > 0 && ` No pending plan in the window for ${l.no_plan.join(", ")}.`}
                  </span>
                </li>
              ))}
            </ol>
          ) : <p className="text-sm text-muted">No instruction logged yet.</p>}
        </div>
      </div>
    </Panel>
  );
}
