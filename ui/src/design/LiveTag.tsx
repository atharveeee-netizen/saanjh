import { cx } from "./cx";

/** The state label a connected view shows ("LIVE"), with what follows it (e.g. "Interactive schematic · 19:30 IST"). */
export function LiveLabel({ children, className }: { children?: React.ReactNode; className?: string }) {
  return (
    <span className={cx("inline-flex flex-wrap items-center gap-x-1.5 text-xs font-semibold text-ink", className)}>
      <span className="h-2 w-2 shrink-0 rounded-full bg-[var(--status-ok)] motion-safe:animate-pulse" aria-hidden />
      <span data-testid="live-label">LIVE</span>
      {children && <span className="font-normal text-muted">{children}</span>}
    </span>
  );
}

/**
 * Small corner note next to a LIVE label while the data behind it is simulated. `children` adds a
 * qualifier (e.g. "Illustrative model").
 */
export function SimulatedNote({ children, className }: { children?: React.ReactNode; className?: string }) {
  return (
    <span data-testid="simulated-note" className={cx("text-xs text-muted", className)}>
      Simulated data (demo){children ? <> · {children}</> : null}
    </span>
  );
}
