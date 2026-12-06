export interface Series {
  key: string;
  label: string;
  values: (number | null)[];
  color: string;            // CSS variable name, e.g. "--series-net"
  width?: number;
  dash?: number[];
  step?: boolean;
  fill?: boolean;           // light area wash under the line
  directLabel?: boolean;
}

export interface RefLine { value: number; label: string; tone?: "faint" | "warn" | "alarm" }

/** Window in absolute 15-minute blocks of the day (same units as `offset`, `now`). */
export interface ChartWindow { from: number; to: number; label: string }

export interface ChartProps {
  series: Series[];
  band?: { lo: (number | null)[]; hi: (number | null)[]; label: string };
  /** Horizontal reference line (kept for callers with a single rating line). */
  rating?: { value: number; label: string };
  refLines?: RefLine[];
  windows?: ChartWindow[];
  /** Absolute block of "now" on the replay clock. */
  now?: number;
  /** Block index of values[0]; axis ticks, tooltip, windows and brush use absolute blocks. */
  offset?: number;
  yLabel: string;
  unit?: string;
  height?: number;
  summary: string;           // text alternative for screen readers
  /** Called with absolute blocks. */
  onBrush?: (from: number, to: number) => void;
}
