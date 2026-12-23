const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const nf3 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const usd0 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const usd2 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const usdCompact = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 2 });

type N = number | null | undefined;
const ok = (v: N): v is number => typeof v === "number" && Number.isFinite(v);
export const DASH = "—";

export const fmtInt = (v: N) => (ok(v) ? nf0.format(v) : DASH);
export const fmtNum = (v: N, digits: 0 | 1 | 2 = 1) => (ok(v) ? (digits === 0 ? nf0 : digits === 1 ? nf1 : nf2).format(v) : DASH);
export const fmtCompact = (v: N) => (ok(v) ? compact.format(v) : DASH);
export const fmtUsd = (v: N) => (ok(v) ? usd0.format(v) : DASH);
export const fmtUsd2 = (v: N) => (ok(v) ? usd2.format(v) : DASH);
export const fmtUsdCompact = (v: N) => (ok(v) ? usdCompact.format(v) : DASH);
export const fmtPct = (v: N, digits = 1) => (ok(v) ? `${v.toFixed(digits)}%` : DASH);
export const fmtProb = (v: N) => (ok(v) ? `${(v * 100).toFixed(1)}%` : DASH);
export const fmtKwh = (v: N) => (ok(v) ? `${nf0.format(v)} kWh` : DASH);
export const fmtKwhKm = (v: N) => (ok(v) ? `${nf3.format(v)} kWh/km` : DASH);
export const fmtKm = (v: N) => (ok(v) ? `${nf0.format(v)} km` : DASH);
export const fmtUsdKm = (v: N) => (ok(v) ? `${usd2.format(v)}/km` : DASH);
export const fmtMin = (v: N) => (ok(v) ? `${nf1.format(v)} min` : DASH);
export const fmtHours = (v: N) => (ok(v) ? `${nf0.format(v)} h` : DASH);
export const fmtSigned = (v: N, digits = 1) => (ok(v) ? `${v > 0 ? "+" : ""}${v.toFixed(digits)}%` : DASH);

/** Format a value according to a KPI-catalog unit ("$", "%", "kWh/km", ...). */
export function fmtByUnit(v: N, unit: string): string {
  switch (unit) {
    case "$":
      return Math.abs(v ?? 0) >= 100_000 ? fmtUsdCompact(v) : fmtUsd2(v);
    case "%":
      return fmtPct(v);
    case "$/km":
      return fmtUsdKm(v);
    case "kWh/km":
      return fmtKwhKm(v);
    case "kWh":
      return fmtKwh(v);
    case "km":
      return fmtKm(v);
    case "min":
      return fmtMin(v);
    case "h":
      return fmtHours(v);
    default:
      return ok(v) && !Number.isInteger(v) ? fmtNum(v, 2) : fmtInt(v);
  }
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-10" -> "Oct 26", "2026-10-03" -> "3 Oct", "2026-W41" -> "W41 26" */
export function fmtPeriod(p: string): string {
  if (/^\d{4}-\d{2}$/.test(p)) return `${MONTHS[Number(p.slice(5, 7)) - 1]} ${p.slice(2, 4)}`;
  if (/^\d{4}-\d{2}-\d{2}$/.test(p)) return `${Number(p.slice(8, 10))} ${MONTHS[Number(p.slice(5, 7)) - 1]}`;
  if (/^\d{4}-W\d{2}$/.test(p)) return `${p.slice(5)} '${p.slice(2, 4)}`;
  return p;
}
export function fmtDate(d: string | null | undefined): string {
  if (!d) return DASH;
  const s = d.slice(0, 10);
  return `${Number(s.slice(8, 10))} ${MONTHS[Number(s.slice(5, 7)) - 1]} ${s.slice(0, 4)}`;
}
export const fmtHour = (h: number) => `${String(h).padStart(2, "0")}:00`;
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
