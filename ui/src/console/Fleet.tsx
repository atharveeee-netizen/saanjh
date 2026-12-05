import { useQueries, useQueryClient } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, DEvent } from "../data/api";
import { FleetRow, useFleet } from "../data/fleet";
import { qk, replayStamp, UNNAMED_OPERATOR, useOperatorName } from "../data/hooks";
import { eventLifecycle } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { RISK_LABEL, riskStatus } from "../data/thresholds";
import { EmptyState, ErrorState, Panel, Skeleton, Sparkline, StatusBadge } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button, Dialog, useToast } from "../design/primitives";
import { SldcIntake } from "./SldcIntake";

/** Pending plans in the operating horizon: the replay day and the next day only, not the whole year. */
function pendingOf(events: DEvent[] | undefined, date: string | null, block: number) {
  const next = date ? new Date(new Date(`${date}T00:00:00Z`).getTime() + 86_400_000).toISOString().slice(0, 10) : null;
  return (events ?? []).filter((e) => (e.date === date || e.date === next)
    && e.status !== "approved" && e.status !== "cancelled" && eventLifecycle(e, date, block).canAct);
}

function BulkApprove({ selected, onDone }: { selected: string[]; onDone: () => void }) {
  const { date, block } = useReplay();
  const qc = useQueryClient();
  const toast = useToast();
  const by = useOperatorName() || UNNAMED_OPERATOR;
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const qs = useQueries({ queries: selected.map((id) => ({ queryKey: qk.events(id), queryFn: () => api.events(id), enabled: open })) });
  const pending = selected.map((id, i) => ({ id, events: pendingOf(qs[i]?.data, date, block) }));
  const total = pending.reduce((s, p) => s + p.events.length, 0);
  const loading = qs.some((q) => q.isLoading);
  const run = async () => {
    setBusy(true);
    let n = 0;
    try {
      for (const p of pending) {
        for (const ev of p.events) {
          await api.act(p.id, ev.id, "approve", { note: "Bulk approval from the Transformers page." }, { by, time: replayStamp(date, block) });
          n++;
        }
      }
      toast({ title: `${n} plans approved`, body: `Approved by ${by} across ${pending.filter((p) => p.events.length).length} transformers.` });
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
        description={`Pending = plans for the replay day and the next day that are not yet approved, not cancelled and not yet started by the replay clock (${replayStamp(date, block)}). Logged as approved by ${by}.`}
        footer={<>
          <Button variant="secondary" onClick={() => setOpen(false)}>Keep as is</Button>
          <Button variant="primary" loading={busy} disabled={loading || !total} onClick={run}>Approve {total} plans</Button>
        </>}>
        {loading ? <Skeleton className="h-16" /> : (
          <ul className="flex flex-col gap-1 text-base" data-testid="bulk-pending">
            {pending.map((p) => <li key={p.id} className="flex justify-between"><span>{p.id}</span><span className="num font-semibold">{p.events.length} pending</span></li>)}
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
        {rows.length ? (
          <ul className="divide-y divide-[var(--rule)]">
            {rows.map((r, i) => {
              const status = riskStatus(r.risk_p90_kwh);
              return (
                <li key={r.dt_id} className="grid items-center gap-x-4 gap-y-2 px-4 py-3 md:grid-cols-[28px_32px_minmax(180px,1.4fr)_120px_1fr_120px_140px]">
                  {r.drillable
                    ? <input type="checkbox" className="h-4 w-4" aria-label={`Select ${r.dt_id} for bulk approval`} checked={selected.includes(r.dt_id)} onChange={() => toggle(r.dt_id)} />
                    : <span aria-hidden />}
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
                    ? <Button size="sm" variant="secondary" onClick={() => { setDtId(r.dt_id); nav("/"); }}>Open {r.dt_id}</Button>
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
