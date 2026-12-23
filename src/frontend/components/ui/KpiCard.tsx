import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import type { ReactNode } from "react";
import { fmtSigned } from "@/lib/format";
import { Skeleton } from "./Skeleton";

/**
 * Stat tile: label, value, optional change vs previous period.
 * `goodWhen` decides whether an increase is good ("up"), bad ("down") or neutral.
 */
export function KpiCard({
  label,
  value,
  change,
  goodWhen = "up",
  hint,
  loading,
  previousLabel = "vs previous period",
  icon,
}: {
  label: string;
  value: ReactNode;
  change?: number | null;
  goodWhen?: "up" | "down" | "neutral";
  hint?: ReactNode;
  loading?: boolean;
  previousLabel?: string;
  icon?: ReactNode;
}) {
  const has = typeof change === "number" && Number.isFinite(change);
  const dir = !has || Math.abs(change) < 0.05 ? 0 : change > 0 ? 1 : -1;
  const good = goodWhen === "neutral" || dir === 0 ? null : (dir > 0) === (goodWhen === "up");
  const tone = good === null ? "text-muted" : good ? "text-good" : "text-bad";
  const Arrow = dir > 0 ? ArrowUpRight : dir < 0 ? ArrowDownRight : Minus;
  return (
    <div className="flex min-w-0 flex-col justify-between rounded-xl border border-line bg-surface p-4 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-xs font-medium text-muted">{label}</p>
        {icon && <span className="text-muted" aria-hidden>{icon}</span>}
      </div>
      {loading ? (
        <Skeleton className="mt-2 h-8 w-2/3" label={`Loading ${label}`} />
      ) : (
        <p className={`mt-1.5 truncate font-semibold tracking-tight text-ink ${typeof value === "string" && value.length > 9 ? "text-xl leading-8" : "text-2xl"}`}>{value}</p>
      )}
      <div className="mt-1.5 flex min-h-4 flex-wrap items-center gap-x-1.5 text-xs">
        {!loading && has && (
          <span className={`inline-flex items-center gap-0.5 font-medium ${tone}`}>
            <Arrow className="h-3.5 w-3.5" aria-hidden />
            <span>{fmtSigned(change)}</span>
            <span className="sr-only">{good === null ? "" : good ? "(improvement)" : "(deterioration)"}</span>
          </span>
        )}
        {!loading && has && <span className="text-muted">{previousLabel}</span>}
        {!loading && !has && hint && <span className="text-muted">{hint}</span>}
      </div>
    </div>
  );
}

export function KpiGrid({ children, cols = 4 }: { children: ReactNode; cols?: 3 | 4 | 5 | 6 }) {
  const map = {
    3: "lg:grid-cols-3",
    4: "lg:grid-cols-4",
    5: "lg:grid-cols-5",
    6: "md:grid-cols-3 desk:grid-cols-6",
  } as const;
  return <div className={`grid grid-cols-2 gap-3 ${map[cols]}`}>{children}</div>;
}
