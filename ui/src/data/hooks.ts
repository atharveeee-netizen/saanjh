import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useSyncExternalStore } from "react";
import { fmtDate, blockTime } from "../design/format";
import { ActionKind, api, DEvent, onActionsChangedElsewhere, PlanModification } from "./api";
import { useReplay } from "./replay";

/** Query keys always carry the DT id, so a DT switch never shows another DT's events. */
export const qk = {
  events: (dtId: string | undefined) => ["events", dtId] as const,
  event: (dtId: string | undefined, id: string) => ["event", dtId, id] as const,
  households: (dtId: string | undefined) => ["households", dtId] as const,
};

export function useEvents() {
  const { dt } = useReplay();
  return useQuery({ queryKey: qk.events(dt?.id), queryFn: () => api.events(dt!.id), enabled: !!dt });
}

export function useEvent(id: string) {
  const { dt } = useReplay();
  return useQuery({ queryKey: qk.event(dt?.id, id), queryFn: () => api.event(dt!.id, id), enabled: !!dt && !!id });
}

export function useHouseholds() {
  const { dt } = useReplay();
  return useQuery({ queryKey: qk.households(dt?.id), queryFn: () => api.households(dt!.id), enabled: !!dt });
}

export function useMeta() {
  return useQuery({ queryKey: ["meta"], queryFn: api.meta });
}

/** Post-submission studies and the guided demo; null when the data bundle predates them. */
export function useFinale() {
  return useQuery({ queryKey: ["finale"], queryFn: api.finale });
}

// ---------------------------------------------------------------- operator identity (Settings)
const OP_KEY = "saanjh.operator";
const listeners = new Set<() => void>();
function readOperator() {
  try { return localStorage.getItem(OP_KEY) ?? ""; } catch { return ""; }
}
let operatorName = readOperator();
export function setOperatorName(name: string) {
  operatorName = name.trim();
  try { if (operatorName) localStorage.setItem(OP_KEY, operatorName); else localStorage.removeItem(OP_KEY); } catch { /* ignore */ }
  listeners.forEach((l) => l());
}
if (typeof window !== "undefined") {
  // Another tab saved or cleared the operator name.
  window.addEventListener("storage", (e) => {
    if (e.key !== OP_KEY && e.key !== null) return;
    operatorName = readOperator();
    listeners.forEach((l) => l());
  });
}
export function useOperatorName() {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => operatorName);
}
export const UNNAMED_OPERATOR = "Unnamed operator (set your name in Settings)";
/** Approve / modify / cancel are refused until an operator name is set: every decision must say who made it. */
export const NAME_REQUIRED = "Set your operator name in Settings first. Every approval, modification and cancellation is logged with a name.";

/**
 * Another tab approved, modified or cancelled a plan: refetch, so this tab never shows (or acts on)
 * a stale status. Mounted once, in the ReplayProvider.
 */
export function useActionsSync() {
  const qc = useQueryClient();
  useEffect(() => onActionsChangedElsewhere(() => {
    qc.invalidateQueries({ queryKey: ["events"] });
    qc.invalidateQueries({ queryKey: ["event"] });
  }), [qc]);
}

/** Timestamp on the replay clock, not the wall clock: the data is a 2023 replay. */
export function replayStamp(date: string | null | undefined, block: number) {
  return `${date ? fmtDate(date) + ", " : ""}${blockTime(block)} IST`;
}

/**
 * Approve / modify / cancel for any event on any DT. Always invalidates the list and the detail query,
 * so the Overview, Events and Event detail never disagree.
 */
export function useEventAction() {
  const { date, block } = useReplay();
  const qc = useQueryClient();
  const name = useOperatorName();
  return useMutation({
    mutationFn: async ({ dtId, ev, kind, body }: { dtId: string; ev: Pick<DEvent, "id">; kind: ActionKind; body?: PlanModification }) => {
      if (!name) throw new Error(NAME_REQUIRED);
      return api.act(dtId, ev.id, kind, body ?? {}, { by: name, time: replayStamp(date, block) });
    },
    onSuccess: (updated, { dtId, ev }) => {
      qc.setQueryData(qk.event(dtId, ev.id), updated);
      qc.invalidateQueries({ queryKey: ["events"] });
      qc.invalidateQueries({ queryKey: qk.event(dtId, ev.id) });
    },
    // An "already approved" answer means this tab was stale: refresh it.
    onError: () => { qc.invalidateQueries({ queryKey: ["events"] }); qc.invalidateQueries({ queryKey: ["event"] }); },
  });
}
