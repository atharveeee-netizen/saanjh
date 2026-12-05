import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useEvents } from "../data/hooks";
import { AUTO_RUN_NOTE, eventEndLabel, eventLifecycle, mvPendingReexport } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { EmptyState, ErrorState, Panel, Reading, Skeleton, StatusBadge } from "../design/data";
import { fmt, fmtDate, monthName } from "../design/format";
import { Select } from "../design/primitives";
import { Table } from "../design/Table";

/** Rotated off plus meter-tripped homes (trips are disconnections too); tripped count only when exported. */
const homesOff = (e: { plan: { homes_shed_max: number; homes_tripped_max?: number } }) => e.plan.homes_shed_max + (e.plan.homes_tripped_max ?? 0);

export default function Events() {
  const { dt, date: replayDate, block } = useReplay();
  const nav = useNavigate();
  const q = useEvents();
  const [month, setMonth] = useState("all");
  const [search, setSearch] = useState("");
  const withLc = useMemo(() => (q.data ?? []).map((e) => ({ ...e, lc: eventLifecycle(e, replayDate, block) })), [q.data, replayDate, block]);
  const rows = useMemo(() => withLc.filter((e) =>
    (month === "all" || Number(e.date.slice(5, 7)) === Number(month)) &&
    (!search || e.id.toLowerCase().includes(search.toLowerCase()) || e.date.includes(search))), [withLc, month, search]);
  if (q.error) return <ErrorState title="Events did not load" body={(q.error as Error).message} onRetry={() => q.refetch()} />;
  if (q.isLoading || !dt) return <Skeleton className="h-96" />;
  const all = withLc;
  const done = all.filter((e) => e.lc.past);
  const pendingFix = done.filter(mvPendingReexport).length;
  const avoided = done.reduce((s, e) => s + e.mv.outage_minutes_avoided, 0);
  const months = Array.from(new Set(all.map((e) => Number(e.date.slice(5, 7))))).sort((a, b) => a - b);
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-lg">Shortfall events, {dt.id}</h1>
        <p className="text-sm text-muted">Every supply shortfall in the simulated year, with what SAANJH did and the verified result against today's load shedding. Status follows the replay clock ({replayDate ? fmtDate(replayDate) : "end of year"}).</p>
      </div>
      <Panel>
        <div className="grid grid-cols-2 gap-4 p-4 md:grid-cols-4">
          <Reading label="Events this year" value={fmt.int(all.length)} delta={`${fmt.int(done.length)} completed by the replay clock`} />
          <Reading label="Hours under shortfall" value={fmt.num1(all.reduce((s, e) => s + e.duration_min, 0) / 60)} unit="h" />
          <Reading label="Household outage hours avoided" value={fmt.int(avoided / 60)} unit="h"
            delta={pendingFix ? `Completed events only; ${pendingFix} midnight events await re-export` : "Completed events only"} />
          <Reading label="Events that needed disconnections" value={fmt.int(all.filter((e) => homesOff(e) > 0).length)}
            status={all.some((e) => homesOff(e) > 0) ? "warn" : "ok"} delta="Rotation or meter trips" />
        </div>
      </Panel>
      <Panel title="All events" actions={
        <div className="flex flex-wrap items-center gap-2">
          <label className="relative" htmlFor="global-search">
            <span className="sr-only">Search events</span>
            <Search size={14} className="absolute left-2.5 top-2.5 text-muted" aria-hidden />
            <input id="global-search" placeholder="Search by ID or date (/)" value={search} onChange={(e) => setSearch(e.target.value)}
              className="h-8 w-56 rounded-ctl border border-rule bg-raised pl-8 pr-2 text-sm" />
          </label>
          <Select id="month-filter" ariaLabel="Filter by month" value={month} onValueChange={setMonth}
            options={[{ value: "all", label: "All months" }, ...months.map((m) => ({ value: String(m), label: monthName(m) }))]} />
        </div>}>
        {rows.length ? (
          <Table caption="Shortfall events" data={rows} onRowClick={(e) => nav(`/events/${e.id}`)} maxHeight={640}
            columns={[
              { header: "Event", accessorKey: "id" },
              { header: "Date", accessorKey: "date", cell: (c) => fmtDate(c.getValue() as string) },
              { header: "Window (IST)", id: "win", accessorFn: (e) => `${e.start}–${eventEndLabel(e)}` },
              { header: "Peak gap", accessorKey: "peak_gap_kw", cell: (c) => fmt.kw(c.getValue() as number), meta: { align: "right" } },
              { header: "Battery", id: "batt", accessorFn: (e) => e.plan.battery_kwh, cell: (c) => fmt.kwh(c.getValue() as number), meta: { align: "right" } },
              { header: "Lowest band", id: "band", accessorFn: (e) => e.plan.lowest_band_w ?? 0, cell: (c) => (c.getValue() ? fmt.watts(c.getValue() as number) : "Not needed") },
              { header: "Homes off (max)", id: "shed", accessorFn: (e) => homesOff(e), meta: { align: "right" } },
              { header: "Outage avoided", id: "avoided", accessorFn: (e) => (e.lc.past ? e.mv.outage_minutes_avoided / 60 : -1), meta: { align: "right" },
                cell: (c) => {
                  const e = c.row.original;
                  if (!e.lc.past) return <span className="text-muted">Not yet</span>;
                  if (mvPendingReexport(e)) return <span title="Midnight event: re-run the export to correct this figure">{fmt.hours(e.mv.outage_minutes_avoided / 60)}*</span>;
                  return fmt.hours(e.mv.outage_minutes_avoided / 60);
                } },
              { header: "Status", id: "status", accessorFn: (e) => e.lc.label, cell: (c) => {
                const e = c.row.original;
                return (
                  <span className="inline-flex flex-col">
                    <span data-testid={`status-${e.id}`}><StatusBadge status={e.lc.tone} label={e.lc.label} /></span>
                    {e.lc.autoRun && <span className="text-xs text-muted" title={AUTO_RUN_NOTE} data-testid={`auto-${e.id}`}>Auto, no approval recorded</span>}
                  </span>
                );
              } },
            ]} />
        ) : <div className="p-4"><EmptyState title="No events match" body="Clear the search or choose All months." /></div>}
      </Panel>
    </div>
  );
}
