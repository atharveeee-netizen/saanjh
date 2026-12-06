import { useEffect, useMemo, useRef, useState } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { ChartProps, RefLine } from "./chartTypes";
import { blockTime } from "./format";
import { useThemeVersion } from "./useThemeVersion";

const cssVar = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
/** Below this width the direct labels to the right of the plot would overlap: use the legend only. */
const NARROW_PX = 560;

function buildData(p: ChartProps, xs: number[]): uPlot.AlignedData {
  const data: (number | null)[][] = [xs, ...p.series.map((s) => s.values)];
  if (p.band) data.push(p.band.hi, p.band.lo);
  return data as uPlot.AlignedData;
}

export default function TimeSeriesChartImpl(props: ChartProps) {
  const { series, band, windows = [], now, offset = 0, height = 260, summary, yLabel, unit = "kW" } = props;
  const host = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot | null>(null);
  const latest = useRef(props);
  latest.current = props;
  const theme = useThemeVersion();
  const [narrow, setNarrow] = useState(false);
  const n = series[0]?.values.length ?? 0;
  const xs = useMemo(() => Array.from({ length: n }, (_, i) => i + offset), [n, offset]);
  const refLines: RefLine[] = useMemo(() => [...(props.rating ? [{ value: props.rating.value, label: props.rating.label }] : []), ...(props.refLines ?? [])],
    [props.rating, props.refLines]);
  const refRef = useRef(refLines);
  refRef.current = refLines;

  // Everything that changes the plot's structure. Values, windows and "now" are not part of it:
  // a replay step only redraws, it never rebuilds the uPlot instance.
  const structure = JSON.stringify([series.map((s) => [s.key, s.label, s.color, s.width, s.dash, s.step, s.fill, s.directLabel]),
    band?.label ?? null, height, yLabel, unit, n, offset, narrow, theme, !!props.onBrush]);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      const w = el.clientWidth;
      if (w > 0) {
        setNarrow(w < NARROW_PX);
        plot.current?.setSize({ width: w, height: latest.current.height ?? 260 });
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    const el = host.current;
    if (!el || !n) return;
    const p = latest.current;
    const ink = cssVar("--ink"), muted = cssVar("--ink-muted"), faint = cssVar("--ink-faint");
    const warn = cssVar("--status-warn"), alarm = cssVar("--status-alarm");
    const grid = cssVar("--chart-grid"), bandFill = cssVar("--accent-wash"), shade = cssVar("--surface-sunken");
    const chip = cssVar("--surface-raised");
    const font = `12px ${cssVar("--font-sans")}`;
    const isNarrow = el.clientWidth < NARROW_PX;

    const sOpts: uPlot.Series[] = [{ label: "Time" }];
    p.series.forEach((s) => sOpts.push({
      label: s.label, stroke: cssVar(s.color), width: s.width ?? 2, dash: s.dash,
      paths: s.step ? uPlot.paths.stepped!({ align: 1 }) : undefined,
      fill: s.fill ? cssVar(s.color) + "1f" : undefined, points: { show: false }, spanGaps: false,
    }));
    const bands: uPlot.Band[] = [];
    if (p.band) {
      const hiIdx = p.series.length + 1, loIdx = p.series.length + 2;
      sOpts.push({ label: `${p.band.label} upper`, stroke: "transparent", points: { show: false } });
      sOpts.push({ label: `${p.band.label} lower`, stroke: "transparent", points: { show: false } });
      bands.push({ series: [hiIdx, loIdx], fill: bandFill });
    }
    const off = p.offset ?? 0;

    const opts: uPlot.Options = {
      width: el.clientWidth, height: p.height ?? 260,
      padding: [12, isNarrow ? 12 : 112, 0, 0],
      legend: { show: false },
      cursor: { drag: { x: true, y: false, setScale: !p.onBrush }, points: { size: 8 } },
      scales: {
        x: { time: false },
        y: { range: (_u, lo, hi) => {
          const top = Math.max(hi, ...refRef.current.map((r) => r.value));
          return [Math.min(0, lo), top * 1.05 || 1];
        } },
      },
      bands,
      axes: [
        { stroke: muted, font, grid: { show: false }, ticks: { stroke: grid },
          values: (_u, vals) => vals.map((v) => (Number.isInteger(v) && v % 4 === 0 ? blockTime(v) : "")),
          incrs: [4, 8, 12, 24] },
        { stroke: muted, font, label: `${p.yLabel} (${p.unit ?? "kW"})`, labelFont: font, labelSize: 18,
          grid: { stroke: grid, width: 1 }, ticks: { show: false }, size: 48 },
      ],
      series: sOpts,
      hooks: {
        drawClear: [(u) => {
          const ctx = u.ctx;
          ctx.save();
          const left = u.bbox.left, right = u.bbox.left + u.bbox.width;
          for (const w of latest.current.windows ?? []) {
            const x0 = Math.max(left, u.valToPos(w.from, "x", true)), x1 = Math.min(right, u.valToPos(w.to, "x", true));
            if (x1 <= x0) continue;
            ctx.fillStyle = shade;
            ctx.fillRect(x0, u.bbox.top, x1 - x0, u.bbox.height);
          }
          ctx.restore();
        }],
        draw: [(u) => {
          const cur = latest.current;
          const ctx = u.ctx;
          const dpr = devicePixelRatio || 1;
          const left = u.bbox.left, right = u.bbox.left + u.bbox.width;
          ctx.save();
          ctx.font = `${12 * dpr}px ${cssVar("--font-sans")}`;
          // uPlot's axis pass leaves textAlign/baseline set for the y-axis; reset them for our labels.
          ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
          const bottom = u.bbox.top + u.bbox.height;
          for (const w of cur.windows ?? []) {
            const x0 = Math.max(left, u.valToPos(w.from, "x", true));
            const x1 = Math.min(right, u.valToPos(w.to, "x", true));
            // Only label windows wide enough to hold the text; the legend explains the shading otherwise.
            if (x0 >= right || x1 - x0 < ctx.measureText(w.label).width + 8 * dpr) continue;
            ctx.fillStyle = muted;
            ctx.fillText(w.label, x0 + 4 * dpr, bottom - 20 * dpr);
          }
          // Reference lines: labels sit above their line, right-aligned at the plot's right edge,
          // pushed down when they would overlap the label of a higher line.
          // Lines first, then labels on an opaque chip so closely spaced lines don't strike them through.
          let lastLabelY = -Infinity;
          const refs = [...refRef.current].sort((a, b) => b.value - a.value)
            .map((r) => ({ r, y: u.valToPos(r.value, "y", true), col: r.tone === "alarm" ? alarm : r.tone === "warn" ? warn : faint }))
            .filter(({ y }) => y >= u.bbox.top && y <= u.bbox.top + u.bbox.height);
          for (const { y, col } of refs) {
            ctx.strokeStyle = col; ctx.setLineDash([4 * dpr, 3 * dpr]); ctx.lineWidth = dpr;
            ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(right, y); ctx.stroke();
          }
          ctx.setLineDash([]);
          ctx.textAlign = "right";
          for (const { r, y, col } of refs) {
            const ly = Math.max(y - 4 * dpr, lastLabelY + 15 * dpr, u.bbox.top + 12 * dpr);
            lastLabelY = ly;
            const tw = ctx.measureText(r.label).width;
            ctx.fillStyle = chip;
            ctx.fillRect(right - tw - 8 * dpr, ly - 11 * dpr, tw + 6 * dpr, 14 * dpr);
            ctx.fillStyle = r.tone ? col : muted;
            ctx.fillText(r.label, right - 5 * dpr, ly);
          }
          ctx.textAlign = "left";
          if (cur.now != null && cur.now >= off && cur.now <= off + n - 1) {
            const x = u.valToPos(cur.now, "x", true);
            ctx.strokeStyle = ink; ctx.lineWidth = 1.5 * dpr;
            ctx.beginPath(); ctx.moveTo(x, u.bbox.top); ctx.lineTo(x, u.bbox.top + u.bbox.height); ctx.stroke();
            ctx.fillStyle = ink; ctx.fillText("Now", x + 4 * dpr, u.bbox.top + u.bbox.height - 6 * dpr);
          }
          if (!isNarrow) {
            const placed: number[] = [];
            cur.series.forEach((s, i) => {
              if (s.directLabel === false) return;
              const vals = u.data[i + 1] as (number | null)[];
              let k = vals.length - 1;
              while (k >= 0 && vals[k] == null) k--;
              if (k < 0) return;
              let y = u.valToPos(vals[k] as number, "y", true);
              while (placed.some((q) => Math.abs(q - y) < 14 * dpr)) y += 14 * dpr;
              placed.push(y);
              const x = right + 6 * dpr;
              ctx.fillStyle = cssVar(s.color); ctx.fillRect(x, y - 1 * dpr, 8 * dpr, 2 * dpr);
              ctx.fillStyle = ink; ctx.fillText(s.label.length > 14 ? s.label.slice(0, 13) + "…" : s.label, x + 12 * dpr, y + 4 * dpr);
            });
          }
          ctx.restore();
        }],
        setCursor: [(u) => {
          const t = tip.current;
          const cur = latest.current;
          if (!t) return;
          const idx = u.cursor.idx;
          if (idx == null || u.cursor.left == null || u.cursor.left < 0) { t.hidden = true; return; }
          const frag = document.createDocumentFragment();
          const hdr = document.createElement("div");
          hdr.style.cssText = "font-weight:600;margin-bottom:2px";
          hdr.dataset.time = blockTime(off + idx);
          hdr.textContent = `${blockTime(off + idx)} IST · ${cur.unit ?? "kW"}`;
          frag.appendChild(hdr);
          cur.series.forEach((s, i) => {
            const v = u.data[i + 1][idx] as number | null;
            const row = document.createElement("div");
            row.style.cssText = "display:flex;gap:8px;align-items:center";
            const swatch = document.createElement("span");
            swatch.style.cssText = `width:8px;height:2px;background:${cssVar(s.color)}`;
            const lbl = document.createElement("span");
            lbl.style.flex = "1";
            lbl.textContent = s.label;
            const val = document.createElement("b");
            val.textContent = v == null ? "–" : v.toFixed(1);
            row.append(swatch, lbl, val);
            frag.appendChild(row);
          });
          if (cur.band) {
            const hi = cur.band.hi[idx], lo = cur.band.lo[idx];
            if (hi != null && lo != null) {
              const bRow = document.createElement("div");
              bRow.style.color = muted;
              bRow.textContent = `${cur.band.label}: ${lo.toFixed(1)}–${hi.toFixed(1)}`;
              frag.appendChild(bRow);
            }
          }
          t.replaceChildren(frag);
          t.hidden = false;
          const left = Math.min(u.cursor.left + 64, el.clientWidth - 200);
          t.style.left = `${Math.max(0, left)}px`;
          t.style.top = `8px`;
        }],
        setSelect: [(u) => {
          const onBrush = latest.current.onBrush;
          if (!onBrush || u.select.width < 4) return;
          const a = Math.round(u.posToVal(u.select.left, "x")), b = Math.round(u.posToVal(u.select.left + u.select.width, "x"));
          onBrush(Math.max(off, a), Math.min(off + n - 1, b));
          u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
        }],
      },
    };
    plot.current?.destroy();
    plot.current = new uPlot(opts, buildData(p, xs), el);
    el.dataset.builds = String(Number(el.dataset.builds ?? 0) + 1);
    return () => { plot.current?.destroy(); plot.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [structure]);

  // New values (same structure): update data in place.
  useEffect(() => {
    if (plot.current && n) plot.current.setData(buildData(latest.current, xs));
  }, [series, band, xs, n]);

  // New windows, now-line or reference lines: redraw only.
  useEffect(() => { plot.current?.redraw(false, false); }, [windows, now, refLines]);

  const lastX = offset + Math.max(0, n - 1);
  const visible = windows.filter((w) => w.to > offset && w.from <= lastX)
    .map((w) => `${blockTime(Math.max(w.from, offset))}-${blockTime(Math.min(w.to, lastX + 1))}`);

  return (
    <figure className="relative m-0 min-w-0" data-x-from={blockTime(offset)} data-x-to={blockTime(lastX)}
      data-windows={visible.join(",")} data-now={now != null ? blockTime(now) : ""}>
      <div ref={host} className="w-full overflow-hidden" role="img" aria-label={summary} data-chart-host="" />
      <div ref={tip} hidden data-chart-tooltip="" className="pointer-events-none absolute z-10 w-48 rounded-ctl border border-rule bg-raised px-2 py-1.5 text-xs text-ink shadow-float" />
      <figcaption className="sr-only">{summary}</figcaption>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-hidden>
        {series.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <span className="inline-block h-0.5 w-4" style={{ background: `var(${s.color})`, borderTop: s.dash ? `2px dashed var(${s.color})` : undefined, height: s.dash ? 0 : 2 }} />
            {s.label}
          </span>
        ))}
        {band && <span className="inline-flex items-center gap-1.5"><span className="inline-block h-2.5 w-4 bg-accent-wash" />{band.label}</span>}
        {visible.length > 0 && <span className="inline-flex items-center gap-1.5"><span className="inline-block h-2.5 w-4 bg-sunken" />Supply shortfall window</span>}
      </div>
    </figure>
  );
}
