/** CSV cell with formula-injection guard (spreadsheet apps execute cells starting with = + - @). */
export function csvCell(v: unknown): string {
  const s = typeof v === "number" ? (Number.isFinite(v) ? String(v) : "") : String(v ?? "");
  // A plain number (including a negative one such as -12.5) is data, not a formula: leave it numeric.
  const numeric = /^-?\d+(\.\d+)?([eE][-+]?\d+)?$/.test(s);
  const safe = !numeric && /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return /[",\n\r]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
}

export function toCsv<T>(cols: (keyof T & string)[], rows: T[], header?: string[]) {
  return [(header ?? cols).map(csvCell).join(","), ...rows.map((r) => cols.map((c) => csvCell(r[c])).join(","))].join("\n");
}

export function downloadCsv<T>(filename: string, cols: (keyof T & string)[], rows: T[], header?: string[]) {
  const blob = new Blob([toCsv(cols, rows, header)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
