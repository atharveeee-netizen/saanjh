import {
  Activity, ArrowRight, BatteryCharging, Cpu, Gauge, Info, MapPin, MessageSquare, Moon,
  Phone, Radio, ShieldCheck, Sliders, Smartphone, Sun, Workflow, Zap,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useFinale, useMeta } from "../data/hooks";
import { fmt, fmtDate } from "../design/format";
import { LiveLabel, SimulatedNote } from "../design/LiveTag";
import { Button, IconButton, SegmentedControl, cx } from "../design/primitives";
import { costFigures, DemoStep, HOME_DTS, lakh1, pct1, regimeFigures, RegimeFigures } from "./homeFigures";

function readTheme(): "light" | "dark" {
  const attr = document.documentElement.getAttribute("data-theme");
  if (attr === "dark" || attr === "light") return attr;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** In-page section links: HashRouter owns the URL hash, so scroll in code instead of href="#id". */
function scrollToSection(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  el.focus({ preventScroll: true });
}

function GridHeroSchematic({ fig }: { fig: RegimeFigures | null }) {
  const [mode, setMode] = useState<"saanjh" | "baseline">("saanjh");
  const isSaanjh = mode === "saanjh";

  const feeders = [
    { id: "LT-1", x: 110, label: "64 homes", saanjhStatus: "BANDED", baseStatus: "SHED" },
    { id: "LT-2", x: 220, label: "62 homes", saanjhStatus: "BANDED", baseStatus: "OK" },
    { id: "LT-3", x: 330, label: "64 homes", saanjhStatus: "OK", baseStatus: "SHED" },
    { id: "LT-4", x: 440, label: "60 homes", saanjhStatus: "BANDED", baseStatus: "OK" },
  ];

  return (
    <div className="min-w-0 rounded-panel border border-rule bg-raised shadow-float" data-testid="home-schematic">
      <div className="flex flex-col gap-2 border-b border-rule px-4 py-3">
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
          <LiveLabel>Interactive schematic · 19:30 IST</LiveLabel>
          <SimulatedNote />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-semibold text-ink">100 kVA transformer · evening shortfall, 28% DT-level cut</p>
          <SegmentedControl label="Compare grid mode" value={mode} onValueChange={(v) => setMode(v as "saanjh" | "baseline")}
            options={[{ value: "saanjh", label: "With SAANJH" }, { value: "baseline", label: "Today (Shedding)" }]} />
        </div>
      </div>

      <div className="p-4">
        <svg viewBox="0 0 540 310" className="block h-auto w-full" role="img"
          aria-label={isSaanjh
            ? "Single-line diagram with SAANJH: the battery discharges and three LT feeders run on the essential band; no feeder is switched off."
            : "Single-line diagram today: LT-1 and LT-3 are switched off in rotation; LT-2 and LT-4 keep full supply."}>
          <defs>
            <pattern id="home-cad-grid" width="24" height="24" patternUnits="userSpaceOnUse">
              <path d="M 24 0 L 0 0 0 24" fill="none" stroke="var(--rule)" strokeWidth="0.5" opacity="0.4" />
            </pattern>
          </defs>
          <rect width="540" height="310" fill="url(#home-cad-grid)" rx="4" />

          <line x1="270" y1="12" x2="270" y2="62" stroke="var(--ink)" strokeWidth="2.5" />
          <line x1="270" y1="12" x2="270" y2="62" stroke={isSaanjh ? "var(--status-ok)" : "var(--status-warn)"} strokeWidth="2.5" className="grid-flow-line" />
          <rect x="150" y="14" width="240" height="24" rx="3" fill="var(--surface-raised)" stroke="var(--rule)" />
          <text x="270" y="30" textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--ink)">11 kV feeder kept on · DT capped at 68 kW</text>

          <circle cx="270" cy="76" r="14" fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth="2" />
          <circle cx="270" cy="96" r="14" fill="var(--surface-raised)" stroke="var(--ink)" strokeWidth="2" />
          <text x="296" y="84" fontSize="12" fontWeight="600" fill="var(--ink)">100 kVA DT</text>
          <text x="296" y="99" fontSize="11" fill="var(--ink-muted)">{isSaanjh ? "Within its cap" : "Feeders rotated off"}</text>

          <line x1="88" y1="132" x2="270" y2="132" stroke="var(--rule)" strokeWidth="2" />
          {isSaanjh && <line x1="88" y1="132" x2="270" y2="132" stroke="var(--series-battery)" strokeWidth="2.5" className="grid-flow-line" />}
          <rect x="16" y="106" width="118" height="52" rx="4" fill="var(--surface-raised)"
            stroke={isSaanjh ? "var(--series-battery)" : "var(--rule)"} strokeWidth={isSaanjh ? 1.8 : 1} />
          <text x="26" y="125" fontSize="11" fontWeight="600" fill="var(--ink)">Community battery</text>
          <text x="26" y="140" fontSize="10" fill="var(--ink-muted)">{isSaanjh ? "Discharging 28 kW" : "Not installed"}</text>
          <text x="26" y="152" fontSize="10" fill="var(--ink-muted)">100 kWh / 40 kW LFP</text>

          <line x1="270" y1="132" x2="452" y2="132" stroke="var(--rule)" strokeWidth="1.5" strokeDasharray="4 3" />
          <rect x="404" y="106" width="120" height="52" rx="4" fill="var(--surface-raised)"
            stroke={isSaanjh ? "var(--accent)" : "var(--rule)"} strokeWidth={isSaanjh ? 1.8 : 1} />
          <text x="414" y="125" fontSize="11" fontWeight="600" fill="var(--ink)">LoRa 865 MHz</text>
          <text x="414" y="140" fontSize="10" fill="var(--ink-muted)">{isSaanjh ? "Inverters above 70%" : "No coordination"}</text>
          <text x="414" y="152" fontSize="10" fill="var(--ink-muted)">share spare energy</text>

          <line x1="270" y1="110" x2="270" y2="174" stroke="var(--ink)" strokeWidth="2.5" />
          <line x1="72" y1="174" x2="478" y2="174" stroke="var(--ink)" strokeWidth="4" />
          <text x="484" y="178" fontSize="10" fontWeight="600" fill="var(--ink-muted)">415 V</text>

          {feeders.map((f) => {
            const st = isSaanjh ? f.saanjhStatus : f.baseStatus;
            const col = st === "SHED" ? "var(--status-alarm)" : st === "BANDED" ? "var(--status-warn)" : "var(--status-ok)";
            const energized = st !== "SHED";
            return (
              <g key={f.id}>
                <line x1={f.x} y1="174" x2={f.x} y2="216" stroke={energized ? "var(--ink)" : "var(--status-alarm)"} strokeWidth="2" />
                {energized && <line x1={f.x} y1="174" x2={f.x} y2="216" stroke={col} strokeWidth="2" className="grid-flow-line" />}
                <rect x={f.x - 7} y="186" width="14" height="14" rx="2" fill="var(--surface-raised)" stroke={col} strokeWidth="2" />
                {!energized && <path d={`M${f.x - 4} 189 l8 8 m0 -8 l-8 8`} stroke="var(--status-alarm)" strokeWidth="1.5" />}
                <rect x={f.x - 48} y="216" width="96" height="68" rx="4" fill="var(--surface-raised)" stroke={col} strokeWidth="1.6" />
                <rect x={f.x - 48} y="216" width="96" height="4" rx="2" fill={col} />
                <text x={f.x} y="236" textAnchor="middle" fontSize="12" fontWeight="600" fill="var(--ink)">{f.id}</text>
                <text x={f.x} y="250" textAnchor="middle" fontSize="10" fill="var(--ink-muted)">{f.label}</text>
                <text x={f.x} y="270" textAnchor="middle" fontSize="10" fontWeight="600" fill={col}>
                  {st === "SHED" ? "0 V · SWITCHED OFF" : st === "BANDED" ? "500 W BAND ON" : "FULL SUPPLY"}
                </text>
              </g>
            );
          })}
        </svg>

        <div className={cx("mt-3 flex flex-wrap items-center justify-between gap-2 rounded-ctl border px-3 py-2 text-xs text-ink",
          isSaanjh ? "border-[var(--status-ok)]/40 bg-[var(--status-ok)]/10" : "border-[var(--status-alarm)]/40 bg-[var(--status-alarm)]/10")}>
          <span>
            {isSaanjh
              ? "No LT feeder is switched off: homes over the band are capped to 500 W, so lights, fans, fridge and phone charging stay on."
              : "128 homes on LT-1 and LT-3 lose all power while their feeders are rotated off."}
          </span>
          <span className="num font-semibold" data-testid="schematic-availability">
            {pct1(isSaanjh ? fig?.saanjh : fig?.baseline)} essential supply, simulated year
          </span>
        </div>
        <p className="mt-2 text-xs text-muted">
          Both views assume the DISCOM keeps the 11 kV feeder on and trims supply per transformer. If the 11 kV feeder is
          opened, the whole transformer is dead in both views and the gain is 0.
        </p>
      </div>
    </div>
  );
}

const PILLARS = [
  {
    num: "01", title: "Smart-meter essential bands", Icon: Sliders,
    summary: "Caps homes at 1000 W, then 750 W, then 500 W during an evening shortfall instead of switching LT feeders off.",
    detail: "Lights, fans, a fridge and phone charging fit inside 500 W; heavy appliances wait. The band's value is equity: every home stays partly on.",
  },
  {
    num: "02", title: "Shared community battery", Icon: BatteryCharging,
    summary: "A 100 kWh / 40 kW LFP battery at the transformer charges at midday and covers the evening cut.",
    detail: "In the simulation the battery supplies most of the energy that keeps homes on.",
  },
  {
    num: "03", title: "LoRa 865 MHz inverter sharing", Icon: Radio,
    summary: "Borrows spare energy from home inverters only above a firmware-enforced 70% reserve on estimated state of charge.",
    detail: "Relays fail to grid supply. Homeowners can opt out on the node, by SMS STOP or from the USSD menu.",
  },
  {
    num: "04", title: "Probabilistic forecast", Icon: Cpu,
    summary: "P10 / P50 / P90 evening-deficit forecasts set the battery reserve ahead of a shortfall.",
    detail: "Planned interfaces: an OpenADR 2.0b message mapping exists; DISCOM ADMS reporting and DFPO aggregation are not built (UP has no DFPO obligation).",
  },
];

const DESTINATIONS = [
  { to: "/", title: "Operator console", desc: "Single-line diagram, 24-hour replay of a simulated day, P10–P90 forecasts and named plan approval.", Icon: Gauge, tag: "Control room" },
  { to: "/city", title: "City Grid (illustrative model)", desc: "3 feeders, 6 transformers, synthetic layout: LT-feeder rotation against SAANJH, and what happens when the 11 kV feeder opens.", Icon: MapPin, tag: "City scale" },
  { to: "/portfolio", title: "Portfolio", desc: "Sub-division transformer risk ranking. DFPO aggregation is a planned interface.", Icon: Activity, tag: "Utility" },
  { to: "/what-if", title: "What-if energy balance", desc: "Change transformer size, battery capacity and inverter adoption and see a first-order energy balance.", Icon: Zap, tag: "Calculator" },
  { to: "/operator", title: "Field operator app", desc: "360 px phone workflow for local SHG operators: enrolment, consent and payouts, with a queue that keeps actions taken offline.", Icon: Smartphone, tag: "Field" },
  { to: "/household/ussd", title: "USSD menu and SMS", desc: "Feature-phone USSD menu and Hindi, Marathi and English SMS alerts with STOP opt-out. Short code not yet assigned.", Icon: Phone, tag: "Households" },
];

const SECTIONS = [["problem", "Problem"], ["solution", "Solution"], ["impact", "Impact"], ["platform", "Platform"]] as const;

const demoLink = (s: DemoStep) => `/?dt=${s.dt}&date=${s.date}&t=${s.open_at}`;

/** Three stops for a short demo: an evening that works, one that does not fully, and today's practice. */
function GuidedDemo({ calm, hard }: { calm: DemoStep; hard: DemoStep }) {
  const steps = [
    { to: demoLink(calm), title: "An evening the battery covers", when: `${fmtDate(calm.date)}, ${calm.start} to ${calm.end}`,
      text: `Today's rotation keeps up to ${calm.baseline_homes_off} homes off at a time. With SAANJH the battery carries the gap and ${calm.homes_off === 0 ? "no home is switched off" : `${calm.homes_off} homes are switched off`}.` },
    { to: demoLink(hard), title: "An evening it only softens", when: `${fmtDate(hard.date)}, ${hard.start} to ${hard.end}`,
      text: `A deep, long shortfall drains the battery. On average ${hard.homes_off_avg} homes are off, against ${hard.baseline_homes_off_avg} today, and at the worst moment ${hard.homes_off} are. Some smart meters trip too.` },
    { to: "/city", title: "When the 11 kV feeder opens", when: "City Grid, feeder-open scenario",
      text: "Today's usual practice. The battery must lock out, so SAANJH as submitted adds nothing here." },
  ];
  return (
    <section aria-labelledby="demo-h" className="border-b border-rule" data-testid="guided-demo">
      <div className="mx-auto max-w-7xl px-4 py-8 lg:px-8">
        <h2 id="demo-h" className="text-lg font-semibold text-ink">See it in three steps</h2>
        <p className="text-sm text-muted">Simulated days, chosen to show where SAANJH works and where it does not.</p>
        <ol className="mt-4 grid gap-4 md:grid-cols-3">
          {steps.map((s, i) => (
            <li key={s.to}>
              <Link to={s.to} className="flex h-full flex-col gap-1.5 rounded-panel border border-rule bg-raised p-5 no-underline transition-colors hover:border-accent">
                <span className="text-xs font-semibold text-muted">{i + 1}. {s.when}</span>
                <span className="text-base font-semibold text-ink">{s.title}</span>
                <span className="text-sm text-muted">{s.text}</span>
              </Link>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

export default function HomePage() {
  const nav = useNavigate();
  const [theme, setTheme] = useState(readTheme);
  const meta = useMeta();
  const peri = regimeFigures(meta.data, HOME_DTS.periUrban);
  const mixed = regimeFigures(meta.data, HOME_DTS.mixedUrban);
  const cost = costFigures(meta.data);
  const finale = useFinale().data;

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("saanjh.theme", next); } catch { /* ignore */ }
    setTheme(next);
  };

  return (
    <div className="min-h-screen bg-surface text-ink">
      <header className="sticky top-0 z-30 border-b border-rule bg-raised">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-4 py-3 lg:px-8">
          <Link to="/home" className="flex min-w-0 items-center gap-2.5 font-semibold text-ink no-underline">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-ctl bg-accent text-accent-ink">
              <Gauge size={18} aria-hidden />
            </span>
            <span className="text-base">SAANJH</span>
            <span className="hidden rounded-ctl border border-rule bg-sunken px-2 py-0.5 text-xs font-normal text-muted lg:inline-block">
              Neighbourhood flexibility network
            </span>
          </Link>

          <nav aria-label="On this page" className="hidden items-center gap-5 text-sm text-muted md:flex">
            {SECTIONS.map(([id, label]) => (
              <button key={id} type="button" onClick={() => scrollToSection(id)} className="hover:text-ink">{label}</button>
            ))}
          </nav>

          <div className="flex shrink-0 items-center gap-2">
            <IconButton label={theme === "dark" ? "Switch to day theme" : "Switch to night-shift theme"} onClick={toggleTheme}>
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </IconButton>
            <Button variant="secondary" size="sm" className="hidden whitespace-nowrap sm:inline-flex" onClick={() => nav("/city")}>City Grid</Button>
            <Button variant="primary" size="sm" className="whitespace-nowrap" onClick={() => nav("/")}>
              Open console <ArrowRight size={14} aria-hidden className="inline" />
            </Button>
          </div>
        </div>
      </header>

      <main id="main">
        <section className="relative overflow-hidden border-b border-rule">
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

          <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-10 lg:grid-cols-[1.05fr_1fr] lg:px-8 lg:py-16">
            <div className="flex min-w-0 flex-col gap-5">
              <div className="inline-flex w-fit items-center gap-2 rounded-ctl border border-rule bg-raised px-3 py-1 text-xs font-semibold text-muted">
                <Zap size={13} className="shrink-0 text-ok" aria-hidden />
                Schneider Electric Yuva Yodha 2026 · Grid reliability and renewable intermittency
              </div>

              <h1 className="text-xl font-semibold leading-tight text-ink lg:text-2xl">
                Keep every home&apos;s essentials on when the evening grid runs short.
              </h1>

              <p className="max-w-xl text-md leading-relaxed text-muted">
                Solar output falls just as evening demand peaks. When supply then runs short, DISCOMs switch feeders off in
                rotation and every home on them goes dark.
                If the DISCOM instead keeps the 11 kV feeder on and trims supply per transformer,{" "}
                <strong className="font-semibold text-ink">SAANJH</strong> uses smart-meter essential bands, a shared
                community battery and LoRa inverter sharing to keep lights, fans, fridges and phone charging running.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button variant="primary" size="md" className="whitespace-nowrap" onClick={() => nav("/")}>
                  Launch operator console <ArrowRight size={16} aria-hidden className="inline" />
                </Button>
                <Button variant="secondary" size="md" className="whitespace-nowrap" onClick={() => nav("/city")}>
                  Explore the City Grid
                </Button>
              </div>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-1 text-sm text-muted">
                <Link to="/what-if" className="inline-flex items-center gap-1.5 hover:text-ink"><Sliders size={14} aria-hidden /> What-if calculator</Link>
                <Link to="/operator" className="inline-flex items-center gap-1.5 hover:text-ink"><Smartphone size={14} aria-hidden /> Field operator app</Link>
                <Link to="/household/ussd" className="inline-flex items-center gap-1.5 hover:text-ink"><Phone size={14} aria-hidden /> USSD menu</Link>
                <Link to="/household/messages" className="inline-flex items-center gap-1.5 hover:text-ink"><MessageSquare size={14} aria-hidden /> SMS in three languages</Link>
              </div>
            </div>

            <GridHeroSchematic fig={peri} />
          </div>
        </section>

        {finale && <GuidedDemo calm={finale.demo.calm} hard={finale.demo.hard} />}

        <section id="impact" tabIndex={-1} aria-labelledby="impact-h" className="border-b border-rule bg-raised outline-none">
          <div className="mx-auto max-w-7xl px-4 py-8 lg:px-8">
            <h2 id="impact-h" className="sr-only">Impact, simulated</h2>
            <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
              <div className="flex flex-col gap-1">
                <span className="text-xs font-semibold text-muted">Peri-urban DT ({HOME_DTS.periUrban})</span>
                <span className="num text-xl font-semibold text-ink" data-testid="fig-peri">{pct1(peri?.baseline)} → {pct1(peri?.saanjh)}</span>
                <span className="text-sm text-muted">Essential supply kept in shortfall windows</span>
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-xs font-semibold text-muted">Mixed urban DT ({HOME_DTS.mixedUrban})</span>
                <span className="num text-xl font-semibold text-ink" data-testid="fig-mixed">{pct1(mixed?.baseline)} → {pct1(mixed?.saanjh)}</span>
                <span className="text-sm text-muted">Essential supply kept in shortfall windows</span>
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-xs font-semibold text-muted">Full outage per home, peri-urban</span>
                <span className="num text-xl font-semibold text-ink" data-testid="fig-outage">
                  {fmt.num1(peri?.baselineOutageH)} → {fmt.num1(peri?.saanjhOutageH)} h
                </span>
                <span className="text-sm text-muted">Hours per home per year, today&apos;s LT-feeder rotation against SAANJH</span>
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-xs font-semibold text-muted">Inverter reserve floor</span>
                <span className="num text-xl font-semibold text-ink">70% SoC</span>
                <span className="text-sm text-muted">0 reserve breaches in a seeded software replay</span>
              </div>
            </div>
            <div className="mt-6 flex flex-col gap-2 rounded-ctl border border-rule bg-surface px-4 py-3 text-sm text-ink" data-testid="home-precondition">
              <p className="flex items-start gap-2">
                <Info size={16} className="mt-0.5 shrink-0 text-accent" aria-hidden />
                <span>
                  These gains hold if the DISCOM keeps the 11 kV feeder on; under feeder opening the gain is 0
                  ({pct1(peri?.feederOpenBaseline)} essential supply with or without SAANJH). Simulated year on inputs calibrated
                  to real data, mean of {peri?.seeds ?? "–"} seeds.
                </span>
              </p>
              <p className="pl-6 text-muted" data-testid="home-npv">
                As a DISCOM asset it does not pay back (NPV {lakh1(peri?.noDfpoNpv)} without DFPO credit, peri-urban DT). It is a
                public-good case, judged on cost per household-hour of essential supply kept
                {cost ? `: ₹${cost.perHour.toFixed(0)} with the ${cost.capacityKwh} kWh battery (${pct1(cost.availability)} essential supply), against ₹${cost.inverterPerHour.toFixed(0)} for the same hour from a home inverter.` : "."}
              </p>
              {finale && (
                <p className="pl-6 text-muted" data-testid="home-islanding">
                  <b className="font-semibold text-ink">Studied after the submission:</b> if the transformer may run as an island on
                  a {finale.islanding.battery} battery while the 11 kV feeder is open, simulated essential supply rises
                  from {pct1(finale.islanding.peri_locked_out)} to {pct1(finale.islanding.peri_island)} (peri-urban) and
                  from {pct1(finale.islanding.mixed_locked_out)} to {pct1(finale.islanding.mixed_island)} (mixed urban), mean
                  of {finale.islanding.seeds} seeds. It needs a protection study and DISCOM approval, and has not been built.
                </p>
              )}
            </div>
          </div>
        </section>

        <section id="problem" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-12 outline-none lg:px-8">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-panel border border-rule bg-raised p-6">
              <p className="text-xs font-semibold text-alarm">The grid problem</p>
              <h2 className="mt-1 text-lg font-semibold text-ink">Rotational load shedding hits every home on a feeder</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                During evening shortfalls (18:00–22:00 IST) the usual lever is to open an 11 kV feeder or switch LT feeders off in
                rotation. Homes without backup lose lights, fans and refrigeration for hours, while some homes have idle
                inverter batteries and midday rooftop solar goes uncoordinated.
              </p>
            </div>
            <div className="rounded-panel border border-rule bg-raised p-6">
              <p className="text-xs font-semibold text-ok">The SAANJH approach</p>
              <h2 className="mt-1 text-lg font-semibold text-ink">Essential bands at the transformer, with the feeder kept on</h2>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                SAANJH needs a change in DISCOM procedure: cap supply per transformer instead of opening the 11 kV feeder, which
                takes a SERC pilot order. A gateway at the 100 kVA DT then coordinates RDSS smart meters, a shared LFP battery and
                RAK4631 LoRa relays, so every consenting home keeps essential power inside a 500–1000 W band. Relays fail to grid supply.
              </p>
            </div>
          </div>
        </section>

        <section id="solution" tabIndex={-1} aria-labelledby="solution-h" className="mx-auto max-w-7xl px-4 pb-12 outline-none lg:px-8">
          <div className="mb-6">
            <h2 id="solution-h" className="text-lg font-semibold text-ink">How the four layers work together</h2>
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

        <section id="platform" tabIndex={-1} aria-labelledby="platform-h" className="border-t border-rule bg-raised py-12 outline-none">
          <div className="mx-auto max-w-7xl px-4 lg:px-8">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 id="platform-h" className="text-lg font-semibold text-ink">Explore the SAANJH platform</h2>
                <p className="text-sm text-muted">The operator console, the City Grid, and the field and household screens.</p>
              </div>
              <Link to="/design/service-blueprint" className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent hover:underline">
                <Workflow size={15} aria-hidden /> View the service blueprint
              </Link>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {DESTINATIONS.map(({ to, title, desc, Icon, tag }) => (
                <Link key={to} to={to}
                  className="group flex flex-col gap-2 rounded-panel border border-rule bg-surface p-5 no-underline transition-colors hover:border-accent hover:bg-raised">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-2 text-xs font-semibold text-muted">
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
      </main>

      <footer className="border-t border-rule bg-surface px-4 py-6 text-xs text-muted lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <span className="inline-flex items-start gap-1.5">
            <ShieldCheck size={14} className="mt-0.5 shrink-0 text-ok" aria-hidden />
            All results are simulated on inputs calibrated to NASA POWER, Prayas eMARC and ESMI data. Hardware so far: a wired
            sensor kit around the RAK4631 node. No hardware result is claimed.
          </span>
          <div className="flex items-center gap-4">
            <Link to="/design" className="hover:text-ink">Design system</Link>
            <Link to="/design/service-blueprint" className="hover:text-ink">Service blueprint</Link>
            <Link to="/" className="font-semibold text-accent hover:underline">Operator console</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
