/** Date-range presets computed relative to the dataset's last day (meta.data_end), not today. */
export type PresetKey = "7d" | "30d" | "90d" | "ytd" | "all" | "custom";

export const PRESETS: { key: PresetKey; label: string }[] = [
  { key: "7d", label: "Last 7 days" },
  { key: "30d", label: "Last 30 days" },
  { key: "90d", label: "Last 90 days" },
  { key: "ytd", label: "This year" },
  { key: "all", label: "All data" },
  { key: "custom", label: "Custom" },
];
export const DEFAULT_PRESET: PresetKey = "90d";

const toDate = (iso: string) => new Date(`${iso}T00:00:00Z`);
export const toIso = (d: Date) => d.toISOString().slice(0, 10);
export function addDays(iso: string, n: number): string {
  const d = toDate(iso);
  d.setUTCDate(d.getUTCDate() + n);
  return toIso(d);
}
const clamp = (iso: string, lo: string, hi: string) => (iso < lo ? lo : iso > hi ? hi : iso);

export interface DateRange {
  start: string;
  end: string;
}

export function resolveRange(
  preset: PresetKey,
  bounds: DateRange,
  custom?: Partial<DateRange>,
): DateRange {
  const { start: lo, end: hi } = bounds;
  switch (preset) {
    case "7d":
      return { start: clamp(addDays(hi, -6), lo, hi), end: hi };
    case "30d":
      return { start: clamp(addDays(hi, -29), lo, hi), end: hi };
    case "90d":
      return { start: clamp(addDays(hi, -89), lo, hi), end: hi };
    case "ytd":
      return { start: clamp(`${hi.slice(0, 4)}-01-01`, lo, hi), end: hi };
    case "all":
      return { start: lo, end: hi };
    case "custom": {
      const s = clamp(custom?.start || addDays(hi, -89), lo, hi);
      const e = clamp(custom?.end || hi, lo, hi);
      return s <= e ? { start: s, end: e } : { start: e, end: s };
    }
  }
}

export function isPreset(v: string | null): v is PresetKey {
  return PRESETS.some((p) => p.key === v);
}
