/**
 * Which simulation a figure comes from. The replay (days, events, monthly report, per-home figures) is one
 * simulated year, seed 0; the annual headline figures are the mean over 30 simulated years. They differ, so
 * every figure says which it is. The export writes `basis` ("seed0_replay" | "mean_30_seeds"); older bundles
 * do not, and the caller passes what that block is known to be.
 */
export type BasisKey = "seed0_replay" | "mean_30_seeds" | string;

export function basisLabel(basis: BasisKey | null | undefined): string {
  if (!basis || typeof basis !== "string") return "";
  if (basis === "seed0_replay") return "seed-0 replay";
  const m = /^mean_(\d+)_seeds$/.exec(basis);
  if (m) return `${m[1]}-seed mean`;
  return basis.replace(/_/g, " ");
}

/** Newer exports write `basis` as a per-section map ({months: "seed0_replay", ...}); pass `section` to pick one. */
export type BasisValue = BasisKey | Record<string, BasisKey> | null | undefined;

export function resolveBasis(basis: BasisValue, fallback: BasisKey, section?: string): BasisKey {
  if (typeof basis === "string" && basis) return basis;
  if (basis && typeof basis === "object" && section && typeof basis[section] === "string") return basis[section];
  return fallback;
}

export function Basis({ basis, fallback, section, className }: { basis?: BasisValue; fallback: BasisKey; section?: string; className?: string }) {
  const b = resolveBasis(basis, fallback, section);
  return (
    <span data-basis={b} title={b === "seed0_replay" ? "One simulated year (seed 0), the same year the replay days and events come from."
      : "Mean over several simulated years (Monte Carlo seeds)."}
      className={`ml-1 inline-flex items-center whitespace-nowrap rounded-[3px] border border-rule px-1 align-middle text-[11px] font-normal text-muted ${className ?? ""}`}>
      {basisLabel(b)}
    </span>
  );
}
