import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FleetRow, useFleet } from "../data/fleet";
import { useReplay } from "../data/replay";
import { EmptyState, ErrorState, Panel, Reading, Skeleton, StatusBadge } from "../design/data";
import { fmt, fmtDate } from "../design/format";
import { Button } from "../design/primitives";

type SortKey = "dt_id" | "homes" | "risk_p90_kwh" | "p_any" | "outage_hours_year";

function riskStatus(p90: number): "alarm" | "warn" | "ok" {
  if (p90 > 40) return "alarm";
  if (p90 > 10) return "warn";
  return "ok";
}

function SortIcon({ active, dir }: { active: boolean; dir: "asc" | "desc" }) {
  if (!active) return <ArrowUpDown size={13} aria-hidden className="text-faint" />;
  return dir === "asc" ? <ArrowUp size={13} aria-hidden /> : <ArrowDown size={13} aria-hidden />;
}

export default function Portfolio() {
  const { setDtId } = useReplay();
  const nav = useNavigate();
  const q = useFleet();
  const [sortKey, setSortKey] = useState<SortKey>("risk_p90_kwh");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  if (q.error) return <ErrorState title="Portfolio view did not load" body={(q.error as Error).message} />;
  if (!q.data) return <Skeleton className="h-96" />;

  const rawRows = q.data.rows;
  const totalHomes = rawRows.reduce((acc, r) => acc + r.homes, 0);
  const totalKva = rawRows.reduce((acc, r) => acc + r.rating_kva, 0);
  const aggRiskP90 = rawRows.reduce((acc, r) => acc + r.risk_p90_kwh, 0);
  const weightedOutage = totalHomes
    ? rawRows.reduce((acc, r) => acc + (r.outage_hours_year ?? 0) * r.homes, 0) / totalHomes
    : 0;
  const atRiskCount = rawRows.filter((r) => r.risk_p90_kwh > 40).length;

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir(key === "dt_id" ? "asc" : "desc");
    }
  };

  const rows: FleetRow[] = [...rawRows].sort((a, b) => {
    const dir = sortDir === "asc" ? 1 : -1;
    if (sortKey === "dt_id") return a.dt_id.localeCompare(b.dt_id) * dir;
    return ((a[sortKey] ?? -1) - (b[sortKey] ?? -1)) * dir;
  });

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
          <Reading label="Weighted outage" value={fmt.num1(weightedOutage)} unit="h / home / yr" />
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
          <p>
            <b className="text-ink">How DFPO aggregation works:</b> State frameworks in Maharashtra (2024, 1.5% target),
            Karnataka (Oct 2025), and Rajasthan (Feb 2026, 0.25% target; draft aggregator route) require DISCOMs to
            procure verifiable demand flexibility. Each SAANJH DT gateway executes local essential-band and storage
            dispatch and can report verified kW/kWh curtailment via OpenADR 2.0b (<code className="text-xs">gateway/openadr.py</code>).
          </p>
          <p className="text-xs">
            Note: DT rows below reflect the simulated Sub-division 4 bundle (<code className="text-xs">fleet.json</code>).
            Verify current SERC regulations before using DFPO numbers in a utility filing (<code className="text-xs">docs/POLICY_ALIGNMENT.md</code>).
          </p>
        </div>
      </Panel>

      <Panel title="Transformer portfolio">
        {rows.length ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-rule text-xs text-muted">
                  <th className="px-4 py-2.5">
                    <button type="button" onClick={() => toggleSort("dt_id")} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                      DT <SortIcon active={sortKey === "dt_id"} dir={sortDir} />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Segment mix</th>
                  <th className="px-4 py-2.5">
                    <button type="button" onClick={() => toggleSort("homes")} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                      Homes <SortIcon active={sortKey === "homes"} dir={sortDir} />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Risk</th>
                  <th className="px-4 py-2.5">
                    <button type="button" onClick={() => toggleSort("risk_p90_kwh")} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                      P90 deficit (kWh) <SortIcon active={sortKey === "risk_p90_kwh"} dir={sortDir} />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">
                    <button type="button" onClick={() => toggleSort("p_any")} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                      P(shortfall) <SortIcon active={sortKey === "p_any"} dir={sortDir} />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">
                    <button type="button" onClick={() => toggleSort("outage_hours_year")} className="inline-flex items-center gap-1 font-semibold hover:text-ink">
                      Outage (h/yr) <SortIcon active={sortKey === "outage_hours_year"} dir={sortDir} />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Drill-down</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--rule)]">
                {rows.map((r) => {
                  const status = riskStatus(r.risk_p90_kwh);
                  return (
                    <tr key={r.dt_id} className="hover:bg-sunken/50">
                      <td className="px-4 py-3 font-semibold">{r.dt_id}<br /><span className="text-xs font-normal text-muted">{r.rating_kva} kVA</span></td>
                      <td className="px-4 py-3 text-muted">{r.segment_mix}</td>
                      <td className="num px-4 py-3">{fmt.int(r.homes)}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={status} label={status === "alarm" ? "High risk" : status === "warn" ? "Watch" : "Low risk"} />
                      </td>
                      <td className="num px-4 py-3 font-semibold">{fmt.num1(r.risk_p90_kwh)}</td>
                      <td className="num px-4 py-3">{fmt.frac(r.p_any)}</td>
                      <td className="num px-4 py-3">{fmt.num1(r.outage_hours_year)}</td>
                      <td className="px-4 py-3">
                        {r.drillable
                          ? <Button size="sm" variant="secondary" onClick={() => { setDtId(r.dt_id); nav("/overview"); }}>Open {r.dt_id}</Button>
                          : <span className="text-xs text-muted">Summary only</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-4"><EmptyState title="No transformers" body="Run the export to build the fleet list." /></div>
        )}
      </Panel>
    </div>
  );
}
