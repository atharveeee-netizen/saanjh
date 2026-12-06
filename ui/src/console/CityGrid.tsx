import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useReplay } from "../data/replay";
import { Panel, Reading, StatusBadge } from "../design/data";
import { blockTime, fmt } from "../design/format";
import { Button, IconButton, SegmentedControl, Select } from "../design/primitives";

type ScenarioKey = "normal" | "deficit" | "heatwave";
type DispatchMode = "saanjh" | "baseline";

interface CityDtSpec {
  id: string;
  feeder: string;
  feederShort: string;
  ward: string;
  segment: string;
  ratingKva: number;
  homes: number;
  bessKwh: number;
  bessKw: number;
  pvKwp: number;
  loraNodes: number;
  rOhm: number;
  x: number;
  y: number;
  drillable: boolean;
}

const CITY_DTS: CityDtSpec[] = [
  { id: "DT-0423", feeder: "F1 · Peri-Urban North", feederShort: "F1", ward: "Ward 14 · Jankipuram Ext", segment: "Peri-urban low-income", ratingKva: 100, homes: 250, bessKwh: 100, bessKw: 40, pvKwp: 12, loraNodes: 22, rOhm: 0.34, x: 165, y: 175, drillable: true },
  { id: "DT-0192", feeder: "F1 · Peri-Urban North", feederShort: "F1", ward: "Ward 15 · Bhitauli", segment: "Peri-urban (no BESS)", ratingKva: 63, homes: 140, bessKwh: 0, bessKw: 0, pvKwp: 4, loraNodes: 8, rOhm: 0.42, x: 165, y: 335, drillable: false },
  { id: "DT-0817", feeder: "F2 · Mixed Urban Central", feederShort: "F2", ward: "Ward 07 · Gomti Nagar", segment: "Mixed urban residential", ratingKva: 100, homes: 200, bessKwh: 100, bessKw: 40, pvKwp: 45, loraNodes: 36, rOhm: 0.24, x: 480, y: 175, drillable: true },
  { id: "DT-0511", feeder: "F2 · Mixed Urban Central", feederShort: "F2", ward: "Ward 09 · Indira Nagar", segment: "Middle-income residential", ratingKva: 100, homes: 210, bessKwh: 50, bessKw: 25, pvKwp: 20, loraNodes: 24, rOhm: 0.26, x: 480, y: 335, drillable: false },
  { id: "DT-0634", feeder: "F3 · Clinic & Commercial", feederShort: "F3", ward: "Ward 03 · Mahanagar PHC", segment: "Clinic + apartments", ratingKva: 250, homes: 380, bessKwh: 150, bessKw: 60, pvKwp: 65, loraNodes: 40, rOhm: 0.16, x: 795, y: 175, drillable: false },
  { id: "DT-0709", feeder: "F3 · Clinic & Commercial", feederShort: "F3", ward: "Ward 04 · Aliganj Market", segment: "Mixed commercial + homes", ratingKva: 100, homes: 180, bessKwh: 100, bessKw: 40, pvKwp: 18, loraNodes: 20, rOhm: 0.25, x: 795, y: 335, drillable: false },
];

const SCENARIOS: Record<ScenarioKey, { label: string; loadMult: number; allocRatio: number; hasDeficit: boolean }> = {
  normal: { label: "Normal clear day", loadMult: 1.0, allocRatio: 1.0, hasDeficit: false },
  deficit: { label: "Evening 11 kV deficit (-28%, 18:00–22:00)", loadMult: 1.04, allocRatio: 0.72, hasDeficit: true },
  heatwave: { label: "Peak summer heatwave (44 °C, +22% load)", loadMult: 1.22, allocRatio: 0.70, hasDeficit: true },
};

interface DtBlockState {
  spec: CityDtSpec;
  demandKw: number;
  pvKw: number;
  netKw: number;
  bessKw: number;
  bessSocPct: number;
  loraKw: number;
  loadingPct: number;
  tailVoltageV: number;
  homesOk: number;
  homesBanded: number;
  homesShed: number;
  bandW: number;
  status: "OK" | "HIGH" | "BANDED" | "SHED";
  inDeficit: boolean;
}

function diurnalFactor(t: number, segment: string): number {
  const h = t / 4;
  const morning = 0.26 * Math.exp(-(((h - 8.2) / 1.9) ** 2));
  const evening = 0.52 * Math.exp(-(((h - 20.3) / 2.2) ** 2));
  const afternoon = 0.16 * Math.exp(-(((h - 14.5) / 2.6) ** 2));
  const base = segment.includes("Clinic") ? 0.34 : 0.26;
  return base + morning + evening + afternoon;
}

function pvFactor(t: number): number {
  const h = t / 4;
  if (h < 6 || h > 18.25) return 0;
  return Math.sin((Math.PI * (h - 6)) / 12.25) ** 1.35;
}

function simulateCity(scenario: ScenarioKey, mode: DispatchMode): DtBlockState[][] {
  const { loadMult, allocRatio, hasDeficit } = SCENARIOS[scenario];
  const timeline: DtBlockState[][] = Array.from({ length: 96 }, () => []);

  for (const dt of CITY_DTS) {
    let soc = dt.bessKwh > 0 ? 88 : 0;
    let invPoolKwh = dt.loraNodes * 0.43;
    const ratingKw = dt.ratingKva * 0.95;

    for (let t = 0; t < 96; t++) {
      const inDeficit = hasDeficit && (scenario === "heatwave" ? t >= 72 && t < 90 : t >= 72 && t < 88);
      const rawDemand = ratingKw * 1.08 * diurnalFactor(t, dt.segment) * loadMult;
      const pvKw = dt.pvKwp * 0.82 * pvFactor(t);
      const netBeforeCtrl = Math.max(4, rawDemand - pvKw);

      let bessKw = 0;
      if (dt.bessKwh > 0 && !inDeficit && t >= 36 && t < 62 && soc < 92) {
        const chg = Math.min(dt.bessKw * 0.55, ((92 - soc) / 100) * dt.bessKwh * 4);
        bessKw = -chg;
        soc = Math.min(92, soc + ((chg * 0.25) / dt.bessKwh) * 100);
      }

      const allocKw = inDeficit ? ratingKw * allocRatio : ratingKw * 1.35;
      const gapKw = Math.max(0, netBeforeCtrl - allocKw);

      let homesBanded = 0;
      let homesShed = 0;
      let loraKw = 0;
      let bandW = 0;
      let servedKw = netBeforeCtrl;
      let status: DtBlockState["status"] = "OK";

      if (mode === "baseline") {
        if (gapKw > 0.5) {
          const shedFrac = Math.min(1, (gapKw / Math.max(netBeforeCtrl, 1)) * 1.15);
          homesShed = Math.round(dt.homes * shedFrac);
          servedKw = Math.max(0, netBeforeCtrl * (1 - shedFrac));
        }
        status = homesShed > 0 ? "SHED" : servedKw > ratingKw * 0.9 ? "HIGH" : "OK";
      } else {
        let remGap = gapKw;
        if (remGap > 0.2 && dt.bessKwh > 0 && soc > 12) {
          const maxDis = Math.min(dt.bessKw, ((soc - 12) / 100) * dt.bessKwh * 4);
          bessKw = Math.min(remGap, maxDis);
          soc = Math.max(12, soc - ((bessKw * 0.25) / dt.bessKwh) * 100);
          remGap -= bessKw;
        }
        if (remGap > 0.2 && invPoolKwh > 0.05) {
          loraKw = Math.min(remGap * 0.45, dt.loraNodes * 0.35, invPoolKwh * 4);
          invPoolKwh = Math.max(0, invPoolKwh - loraKw * 0.25);
          remGap -= loraKw;
        }
        if (remGap > 0.2) {
          bandW = remGap > ratingKw * 0.16 ? 500 : remGap > ratingKw * 0.08 ? 750 : 1000;
          const bandCurtailKw = Math.min(remGap, dt.homes * (bandW === 500 ? 0.24 : 0.16));
          homesBanded = Math.min(dt.homes, Math.round(dt.homes * Math.min(1, bandCurtailKw / Math.max(1, dt.homes * 0.22))));
          remGap = Math.max(0, remGap - bandCurtailKw);
        }
        if (remGap > 1.5) {
          homesShed = Math.min(dt.homes - homesBanded, Math.round(remGap / 0.45));
        }
        servedKw = inDeficit ? Math.min(allocKw, Math.max(0, netBeforeCtrl - bessKw - loraKw)) : netBeforeCtrl;
        status = homesShed > 0 ? "SHED" : homesBanded > 0 ? "BANDED" : servedKw > ratingKw * 0.9 ? "HIGH" : "OK";
      }

      const loadingPct = (servedKw / ratingKw) * 100;
      const vDrop = (servedKw / Math.max(ratingKw, 1)) * dt.rOhm * 22;
      const tailVoltageV = homesShed < dt.homes ? 232 - vDrop : 0;
      const homesOk = Math.max(0, dt.homes - homesBanded - homesShed);

      timeline[t].push({
        spec: dt,
        demandKw: rawDemand,
        pvKw,
        netKw: servedKw,
        bessKw,
        bessSocPct: soc,
        loraKw,
        loadingPct,
        tailVoltageV,
        homesOk,
        homesBanded,
        homesShed,
        bandW,
        status,
        inDeficit,
      });
    }
  }
  return timeline;
}

function statusColor(status: DtBlockState["status"]): string {
  if (status === "SHED") return "var(--status-alarm)";
  if (status === "BANDED" || status === "HIGH") return "var(--status-warn)";
  return "var(--status-ok)";
}

function badgeStatus(status: DtBlockState["status"]): "ok" | "warn" | "alarm" {
  if (status === "SHED") return "alarm";
  if (status === "BANDED" || status === "HIGH") return "warn";
  return "ok";
}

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
        if (b >= 95) { setPlaying(false); return 95; }
        return b + 1;
      });
    }, 900);
    return () => window.clearInterval(id);
  }, [playing]);

  const timeline = useMemo(() => simulateCity(scenario, mode), [scenario, mode]);
  const snap = timeline[block] ?? timeline[0];
  const selected = snap.find((s) => s.spec.id === selectedId) ?? snap[0];

  const totalKw = snap.reduce((acc, s) => acc + s.netKw, 0);
  const totalHomes = snap.reduce((acc, s) => acc + s.spec.homes, 0);
  const totalOk = snap.reduce((acc, s) => acc + s.homesOk, 0);
  const totalBanded = snap.reduce((acc, s) => acc + s.homesBanded, 0);
  const totalShed = snap.reduce((acc, s) => acc + s.homesShed, 0);
  const inDeficit = snap.some((s) => s.inDeficit);
  const freqHz = inDeficit ? (mode === "baseline" ? 49.84 : 49.94) : 50.0;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg">City distribution grid simulation · Sub-division 4</h1>
          <p className="text-sm text-muted">
            33/11 kV substation (GSS-04), 3 primary feeders, 6 transformers, and {fmt.int(totalHomes)} homes.
            Compare rotational load shedding against SAANJH.
          </p>
        </div>
        <SegmentedControl
          label="Dispatch mode"
          value={mode}
          onValueChange={(v) => setMode(v as DispatchMode)}
          options={[
            { value: "saanjh", label: "SAANJH active" },
            { value: "baseline", label: "Baseline (shedding)" },
          ]}
        />
      </div>

      <Panel className="p-3">
        <div className="flex flex-wrap items-end gap-4">
          <Select
            id="city-scenario"
            label="Grid condition"
            value={scenario}
            onValueChange={(v) => setScenario(v as ScenarioKey)}
            options={(Object.keys(SCENARIOS) as ScenarioKey[]).map((k) => ({ value: k, label: SCENARIOS[k].label }))}
          />
          <div className="flex items-center gap-1">
            <IconButton label="Back 15 minutes" onClick={() => setBlock(Math.max(0, block - 1))}>
              <SkipBack size={16} />
            </IconButton>
            <Button size="sm" variant="secondary" icon={playing ? <Pause size={14} /> : <Play size={14} />}
              onClick={() => setPlaying(!playing)}>
              {playing ? "Pause" : "Simulate 24h"}
            </Button>
            <IconButton label="Forward 15 minutes" onClick={() => setBlock(Math.min(95, block + 1))}>
              <SkipForward size={16} />
            </IconButton>
          </div>
          <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-sm font-semibold" htmlFor="city-time-slider">
            Time of day: <span className="num font-normal text-muted">{blockTime(block)} IST</span>
            <input id="city-time-slider" type="range" min={0} max={95} value={block}
              onChange={(e) => setBlock(Number(e.target.value))} className="accent-[var(--accent)]" />
          </label>
        </div>
      </Panel>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Panel className="p-3.5">
          <Reading label="Substation load" value={fmt.num1(totalKw)} unit="kW" delta={`${freqHz.toFixed(2)} Hz bus`} />
        </Panel>
        <Panel className="p-3.5">
          <Reading label="Homes full supply" value={fmt.int(totalOk)} unit={`of ${fmt.int(totalHomes)}`} status="ok" />
        </Panel>
        <Panel className="p-3.5">
          <Reading label="On essential band" value={fmt.int(totalBanded)} unit="homes" status={totalBanded > 0 ? "warn" : "ok"} />
        </Panel>
        <Panel className="p-3.5">
          <Reading label="Disconnected" value={fmt.int(totalShed)} unit="homes" status={totalShed > 0 ? "alarm" : "ok"} />
        </Panel>
        <Panel className="p-3.5">
          <Reading label="Essential supply kept"
            value={fmt.pct(((totalHomes - totalShed) / totalHomes) * 100)}
            status={totalShed === 0 ? "ok" : totalShed < 120 ? "warn" : "alarm"} />
        </Panel>
      </div>

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <Panel title="33/11 kV feeder &amp; ward topology"
          actions={<StatusBadge status={inDeficit ? "warn" : "ok"} label={inDeficit ? "11 kV deficit active" : "Normal supply"} />}>
          <div className="overflow-x-auto p-3">
            <svg viewBox="0 0 960 460" className="block h-auto w-full min-w-[660px]" role="img"
              aria-label="City distribution grid topology across 3 feeders and 6 transformers">
              {/* Architectural ward cadastre grid */}
              <g stroke="var(--rule)" strokeWidth={1} strokeDasharray="3 4" opacity={0.65}>
                <line x1={322} y1={72} x2={322} y2={425} />
                <line x1={638} y1={72} x2={638} y2={425} />
                <line x1={28} y1={262} x2={932} y2={262} />
                <rect x={28} y={72} width={904} height={353} fill="none" />
              </g>

              {/* 33/11 kV Substation GSS-04 */}
              <rect x={370} y={10} width={220} height={36} rx={3} fill="var(--surface-sunken)" stroke="var(--ink)" strokeWidth={1.5} />
              <text x={480} y={26} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--ink)">GSS-04 · 33/11 kV Substation</text>
              <text x={480} y={40} textAnchor="middle" fontSize={11} fill="var(--ink-muted)">
                {fmt.num1(totalKw)} kW · {freqHz.toFixed(2)} Hz
              </text>
              <line x1={480} y1={46} x2={480} y2={64} stroke="var(--ink)" strokeWidth={2.5} />
              {/* 11 kV Busbar */}
              <line x1={165} y1={64} x2={795} y2={64} stroke="var(--ink)" strokeWidth={4} />

              {/* 3 x 11 kV Feeders */}
              {[
                { x: 165, label: "F1 · Peri-Urban North" },
                { x: 480, label: "F2 · Mixed Urban Central" },
                { x: 795, label: "F3 · Clinic & Commercial" },
              ].map((f) => (
                <g key={f.label}>
                  <line x1={f.x} y1={64} x2={f.x} y2={335} stroke="var(--ink-muted)" strokeWidth={2} />
                  <rect x={f.x - 6} y={74} width={12} height={12} fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth={1.5} />
                  <text x={f.x + 14} y={84} fontSize={11} fontWeight={600} fill="var(--ink-muted)">{f.label}</text>
                </g>
              ))}

              {/* 6 Distribution Transformer Ward Cards */}
              {snap.map((s) => {
                const isSel = s.spec.id === selected.spec.id;
                const col = statusColor(s.status);
                const w = 248, h = 116;
                const x0 = s.spec.x - w / 2, y0 = s.spec.y - 42;
                const okW = (s.homesOk / s.spec.homes) * (w - 24);
                const bandW = (s.homesBanded / s.spec.homes) * (w - 24);
                const shedW = (s.homesShed / s.spec.homes) * (w - 24);

                return (
                  <g key={s.spec.id} role="button" tabIndex={0} className="cursor-pointer outline-none"
                    aria-label={`${s.spec.id}, ${s.spec.ward}, ${Math.round(s.loadingPct)}% loading, ${s.status}`}
                    onClick={() => setSelectedId(s.spec.id)}
                    onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelectedId(s.spec.id); } }}>
                    <rect x={x0} y={y0} width={w} height={h} rx={4}
                      fill="var(--surface-raised)" stroke={isSel ? "var(--accent)" : "var(--rule)"} strokeWidth={isSel ? 2 : 1.2} />
                    <rect x={x0} y={y0} width={4} height={h} rx={2} fill={col} />
                    <text x={x0 + 14} y={y0 + 20} fontSize={13} fontWeight={600} fill="var(--ink)">
                      {s.spec.id} · {s.spec.ratingKva} kVA
                    </text>
                    <text x={x0 + w - 12} y={y0 + 20} textAnchor="end" fontSize={11} fontWeight={600} fill={col}>
                      {s.status}
                    </text>
                    <text x={x0 + 14} y={y0 + 36} fontSize={11} fill="var(--ink-muted)">{s.spec.ward}</text>
                    <text x={x0 + 14} y={y0 + 56} fontSize={12} fill="var(--ink)">
                      {fmt.num1(s.netKw)} kW ({Math.round(s.loadingPct)}%) · {Math.round(s.tailVoltageV)} V
                    </text>
                    <text x={x0 + 14} y={y0 + 73} fontSize={11} fill="var(--ink-muted)">
                      {s.spec.bessKwh > 0 ? `BESS ${Math.round(s.bessSocPct)}%` : "No BESS"} · {s.homesOk} ok · {s.homesBanded} band · {s.homesShed} off
                    </text>
                    {/* Proportional home status bar */}
                    <rect x={x0 + 14} y={y0 + 86} width={w - 24} height={8} rx={2} fill="var(--surface-sunken)" />
                    <rect x={x0 + 14} y={y0 + 86} width={okW} height={8} fill="var(--status-ok)" />
                    <rect x={x0 + 14 + okW} y={y0 + 86} width={bandW} height={8} fill="var(--status-warn)" />
                    <rect x={x0 + 14 + okW + bandW} y={y0 + 86} width={shedW} height={8} fill="var(--status-alarm)" />
                    <text x={x0 + 14} y={y0 + 106} fontSize={10} fill="var(--ink-faint)">
                      {s.spec.homes} homes · {s.spec.loraNodes} LoRa relays
                    </text>
                  </g>
                );
              })}

              {/* Legend */}
              <g transform="translate(32 438)" fontSize={11} fill="var(--ink-muted)">
                <rect x={0} y={0} width={10} height={10} rx={2} fill="var(--status-ok)" />
                <text x={15} y={9}>Full supply</text>
                <rect x={95} y={0} width={10} height={10} rx={2} fill="var(--status-warn)" />
                <text x={110} y={9}>Essential band (500–1000 W)</text>
                <rect x={285} y={0} width={10} height={10} rx={2} fill="var(--status-alarm)" />
                <text x={300} y={9}>Disconnected (shed)</text>
                <text x={450} y={9}>Click any transformer card to inspect its telemetry.</text>
              </g>
            </svg>
          </div>
        </Panel>

        <Panel title={`Inspector · ${selected.spec.id}`}
          actions={<StatusBadge status={badgeStatus(selected.status)} label={selected.status} />}>
          <div className="flex flex-col gap-4 p-4">
            <div>
              <p className="font-semibold text-ink">{selected.spec.ward}</p>
              <p className="text-sm text-muted">{selected.spec.feeder} · {selected.spec.segment}</p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Reading label="DT loading" value={fmt.int(selected.loadingPct)} unit="%" status={badgeStatus(selected.status)} />
              <Reading label="Tail voltage" value={fmt.int(selected.tailVoltageV)} unit="V"
                status={selected.tailVoltageV < 216.2 ? "warn" : "ok"} />
              <Reading label="Net DT load" value={fmt.num1(selected.netKw)} unit="kW"
                delta={`Demand ${fmt.num1(selected.demandKw)} · PV ${fmt.num1(selected.pvKw)}`} />
              <Reading label="BESS SoC" value={selected.spec.bessKwh > 0 ? fmt.int(selected.bessSocPct) : "0"} unit="%"
                delta={selected.spec.bessKwh > 0 ? `${fmt.num1(selected.bessKw)} kW` : "No community BESS"} />
              <Reading label="LoRa P2P assist" value={fmt.num1(selected.loraKw)} unit="kW"
                delta={`${selected.spec.loraNodes} nodes (≥70% floor)`} />
              <Reading label="Band ceiling" value={selected.bandW ? `${selected.bandW}` : "None"} unit={selected.bandW ? "W" : ""}
                delta={`${selected.homesBanded} banded · ${selected.homesShed} off`} />
            </div>
            {selected.spec.drillable ? (
              <Button variant="primary" onClick={() => { setDtId(selected.spec.id); nav("/overview"); }}>
                Open {selected.spec.id} Single-Line Diagram
              </Button>
            ) : (
              <p className="text-xs text-muted">
                Full 96-block replay and Single-Line Diagram drill-down are available for DT-0423 and DT-0817.
              </p>
            )}
          </div>
        </Panel>
      </div>

      <Panel title={`All transformers at ${blockTime(block)} IST`}>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-rule text-xs text-muted">
                <th className="px-4 py-2.5">DT</th>
                <th className="px-4 py-2.5">Ward</th>
                <th className="px-4 py-2.5 text-right">Net load</th>
                <th className="px-4 py-2.5 text-right">Loading</th>
                <th className="px-4 py-2.5 text-right">Voltage</th>
                <th className="px-4 py-2.5 text-right">BESS SoC</th>
                <th className="px-4 py-2.5 text-right">Full / Band / Off</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--rule)]">
              {snap.map((s) => (
                <tr key={s.spec.id} onClick={() => setSelectedId(s.spec.id)}
                  className="cursor-pointer hover:bg-sunken/50">
                  <td className="px-4 py-2.5 font-semibold">{s.spec.id}</td>
                  <td className="px-4 py-2.5 text-muted">{s.spec.ward}</td>
                  <td className="num px-4 py-2.5 text-right">{fmt.num1(s.netKw)} kW</td>
                  <td className="num px-4 py-2.5 text-right">{Math.round(s.loadingPct)}%</td>
                  <td className="num px-4 py-2.5 text-right">{Math.round(s.tailVoltageV)} V</td>
                  <td className="num px-4 py-2.5 text-right">{s.spec.bessKwh > 0 ? `${Math.round(s.bessSocPct)}%` : "—"}</td>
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
