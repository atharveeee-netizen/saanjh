import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import type { Block } from "../data/api";
import { useReplay } from "../data/replay";
import type { ChartWindow } from "../design/chartTypes";
import { blockTime, fmtDate } from "../design/format";
import { Button, IconButton, Select } from "../design/primitives";

/**
 * Shortfall windows in absolute blocks (b.t), so they line up with a chart whose `offset` is the
 * first block shown. Works for a full day or any zoomed slice.
 */
export function eventWindows(blocks: Block[]): (ChartWindow & { id: string })[] {
  const out: (ChartWindow & { id: string })[] = [];
  for (const b of blocks) {
    if (!b.event_id) continue;
    const last = out[out.length - 1];
    if (last && last.id === b.event_id && last.to === b.t) last.to = b.t + 1;
    else out.push({ from: b.t, to: b.t + 1, label: "Shortfall", id: b.event_id });
  }
  return out;
}

export function ReplayControls() {
  const { dts, dt, setDtId, days, date, setDate, block, setBlock, playing, setPlaying } = useReplay();
  return (
    <div className="no-print flex flex-wrap items-end gap-3">
      {dts.length > 1 && dt && (
        <Select id="dt-select" label="Transformer" value={dt.id} onValueChange={setDtId}
          options={dts.map((d) => ({ value: d.id, label: `${d.id} · ${d.location_label}` }))} />
      )}
      {date && (
        <Select id="day-select" label="Replay day (simulated)" value={date} onValueChange={setDate}
          options={days.map((d) => ({ value: d.date, label: `${fmtDate(d.date)} · ${d.day_type}${d.events.length ? ` · ${d.events.length} shortfall${d.events.length > 1 ? "s" : ""}` : " · no shortfall"}` }))} />
      )}
      <div className="flex items-center gap-1">
        <IconButton label="Back 15 minutes" onClick={() => setBlock(Math.max(0, block - 1))}><SkipBack size={16} /></IconButton>
        <Button size="sm" variant="secondary" icon={playing ? <Pause size={14} /> : <Play size={14} />} onClick={() => setPlaying(!playing)}>
          {playing ? "Pause replay" : "Play replay"}
        </Button>
        <IconButton label="Forward 15 minutes" onClick={() => setBlock(Math.min(95, block + 1))}><SkipForward size={16} /></IconButton>
      </div>
      <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-sm font-semibold" htmlFor="replay-slider">
        <span>Time of day: <span className="num font-normal text-muted" data-testid="replay-time">{blockTime(block)} IST</span></span>
        <input id="replay-slider" type="range" min={0} max={95} value={block} onChange={(e) => setBlock(Number(e.target.value))}
          className="accent-[var(--accent)]" />
      </label>
    </div>
  );
}
