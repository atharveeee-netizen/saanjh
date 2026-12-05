import { Download } from "lucide-react";
import { useMemo, useState } from "react";
import type { FleetRow } from "../data/fleet";
import { useReplay } from "../data/replay";
import { downloadCsv } from "../design/csv";
import { Panel, StatusBadge } from "../design/data";
import { fmt } from "../design/format";
import { Button, Checkbox, TextField } from "../design/primitives";
import { Table } from "../design/Table";
import { allocateCut, DtAllocation } from "./sldc";

/**
 * SLDC/ALDC instruction intake: "reduce feeder X by Y MW from–to". Converts the MW instruction into a
 * kW cap per transformer, pro-rata to forecast P50 net load. Decision support only: nothing is dispatched.
 */
export function SldcIntake({ rows }: { rows: FleetRow[] }) {
  const { dt } = useReplay();
  const [feeder, setFeeder] = useState(dt?.feeder_11kv ?? "FDR-11kV-07");
  const [mw, setMw] = useState("0.08");
  const [from, setFrom] = useState("19:00");
  const [to, setTo] = useState("22:00");
  const [feederOpen, setFeederOpen] = useState(false);
  const mwNum = Number(mw);
  const valid = mw.trim() !== "" && Number.isFinite(mwNum) && mwNum >= 0 && /^\d{2}:\d{2}$/.test(from) && /^\d{2}:\d{2}$/.test(to);
  const res = useMemo(() => (valid ? allocateCut(rows, { feeder, mw: mwNum, from, to, feederOpen }) : null), [rows, feeder, mwNum, from, to, feederOpen, valid]);
  const cols: (keyof DtAllocation & string)[] = ["dt_id", "rating_kva", "forecast_kw", "cut_kw", "cap_kw", "cap_pct_rating"];
  return (
    <Panel id="sldc" title="SLDC / ALDC instruction intake" actions={<StatusBadge status="warn" label="Decision support, not dispatch" />}>
      <div className="flex flex-col gap-4 p-4">
        <p className="max-w-prose text-sm text-muted">
          Enter the load-relief instruction as received from the SLDC/ALDC. SAANJH splits the cut across the transformers
          pro-rata to their forecast P50 net load in the window and shows the kW cap each gateway would hold. The sub-division
          officer confirms before anything is sent. The fleet bundle does not record which 11 kV feeder each DT is on, so this demo
          treats all {rows.length} transformers below as on the instructed feeder.
        </p>
        <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5" onSubmit={(e) => e.preventDefault()}>
          <TextField id="sldc-feeder" label="11 kV feeder" value={feeder} onChange={(e) => setFeeder(e.target.value)} />
          <TextField id="sldc-mw" label="Reduce by (MW)" type="number" step="0.01" min={0} inputMode="decimal" value={mw}
            onChange={(e) => setMw(e.target.value)} error={valid ? undefined : "Enter MW and times as HH:MM."} />
          <TextField id="sldc-from" label="From (IST)" type="time" value={from} onChange={(e) => setFrom(e.target.value)} />
          <TextField id="sldc-to" label="To (IST)" type="time" value={to} onChange={(e) => setTo(e.target.value)} />
          <div className="flex items-end pb-2">
            <Checkbox id="sldc-open" label="Whole feeder open" checked={feederOpen} onCheckedChange={setFeederOpen} />
          </div>
        </form>
        {res && (
          <>
            {feederOpen ? (
              <div role="status" className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm">
                <b>Whole feeder open: every transformer goes to 0 kW, community batteries locked out.</b> With the 11 kV feeder open there is
                no grid reference, and anti-islanding rules forbid the batteries from carrying the homes. Essential bands do nothing. Ask the
                SLDC/ALDC whether the same MW can be met by trimming per transformer instead (the caps for {mw} MW are what SAANJH would need).
              </div>
            ) : !res.feasible ? (
              <div role="alert" className="rounded-ctl border border-l-4 border-rule border-l-alarm px-3 py-2 text-sm">
                The instruction ({fmt.num1(mwNum * 1000)} kW) is more than the forecast load of these transformers ({fmt.num1(res.total_forecast_kw)} kW).
                Trimming cannot meet it; the feeder would have to be opened.
              </div>
            ) : null}
            <div data-testid="sldc-result" data-total-cut-kw={res.total_cut_kw.toFixed(3)} data-requested-kw={(mwNum * 1000).toFixed(3)}>
              <Table caption="Per-transformer caps for the SLDC instruction" data={res.rows} density="compact" maxHeight={360}
                columns={[
                  { header: "DT", accessorKey: "dt_id" },
                  { header: "Rating", accessorKey: "rating_kva", meta: { align: "right" }, cell: (c) => `${fmt.int(c.getValue() as number)} kVA` },
                  { header: "Forecast P50 (peak in window)", accessorKey: "forecast_kw", meta: { align: "right" }, cell: (c) => fmt.kw(c.getValue() as number) },
                  { header: "Share of cut", accessorKey: "cut_kw", meta: { align: "right" }, cell: (c) => <span data-cut-kw={(c.getValue() as number).toFixed(3)}>{fmt.kw(c.getValue() as number)}</span> },
                  { header: "Cap for the gateway", accessorKey: "cap_kw", meta: { align: "right" }, cell: (c) => <b>{fmt.kw(c.getValue() as number)}</b> },
                  { header: "Cap, % of rating", accessorKey: "cap_pct_rating", meta: { align: "right" }, cell: (c) => fmt.pct(c.getValue() as number) },
                ]} />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span>Total cut <b className="num">{fmt.num1(res.total_cut_kw)} kW</b> of {fmt.num1(mwNum * 1000)} kW requested · window {from}–{to} IST · {feeder}</span>
              <Button size="sm" icon={<Download size={14} />} onClick={() => downloadCsv(`sldc-${feeder}-${from.replace(":", "")}.csv`, cols, res.rows)}>Export caps (CSV)</Button>
            </div>
          </>
        )}
      </div>
    </Panel>
  );
}
