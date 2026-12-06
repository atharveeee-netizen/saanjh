import {
  BarChart3, CalendarClock, FileText, Gauge, Home, Info, ListOrdered, MapPin, Menu, MessageSquare, Moon,
  PanelLeftClose, PanelLeftOpen, Phone, Settings as SettingsIcon, Smartphone, Sun, Users, Workflow,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { UNNAMED_OPERATOR, useOperatorName } from "../data/hooks";
import { isDtScoped, useReplay } from "../data/replay";
import { StatusBadge } from "../design/data";
import { blockTime, fmtDate } from "../design/format";
import { Breadcrumb, cx, IconButton, Kbd, Tooltip } from "../design/primitives";

const NAV = [
  { to: "/", label: "Overview", Icon: Home, key: "o" },
  { to: "/city", label: "City Grid", Icon: MapPin, key: "c" },
  { to: "/events", label: "Events", Icon: ListOrdered, key: "e" },
  { to: "/forecast", label: "Forecast", Icon: CalendarClock, key: "f" },
  { to: "/households", label: "Households", Icon: Users, key: "h" },
  { to: "/reports", label: "Reports", Icon: FileText, key: "r" },
  { to: "/fleet", label: "Transformers", Icon: BarChart3, key: "t" },
  { to: "/portfolio", label: "Portfolio", Icon: Gauge, key: "p" },
  { to: "/what-if", label: "What-if", Icon: FileText, key: "w" },
  { to: "/settings", label: "Settings", Icon: SettingsIcon, key: "s" },
];

const COMPANION_LINKS = [
  { to: "/home", label: "About SAANJH", Icon: Info },
  { to: "/operator", label: "Operator app", Icon: Smartphone },
  { to: "/household/ussd", label: "USSD *123#", Icon: Phone },
  { to: "/household/messages", label: "SMS alerts", Icon: MessageSquare },
  { to: "/design/service-blueprint", label: "Blueprint", Icon: Workflow },
];

function readTheme(): "light" | "dark" {
  const attr = document.documentElement.getAttribute("data-theme");
  if (attr === "dark" || attr === "light") return attr;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.length ? parts.slice(0, 2).map((p) => p[0]!.toUpperCase()).join("") : "?";
}

/**
 * Meter readings arrive once per 15-minute block. In the replay the latest reading is the current block's,
 * unless delayed meter data is being simulated (then the last reading is the previous block's).
 */
function lastDataBlock(blocks: { t: number; net_kw: number | null }[], block: number, stale: boolean) {
  const upTo = stale ? block - 1 : block;
  for (let i = Math.min(upTo, blocks.length - 1); i >= 0; i--) if (blocks[i]?.net_kw != null) return blocks[i].t;
  return null;
}

function MeterAge({ block, lastBlockWithData, hasDay }: { block: number; lastBlockWithData: number | null; hasDay: boolean }) {
  if (!hasDay) return null;
  if (lastBlockWithData == null) return <StatusBadge status="stale" label="No meter data yet" />;
  // Age at the end of the current replay block, measured from the end of the block the last reading covers.
  const age = (block - lastBlockWithData) * 15;
  // Same clock as the header time next to it: the reading for the current block (HH:MM–HH:MM+15).
  if (age <= 0) return <span className="text-muted" data-testid="meter-age">Meter data current ({blockTime(block)} block)</span>;
  return <StatusBadge status="stale" label={`Meter data ${age} min old`} />;
}

export default function Shell() {
  const { dt, date, block, day, staleMeter } = useReplay();
  const operator = useOperatorName();
  const nav = useNavigate();
  const loc = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileNav, setMobileNav] = useState(false);
  const [theme, setTheme] = useState(readTheme);
  const pending = useRef<string | null>(null);
  const dtRef = useRef<string | null>(null);
  dtRef.current = dt?.id ?? null;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "Escape") { setMobileNav(false); return; }
      if (pending.current === "g") {
        const hit = NAV.find((n) => n.key === e.key);
        pending.current = null;
        if (hit) { e.preventDefault(); nav(dtRef.current && isDtScoped(hit.to) ? `${hit.to}?dt=${encodeURIComponent(dtRef.current)}` : hit.to); }
        return;
      }
      if (e.key === "g") { pending.current = "g"; window.setTimeout(() => (pending.current = null), 1200); }
      if (e.key === "/") {
        const s = document.getElementById("global-search") as HTMLInputElement | null;
        if (s) { e.preventDefault(); s.focus(); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nav]);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("saanjh.theme", next); } catch { /* ignore */ }
    setTheme(next);
  };

  const navList = (
    <div className="flex flex-col gap-2 p-2">
      <ul className="flex flex-col gap-0.5">
        {NAV.map(({ to, label, Icon, key }) => (
          <li key={to}>
            <NavLink to={dt && isDtScoped(to) ? { pathname: to, search: `?dt=${encodeURIComponent(dt.id)}` } : to} end={to === "/"} onClick={() => setMobileNav(false)}
              className={({ isActive }) => cx("flex h-9 items-center gap-3 rounded-ctl px-2.5 text-base",
                isActive ? "bg-accent-wash font-semibold text-ink" : "text-muted hover:bg-sunken hover:text-ink")}>
              <Icon size={18} aria-hidden className="shrink-0" />
              {!collapsed && <span className="flex-1">{label}</span>}
              {!collapsed && <span className="hidden xl:inline"><Kbd keys={["g", key]} /></span>}
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="border-t border-rule pt-2">
        {!collapsed && <p className="px-2.5 pb-1 text-xs font-semibold text-muted">Field and household</p>}
        <ul className="flex flex-col gap-0.5">
          {COMPANION_LINKS.map(({ to, label, Icon }) => (
            <li key={to}>
              <Link to={to} onClick={() => setMobileNav(false)} aria-label={collapsed ? label : undefined}
                className="flex h-8 items-center gap-3 rounded-ctl px-2.5 text-sm text-muted hover:bg-sunken hover:text-ink">
                <Icon size={16} aria-hidden className="shrink-0" />
                {!collapsed && <span className="flex-1 truncate">{label}</span>}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-full flex-col">
      <a href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main")?.focus(); }}
        className="sr-only z-50 rounded-ctl bg-accent px-3 py-2 text-accent-ink focus:not-sr-only focus:fixed focus:left-2 focus:top-2">Skip to main content</a>
      <header className="sticky top-0 z-30 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-rule bg-raised px-4 py-2"
        style={{ top: "env(safe-area-inset-top, 0px)" }}>
        <div className="flex items-center gap-2">
          <IconButton label="Open navigation" className="lg:hidden" onClick={() => setMobileNav((x) => !x)}><Menu size={18} /></IconButton>
          <Link to="/home" className="flex items-center gap-2 font-semibold text-ink no-underline hover:text-accent">
            <Gauge size={18} aria-hidden className="text-accent" />
            SAANJH
          </Link>
        </div>
        <div className="min-w-0 flex-1">
          {dt && <Breadcrumb items={[{ label: dt.circle }, { label: dt.division }, { label: dt.subdivision },
            { label: dt.name, onClick: loc.pathname !== "/" ? () => nav(`/?dt=${encodeURIComponent(dt.id)}`) : undefined }]} />}
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          {date && (
            <Tooltip content="Replay of a simulated day. Use the replay controls on the Overview to move through it.">
              <span className="num text-ink">{fmtDate(date)}, <b>{blockTime(block)} IST</b></span>
            </Tooltip>
          )}
          <MeterAge block={block} hasDay={!!day} lastBlockWithData={day ? lastDataBlock(day.blocks, block, staleMeter) : null} />
          <IconButton label={theme === "dark" ? "Switch to day theme" : "Switch to night-shift theme"} onClick={toggleTheme}>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </IconButton>
          <span className="hidden items-center gap-2 sm:flex">
            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-sunken text-xs font-semibold" aria-hidden>{initials(operator)}</span>
            <span className="text-muted" title={operator ? "Operator name from Settings" : UNNAMED_OPERATOR}>{operator || "Operator not set"}</span>
          </span>
        </div>
      </header>

      <div className="relative flex flex-1">
        <nav aria-label="Main" className={cx("no-print hidden shrink-0 border-r border-rule bg-raised lg:flex lg:flex-col", collapsed ? "w-14" : "w-56")}>
          {navList}
          <div className="mt-auto p-2">
            <IconButton label={collapsed ? "Expand navigation" : "Collapse navigation"} onClick={() => setCollapsed((c) => !c)}>
              {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
            </IconButton>
          </div>
        </nav>
        {mobileNav && (
          <>
            <div className="fixed inset-0 z-20 bg-black/25 lg:hidden" aria-hidden onClick={() => setMobileNav(false)} />
            <nav aria-label="Main" className="absolute inset-x-0 top-0 z-30 border-b border-rule bg-raised shadow-float lg:hidden">{navList}</nav>
          </>
        )}
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 px-4 py-4 outline-none lg:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
