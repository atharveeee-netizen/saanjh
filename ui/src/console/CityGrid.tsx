import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useReplay } from "../data/replay";
import { Panel, Reading, StatusBadge } from "../design/data";
import { blockTime, fmt } from "../design/format";
import { LiveLabel, SimulatedNote } from "../design/LiveTag";
import { Button, IconButton, SegmentedControl, Select } from "../design/primitives";
import { CityStatus, DispatchMode, DtBlockState, SCENARIO_KEYS, SCENARIOS, ScenarioKey, simulateCity, STEPS } from "./citySim";

function statusColor(status: CityStatus): string {
  if (status === "SHED" || status === "FEEDER OPEN") return "var(--status-alarm)";
  if (status === "BANDED" || status === "HIGH") return "var(--status-warn)";
  return "var(--status-ok)";
}

function badgeStatus(status: CityStatus): "ok" | "warn" | "alarm" {
  if (status === "SHED" || status === "FEEDER OPEN") return "alarm";
  if (status === "BANDED" || status === "HIGH") return "warn";
  return "ok";
}

const FEEDERS = [
  { x: 165, label: "F1 · Peri-urban north" },
  { x: 480, label: "F2 · Mixed urban central" },
  { x: 795, label: "F3 · Clinic, shops" },
];

export default function CityGrid() {
  const { setDtId } = useReplay();
  const nav = useNavigate();
  const [scenario, setScenario] = useState<ScenarioKey>("deficit");
  const [mode, setMode] = useState<DispatchMode>("saanjh");
  const [block, setBlock] = useState(78); // 19:30 IST
  const [playing, setPlaying] = useState(false);
  const [selectedId, setSelectedId] = useState("DT-0423");

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => {
      setBlock((b) => {
        if (b >= STEPS - 1) { setPlaying(false); return STEPS - 1; }
        return b + 1;
      });
    }, 900);
    return () => window.clearInterval(id);
  }, [playing]);

  const timeline = useMemo(() => simulateCity(scenario, mode), [scenario, mode]);
  const snap = timeline[block] ?? timeline[0];
  const selected: DtBlockState = snap.find((s) => s.spec.id === selectedId) ?? snap[0];

  const totalKw = snap.reduce((acc, s) => acc + s.netKw, 0);
  const totalHomes = snap.reduce((acc, s) => acc + s.spec.homes, 0);
  const totalOk = snap.reduce((acc, s) => acc + s.homesOk, 0);
  const totalBanded = snap.reduce((acc, s) => acc + s.homesBanded, 0);
  const totalShed = snap.reduce((acc, s) => acc + s.homesShed, 0);
  const inDeficit = snap.some((s) => s.inDeficit);
  const feederOpen = inDeficit && SCENARIOS[scenario].feeder_open;
  const kept = ((totalHomes - totalShed) / totalHomes) * 100;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-lg">City distribution grid · Sub-division 4</h1>
          <p className="text-sm text-muted">
            One 33/11 kV substation, 3 feeders, 6 transformers and {fmt.int(totalHomes)} homes in a synthetic layout.
            Compare LT-feeder rotation against SAANJH. This is an illustrative model, not the validated simulation:
            open DT-0423 or DT-0187 for the replay.
          </p>
        </div>
        <SegmentedControl label="Dispatch mode" value={mode} onValueChange={(v) => setMode(v as DispatchMode)}
          options={[{ value: "saanjh", label: "SAANJH active" }, { value: "baseline", label: "Baseline (shedding)" }]} />
      </div>

      <Panel className="p-3">
        <div className="flex flex-wrap items-end gap-4">
          <Select id="city-scenario" label="Grid condition" className="min-w-0 max-w-full" value={scenario} onValueChange={(v) => setScenario(v as ScenarioKey)}
            options={SCENARIO_KEYS.map((k) => ({ value: k, label: SCENARIOS[k].label }))} />
          <div className="flex items-center gap-1">
            <IconButton label="Back 15 minutes" onClick={() => setBlock(Math.max(0, block - 1))}><SkipBack size={16} /></IconButton>
            <Button size="sm" variant="secondary" icon={playing ? <Pause size={14} /> : <Play size={14} />} onClick={() => setPlaying(!playing)}>
              {playing ? "Pause" : "Play 24 hours"}
            </Button>
            <IconButton label="Forward 15 minutes" onClick={() => setBlock(Math.min(STEPS - 1, block + 1))}><SkipForward size={16} /></IconButton>
          </div>
          <div className="flex min-w-[200px] flex-1 flex-col gap-1 text-sm">
            <label htmlFor="city-time-slider" className="font-semibold">Time of day</label>
            <input id="city-time-slider" type="range" min={0} max={STEPS - 1} value={block} aria-valuetext={`${blockTime(block)} IST`}
              onChange={(e) => setBlock(Number(e.target.value))} className="accent-[var(--accent)]" />
            <span className="num text-muted">{blockTime(block)} IST</span>
          </div>
        </div>
        {SCENARIOS[scenario].feeder_open && (
          <p className="mt-3 text-sm text-muted" data-testid="feeder-open-note">
            With the 11 kV feeder opened every transformer on it is dead. The battery must not island and the band has
            nothing to act on, so SAANJH gives the same result as the baseline.
          </p>
        )}
      </Panel>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Panel className="p-3.5"><Reading label="Substation load" value={fmt.num1(totalKw)} unit="kW" delta={feederOpen ? "11 kV feeders open" : undefined} /></Panel>
        <Panel className="p-3.5"><Reading label="Homes full supply" value={fmt.int(totalOk)} unit={`of ${fmt.int(totalHomes)}`} /></Panel>
        <Panel className="p-3.5"><Reading label="On essential band" value={fmt.int(totalBanded)} unit="homes" status={totalBanded > 0 ? "warn" : "ok"} /></Panel>
        <Panel className="p-3.5"><Reading label="Disconnected" value={fmt.int(totalShed)} unit="homes" status={totalShed > 0 ? "alarm" : "ok"} /></Panel>
        <Panel className="p-3.5">
          <Reading label="Homes with essential supply, this block" value={`${kept.toFixed(1)}%`}
            status={totalShed === 0 ? "ok" : kept >= 90 ? "warn" : "alarm"} />
        </Panel>
      </div>

      <div className="grid items-start gap-4 2xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <Panel
          title={<div className="flex flex-col"><h2 className="text-base font-semibold">Feeder and transformer layout</h2><LiveLabel>{blockTime(block)} IST</LiveLabel></div>}
          actions={<div className="flex flex-col items-end gap-0.5">
            <StatusBadge status={feederOpen ? "alarm" : inDeficit ? "warn" : "ok"} label={feederOpen ? "11 kV feeder opened" : inDeficit ? "DT-level cut active" : "Normal supply"} />
            <SimulatedNote>Illustrative model</SimulatedNote>
          </div>}>
          <div className="overflow-x-auto p-3" tabIndex={0} role="region" aria-label="Feeder and transformer layout, scrolls sideways on narrow screens">
            {/* Mouse shortcut only: the table below is the keyboard and screen-reader route to every transformer. */}
            <svg viewBox="0 0 960 470" className="block h-auto w-full min-w-[640px]" aria-hidden="true" focusable="false">
              <g stroke="var(--rule)" strokeWidth={1} strokeDasharray="3 4" opacity={0.65}>
                <line x1={322} y1={72} x2={322} y2={425} />
                <line x1={638} y1={72} x2={638} y2={425} />
                <line x1={28} y1={262} x2={932} y2={262} />
                <rect x={28} y={72} width={904} height={353} fill="none" />
              </g>
              <rect x={350} y={6} width={260} height={42} rx={3} fill="var(--surface-sunken)" stroke="var(--ink)" strokeWidth={1.5} />
              <text x={480} y={24} textAnchor="middle" fontSize={15} fontWeight={600} fill="var(--ink)">33/11 kV substation</text>
              <text x={480} y={42} textAnchor="middle" fontSize={14} fill="var(--ink-muted)">{fmt.num1(totalKw)} kW</text>
              <line x1={480} y1={48} x2={480} y2={64} stroke="var(--ink)" strokeWidth={2.5} />
              <line x1={165} y1={64} x2={795} y2={64} stroke="var(--ink)" strokeWidth={4} />
              {FEEDERS.map((f) => (
                <g key={f.label}>
                  <line x1={f.x} y1={64} x2={f.x} y2={335} stroke={feederOpen ? "var(--status-alarm)" : "var(--ink-muted)"} strokeWidth={2}
                    strokeDasharray={feederOpen ? "6 5" : undefined} />
                  {!feederOpen && <line x1={f.x} y1={64} x2={f.x} y2={120} stroke="var(--status-ok)" strokeWidth={2} className="grid-flow-line" />}
                  <rect x={f.x - 7} y={73} width={14} height={14} fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth={1.5} />
                  <text x={f.x + 14} y={86} fontSize={14} fontWeight={600} fill="var(--ink-muted)">{f.label}</text>
                </g>
              ))}
              {snap.map((s) => {
                const isSel = s.spec.id === selected.spec.id;
                const col = statusColor(s.status);
                const w = 290, h = 124;
                const x0 = s.spec.x - w / 2, y0 = s.spec.y - 46;
                const okW = (s.homesOk / s.spec.homes) * (w - 24);
                const bandW = (s.homesBanded / s.spec.homes) * (w - 24);
                const shedW = (s.homesShed / s.spec.homes) * (w - 24);
                return (
                  <g key={s.spec.id} className="cursor-pointer" onClick={() => setSelectedId(s.spec.id)}>
                    <rect x={x0} y={y0} width={w} height={h} rx={4} fill="var(--surface-raised)"
                      stroke={isSel ? "var(--accent)" : "var(--rule)"} strokeWidth={isSel ? 2.5 : 1.2} />
                    <rect x={x0} y={y0} width={5} height={h} rx={2} fill={col} />
                    <text x={x0 + 14} y={y0 + 22} fontSize={16} fontWeight={600} fill="var(--ink)">{s.spec.id} · {s.spec.rating_kva} kVA</text>
                    <text x={x0 + w - 12} y={y0 + 22} textAnchor="end" fontSize={13} fontWeight={600} fill={col}>{s.status}</text>
                    <text x={x0 + 14} y={y0 + 42} fontSize={13} fill="var(--ink-muted)">{s.spec.ward}</text>
                    <text x={x0 + 14} y={y0 + 63} fontSize={14} fill="var(--ink)">{fmt.num1(s.netKw)} kW ({Math.round(s.loadingPct)}%) · {Math.round(s.tailVoltageV)} V</text>
                    <text x={x0 + 14} y={y0 + 82} fontSize={13} fill="var(--ink-muted)">
                      {s.homesOk} full · {s.homesBanded} band · {s.homesShed} off
                    </text>
                    <rect x={x0 + 14} y={y0 + 94} width={w - 24} height={9} rx={2} fill="var(--surface-sunken)" />
                    <rect x={x0 + 14} y={y0 + 94} width={okW} height={9} fill="var(--status-ok)" />
                    <rect x={x0 + 14 + okW} y={y0 + 94} width={bandW} height={9} fill="var(--status-warn)" />
                    <rect x={x0 + 14 + okW + bandW} y={y0 + 94} width={shedW} height={9} fill="var(--status-alarm)" />
                    <text x={x0 + 14} y={y0 + 118} fontSize={12} fill="var(--ink-muted)">{s.spec.homes} homes · {s.spec.bess_kwh > 0 ? `${s.spec.bess_kwh} kWh battery` : "no battery"}</text>
                  </g>
                );
              })}
              <g transform="translate(32 446)" fontSize={13} fill="var(--ink-muted)">
                <rect x={0} y={0} width={11} height={11} rx={2} fill="var(--status-ok)" />
                <text x={16} y={10}>Full supply</text>
                <rect x={110} y={0} width={11} height={11} rx={2} fill="var(--status-warn)" />
                <text x={126} y={10}>Essential band (500–1000 W)</text>
                <rect x={330} y={0} width={11} height={11} rx={2} fill="var(--status-alarm)" />
                <text x={346} y={10}>Disconnected</text>
                <text x={470} y={10}>Ward names are placeholders; transformers and homes are synthetic.</text>
              </g>
            </svg>
          </div>
        </Panel>

        <Panel title={`Inspector · ${selected.spec.id}`} actions={<StatusBadge status={badgeStatus(selected.status)} label={selected.status} />}>
          <div className="flex flex-col gap-4 p-4">
            <div>
              <p className="font-semibold text-ink">{selected.spec.ward}</p>
              <p className="text-sm text-muted">{selected.spec.feeder} · {selected.spec.segment} · {selected.spec.homes} homes</p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Reading label="DT loading" value={fmt.int(selected.loadingPct)} unit="%" />
              <Reading label="Tail voltage (illustrative)" value={fmt.int(selected.tailVoltageV)} unit="V" />
              <Reading label="Net DT load" value={fmt.num1(selected.netKw)} unit="kW"
                delta={`Demand ${fmt.num1(selected.demandKw)} · PV ${fmt.num1(selected.pvKw)}`} />
              <Reading label="Community battery" value={mode === "saanjh" && selected.spec.bess_kwh > 0 ? fmt.int(selected.bessSocPct) : "–"} unit={mode === "saanjh" && selected.spec.bess_kwh > 0 ? "%" : undefined}
                delta={selected.spec.bess_kwh === 0 ? "None at this DT" : mode === "baseline" ? "Not used in the baseline" : selected.status === "FEEDER OPEN" ? "Locked out (no islanding)" : `${fmt.num1(selected.bessKw)} kW`} />
              <Reading label="Inverter sharing" value={fmt.num1(selected.loraKw)} unit="kW" delta={`${selected.spec.lora_nodes} homes, above 70% reserve`} />
              <Reading label="Band ceiling" value={selected.bandW ? `${selected.bandW}` : "None"} unit={selected.bandW ? "W" : undefined}
                delta={`${selected.homesBanded} banded · ${selected.homesShed} off`} />
            </div>
            {selected.spec.replay ? (
              <Button variant="primary" onClick={() => { setDtId(selected.spec.id); nav(`/?dt=${encodeURIComponent(selected.spec.id)}`); }}>
                Open {selected.spec.id} replay
              </Button>
            ) : (
              <p className="text-xs text-muted">The simulated replay and single-line diagram exist for DT-0423 and DT-0187 only.</p>
            )}
          </div>
        </Panel>
      </div>

      <Panel title={`All transformers at ${blockTime(block)} IST`}>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Transformers in the illustrative City Grid model at {blockTime(block)} IST. Choose a transformer to inspect it.</caption>
            <thead>
              <tr className="border-b border-rule text-xs text-muted">
                <th scope="col" className="px-4 py-2.5">DT</th>
                <th scope="col" className="px-4 py-2.5">Ward (synthetic)</th>
                <th scope="col" className="px-4 py-2.5 text-right">Net load</th>
                <th scope="col" className="px-4 py-2.5 text-right">Loading</th>
                <th scope="col" className="px-4 py-2.5 text-right">Voltage</th>
                <th scope="col" className="px-4 py-2.5 text-right">Battery</th>
                <th scope="col" className="px-4 py-2.5 text-right">Full / band / off</th>
                <th scope="col" className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--rule)]">
              {snap.map((s) => (
                <tr key={s.spec.id} onClick={() => setSelectedId(s.spec.id)}
                  className={s.spec.id === selected.spec.id ? "cursor-pointer shadow-[inset_4px_0_0_var(--accent)]" : "cursor-pointer hover:bg-sunken"}>
                  <td className="px-4 py-2.5">
                    <button type="button" aria-pressed={s.spec.id === selected.spec.id}
                      onClick={(e) => { e.stopPropagation(); setSelectedId(s.spec.id); }}
                      className="font-semibold text-accent underline-offset-2 hover:underline">
                      {s.spec.id}
                    </button>
                  </td>
                  <td className="px-4 py-2.5 text-muted">{s.spec.ward}</td>
                  <td className="num px-4 py-2.5 text-right">{fmt.num1(s.netKw)} kW</td>
                  <td className="num px-4 py-2.5 text-right">{Math.round(s.loadingPct)}%</td>
                  <td className="num px-4 py-2.5 text-right">{Math.round(s.tailVoltageV)} V</td>
                  <td className="num px-4 py-2.5 text-right">{mode === "saanjh" && s.spec.bess_kwh > 0 ? `${Math.round(s.bessSocPct)}%` : "–"}</td>
                  <td className="num px-4 py-2.5 text-right">{s.homesOk} / {s.homesBanded} / {s.homesShed}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={badgeStatus(s.status)} label={s.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
