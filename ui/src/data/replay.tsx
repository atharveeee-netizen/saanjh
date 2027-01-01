import { useQuery } from "@tanstack/react-query";
import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, Day, DayInfo, DT } from "./api";
import { useActionsSync } from "./hooks";

interface Replay {
  dts: DT[];
  dt: DT | null;
  setDtId: (id: string) => void;
  days: DayInfo[];
  date: string | null;
  setDate: (d: string) => void;
  block: number;
  setBlock: (b: number) => void;
  playing: boolean;
  setPlaying: (p: boolean) => void;
  day: Day | undefined;
  dayLoading: boolean;
  dayError: Error | null;
  staleMeter: boolean;
  setStaleMeter: (s: boolean) => void;
}

const Ctx = createContext<Replay | null>(null);
export const useReplay = () => {
  const c = useContext(Ctx);
  if (!c) throw new Error("useReplay outside ReplayProvider");
  return c;
};

/** Pages that show one transformer: their URL carries it (`#/events?dt=DT-0187`), so a shared link opens that DT. */
export const DT_SCOPED_PATHS = ["/", "/events", "/forecast", "/households", "/reports"];
export const isDtScoped = (pathname: string) => DT_SCOPED_PATHS.includes(pathname.replace(/\/+$/, "") || "/");
/** `search` with dt set to `id` (other parameters kept). */
export function withDtParam(search: string, id: string) {
  const p = new URLSearchParams(search);
  p.set("dt", id);
  return `?${p.toString()}`;
}

/**
 * A demo link can also name the day and time: `#/?dt=DT-0423&date=2023-07-21&t=18:45`. Both are applied
 * once and then dropped from the URL, because moving the replay slider would make them wrong.
 */
export function replayLinkTarget(search: string): { date: string | null; block: number | null } {
  const p = new URLSearchParams(search);
  const m = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(p.get("t") ?? "");
  return { date: p.get("date"), block: m ? Number(m[1]) * 4 + Math.floor(Number(m[2]) / 15) : null };
}

function readPref(key: string) {
  try { return localStorage.getItem(key); } catch { return null; }
}
function writePref(key: string, v: string) {
  try { localStorage.setItem(key, v); } catch { /* ignore */ }
}

export function ReplayProvider({ children }: { children: React.ReactNode }) {
  useActionsSync();
  const dtsQ = useQuery({ queryKey: ["dts"], queryFn: api.dts });
  const loc = useLocation();
  const navigate = useNavigate();
  const urlDt = new URLSearchParams(loc.search).get("dt");
  const [dtId, setDtIdState] = useState<string | null>(() => urlDt ?? readPref("saanjh.dt"));
  const dts = dtsQ.data ?? [];
  const dt = dts.find((d) => d.id === dtId) ?? dts[0] ?? null;
  const [date, setDateState] = useState<string | null>(null);
  const [block, setBlock] = useState<number | null>(null);
  const selectDt = (id: string) => { setDtIdState(id); writePref("saanjh.dt", id); setDateState(null); setBlock(null); };
  // A link (or back/forward) names a transformer: select it.
  const urlKnown = !!urlDt && dts.some((d) => d.id === urlDt);
  useEffect(() => { if (urlKnown && urlDt !== dtId) selectDt(urlDt!); }, [urlKnown, urlDt]); // eslint-disable-line react-hooks/exhaustive-deps
  // A DT-scoped page without a (valid) ?dt= gets the current one, so its URL can be shared as is.
  useEffect(() => {
    if (!dt || !isDtScoped(loc.pathname) || urlDt === dt.id || urlKnown) return;
    navigate({ pathname: loc.pathname, search: withDtParam(loc.search, dt.id) }, { replace: true });
  }, [dt, loc.pathname, loc.search, urlDt, urlKnown, navigate]);
  const daysQ = useQuery({ queryKey: ["days", dt?.id], queryFn: () => api.days(dt!.id), enabled: !!dt });
  const days = daysQ.data ?? [];
  // A demo link names a day and time: apply them once this transformer's days are known, then clean the URL.
  useEffect(() => {
    const link = replayLinkTarget(loc.search);
    const p = new URLSearchParams(loc.search);
    if ((!p.has("date") && !p.has("t")) || !days.length || !dt || (urlKnown && urlDt !== dt.id)) return;
    if (link.date && days.some((d) => d.date === link.date)) setDateState(link.date);
    if (link.block != null) setBlock(link.block);
    p.delete("date"); p.delete("t");
    navigate({ pathname: loc.pathname, search: p.toString() ? `?${p.toString()}` : "" }, { replace: true });
  }, [days, dt, loc.pathname, loc.search, urlDt, urlKnown, navigate]);
  const activeDate = date && days.some((d) => d.date === date) ? date : (days.find((d) => d.featured) ?? days[0])?.date ?? null;
  const dayQ = useQuery({ queryKey: ["day", dt?.id, activeDate], queryFn: () => api.day(dt!.id, activeDate!), enabled: !!dt && !!activeDate });
  const [playing, setPlaying] = useState(false);
  const [staleMeter, setStaleMeter] = useState(false);

  const featuredEvent = days.find((d) => d.date === activeDate)?.featured_event ?? null;
  const defaultBlock = useMemo(() => {
    const blocks = dayQ.data?.blocks ?? [];
    // Start one hour before the day's featured event (the export picks it), or the first evening event,
    // but never inside an earlier event: the "next window" panel then opens on that event.
    const b = (featuredEvent ? blocks.find((x) => x.event_id === featuredEvent) : undefined)
      ?? blocks.find((x) => x.event_id && x.t >= 68) ?? blocks.find((x) => x.event_id);
    if (!b) return 68;
    const prior = blocks.filter((x) => x.t < b.t && x.event_id && x.event_id !== b.event_id);
    const afterPrior = prior.length ? prior[prior.length - 1].t + 1 : 0;
    return Math.max(0, b.t - 4, afterPrior);
  }, [dayQ.data, featuredEvent]);
  const current = block ?? defaultBlock;

  useEffect(() => {
    if (!playing) return;
    const id = window.setInterval(() => setBlock((b) => {
      const next = (b ?? defaultBlock) + 1;
      if (next > 95) { setPlaying(false); return 95; }
      return next;
    }), 2000);
    return () => window.clearInterval(id);
  }, [playing, defaultBlock]);

  const value: Replay = {
    dts, dt,
    // Switching the DT on a DT-scoped page updates its URL too (other pages navigate with ?dt= themselves).
    setDtId: (id) => {
      selectDt(id);
      if (isDtScoped(loc.pathname) && urlDt !== id) navigate({ pathname: loc.pathname, search: withDtParam(loc.search, id) }, { replace: true });
    },
    days, date: activeDate,
    setDate: (d) => { setDateState(d); setBlock(null); },
    block: current, setBlock, playing, setPlaying,
    day: dayQ.data, dayLoading: dtsQ.isLoading || daysQ.isLoading || dayQ.isLoading,
    dayError: (dtsQ.error || daysQ.error || dayQ.error) as Error | null,
    staleMeter, setStaleMeter,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
