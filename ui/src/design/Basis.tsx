/**
 * Which simulation a figure comes from. The replay (days, events, monthly report, per-home figures) is one
 * simulated year, seed 0; the annual headline figures are the mean over 30 simulated years. They differ, so
 * every figure says which it is. The export writes `basis` ("seed0_replay" | "mean_30_seeds"); older bundles
 * do not, and the caller passes what that block is known to be.
 */
export type BasisKey = "seed0_replay" | "mean_30_seeds" | string;

export function basisLabel(basis: BasisKey | null | undefined): string {
  if (!basis) return "";
  if (basis === "seed0_replay") return "seed-0 replay";
  const m = /^mean_(\d+)_seeds$/.exec(basis);
  if (m) return `${m[1]}-seed mean`;
  return basis.replace(/_/g, " ");
}

export function Basis({ basis, fallback, className }: { basis?: BasisKey | null; fallback: BasisKey; className?: string }) {
  const b = basis || fallback;
  return (
    <span data-basis={b} title={b === "seed0_replay" ? "One simulated year (seed 0), the same year the replay days and events come from."
      : "Mean over several simulated years (Monte Carlo seeds)."}
      className={`ml-1 inline-flex items-center whitespace-nowrap rounded-[3px] border border-rule px-1 align-middle text-[11px] font-normal text-muted ${className ?? ""}`}>
      {basisLabel(b)}
    </span>
  );
}
