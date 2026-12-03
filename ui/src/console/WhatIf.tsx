import { useState } from "react";
import { Link } from "react-router-dom";
import { Panel, Reading, StatusBadge } from "../design/data";
import { fmt } from "../design/format";
import { SegmentedControl } from "../design/primitives";

const BANDS = [
  { value: "300", label: "300 W" },
  { value: "500", label: "500 W" },
  { value: "750", label: "750 W" },
  { value: "1000", label: "1,000 W" },
];

function Slider({
  id,
  label,
  value,
  min,
  max,
  step,
  unit,
  onChange,
}: {
  id: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange: (v: number) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between text-sm">
        <label htmlFor={id} className="font-semibold text-ink">{label}</label>
        <span className="num font-semibold text-accent">{value} {unit}</span>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-[var(--accent)]"
      />
      <div className="flex justify-between text-xs text-faint">
        <span>{min} {unit}</span>
        <span>{max} {unit}</span>
      </div>
    </div>
  );
}

export default function WhatIf() {
  const [homes, setHomes] = useState(250);
  const [batteryKwh, setBatteryKwh] = useState(100);
  const [inverterAdoptionPct, setInverterAdoptionPct] = useState(60);
  const [shortfallHours, setShortfallHours] = useState(2.0);
  const [bandW, setBandW] = useState(500);

  // Transparent energy-balance model (documented in docs/RELIABILITY_METRICS.md)
  const coincidence = 0.5;
  const deficitDepth = 0.35;
  const inverterOwnership = 0.09;
  const inverterUsablePerHomeKwh = 1.8 * 0.3 * 0.8; // 1.8 kWh * 30% above 70% reserve * 80% RTE
  const batteryUsableKwh = batteryKwh * 0.8 * 0.85; // 80% DoD (10-90%) * 85% RTE

  const essentialDemandKwh = homes * (bandW / 1000) * coincidence * shortfallHours;
  const shortfallGapKwh = essentialDemandKwh * deficitDepth;
  const enrolledInverters = Math.round(homes * inverterOwnership * (inverterAdoptionPct / 100));
  const inverterEnergyKwh = enrolledInverters * inverterUsablePerHomeKwh;

  const servedGapKwh = Math.min(shortfallGapKwh, batteryUsableKwh + inverterEnergyKwh);
  const unservedKwh = Math.max(0, shortfallGapKwh - servedGapKwh);
  const servedFraction = essentialDemandKwh > 0 ? Math.max(0, (essentialDemandKwh - unservedKwh) / essentialDemandKwh) : 1;
  const homesFullyServed = Math.round(homes * servedFraction);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg">What-if energy balance calculator</h1>
          <p className="text-sm text-muted">
            <StatusBadge status="warn" label="Illustrative energy balance, not a simulation result" />{" "}
            Adjust DT size, second-life storage, and inverter relay adoption to inspect first-order energy adequacy.
          </p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[360px_1fr]">
        <Panel title="Inputs">
          <div className="flex flex-col gap-5 p-4">
            <Slider id="wi-homes" label="Homes on transformer" value={homes} min={100} max={400} step={10} unit="homes" onChange={setHomes} />
            <Slider id="wi-battery" label="Community battery" value={batteryKwh} min={0} max={200} step={10} unit="kWh" onChange={setBatteryKwh} />
            <Slider id="wi-adoption" label="Inverter relay adoption" value={inverterAdoptionPct} min={0} max={100} step={5} unit="%" onChange={setInverterAdoptionPct} />
            <Slider id="wi-hours" label="Evening shortfall length" value={shortfallHours} min={1} max={6} step={0.5} unit="h" onChange={setShortfallHours} />
            <div className="flex flex-col gap-1.5">
              <span className="text-sm font-semibold text-ink">Essential band ceiling</span>
              <SegmentedControl
                label="Essential band ceiling"
                value={String(bandW)}
                onValueChange={(v) => setBandW(Number(v))}
                options={BANDS}
              />
            </div>
          </div>
        </Panel>

        <div className="flex flex-col gap-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Panel className="p-4">
              <Reading label="Essential demand" value={fmt.num1(essentialDemandKwh)} unit="kWh" delta={`${fmt.num1(shortfallGapKwh)} kWh shortfall gap (35%)`} />
            </Panel>
            <Panel className="p-4">
              <Reading label="Battery energy usable" value={fmt.num1(batteryUsableKwh)} unit="kWh" delta="80% DoD x 85% RTE" />
            </Panel>
            <Panel className="p-4">
              <Reading label="Inverter energy" value={fmt.num1(inverterEnergyKwh)} unit="kWh" delta={`${enrolledInverters} enrolled nodes (>70% reserve)`} />
            </Panel>
            <Panel className="p-4">
              <Reading
                label="Essential served fraction"
                value={fmt.frac(servedFraction)}
                status={servedFraction >= 0.95 ? "ok" : servedFraction >= 0.75 ? "warn" : "alarm"}
              />
            </Panel>
            <Panel className="p-4">
              <Reading label="Unserved energy" value={fmt.num1(unservedKwh)} unit="kWh" />
            </Panel>
            <Panel className="p-4">
              <Reading label="Homes fully served" value={`${fmt.int(homesFullyServed)} / ${fmt.int(homes)}`} unit="homes" />
            </Panel>
          </div>

          <Panel title="Formula &amp; committed evidence links">
            <div className="flex flex-col gap-3 p-4 text-sm text-muted">
              <p className="font-mono text-xs text-ink">
                E_ess = N_homes * (band_W / 1000) * 0.5 * T_shortfall<br />
                E_gap = 0.35 * E_ess<br />
                E_cb  = C_cb * 0.80 * 0.85<br />
                E_inv = round(N_homes * 0.09 * adoption) * (1.8 * 0.30 * 0.80)<br />
                Served_fraction = (E_ess - max(0, E_gap - (E_cb + E_inv))) / E_ess
              </p>
              <p>
                This simplified equation ignores 15-minute rebound, ambient thermal derating, and day-to-day weather variance.
                For 30-seed Monte Carlo outputs calibrated to NASA POWER, Prayas eMARC, and Prayas ESMI, review{" "}
                <Link to="/reports" className="text-accent hover:underline">Monthly reports</Link>,{" "}
                <Link to="/portfolio" className="text-accent hover:underline">Portfolio / DFPO view</Link>,{" "}
                and the committed bundles <code className="text-xs">simulation/results/low_income.json</code> and{" "}
                <code className="text-xs">simulation/results/reliability.json</code>.
              </p>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
