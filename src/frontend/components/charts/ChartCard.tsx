"use client";

import { Table2, LineChart as LineIcon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Card } from "@/components/ui/Card";
import { ErrorState, EmptyState } from "@/components/ui/States";
import { Skeleton } from "@/components/ui/Skeleton";
import { DataTable, type Column } from "@/components/ui/DataTable";

/**
 * Card wrapper for every chart: title, accessible description, loading / error / empty
 * states and a "table view" toggle so no value is reachable only through hover.
 */
export function ChartCard<T>({
  title,
  subtitle,
  summary,
  loading,
  error,
  onRetry,
  empty,
  height = 260,
  table,
  actions,
  children,
  className,
  dimmed,
}: {
  title: string;
  subtitle?: ReactNode;
  /** screen-reader summary of what the chart shows */
  summary: string;
  loading?: boolean;
  error?: Error;
  onRetry?: () => void;
  empty?: boolean;
  height?: number;
  table?: { columns: Column<T>[]; rows: T[]; rowKey: (r: T) => string; csvName?: string };
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  dimmed?: boolean;
}) {
  const [showTable, setShowTable] = useState(false);
  return (
    <Card
      title={title}
      subtitle={subtitle}
      className={className}
      actions={
        <>
          {actions}
          {table && (
            <button
              type="button"
              aria-pressed={showTable}
              aria-label={showTable ? `Show ${title} as chart` : `Show ${title} as table`}
              onClick={() => setShowTable((s) => !s)}
              className="rounded-md border border-line p-1.5 text-muted hover:bg-surface-2 hover:text-ink"
            >
              {showTable ? <LineIcon className="h-3.5 w-3.5" aria-hidden /> : <Table2 className="h-3.5 w-3.5" aria-hidden />}
            </button>
          )}
        </>
      }
    >
      {error && !loading ? (
        <ErrorState error={error} onRetry={onRetry} />
      ) : loading ? (
        <Skeleton height={height} className="w-full" label={`Loading ${title}`} />
      ) : empty ? (
        <EmptyState />
      ) : showTable && table ? (
        <div className="max-h-[420px] overflow-auto">
          <DataTable caption={title} columns={table.columns} rows={table.rows} rowKey={table.rowKey} pageSize={12} dense csvName={table.csvName} />
        </div>
      ) : (
        <figure role="img" aria-label={`${title}. ${summary}`} className={`m-0 transition-opacity ${dimmed ? "opacity-60" : ""}`}>
          {children}
          <figcaption className="sr-only">{summary}</figcaption>
        </figure>
      )}
    </Card>
  );
}

/** Legend: colored swatch + text in ink (never series-colored text). */
export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean; band?: boolean }[] }) {
  return (
    <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-hidden>
      {items.map((i) => (
        <li key={i.label} className="inline-flex items-center gap-1.5">
          {i.band ? (
            <span className="h-2.5 w-4 rounded-sm" style={{ background: i.color }} />
          ) : (
            <span
              className="h-0 w-4"
              style={{ borderTop: `2px ${i.dashed ? "dashed" : "solid"} ${i.color}` }}
            />
          )}
          {i.label}
        </li>
      ))}
    </ul>
  );
}
