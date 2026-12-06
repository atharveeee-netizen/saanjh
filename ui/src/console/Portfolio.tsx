import { Link, useNavigate } from "react-router-dom";
import { FleetRow, useFleet } from "../data/fleet";
import { useReplay } from "../data/replay";
import { EmptyState, ErrorState, Panel, Reading, Skeleton, StatusBadge } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button } from "../design/primitives";
import { Table } from "../design/Table";
import { RISK_LABEL, riskStatus } from "../data/thresholds";
import { Basis } from "../design/Basis";

/** Older bundles have no `equipped`: a drillable DT is the one with a gateway. */
export const isEquipped = (r: FleetRow) => r.equipped ?? r.drillable;

export default function Portfolio() {
  const { setDtId } = useReplay();
  const nav = useNavigate();
  const q = useFleet();

  if (q.error) return <ErrorState title="Portfolio view did not load" body={(q.error as Error).message} />;
  if (!q.data) return <Skeleton className="h-96" />;

  const rawRows = q.data.rows;
  const totalHomes = rawRows.reduce((acc, r) => acc + r.homes, 0);
  const totalKva = rawRows.reduce((acc, r) => acc + r.rating_kva, 0);
  const aggRiskP90 = rawRows.reduce((acc, r) => acc + r.risk_p90_kwh, 0);
  const weightedOutage = totalHomes
    ? rawRows.reduce((acc, r) => acc + (r.outage_hours_year ?? 0) * r.homes, 0) / totalHomes
    : 0;
  // fleet.json outage hours are the replay year (seed 0) unless the export says otherwise.
  const outageBasis = q.data.basis ?? rawRows.find((r) => r.basis)?.basis ?? "seed0_replay";
  const atRiskCount = rawRows.filter((r) => riskStatus(r.risk_p90_kwh) === "alarm").length;

  const rows: FleetRow[] = [...rawRows].sort((a, b) => b.risk_p90_kwh - a.risk_p90_kwh);

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-lg">Portfolio &amp; DFPO aggregation across Sub-division 4</h1>
        <p className="text-sm text-muted">
          Forecast horizon {fmtDate(q.data.date)}. {q.data.label} — simulated sub-division fleet bundle.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Panel className="p-4">
          <Reading label="Transformers" value={fmt.int(rawRows.length)} unit="DTs" delta={`${fmt.int(totalKva)} kVA total`} />
        </Panel>
        <Panel className="p-4">
          <Reading label="Connected homes" value={fmt.int(totalHomes)} unit="homes" />
        </Panel>
        <Panel className="p-4">
          <Reading label="Aggregate P90 risk" value={fmt.num1(aggRiskP90)} unit="kWh" delta="Evening window sum" />
        </Panel>
        <Panel className="p-4">
          <Reading label={<>Weighted outage, all DTs as they run <Basis basis={outageBasis} fallback="seed0_replay" /></>} value={fmt.num1(weightedOutage)} unit="h / home / yr"
            delta={`SAANJH (incl. meter trips) on the ${rawRows.filter(isEquipped).length} equipped DTs; baseline on the other ${rawRows.filter((r) => !isEquipped(r)).length}`} />
        </Panel>
        <Panel className="p-4">
          <Reading
            label="DTs at high risk"
            value={fmt.int(atRiskCount)}
            unit={`of ${rawRows.length}`}
            status={atRiskCount > 0 ? "warn" : "ok"}
          />
        </Panel>
      </div>

      <Panel title="Demand Flexibility Portfolio Obligation (DFPO) framing">
        <div className="flex flex-col gap-2 p-4 text-sm text-muted">
          <p data-testid="dfpo-policy">
            <b className="text-ink">How DFPO aggregation works:</b> state Demand Flexibility Portfolio Obligations require DISCOMs to procure
            verifiable demand flexibility. <b className="text-ink">Rajasthan</b>: RERC Demand Flexibility and DSM Regulations, 2026, final
            (April 2026); DFPO rises from 0.25% of the previous year's peak in FY 2026-27 to 2% in FY 2029-30. <b className="text-ink">Karnataka</b>:
            KERC framework notified in March 2026. <b className="text-ink">Maharashtra</b>: draft regulations (2024) only; we found no final
            notification, so no target is quoted here. Whether a DT battery counts toward a DFPO is not confirmed in any of them. Each SAANJH DT
            gateway runs local essential-band and storage dispatch and can report verified kW/kWh curtailment via OpenADR 2.0b
            (<code className="text-xs">gateway/openadr.py</code>).
          </p>
          <p className="text-xs">
            Note: DT rows below reflect the simulated Sub-division 4 bundle (<code className="text-xs">fleet.json</code>).
            Verify current SERC regulations before using DFPO numbers in a utility filing (<code className="text-xs">docs/POLICY_ALIGNMENT.md</code>).
          </p>
        </div>
      </Panel>

      <Panel title="Transformer portfolio">
        {rows.length ? (
          <Table caption="Transformer portfolio" data={rows} maxHeight={560}
            columns={[
              { header: "DT", accessorKey: "dt_id", cell: (c) => <span className="font-semibold">{c.row.original.dt_id}<br /><span className="text-xs font-normal text-muted">{c.row.original.rating_kva} kVA</span></span> },
              { header: "Segment mix", accessorKey: "segment_mix", enableSorting: false, cell: (c) => <span className="text-muted">{c.getValue() as string}</span> },
              { header: "Homes", accessorKey: "homes", meta: { align: "right" }, cell: (c) => fmt.int(c.getValue() as number) },
              { header: "Risk", id: "risk", accessorFn: (r) => r.risk_p90_kwh, cell: (c) => { const st = riskStatus(c.getValue() as number); return <StatusBadge status={st} label={RISK_LABEL[st]} />; } },
              { header: "P90 deficit (kWh)", accessorKey: "risk_p90_kwh", meta: { align: "right" }, cell: (c) => <b>{fmt.num1(c.getValue() as number)}</b> },
              { header: "P(shortfall)", accessorKey: "p_any", meta: { align: "right" }, cell: (c) => fmt.frac(c.getValue() as number) },
              { header: "SAANJH", id: "equipped", accessorFn: (r) => (isEquipped(r) ? 1 : 0), cell: (c) => (isEquipped(c.row.original)
                ? <span data-testid={`equipped-${c.row.original.dt_id}`}><StatusBadge status="ok" label="Equipped" /></span>
                : <span data-testid={`equipped-${c.row.original.dt_id}`}><StatusBadge status="offline" label="Not equipped (counted at baseline)" /></span>) },
              { header: "Outage (h/home/yr, own simulated year)", id: "outage", accessorFn: (r) => r.outage_hours_year ?? -1, meta: { align: "right" }, cell: (c) => {
                const r = c.row.original;
                return (
                  <span data-testid={`outage-${r.dt_id}`}>{fmt.num1(r.outage_hours_year)}
                    <br /><span className="text-xs text-muted">{isEquipped(r) ? "SAANJH, incl. meter trips" : `baseline${r.outage_hours_year_if_equipped != null ? `; ${fmt.num1(r.outage_hours_year_if_equipped)} if equipped (what-if)` : ""}`}</span>
                  </span>
                );
              } },
              { header: "Drill-down", id: "drill", enableSorting: false, cell: (c) => c.row.original.drillable
                ? <Button size="sm" variant="secondary" onClick={() => { setDtId(c.row.original.dt_id); nav(`/?dt=${encodeURIComponent(c.row.original.dt_id)}`); }}>Open {c.row.original.dt_id}</Button>
                : <span className="text-xs text-muted">Summary only</span> },
            ]} />
        ) : (
          <div className="p-4"><EmptyState title="No transformers" body="Run python scripts/sync_ui_data.py to build the fleet list." /></div>
        )}
      </Panel>
      <p className="text-sm text-muted">To turn an SLDC/ALDC MW instruction into per-transformer caps, use the <Link to="/fleet" className="text-accent underline">instruction intake on the Transformers page</Link>.</p>
    </div>
  );
}
