"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from "recharts";
import { useTheme } from "@/components/app/ThemeProvider";
import { fmtCompact, fmtNum, fmtPct } from "@/lib/format";
import { inkOnRamp, rampColor } from "@/lib/theme";
import { Legend } from "./ChartCard";

export interface Series<T> {
  key: keyof T & string;
  label: string;
  /** categorical slot index (0-3) or explicit color */
  slot?: 0 | 1 | 2 | 3;
  color?: string;
  kind?: "line" | "bar" | "area";
  dashed?: boolean;
  format?: (v: number) => string;
  stackId?: string;
}

interface TipRow {
  payload?: unknown;
}
interface TipProps {
  active?: boolean;
  payload?: ReadonlyArray<TipRow>;
  label?: string | number;
}

function TooltipBox({ title, rows }: { title: ReactNode; rows: { label: string; value: string; color?: string; band?: boolean }[] }) {
  return (
    <div className="pointer-events-none min-w-[160px] rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-ink">{title}</p>
      <ul className="space-y-0.5">
        {rows.map((r) => (
          <li key={r.label} className="flex items-center justify-between gap-4">
            <span className="inline-flex items-center gap-1.5 text-muted">
              {r.color && <span className={`inline-block ${r.band ? "h-2.5 w-2.5 rounded-sm" : "h-0.5 w-3"}`} style={{ background: r.color }} />}
              {r.label}
            </span>
            <span className="tabular font-medium text-ink">{r.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const axisTick = (color: string) => ({ fill: color, fontSize: 11 });

/** Line / bar / area over a shared x axis. One y axis only (never dual-axis). */
export function TimeChart<T extends object>({
  data,
  xKey,
  series,
  height = 260,
  yFormat = fmtCompact,
  xFormat = (v: string) => v,
  yDomain,
  legend,
  referenceY,
}: {
  data: T[];
  xKey: keyof T & string;
  series: Series<T>[];
  height?: number;
  yFormat?: (v: number) => string;
  xFormat?: (v: string) => string;
  yDomain?: [number | "auto" | "dataMin", number | "auto" | "dataMax"];
  legend?: boolean;
  referenceY?: { y: number; label: string };
}) {
  const { chart } = useTheme();
  const colorOf = (s: Series<T>) => s.color ?? chart.series[s.slot ?? 0];
  const showLegend = legend ?? series.length > 1;
  const hasBars = series.some((s) => s.kind === "bar");

  const renderTip = (p: TipProps) => {
    if (!p.active || !p.payload?.length) return null;
    const row = p.payload[0].payload as T;
    return (
      <TooltipBox
        title={xFormat(String(row[xKey]))}
        rows={series.map((s) => {
          const v = row[s.key] as unknown;
          return {
            label: s.label,
            color: colorOf(s),
            band: s.kind === "bar",
            value: typeof v === "number" ? (s.format ?? yFormat)(v) : "—",
          };
        })}
      />
    );
  };

  return (
    <div>
      {showLegend && <Legend items={series.map((s) => ({ label: s.label, color: colorOf(s), dashed: s.dashed, band: s.kind === "bar" }))} />}
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: 0 }} barCategoryGap="18%" barGap={2}>
            <CartesianGrid vertical={false} stroke={chart.grid} />
            <XAxis
              dataKey={xKey as string}
              tickFormatter={(v: string) => xFormat(String(v))}
              tick={axisTick(chart.muted)}
              axisLine={{ stroke: chart.axis }}
              tickLine={false}
              minTickGap={18}
            />
            <YAxis
              tickFormatter={(v: number) => yFormat(v)}
              tick={axisTick(chart.muted)}
              axisLine={false}
              tickLine={false}
              width={56}
              domain={yDomain}
            />
            <Tooltip content={renderTip} cursor={hasBars ? { fill: chart.grid, opacity: 0.6 } : { stroke: chart.axis }} />
            {referenceY && (
              <ReferenceLine y={referenceY.y} stroke={chart.axis} label={{ value: referenceY.label, fill: chart.muted, fontSize: 11, position: "insideTopRight" }} />
            )}
            {series.map((s) =>
              s.kind === "bar" ? (
                <Bar
                  key={s.key}
                  dataKey={s.key as string}
                  name={s.label}
                  fill={colorOf(s)}
                  radius={s.stackId ? 0 : [4, 4, 0, 0]}
                  stackId={s.stackId}
                  maxBarSize={28}
                  stroke={s.stackId ? chart.surface : undefined}
                  strokeWidth={s.stackId ? 1 : 0}
                  isAnimationActive={false}
                />
              ) : s.kind === "area" ? (
                <Area
                  key={s.key}
                  dataKey={s.key as string}
                  name={s.label}
                  type="monotone"
                  stroke={colorOf(s)}
                  strokeWidth={2}
                  fill={colorOf(s)}
                  fillOpacity={0.12}
                  stackId={s.stackId}
                  isAnimationActive={false}
                  activeDot={{ r: 4, strokeWidth: 2, stroke: chart.surface }}
                />
              ) : (
                <Line
                  key={s.key}
                  dataKey={s.key as string}
                  name={s.label}
                  type="monotone"
                  stroke={colorOf(s)}
                  strokeWidth={2}
                  strokeDasharray={s.dashed ? "5 4" : undefined}
                  dot={false}
                  activeDot={{ r: 4, strokeWidth: 2, stroke: chart.surface }}
                  isAnimationActive={false}
                  connectNulls
                />
              ),
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/** Forecast with interval band (lower..upper) plus one or more lines. */
export function BandChart<T extends object>({
  data,
  xKey,
  lowKey,
  highKey,
  bandLabel = "95% interval",
  lines,
  height = 280,
  yFormat = fmtCompact,
  xFormat = (v: string) => v,
}: {
  data: T[];
  xKey: keyof T & string;
  lowKey: keyof T & string;
  highKey: keyof T & string;
  bandLabel?: string;
  lines: Series<T>[];
  height?: number;
  yFormat?: (v: number) => string;
  xFormat?: (v: string) => string;
}) {
  const { chart } = useTheme();
  const colorOf = (s: Series<T>) => s.color ?? chart.series[s.slot ?? 0];
  const bandColor = chart.band;
  const renderTip = (p: TipProps) => {
    if (!p.active || !p.payload?.length) return null;
    const row = p.payload[0].payload as T;
    const lo = row[lowKey] as unknown;
    const hi = row[highKey] as unknown;
    return (
      <TooltipBox
        title={xFormat(String(row[xKey]))}
        rows={[
          ...lines.map((s) => {
            const v = row[s.key] as unknown;
            return { label: s.label, color: colorOf(s), value: typeof v === "number" ? yFormat(v) : "—" };
          }),
          {
            label: bandLabel,
            color: bandColor,
            band: true,
            value: typeof lo === "number" && typeof hi === "number" ? `${yFormat(lo)} – ${yFormat(hi)}` : "—",
          },
        ]}
      />
    );
  };
  return (
    <div>
      <Legend items={[...lines.map((s) => ({ label: s.label, color: colorOf(s), dashed: s.dashed })), { label: bandLabel, color: bandColor, band: true }]} />
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={chart.grid} />
            <XAxis dataKey={xKey as string} tickFormatter={(v: string) => xFormat(String(v))} tick={axisTick(chart.muted)} axisLine={{ stroke: chart.axis }} tickLine={false} minTickGap={18} />
            <YAxis tickFormatter={(v: number) => yFormat(v)} tick={axisTick(chart.muted)} axisLine={false} tickLine={false} width={56} />
            <Tooltip content={renderTip} cursor={{ stroke: chart.axis }} />
            <Area
              dataKey={(d: T) => [d[lowKey] as unknown as number, d[highKey] as unknown as number]}
              name={bandLabel}
              stroke="none"
              fill={bandColor}
              fillOpacity={1}
              isAnimationActive={false}
              activeDot={false}
            />
            {lines.map((s) => (
              <Line
                key={s.key}
                dataKey={s.key as string}
                name={s.label}
                type="monotone"
                stroke={colorOf(s)}
                strokeWidth={2}
                strokeDasharray={s.dashed ? "5 4" : undefined}
                dot={false}
                activeDot={{ r: 4, strokeWidth: 2, stroke: chart.surface }}
                isAnimationActive={false}
              />
            ))}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/** Ranked horizontal bars in plain HTML (one series → one color). */
export function HBars({
  rows,
  format = (v: number) => fmtNum(v),
  max,
  slot = 0,
  color,
}: {
  rows: { key: string; label: ReactNode; value: number; href?: string; sub?: ReactNode }[];
  format?: (v: number) => string;
  max?: number;
  slot?: 0 | 1 | 2 | 3;
  color?: string;
}) {
  const { chart } = useTheme();
  const top = max ?? Math.max(...rows.map((r) => r.value), 0) ?? 1;
  const fill = color ?? chart.series[slot];
  return (
    <ul className="space-y-2.5">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-xs">
            <span className="min-w-0 truncate text-ink">
              {r.href ? (
                <Link href={r.href} className="font-medium text-accent hover:underline">
                  {r.label}
                </Link>
              ) : (
                r.label
              )}
              {r.sub && <span className="ml-1.5 text-muted">{r.sub}</span>}
            </span>
            <span className="tabular shrink-0 font-medium text-ink">{format(r.value)}</span>
          </div>
          <div className="h-2 w-full rounded-full bg-surface-2">
            <div className="h-2 rounded-full" style={{ width: `${top > 0 ? Math.max(1.5, (r.value / top) * 100) : 0}%`, background: fill }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Part-to-whole: one segmented bar (≤ 6 parts) with a labelled legend. */
export function SegmentedBar({
  items,
  format = (v: number) => fmtNum(v, 0),
}: {
  items: { label: string; value: number; color: string; icon?: ReactNode }[];
  format?: (v: number) => string;
}) {
  const total = items.reduce((a, b) => a + b.value, 0) || 1;
  return (
    <div>
      <div className="flex h-7 w-full gap-[2px] overflow-hidden rounded-md">
        {items.map((i) =>
          i.value > 0 ? (
            <div key={i.label} title={`${i.label}: ${format(i.value)}`} style={{ width: `${(i.value / total) * 100}%`, background: i.color }} />
          ) : null,
        )}
      </div>
      <ul className="mt-3 space-y-1.5 text-xs">
        {items.map((i) => (
          <li key={i.label} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: i.color }} aria-hidden />
            {i.icon}
            <span className="text-ink">{i.label}</span>
            <span className="tabular ml-auto font-medium text-ink">{format(i.value)}</span>
            <span className="tabular w-12 text-right text-muted">{fmtPct((i.value / total) * 100)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Weekday × hour (or any row × col) heatmap on a single-hue sequential ramp. */
export function Heatmap({
  cells,
  rowLabels = DAYS,
  colLabels,
  format = (v: number) => fmtPct(v),
  describe,
  valueLabel,
}: {
  cells: { row: number; col: number; value: number | null; extra?: string }[];
  rowLabels?: string[];
  colLabels: string[];
  format?: (v: number) => string;
  describe?: (row: string, col: string) => string;
  valueLabel: string;
}) {
  const { theme, chart } = useTheme();
  const [hover, setHover] = useState<{ row: number; col: number; value: number | null; extra?: string } | null>(null);
  const vals = cells.map((c) => c.value).filter((v): v is number => v !== null);
  const lo = vals.length ? Math.min(...vals) : 0;
  const hi = vals.length ? Math.max(...vals) : 1;
  const t = (v: number) => (hi === lo ? 0.5 : (v - lo) / (hi - lo));
  const map = new Map(cells.map((c) => [`${c.row}:${c.col}`, c]));

  return (
    <div>
      <p className="mb-2 h-4 text-xs text-muted" aria-live="polite">
        {hover
          ? `${describe ? describe(rowLabels[hover.row], colLabels[hover.col]) : `${rowLabels[hover.row]} ${colLabels[hover.col]}`}: ${
              hover.value === null ? "no trips" : `${format(hover.value)} ${valueLabel}`
            }${hover.extra ? ` · ${hover.extra}` : ""}`
          : `Hover a cell for details · ${valueLabel}`}
      </p>
      <div className="overflow-x-auto">
        <div className="grid min-w-[420px] gap-[2px]" style={{ gridTemplateColumns: `36px repeat(${colLabels.length}, minmax(0, 1fr))` }}>
          <span />
          {colLabels.map((c, i) => (
            <span key={c} className="tabular text-center text-[10px] text-muted">
              {i % 2 === 0 ? c : ""}
            </span>
          ))}
          {rowLabels.map((r, ri) => (
            <div key={r} className="contents">
              <span className="self-center text-[11px] text-muted">{r}</span>
              {colLabels.map((_, ci) => {
                const cell = map.get(`${ri}:${ci}`);
                const v = cell?.value ?? null;
                const k = v === null ? 0 : t(v);
                return (
                  <div
                    key={ci}
                    onMouseEnter={() => setHover(cell ?? { row: ri, col: ci, value: null })}
                    onMouseLeave={() => setHover(null)}
                    className="h-6 rounded-[3px] sm:h-7"
                    style={{ background: v === null ? chart.grid : rampColor(chart.seqLow, chart.seqHigh, k), color: inkOnRamp(theme, k) }}
                  />
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2 text-[11px] text-muted" aria-hidden>
        <span className="tabular">{format(lo)}</span>
        <span className="h-2 w-32 rounded-full" style={{ background: `linear-gradient(90deg, ${chart.seqLow}, ${chart.seqHigh})` }} />
        <span className="tabular">{format(hi)}</span>
      </div>
    </div>
  );
}
