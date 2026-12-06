import { useEffect, useState } from "react";
import type { DEvent } from "../data/api";
import { useEventAction } from "../data/hooks";
import { eventEndLabel } from "../data/lifecycle";
import { useReplay } from "../data/replay";
import { batteryUsableKwh } from "../data/thresholds";
import { Button, Dialog, SegmentedControl, TextField, useToast } from "../design/primitives";

/** The band levels the gateway and the simulation use (config/saanjh.yaml). No 300 W level exists in the data. */
export const BANDS = [1000, 750, 500] as const;
const bandOrDefault = (w: number | null | undefined) => String(BANDS.find((b) => b === w) ?? 500);

export function defaultReserve(event: DEvent, usable: number) {
  return String(Math.min(usable, Math.round(event.modification?.battery_reserve_kwh ?? (event.mv.deficit_kwh || 40))));
}

export function ModifyPlanDialog({ open, onOpenChange, event }: { open: boolean; onOpenChange: (o: boolean) => void; event: DEvent }) {
  const { dt } = useReplay();
  const toast = useToast();
  const act = useEventAction();
  // Usable energy of this DT's battery from dts.json; 80 kWh fallback (100 kWh pack, 10–90% window).
  const usable = batteryUsableKwh(dt);
  const [reserve, setReserve] = useState(() => defaultReserve(event, usable));
  const [band, setBand] = useState(bandOrDefault(event.modification?.band_floor_w ?? event.plan.lowest_band_w));
  const [note, setNote] = useState("");
  useEffect(() => {
    if (!open) return;
    setReserve(defaultReserve(event, usable));
    setBand(bandOrDefault(event.modification?.band_floor_w ?? event.plan.lowest_band_w));
    setNote("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, event.id]);
  const trimmed = reserve.trim();
  const r = Number(trimmed);
  const invalid = trimmed === "" || !Number.isFinite(r) || r < 0 || r > usable;
  const save = () => {
    if (invalid || !dt) return;
    act.mutate({ dtId: dt.id, ev: event, kind: "modify", body: { battery_reserve_kwh: r, band_floor_w: Number(band), note } }, {
      onSuccess: () => {
        toast({ title: "Plan modified, awaiting approval", body: `Battery reserve ${r} kWh, lowest band ${band} W. Battery figures are re-estimated (labelled estimate); the rest of the projection is not recalculated. Approve the plan to dispatch it.`, tone: "warn" });
        onOpenChange(false);
      },
      onError: (e: Error) => toast({ title: "Could not modify the plan", body: e.message, tone: "alarm" }),
    });
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={`Modify plan for ${event.id}`}
      description={`${event.start}–${eventEndLabel(event)} IST. Changes apply to this event only. A modified plan still needs approval.`}
      footer={<>
        <Button variant="secondary" onClick={() => onOpenChange(false)}>Keep current plan</Button>
        <Button variant="primary" disabled={invalid} loading={act.isPending} onClick={save}>Save modified plan</Button>
      </>}>
      <div className="flex flex-col gap-5">
        <TextField id="reserve-kwh" label="Community battery energy kept for this window (kWh)" type="number" min={0} max={usable}
          inputMode="decimal" required value={reserve} onChange={(e) => setReserve(e.target.value)}
          hint={`Between 0 and ${usable} kWh usable on this battery.`}
          error={invalid ? `Enter a value from 0 to ${usable} kWh.` : undefined} />
        <div className="flex flex-col gap-2">
          <span className="text-sm font-semibold">Lowest essential band allowed</span>
          <SegmentedControl label="Lowest essential band" value={band} onValueChange={setBand}
            options={BANDS.map((b) => ({ value: String(b), label: `${b.toLocaleString("en-IN")} W` }))} />
          <p className="text-xs text-muted">The gateway steps down 1,000 → 750 → 500 W, starting at the gentlest band. 500 W is the floor the simulation and the household messages use; there is no lower band. Homes flagged critical keep 1,000 W.</p>
        </div>
        <TextField id="modify-note" label="Note for the log (optional)" value={note} onChange={(e) => setNote(e.target.value)} />
      </div>
    </Dialog>
  );
}
