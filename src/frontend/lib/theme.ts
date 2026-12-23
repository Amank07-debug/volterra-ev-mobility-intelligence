/**
 * Chart color tokens per theme (validated with the dataviz validator:
 * light vs #ffffff, dark vs #161a1d — adjacent CVD ΔE ≥ 21, all hard gates pass;
 * light slot 3 (orange) is < 3:1 so charts using it always ship a table view / labels).
 */
export type ThemeName = "light" | "dark";

export interface ChartTheme {
  series: [string, string, string, string];
  ink: string;
  muted: string;
  grid: string;
  axis: string;
  surface: string;
  band: string;
  /** sequential single-hue (green) ramp endpoints for heatmaps: [low, high] */
  seqLow: string;
  seqHigh: string;
  status: { good: string; warning: string; serious: string; critical: string };
}

export const CHART_THEMES: Record<ThemeName, ChartTheme> = {
  light: {
    series: ["#0b8f5a", "#257de0", "#f47230", "#6a4ce2"],
    ink: "#212121",
    muted: "#5f6368",
    grid: "#ececec",
    axis: "#c2c2c2",
    surface: "#ffffff",
    band: "rgba(11,143,90,0.14)",
    seqLow: "#eaf7f0",
    seqHigh: "#05482d",
    status: { good: "#0aac23", warning: "#fbb315", serious: "#f18a59", critical: "#dc3c3d" },
  },
  dark: {
    series: ["#17b26a", "#338ced", "#e76624", "#9887ef"],
    ink: "#eeeeee",
    muted: "#a1a8ae",
    grid: "#262b30",
    axis: "#474747",
    surface: "#161a1d",
    band: "rgba(23,178,106,0.20)",
    seqLow: "#1b2a22",
    seqHigh: "#3df59b",
    status: { good: "#0aac23", warning: "#fbb315", serious: "#f18a59", critical: "#dc3c3d" },
  },
};

function hexToRgb(h: string): [number, number, number] {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
/** Linear interpolation on a single-hue ramp, t in [0,1]. */
export function rampColor(low: string, high: string, t: number): string {
  const a = hexToRgb(low);
  const b = hexToRgb(high);
  const k = Math.max(0, Math.min(1, t));
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * k));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
/** Ink that stays readable on a ramp cell. */
export function inkOnRamp(theme: ThemeName, t: number): string {
  return theme === "light" ? (t > 0.55 ? "#ffffff" : "#1b1b1b") : t > 0.6 ? "#05140c" : "#eeeeee";
}
