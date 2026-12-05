const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const one = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const zero = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const fmt = {
  kw: (x: number | null | undefined) => (x == null ? "–" : `${one.format(x)} kW`),
  kwh: (x: number | null | undefined) => (x == null ? "–" : `${one.format(x)} kWh`),
  num1: (x: number | null | undefined) => (x == null ? "–" : one.format(x)),
  int: (x: number | null | undefined) => (x == null ? "–" : zero.format(x)),
  pct: (x: number | null | undefined) => (x == null ? "–" : `${zero.format(x)}%`),
  frac: (x: number | null | undefined) => (x == null ? "–" : `${zero.format(x * 100)}%`),
  volts: (x: number | null | undefined) => (x == null ? "–" : `${zero.format(x)} V`),
  amps: (x: number | null | undefined) => (x == null ? "–" : `${zero.format(x)} A`),
  watts: (x: number | null | undefined) => (x == null ? "–" : `${zero.format(x)} W`),
  hours: (x: number | null | undefined) => (x == null ? "–" : `${one.format(x)} h`),
  rupees: (x: number | null | undefined) => (x == null ? "–" : `Rs ${inr.format(Math.round(x))}`),
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function fmtDate(iso: string) {
  if (!iso || !/^\d{4}-\d{2}-\d{2}/.test(iso)) return iso || "–";
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1] ?? "–"} ${y}`;
}

export function blockTime(block: number) {
  const m = block * 15;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

export const ist = (hhmm: string) => `${hhmm} IST`;

export function monthName(m: number) {
  return MONTHS[m - 1] ?? "–";
}
