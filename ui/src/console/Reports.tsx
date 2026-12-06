import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { api, ReliabilityBlock, Rollup, SYNC_HINT } from "../data/api";
import { useMeta } from "../data/hooks";
import { downloadCsv } from "../design/csv";
import { useReplay } from "../data/replay";
import { EmptyState, ErrorState, Panel, Reading, Skeleton } from "../design/data";
import { fmt, monthName } from "../design/format";
import { Button, Tabs } from "../design/primitives";
import { Basis } from "../design/Basis";
import { Table } from "../design/Table";

function MonthlyBars({ months, a, b, labelA, labelB, unit, summary }:
  { months: number[]; a: number[]; b: number[]; labelA: string; labelB: string; unit: string; summary: string }) {
  const W = 720, H = 220, L = 44, B = 24, T = 10;
  const max = Math.max(1, ...a, ...b);
  const step = (W - L - 8) / months.length;
  const bw = Math.min(18, (step - 10) / 2);
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const ticks = [0, max / 2, max];
  return (
    <figure className="m-0">
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={`${summary} (scrolls sideways on small screens)`}>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full min-w-[520px]" role="img" aria-label={summary}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={L} x2={W} y1={y(t)} y2={y(t)} stroke="var(--chart-grid)" strokeWidth={1} />
              <text x={L - 6} y={y(t) + 4} textAnchor="end" fontSize={11} fill="var(--ink-muted)">{Math.round(t)}</text>
            </g>
          ))}
          {months.map((m, i) => {
            const x = L + i * step + step / 2;
            const bar = (v: number, dx: number, color: string, label: string) => {
              const h = (H - T - B) * (v / max);
              const top = y(v), r = Math.min(4, h);
              return (
                <path d={`M${x + dx} ${H - B}V${top + r}q0 -${r} ${r} -${r}h${bw - 2 * r}q${r} 0 ${r} ${r}V${H - B}Z`} fill={color}>
                  <title>{`${monthName(m)}, ${label}: ${v.toFixed(1)} ${unit}`}</title>
                </path>
              );
            };
            return (
              <g key={m}>
                {bar(a[i], -bw - 1, "var(--series-baseline)", labelA)}
                {bar(b[i], 1, "var(--series-net)", labelB)}
                <text x={x} y={H - 8} textAnchor="middle" fontSize={11} fill="var(--ink-muted)">{monthName(m)}</text>
              </g>
            );
          })}
        </svg>
      </div>
      <figcaption className="mt-2 flex flex-wrap gap-4 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-[2px] bg-[var(--series-baseline)]" />{labelA}</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-[2px] bg-[var(--series-net)]" />{labelB}</span>
        <span>Values in {unit}; hover a column for its value.</span>
      </figcaption>
    </figure>
  );
}

const isRel = (x: unknown): x is ReliabilityBlock =>
  typeof x === "object" && x !== null && typeof (x as ReliabilityBlock).saifi === "number" && typeof (x as ReliabilityBlock).saidi_min === "number";

/** `reliability_indices` is one block per case (baseline, SAANJH); also accept a single block. */
export function reliabilityCases(raw: unknown): { name: string; r: ReliabilityBlock }[] {
  if (isRel(raw)) return [{ name: "SAANJH", r: raw }];
  if (typeof raw !== "object" || raw === null) return [];
  const names: Record<string, string> = {
    baseline: "Today's practice (LT-feeder rotation)", baseline_per_home: "Baseline (per-home rotation)",
    saanjh_no_battery: "SAANJH without community battery", saanjh: "SAANJH",
  };
  const pretty = (k: string) => k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  return Object.entries(raw as Record<string, unknown>).filter(([, v]) => isRel(v))
    .map(([k, v]) => ({ name: names[k] ?? pretty(k), r: v as ReliabilityBlock }));
}

function ReliabilityIndices({ raw, dtId }: { raw: unknown; dtId: string }) {
  const cases = reliabilityCases(raw);
  if (!cases.length) {
    return <EmptyState title="Reliability indices are not in this data bundle"
      body={`SAIFI, SAIDI and CAIDI per LT feeder come from the remediation export (reports.json → reliability_indices). ${SYNC_HINT}`} />;
  }
  const feederRows = cases.flatMap(({ name, r }) => (r.by_lt_feeder ?? []).map((f) => ({ case: name, feeder: `LT-${f.feeder}`, saifi: f.saifi, saidi_min: f.saidi_min })));
  const summaryRows = cases.map(({ name, r }) => ({ case: name, saifi: r.saifi, saidi_min: r.saidi_min, saidi_h: r.saidi_min / 60, caidi_min: r.caidi_min,
    planned_min: r.planned_min ?? null, unplanned_min: r.unplanned_min ?? null, label: r.label ?? "SIMULATED",
    basis: (r as { basis?: string }).basis ?? "seed0_replay" }));
  return (
    <div className="flex flex-col gap-4" data-testid="reliability-indices">
      <p className="max-w-prose text-sm text-muted">Per consumer, per year (IEEE 1366 definitions). SAIFI counts interruptions, SAIDI and CAIDI are in minutes (SAIDI also in hours, to compare with outage hours per home). Planned = scheduled load shedding; unplanned = faults and unscheduled outages. <b>{summaryRows[0].label}</b>, <Basis basis={summaryRows[0].basis} fallback="seed0_replay" />: the same simulated year as the monthly table, not the 30-seed mean.</p>
      <Table caption="Reliability indices" data={summaryRows} density="compact"
        columns={[
          { header: "Case", accessorKey: "case" },
          { header: "SAIFI", accessorKey: "saifi", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
          { header: "SAIDI (min)", accessorKey: "saidi_min", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          { header: "SAIDI (h)", accessorKey: "saidi_h", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
          { header: "CAIDI (min)", accessorKey: "caidi_min", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          { header: "Planned (min)", accessorKey: "planned_min", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number | null) },
          { header: "Unplanned (min)", accessorKey: "unplanned_min", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number | null) },
        ]} />
      {feederRows.length > 0 && (
        <Table caption="Reliability indices by LT feeder" data={feederRows} density="compact"
          columns={[
            { header: "Case", accessorKey: "case" },
            { header: "LT feeder", accessorKey: "feeder" },
            { header: "SAIFI", accessorKey: "saifi", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
            { header: "SAIDI (min)", accessorKey: "saidi_min", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          ]} />
      )}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" icon={<Download size={14} />} onClick={() => downloadCsv(`${dtId}-reliability.csv`, ["case", "saifi", "saidi_min", "saidi_h", "caidi_min", "planned_min", "unplanned_min", "label", "basis"], summaryRows)}>Export indices (CSV)</Button>
        {feederRows.length > 0 && <Button size="sm" icon={<Download size={14} />} onClick={() => downloadCsv(`${dtId}-reliability-by-feeder.csv`, ["case", "feeder", "saifi", "saidi_min"], feederRows)}>Export by LT feeder (CSV)</Button>}
      </div>
    </div>
  );
}

/** Feeder and sub-division roll-up for standards-of-performance returns (SAIFI/SAIDI/CAIDI across DTs). */
function RollupPanel() {
  const q = useQuery({ queryKey: ["rollup"], queryFn: () => api.rollup() });
  if (q.isLoading) return <Skeleton className="h-40" />;
  const r = q.data as Rollup | null | undefined;
  if (!r) return <EmptyState title="Roll-up not in this data bundle" body={`The 11 kV feeder and sub-division roll-up comes from rollup.json. ${SYNC_HINT}`} />;
  const rows = [
    ...r.by_feeder_11kv.map((f) => ({ level: `Feeder ${f.feeder_11kv}`, dts: f.dt_ids.join(", "), homes: f.homes, b: f.baseline, s: f.saanjh })),
    { level: `Sub-division: ${r.subdivision.name}`, dts: r.subdivision.dt_ids.join(", "), homes: r.subdivision.homes, b: r.subdivision.baseline, s: r.subdivision.saanjh },
  ];
  const csvRows = rows.map((x) => ({
    level: x.level, dts: x.dts, homes: x.homes,
    baseline_saifi: Number(x.b.saifi.toFixed(2)), baseline_saidi_min: Number(x.b.saidi_min.toFixed(1)), baseline_caidi_min: Number(x.b.caidi_min.toFixed(1)),
    saanjh_saifi: Number(x.s.saifi.toFixed(2)), saanjh_saidi_min: Number(x.s.saidi_min.toFixed(1)), saanjh_caidi_min: Number(x.s.caidi_min.toFixed(1)),
  }));
  const csv = () => downloadCsv("saanjh-reliability-rollup.csv",
    ["level", "dts", "homes", "baseline_saifi", "baseline_saidi_min", "baseline_caidi_min", "saanjh_saifi", "saanjh_saidi_min", "saanjh_caidi_min"], csvRows);
  return (
    <div className="flex flex-col gap-3" data-testid="rollup">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="max-w-prose text-sm text-muted">{r.label}. Interruptions are counted per outage spell. {r.note}</p>
        <div className="flex items-center gap-2"><Basis basis={r.basis} fallback="mean_30_seeds" /><Button size="sm" icon={<Download size={14} />} onClick={csv}>Export CSV</Button></div>
      </div>
      <Table caption="Reliability roll-up by 11 kV feeder and sub-division" density="compact" data={rows}
        columns={[
          { header: "Level", accessorKey: "level" },
          { header: "DTs", accessorKey: "dts" },
          { header: "Homes", accessorKey: "homes", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          { header: "SAIFI, baseline", id: "bs", accessorFn: (x) => x.b.saifi, meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
          { header: "SAIFI, SAANJH", id: "ss", accessorFn: (x) => x.s.saifi, meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
          { header: "SAIDI min, baseline", id: "bd", accessorFn: (x) => x.b.saidi_min, meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          { header: "SAIDI min, SAANJH", id: "sd", accessorFn: (x) => x.s.saidi_min, meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
          { header: "CAIDI min, SAANJH", id: "sc", accessorFn: (x) => x.s.caidi_min, meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
        ]} />
    </div>
  );
}

export default function Reports() {
  const { dt } = useReplay();
  const [tab, setTab] = useState("reliability");
  const rq = useQuery({ queryKey: ["report", dt?.id], queryFn: () => api.report(dt!.id), enabled: !!dt });
  const meta = useMeta();
  if (rq.error) return <ErrorState title="Report did not load" body={(rq.error as Error).message} />;
  if (!rq.data || !meta.data || !dt) return <Skeleton className="h-96" />;
  const r = rq.data;
  const ann = meta.data.annual?.scenarios?.[dt.scenario];
  const eco = meta.data.economics?.scenarios?.[dt.scenario]?.reliability_only;
  const months = r.months.map((m) => m.month);
  const annualBasis = (meta.data.annual?.basis as string | undefined) ?? `mean_${meta.data.annual?.seeds ?? 30}_seeds`;
  const replayYear = r.months.reduce((s, m) => s + m.saanjh_outage_hours_per_home, 0);
  const replayYearBase = r.months.reduce((s, m) => s + m.baseline_outage_hours_per_home, 0);
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-lg">Reports, {dt.id}, {r.year}</h1>
        <p className="text-sm text-muted">{r.label}. Every figure is labelled: <Basis basis={annualBasis} fallback="mean_30_seeds" /> = the mean of {meta.data.annual?.seeds ?? 30} simulated years;
          <Basis basis={r.basis} section="months" fallback="seed0_replay" /> = the one simulated year the replay days, events, monthly table and SAIFI/SAIDI come from.</p>
      </div>
      {ann && (
        <Panel title={<>Year at a glance <Basis basis={annualBasis} fallback="mean_30_seeds" /></>}>
          <div className="grid grid-cols-2 gap-4 p-4 md:grid-cols-4">
            <Reading label="Essential supply in deficit windows" value={fmt.frac(ann.saanjh.essential_supply_availability.mean)}
              delta={`Baseline ${fmt.frac(ann.baseline.essential_supply_availability.mean)}`} />
            <Reading label="Outage hours per home" value={fmt.num1(ann.saanjh.outage_hours_per_home.mean)} unit="h"
              delta={<>Baseline {fmt.hours(ann.baseline.outage_hours_per_home.mean)}. Replay year: {fmt.hours(replayYear)} (baseline {fmt.hours(replayYearBase)}) <Basis basis={r.basis} section="months" fallback="seed0_replay" /></>} />
            <Reading label="Household-hours preserved" value={fmt.int(ann.essential_household_hours_preserved.mean)} unit="h" />
            <Reading label="Demand flexibility for DFPO" value={fmt.num1(ann.saanjh.flexibility.demand_flexibility_mwh.mean)} unit="MWh"
              delta={`+ ${fmt.num1(ann.saanjh.flexibility.community_battery_kwh.mean / 1000)} MWh from the battery`} />
          </div>
        </Panel>
      )}
      <Panel>
        <div className="p-4">
          <Tabs label="Report" value={tab} onValueChange={setTab} items={[
            { value: "reliability", label: "Monthly reliability", content: (
              <div className="flex flex-col gap-4">
                <p className="text-sm text-muted">One simulated year <Basis basis={r.basis} section="months" fallback="seed0_replay" />: these months add up to {fmt.hours(replayYear)} per home with SAANJH, not the {fmt.hours(ann?.saanjh.outage_hours_per_home.mean)} 30-seed mean above.</p>
                <MonthlyBars months={months} a={r.months.map((m) => m.baseline_outage_hours_per_home)} b={r.months.map((m) => m.saanjh_outage_hours_per_home)}
                  labelA="Baseline outage hours per home" labelB="SAANJH outage hours per home" unit="h"
                  summary="Outage hours per home each month, baseline against SAANJH." />
                <Table caption="Monthly reliability" density="compact" data={r.months} maxHeight={420}
                  columns={[
                    { header: "Month", accessorKey: "month", cell: (c) => monthName(c.getValue() as number) },
                    { header: "Shortfall hours", accessorKey: "deficit_hours", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
                    { header: "Outage h/home, baseline", accessorKey: "baseline_outage_hours_per_home", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
                    { header: "Outage h/home, SAANJH", accessorKey: "saanjh_outage_hours_per_home", meta: { align: "right" }, cell: (c) => fmt.num1(c.getValue() as number) },
                    { header: "Home-hours on band", accessorKey: "banded_home_hours", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
                  ]} />
              </div>) },
            { value: "indices", label: "SAIFI / SAIDI", content: <ReliabilityIndices raw={r.reliability_indices} dtId={dt.id} /> },
            { value: "rollup", label: "Feeder & sub-division", content: <RollupPanel /> },
            { value: "dfpo", label: "Demand flexibility (DFPO)", content: (
              <div className="flex flex-col gap-4">
                <MonthlyBars months={months} a={r.months.map((m) => m.community_battery_kwh)} b={r.months.map((m) => m.demand_flexibility_kwh)}
                  labelA="Community battery (storage)" labelB="Demand flexibility (relays, appliances, band)" unit="kWh"
                  summary="Flexibility delivered each month." />
                <p className="max-w-prose text-sm text-muted">Demand flexibility is what homes stopped drawing from the grid during shortfalls: inverter relays, deferred appliances and energy capped by the essential band. Battery discharge is reported separately, because whether storage counts toward the Demand Flexibility Portfolio Obligation depends on the state regulation.</p>
              </div>) },
            { value: "economics", label: "Unit economics", content: eco ? (
              <dl className="grid max-w-xl grid-cols-[1fr_auto] gap-x-6 gap-y-2 text-base">
                <dt className="text-muted">Up-front cost (battery + edge)</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.capex.total)}</dd>
                <dt className="text-muted">Annual DISCOM benefits</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.annual.benefits_total)}</dd>
                <dt className="text-muted">Annual operating cost</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.annual.opex_total)}</dd>
                <dt className="text-muted">Net cost per home per month</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.net_cost_per_home_per_month)}</dd>
                <dt className="text-muted">Cost per household-hour preserved</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.cost_per_household_hour_preserved)}</dd>
                <dt className="text-muted">A home inverter, per backup hour</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.home_inverter_cost_per_backup_hour)}</dd>
                <dt className="text-muted">Up-front cost to a low-income home</dt><dd className="num m-0 text-right font-semibold">{fmt.rupees(eco.household.low_income_upfront)}</dd>
              </dl>) : <Skeleton className="h-40" /> },
          ]} />
        </div>
      </Panel>
      <p className="text-xs text-muted">To file this report on paper, use your browser's print command; the page prints on A4 without navigation.</p>
    </div>
  );
}
