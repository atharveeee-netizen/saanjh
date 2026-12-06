import {
  Activity, ArrowRight, BatteryCharging, Cpu, Gauge, MapPin, MessageSquare, Moon,
  Phone, Radio, ShieldCheck, Sliders, Smartphone, Sun, Workflow, Zap,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button, IconButton, SegmentedControl, cx } from "../design/primitives";

function readTheme(): "light" | "dark" {
  const attr = document.documentElement.getAttribute("data-theme");
  if (attr === "dark" || attr === "light") return attr;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function GridHeroSchematic() {
  const [mode, setMode] = useState<"saanjh" | "baseline">("saanjh");
  const isSaanjh = mode === "saanjh";

  const feeders = [
    { id: "LT-1", x: 110, label: "64 homes", saanjhStatus: "BANDED", baseStatus: "SHED" },
    { id: "LT-2", x: 220, label: "62 homes", saanjhStatus: "BANDED", baseStatus: "OK" },
    { id: "LT-3", x: 330, label: "64 homes", saanjhStatus: "OK", baseStatus: "SHED" },
    { id: "LT-4", x: 440, label: "60 homes", saanjhStatus: "BANDED", baseStatus: "OK" },
  ];

  return (
    <div className="rounded-panel border border-rule bg-raised shadow-float">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-rule px-4 py-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Live Interactive Schematic · 19:30 IST</p>
          <p className="text-sm font-semibold text-ink">100 kVA Distribution Transformer · Evening -28% Deficit</p>
        </div>
        <SegmentedControl
          label="Compare grid mode"
          value={mode}
          onValueChange={(v) => setMode(v as "saanjh" | "baseline")}
          options={[
            { value: "saanjh", label: "With SAANJH" },
            { value: "baseline", label: "Today (Shedding)" },
          ]}
        />
      </div>

      <div className="p-4">
        <svg viewBox="0 0 540 310" className="block h-auto w-full" role="img"
          aria-label="Interactive electric grid line diagram comparing rotational load shedding with SAANJH">
          {/* Architectural CAD background grid */}
          <defs>
            <pattern id="home-cad-grid" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="var(--rule)" strokeWidth="0.5" opacity="0.4" />
            </pattern>
          </defs>
          <rect width="540" height="310" fill="url(#home-cad-grid)" rx="4" />

          {/* 11 kV Incomer Line */}
          <line x1="270" y1="12" x2="270" y2="62" stroke="var(--ink)" strokeWidth="2.5" />
          <line x1="270" y1="12" x2="270" y2="62" stroke={isSaanjh ? "var(--status-ok)" : "var(--status-warn)"}
            strokeWidth="2.5" className="grid-flow-line" />
          <rect x="170" y="14" width="200" height="24" rx="3" fill="var(--surface-raised)" stroke="var(--rule)" />
          <text x="270" y="30" textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--ink)">
            11 kV Feeder · 68 kW Limit (-28% Cut)
          </text>

          {/* 100 kVA Transformer symbol */}
          <circle cx="270" cy="76" r="14" fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth="2" />
          <circle cx="270" cy="96" r="14" fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth="2" />
          <text x="296" y="84" fontSize="12" fontWeight="600" fill="var(--ink)">100 kVA DT</text>
          <text x="296" y="99" fontSize="11" fill="var(--ink-muted)">
            {isSaanjh ? "227 V · Protected" : "Overloaded · Shedding"}
          </text>

          {/* Community BESS Branch (Left) */}
          <line x1="88" y1="132" x2="270" y2="132" stroke="var(--rule)" strokeWidth="2" />
          {isSaanjh && (
            <line x1="88" y1="132" x2="270" y2="132" stroke="var(--series-battery)" strokeWidth="2.5" className="grid-flow-line" />
          )}
          <rect x="16" y="106" width="118" height="52" rx="4" fill="var(--surface-raised)"
            stroke={isSaanjh ? "var(--series-battery)" : "var(--rule)"} strokeWidth={isSaanjh ? 1.8 : 1} />
          <text x="26" y="125" fontSize="11" fontWeight="600" fill="var(--ink)">Community BESS</text>
          <text x="26" y="140" fontSize="10" fill={isSaanjh ? "var(--series-battery)" : "var(--ink-faint)"}>
            {isSaanjh ? "Discharging 28 kW" : "Not installed"}
          </text>
          <text x="26" y="152" fontSize="10" fill="var(--ink-muted)">100 kWh / 40 kW LFP</text>

          {/* LoRa P2P Gateway Branch (Right) */}
          <line x1="270" y1="132" x2="452" y2="132" stroke="var(--rule)" strokeWidth="1.5" strokeDasharray="4 3" />
          <rect x="404" y="106" width="120" height="52" rx="4" fill="var(--surface-raised)"
            stroke={isSaanjh ? "var(--accent)" : "var(--rule)"} strokeWidth={isSaanjh ? 1.8 : 1} />
          <text x="414" y="125" fontSize="11" fontWeight="600" fill="var(--ink)">LoRa 865 MHz</text>
          <text x="414" y="140" fontSize="10" fill={isSaanjh ? "var(--accent)" : "var(--ink-faint)"}>
            {isSaanjh ? "Inverters ≥70% SoC" : "No coordination"}
          </text>
          <text x="414" y="152" fontSize="10" fill="var(--ink-muted)">+8.5 kW P2P assist</text>

          {/* 415 V LT Busbar */}
          <line x1="270" y1="110" x2="270" y2="174" stroke="var(--ink)" strokeWidth="2.5" />
          <line x1="72" y1="174" x2="478" y2="174" stroke="var(--ink)" strokeWidth="4" />
          <text x="484" y="178" fontSize="10" fontWeight="600" fill="var(--ink-muted)">415 V</text>

          {/* 4 LT Feeders & Ward Blocks */}
          {feeders.map((f) => {
            const st = isSaanjh ? f.saanjhStatus : f.baseStatus;
            const col = st === "SHED" ? "var(--status-alarm)" : st === "BANDED" ? "var(--status-warn)" : "var(--status-ok)";
            const energized = st !== "SHED";
            return (
              <g key={f.id}>
                <line x1={f.x} y1="174" x2={f.x} y2="216" stroke={energized ? "var(--ink)" : "var(--status-alarm)"} strokeWidth="2" />
                {energized && (
                  <line x1={f.x} y1="174" x2={f.x} y2="216" stroke={col} strokeWidth="2" className="grid-flow-line" />
                )}
                {/* Breaker / Smart Meter node */}
                <rect x={f.x - 7} y="186" width="14" height="14" rx="2" fill="var(--surface-raised)" stroke={col} strokeWidth="2" />
                {!energized && (
                  <path d={`M${f.x - 4} 189 l8 8 m0 -8 l-8 8`} stroke="var(--status-alarm)" strokeWidth="1.5" />
                )}
                {/* Ward Card */}
                <rect x={f.x - 48} y="216" width="96" height="68" rx="4" fill="var(--surface-raised)" stroke={col} strokeWidth="1.6" />
                <rect x={f.x - 48} y="216" width="96" height="4" rx="2" fill={col} />
                <text x={f.x} y="236" textAnchor="middle" fontSize="12" fontWeight="600" fill="var(--ink)">{f.id}</text>
                <text x={f.x} y="250" textAnchor="middle" fontSize="10" fill="var(--ink-muted)">{f.label}</text>
                <text x={f.x} y="270" textAnchor="middle" fontSize="10" fontWeight="600" fill={col}>
                  {st === "SHED" ? "0 V · BLACKOUT" : st === "BANDED" ? "500 W BAND ON" : "FULL SUPPLY"}
                </text>
              </g>
            );
          })}
        </svg>

        <div className={cx(
          "mt-3 flex flex-wrap items-center justify-between gap-2 rounded-ctl border px-3 py-2 text-xs",
          isSaanjh ? "border-[var(--status-ok)]/40 bg-[var(--status-ok)]/10 text-ink" : "border-[var(--status-alarm)]/40 bg-[var(--status-alarm)]/10 text-ink",
        )}>
          <span>
            {isSaanjh
              ? "All 250 homes keep lights, fans, fridge, and phone charging powered during the evening deficit."
              : "128 homes on LT-1 & LT-3 lose all power (0 V) under rotational feeder shedding."}
          </span>
          <span className="num font-semibold">
            {isSaanjh ? "98% essential availability" : "59% essential availability"}
          </span>
        </div>
      </div>
    </div>
  );
}

const PILLARS = [
  {
    num: "01",
    title: "RDSS Smart Meter Essential Bands",
    Icon: Sliders,
    summary: "Applies graceful power ceilings (1000 W → 750 W → 500 W) during evening deficits instead of tripping whole feeders.",
    detail: "Protects LED lights, ceiling fans, refrigerator, and phone charging inside 500 W while deferring heavy appliances.",
  },
  {
    num: "02",
    title: "Shared Second-Life Community BESS",
    Icon: BatteryCharging,
    summary: "A 100 kWh / 40 kW LFP battery at the 100 kVA distribution transformer absorbs midday solar and bridges evening peaks.",
    detail: "Delivers the majority of reliability gains for low-income peri-urban homes that cannot afford individual wall batteries.",
  },
  {
    num: "03",
    title: "LoRa 865 MHz Home Energy Sharing",
    Icon: Radio,
    summary: "Borrows spare inverter capacity strictly above a hardware-enforced 70% SoC reserve floor with fail-safe NC relays.",
    detail: "Homeowners can opt out in 1.5 s on the node, by SMS STOP, or via *123# USSD — never compromising home backup.",
  },
  {
    num: "04",
    title: "Probabilistic Forecast & OpenADR 2.0b",
    Icon: Cpu,
    summary: "P10 / P50 / P90 evening deficit forecasts schedule battery reserves ahead of shortfalls and report to DISCOM ADMS.",
    detail: "Enables verifiable Demand Flexibility Portfolio Obligation (DFPO) aggregation across sub-division transformers.",
  },
];

const DESTINATIONS = [
  {
    to: "/overview",
    title: "Operator Console (SLD & Replay)",
    desc: "Interactive single-line diagram, 24h replay, P10–P90 forecasts, and event plan approval.",
    Icon: Gauge,
    tag: "Control room",
  },
  {
    to: "/city",
    title: "City Grid Simulation (33/11 kV)",
    desc: "Sub-division 4 across 3 feeders, 6 transformers, and 1,360 homes — Baseline vs SAANJH.",
    Icon: MapPin,
    tag: "City topology",
  },
  {
    to: "/portfolio",
    title: "Portfolio & DFPO Aggregation",
    desc: "Sub-division transformer risk ranking aligned with state DFPO flexibility targets.",
    Icon: Activity,
    tag: "Utility",
  },
  {
    to: "/what-if",
    title: "What-If Energy Balance",
    desc: "Adjust DT size, community battery capacity, and inverter adoption in real time.",
    Icon: Zap,
    tag: "Calculator",
  },
  {
    to: "/operator",
    title: "Field Operator App",
    desc: "Offline-first 360 px mobile workflow for local SHG operators, consent, and payouts.",
    Icon: Smartphone,
    tag: "Field",
  },
  {
    to: "/household/ussd",
    title: "Feature-Phone *123# USSD & SMS",
    desc: "Zero-data USSD menu and Hindi/Marathi/English SMS alerts with instant STOP opt-out.",
    Icon: Phone,
    tag: "Equitable reach",
  },
];

export default function HomePage() {
  const nav = useNavigate();
  const [theme, setTheme] = useState(readTheme);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("saanjh.theme", next); } catch { /* ignore */ }
    setTheme(next);
  };

  return (
    <div className="min-h-screen bg-surface text-ink">
      {/* Sticky Top Header */}
      <header className="sticky top-0 z-30 border-b border-rule bg-raised/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5 font-semibold text-ink no-underline">
            <span className="flex h-8 w-8 items-center justify-center rounded-ctl bg-accent text-[var(--accent-ink)]">
              <Gauge size={18} aria-hidden />
            </span>
            <span className="text-base tracking-tight">SAANJH</span>
            <span className="hidden rounded-ctl border border-rule bg-sunken px-2 py-0.5 text-xs font-normal text-muted sm:inline-block">
              Neighbourhood Flexibility Network
            </span>
          </Link>

          <nav aria-label="Landing navigation" className="hidden items-center gap-6 text-sm text-muted md:flex">
            <a href="#problem" className="hover:text-ink">Problem</a>
            <a href="#solution" className="hover:text-ink">Solution</a>
            <a href="#impact" className="hover:text-ink">Impact</a>
            <a href="#platform" className="hover:text-ink">Platform</a>
          </nav>

          <div className="flex items-center gap-2">
            <IconButton label={theme === "dark" ? "Switch to day theme" : "Switch to night-shift theme"} onClick={toggleTheme}>
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </IconButton>
            <Button variant="secondary" size="sm" onClick={() => nav("/city")}>City Grid</Button>
            <Button variant="primary" size="sm" onClick={() => nav("/overview")}>
              Open Console <ArrowRight size={14} />
            </Button>
          </div>
        </div>
      </header>

      {/* Hero Section with Electric Grid Lines */}
      <section className="relative overflow-hidden border-b border-rule">
        {/* Subtle electric transmission grid background */}
        <svg className="pointer-events-none absolute inset-0 h-full w-full opacity-35" preserveAspectRatio="none" aria-hidden>
          <defs>
            <pattern id="hero-grid-lines" width="64" height="64" patternUnits="userSpaceOnUse">
              <path d="M 64 0 L 0 0 0 64" fill="none" stroke="var(--rule)" strokeWidth="0.75" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#hero-grid-lines)" />
          <path d="M 0 120 H 420 L 480 180 H 1400" fill="none" stroke="var(--accent)" strokeWidth="1.2" opacity="0.35" className="grid-flow-line" />
          <path d="M 0 420 H 620 L 680 360 H 1400" fill="none" stroke="var(--status-ok)" strokeWidth="1.2" opacity="0.3" className="grid-flow-line" />
        </svg>

        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 lg:grid-cols-[1.05fr_1fr] lg:px-8 lg:py-16">
          <div className="flex flex-col gap-5">
            <div className="inline-flex w-fit items-center gap-2 rounded-ctl border border-rule bg-raised px-3 py-1 text-xs font-semibold text-muted">
              <Zap size={13} className="text-[var(--status-ok)]" aria-hidden />
              Schneider Electric Yuva Yodha 2026 · Grid Reliability &amp; Renewable Intermittency
            </div>

            <h1 className="text-3xl font-semibold leading-tight tracking-tight text-ink sm:text-4xl lg:text-[42px] lg:leading-[1.12]">
              Keep every home&apos;s essentials on when the evening grid runs short.
            </h1>

            <p className="max-w-xl text-md leading-relaxed text-muted">
              When evening demand spikes and renewable generation drops, DISCOMs switch off entire distribution feeders in rotation — leaving every household in the dark.{" "}
              <strong className="font-semibold text-ink">SAANJH</strong> coordinates smart-meter essential bands, a shared second-life community battery, and LoRa P2P inverter sharing to keep lights, fans, refrigerators, and phone charging running.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button variant="primary" size="md" onClick={() => nav("/overview")}>
                Launch Operator Console <ArrowRight size={16} />
              </Button>
              <Button variant="secondary" size="md" onClick={() => nav("/city")}>
                Explore City Grid Simulation
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-1 text-sm text-muted">
              <Link to="/what-if" className="inline-flex items-center gap-1.5 hover:text-ink">
                <Sliders size={14} /> What-if Calculator
              </Link>
              <Link to="/operator" className="inline-flex items-center gap-1.5 hover:text-ink">
                <Smartphone size={14} /> Field Operator App
              </Link>
              <Link to="/household/ussd" className="inline-flex items-center gap-1.5 hover:text-ink">
                <Phone size={14} /> Feature-Phone *123# USSD
              </Link>
              <Link to="/household/messages" className="inline-flex items-center gap-1.5 hover:text-ink">
                <MessageSquare size={14} /> Multilingual SMS
              </Link>
            </div>
          </div>

          <GridHeroSchematic />
        </div>
      </section>

      {/* Impact Metrics Strip */}
      <section id="impact" className="border-b border-rule bg-raised">
        <div className="mx-auto grid max-w-7xl grid-cols-2 gap-6 px-4 py-8 lg:grid-cols-4 lg:px-8">
          <div className="flex flex-col gap-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Peri-urban DT (250 homes)</span>
            <span className="num text-2xl font-semibold text-ink">59% → 98%</span>
            <span className="text-sm text-muted">Essential supply kept during shortfall</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Mixed urban DT (200 homes)</span>
            <span className="num text-2xl font-semibold text-ink">62% → 100%</span>
            <span className="text-sm text-muted">Essential supply kept during shortfall</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Annual outage reduction</span>
            <span className="num text-2xl font-semibold text-ink">240 → 10.8 h</span>
            <span className="text-sm text-muted">Full disconnection per home / year</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">Hardware safety floor</span>
            <span className="num text-2xl font-semibold text-[var(--status-ok)]">70.0% SoC</span>
            <span className="text-sm text-muted">0 reserve breaches in HIL replay</span>
          </div>
        </div>
      </section>

      {/* Problem & Solution Section */}
      <section id="problem" className="mx-auto max-w-7xl px-4 py-12 lg:px-8">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-panel border border-rule bg-raised p-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-[var(--status-alarm)]">The Grid Problem</p>
            <h2 className="mt-1 text-xl font-semibold text-ink">Blunt rotational load shedding hurts everyone</h2>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              During evening peak deficits (18:00–22:00 IST), utilities have only one lever: trip entire 11 kV or LT feeders. Low-income households without backup lose lights, cooling, and refrigeration for hours, while affluent homes sit on idle inverter batteries and rooftop solar surpluses go uncoordinated.
            </p>
          </div>
          <div className="rounded-panel border border-rule bg-raised p-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-[var(--status-ok)]">The SAANJH Approach</p>
            <h2 className="mt-1 text-xl font-semibold text-ink">Graceful essential-band coordination at the transformer</h2>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Instead of 0 V blackouts, SAANJH pairs a local Raspberry Pi CM4 gateway at the 100 kVA DT with RDSS smart meters, a shared second-life LFP battery, and RAK4631 LoRa 865 MHz relays. Every home keeps essential power inside a 500–1000 W band, with full homeowner consent and a fail-safe grid-default NC relay.
            </p>
          </div>
        </div>
      </section>

      {/* 4-Pillar Architecture */}
      <section id="solution" className="mx-auto max-w-7xl px-4 pb-12 lg:px-8">
        <div className="mb-6">
          <h2 className="text-xl font-semibold text-ink">How the four-layer network works together</h2>
          <p className="text-sm text-muted">Designed for Indian peri-urban and mixed-urban distribution transformers.</p>
        </div>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {PILLARS.map(({ num, title, Icon, summary, detail }) => (
            <article key={num} className="flex flex-col gap-3 rounded-panel border border-rule bg-raised p-5">
              <div className="flex items-center justify-between">
                <span className="font-cond text-xs font-semibold text-accent">{num}</span>
                <Icon size={18} className="text-muted" aria-hidden />
              </div>
              <h3 className="text-base font-semibold text-ink">{title}</h3>
              <p className="text-sm text-ink">{summary}</p>
              <p className="mt-auto text-xs leading-relaxed text-muted">{detail}</p>
            </article>
          ))}
        </div>
      </section>

      {/* Platform Destinations */}
      <section id="platform" className="border-t border-rule bg-raised py-12">
        <div className="mx-auto max-w-7xl px-4 lg:px-8">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-ink">Explore the SAANJH platform</h2>
              <p className="text-sm text-muted">Jump directly into the operator console, city simulation, or field &amp; household interfaces.</p>
            </div>
            <Link to="/design/service-blueprint" className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent hover:underline">
              <Workflow size={15} /> View end-to-end service blueprint
            </Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {DESTINATIONS.map(({ to, title, desc, Icon, tag }) => (
              <Link key={to} to={to}
                className="group flex flex-col gap-2 rounded-panel border border-rule bg-surface p-5 no-underline transition-colors hover:border-accent hover:bg-raised">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-muted">
                    <Icon size={15} className="text-accent" aria-hidden />
                    {tag}
                  </span>
                  <ArrowRight size={15} className="text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-accent" aria-hidden />
                </div>
                <h3 className="text-base font-semibold text-ink">{title}</h3>
                <p className="text-sm text-muted">{desc}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-rule bg-surface px-4 py-6 text-xs text-muted lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck size={14} className="text-[var(--status-ok)]" aria-hidden />
            Simulated on inputs calibrated to NASA POWER, Prayas eMARC &amp; ESMI · ≤12 V DC HIL bench prototype (no mains switching).
          </span>
          <div className="flex items-center gap-4">
            <Link to="/design" className="hover:text-ink">Design system</Link>
            <Link to="/design/service-blueprint" className="hover:text-ink">Service blueprint</Link>
            <Link to="/overview" className="font-semibold text-accent hover:underline">Operator Console</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
