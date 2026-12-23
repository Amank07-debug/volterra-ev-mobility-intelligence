"use client";

import { useTheme } from "@/components/app/ThemeProvider";
import type { HealthBand } from "@/lib/types";

/** Status palette (reserved for state, always shipped with icon + label). */
export function useStatusColors() {
  const { chart } = useTheme();
  return chart.status;
}

export function bandColor(band: HealthBand | string, s: { good: string; warning: string; critical: string }) {
  return band === "healthy" ? s.good : band === "attention" ? s.warning : band === "action_required" ? s.critical : "#9e9e9e";
}

export const HOURS_5_23 = Array.from({ length: 19 }, (_, i) => i + 5);
export const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Build heatmap cells for weekday (dow 1..7) × hour (5..23). */
export function weekHourCells<T extends { dow: number; hour: number }>(rows: T[], value: (r: T) => number | null, extra?: (r: T) => string) {
  return rows
    .filter((r) => r.hour >= 5 && r.hour <= 23)
    .map((r) => ({ row: (r.dow - 1 + 7) % 7, col: r.hour - 5, value: value(r), extra: extra?.(r) }));
}
