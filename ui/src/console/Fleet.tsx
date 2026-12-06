import { useQueries, useQueryClient } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlreadyDoneError, api, DEvent } from "../data/api";
import { FleetRow, useFleet } from "../data/fleet";
import { qk, replayStamp, useOperatorName } from "../data/hooks";
import { eventEndLabel, pendingOf } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { RISK_LABEL, riskStatus } from "../data/thresholds";
import { EmptyState, ErrorState, Panel, Skeleton, Sparkline, StatusBadge } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button, Dialog, useToast } from "../design/primitives";
import { NameGate } from "./NameGate";
import { SldcIntake } from "./SldcIntake";

/** Homes the plan bands, and homes it takes off (rotation + meter trips when exported), for one pending event. */
function planImpact(e: DEvent) {
  return { banded: e.plan.homes_banded_max, off: e.plan.homes_shed_max + (e.plan.homes_tripped_max ?? 0), band: e.plan.lowest_band_w };
}

function BulkApprove({ selected, onDone }: { selected: string[]; onDone: () => void }) {
  const { date, block } = useReplay();
  const qc = useQueryClient();
  const toast = useToast();
  const by = useOperatorName();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const qs = useQueries({ queries: selected.map((id) => ({ queryKey: qk.events(id), queryFn: () => api.events(id), enabled: open })) });
  const pending = selected.map((id, i) => ({ id, events: pendingOf(qs[i]?.data, date, block) }));
  const total = pending.reduce((s, p) => s + p.events.length, 0);
  const loading = qs.some((q) => q.isLoading);
  const run = async () => {
    if (!by) return;
    setBusy(true);
    let n = 0, already = 0;
    try {
      for (const p of pending) {
        for (const ev of p.events) {
          try {
            await api.act(p.id, ev.id, "approve", { note: "Bulk approval from the Transformers page." }, { by, time: replayStamp(date, block) });
            n++;
          } catch (e) {
            // Approved meanwhile (another tab): idempotent, not a failure.
            if (e instanceof AlreadyDoneError) already++; else throw e;
          }
        }
      }
      toast({ title: `${n} plans approved`, body: `Approved by ${by} across ${pending.filter((p) => p.events.length).length} transformers.${already ? ` ${already} were already approved.` : ""}` });
      setOpen(false);
      onDone();
    } catch (e) {
      toast({ title: "Bulk approval stopped", body: `${n} approved before an error: ${(e as Error).message}`, tone: "alarm" });
    } finally {
      setBusy(false);
      qc.invalidateQueries({ queryKey: ["events"] });
      qc.invalidateQueries({ queryKey: ["event"] });
    }
  };
  return (
    <>
      <Button variant="primary" size="sm" icon={<CheckCheck size={14} />} disabled={!selected.length} onClick={() => setOpen(true)}>
        Approve pending plans ({selected.length} DT{selected.length === 1 ? "" : "s"})
      </Button>
      <Dialog open={open} onOpenChange={setOpen} title="Approve all pending plans for the selected transformers?"
        description={`Pending = plans for the replay day and the next day that are not yet approved, not cancelled and not yet started by the replay clock (${replayStamp(date, block)}).${by ? ` Logged as approved by ${by}.` : ""}`}
        footer={<>
          <Button variant="secondary" onClick={() => setOpen(false)}>Keep as is</Button>
          <Button variant="primary" loading={busy} disabled={loading || !total || !by} onClick={run}>Approve {total} plans</Button>
        </>}>
        <NameGate action="approve plans" />
        {loading ? <Skeleton className="h-16" /> : (
          <ul className="flex flex-col gap-3 text-base" data-testid="bulk-pending">
            {pending.map((p) => {
              const worst = p.events.map(planImpact);
              const off = Math.max(0, ...worst.map((w) => w.off));
              const bands = worst.map((w) => w.band).filter((b): b is number => b != null);
              return (
                <li key={p.id} className="flex flex-col gap-1" data-testid={`bulk-${p.id}`}>
                  <span className="flex justify-between"><b>{p.id}</b><span className="num font-semibold">{p.events.length} pending</span></span>
                  <span className="text-sm text-muted">
                    Lowest band {bands.length ? fmt.watts(Math.min(...bands)) : "not needed"} · up to {Math.max(0, ...worst.map((w) => w.banded))} homes banded ·{" "}
                    <span className={off ? "font-semibold text-alarm" : ""}>{off ? `up to ${off} homes off` : "no homes off"}</span>
                  </span>
                  {p.events.length > 0 && (
                    <ul className="ml-3 text-xs text-muted">
                      {p.events.map((e) => {
                        const w = planImpact(e);
                        return <li key={e.id}>{e.id} · {e.start}–{eventEndLabel(e)} · {w.band ? fmt.watts(w.band) : "no band"}, {w.banded} banded, {w.off} off</li>;
                      })}
                    </ul>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Dialog>
    </>
  );
}

export default function Fleet() {
  const { setDtId } = useReplay();
  const nav = useNavigate();
  const q = useFleet();
  const [selected, setSelected] = useState<string[]>([]);
  const rows: FleetRow[] = useMemo(() => [...(q.data?.rows ?? [])].sort((a, b) => b.risk_p90_kwh - a.risk_p90_kwh), [q.data]);
  if (q.error) return <ErrorState title="Fleet view did not load" body={(q.error as Error).message} />;
  if (!q.data) return <Skeleton className="h-96" />;
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-lg">Transformers in Sub-division 4, ranked by tomorrow's deficit risk</h1>
        <p className="text-sm text-muted">Forecast for {fmtDate(q.data.date)}, issued at midnight. {q.data.label}</p>
      </div>
      <Panel title="Transformers" actions={<BulkApprove selected={selected} onDone={() => setSelected([])} />}>
        <p className="px-4 pt-3 text-xs text-muted">Only transformers with a SAANJH gateway (and community battery) have plans to approve; the others are forecast only and keep today's feeder-level shedding, so they cannot be selected.</p>
        {rows.length ? (
          <ul className="divide-y divide-[var(--rule)]">
            {rows.map((r, i) => {
              const status = riskStatus(r.risk_p90_kwh);
              return (
                <li key={r.dt_id} className="grid items-center gap-x-4 gap-y-2 px-4 py-3 md:grid-cols-[28px_32px_minmax(180px,1.4fr)_120px_1fr_120px_140px]">
                  {r.drillable
                    ? <input type="checkbox" className="h-4 w-4" aria-label={`Select ${r.dt_id} for bulk approval`} checked={selected.includes(r.dt_id)} onChange={() => toggle(r.dt_id)} />
                    : <input type="checkbox" className="h-4 w-4" disabled aria-label={`${r.dt_id} has no SAANJH gateway: nothing to approve`} title="No SAANJH gateway: no plans to approve" />}
                  <span className="num text-sm text-muted">{i + 1}</span>
                  <span className="min-w-0">
                    <b className="font-semibold">{r.dt_id}</b> <span className="text-sm text-muted">· {r.rating_kva} kVA · {r.homes} homes</span><br />
                    <span className="text-sm text-muted">{r.location_label} · {r.segment_mix}</span>
                  </span>
                  <StatusBadge status={status} label={RISK_LABEL[status]} />
                  <span className="flex items-center gap-3">
                    <Sparkline values={r.forecast_p50} label={`Forecast demand for ${r.dt_id}`} width={140} height={28} />
                    <span className="text-xs text-muted">P(shortfall) {fmt.frac(r.p_any)}</span>
                  </span>
                  <span className="num text-sm"><b>{fmt.num1(r.risk_p90_kwh)}</b> kWh<br /><span className="text-xs text-muted">P90 evening deficit</span></span>
                  {r.drillable
                    ? <Button size="sm" variant="secondary" onClick={() => { setDtId(r.dt_id); nav(`/?dt=${encodeURIComponent(r.dt_id)}`); }}>Open {r.dt_id}</Button>
                    : <span className="text-xs text-muted">Forecast only in this demo</span>}
                </li>
              );
            })}
          </ul>
        ) : <div className="p-4"><EmptyState title="No transformers" body="Run python scripts/sync_ui_data.py to build the fleet list." /></div>}
      </Panel>
      <SldcIntake rows={rows} />
    </div>
  );
}
