"use client";

import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Download } from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";
import { downloadCsv } from "@/lib/csv";
import { fmtInt } from "@/lib/format";
import { EmptyState } from "./States";
import { TableSkeleton } from "./Skeleton";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  /** value used for sorting and CSV export; defaults to row[key] */
  value?: (row: T) => string | number | null | undefined;
  align?: "left" | "right" | "center";
  sortable?: boolean;
  className?: string;
}

interface ServerPaging {
  total: number;
  offset: number;
  limit: number;
  onOffset: (offset: number) => void;
}

function cellValue<T>(row: T, col: Column<T>): string | number | null | undefined {
  if (col.value) return col.value(row);
  const v = (row as Record<string, unknown>)[col.key];
  return typeof v === "number" || typeof v === "string" ? v : v == null ? null : String(v);
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  caption,
  pageSize = 10,
  defaultSort,
  rowHref,
  onRowClick,
  csvName,
  loading,
  server,
  emptyMessage,
  dense,
  toolbar,
}: {
  columns: Column<T>[];
  rows: T[] | undefined;
  rowKey: (row: T) => string;
  caption: string;
  pageSize?: number;
  defaultSort?: { key: string; dir: "asc" | "desc" };
  rowHref?: (row: T) => string;
  onRowClick?: (row: T) => void;
  csvName?: string;
  loading?: boolean;
  /** server-side pagination (sorting then applies to the current page only) */
  server?: ServerPaging;
  emptyMessage?: string;
  dense?: boolean;
  toolbar?: ReactNode;
}) {
  const [sort, setSort] = useState(defaultSort ?? null);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    const list = rows ? [...rows] : [];
    if (!sort) return list;
    const col = columns.find((c) => c.key === sort.key);
    if (!col) return list;
    const m = sort.dir === "asc" ? 1 : -1;
    return list.sort((a, b) => {
      const va = cellValue(a, col);
      const vb = cellValue(b, col);
      if (va == null) return 1;
      if (vb == null) return -1;
      return (typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb))) * m;
    });
  }, [rows, sort, columns]);

  const total = server ? server.total : sorted.length;
  const size = server ? server.limit : pageSize;
  const pages = Math.max(1, Math.ceil(total / size));
  const current = server ? Math.floor(server.offset / server.limit) : Math.min(page, pages - 1);
  const visible = server ? sorted : sorted.slice(current * size, current * size + size);

  const go = (p: number) => {
    const n = Math.max(0, Math.min(pages - 1, p));
    if (server) server.onOffset(n * server.limit);
    else setPage(n);
  };

  const toggleSort = (key: string) => {
    setPage(0);
    setSort((s) => (s?.key === key ? { key, dir: s.dir === "desc" ? "asc" : "desc" } : { key, dir: "desc" }));
  };

  const exportCsv = () => {
    if (!csvName) return;
    const out = sorted.map((r) => Object.fromEntries(columns.map((c) => [c.header, cellValue(r, c)])));
    downloadCsv(csvName, out, columns.map((c) => c.header));
  };

  const pad = dense ? "px-3 py-1.5" : "px-3 py-2.5";
  const alignCls = (a?: string) => (a === "right" ? "text-right" : a === "center" ? "text-center" : "text-left");

  return (
    <div className="min-w-0">
      {(toolbar || csvName) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">{toolbar}</div>
          {csvName && (
            <button
              type="button"
              onClick={exportCsv}
              disabled={!rows?.length}
              className="inline-flex items-center gap-1.5 rounded-md border border-line px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-surface-2 disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" aria-hidden /> Export CSV
            </button>
          )}
        </div>
      )}
      {loading && !rows ? (
        <TableSkeleton rows={Math.min(size, 8)} />
      ) : !sorted.length ? (
        <EmptyState message={emptyMessage} />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-max border-collapse text-sm">
            <caption className="sr-only">{caption}</caption>
            <thead className="bg-surface-2">
              <tr>
                {columns.map((c) => {
                  const active = sort?.key === c.key;
                  const canSort = c.sortable !== false;
                  return (
                    <th
                      key={c.key}
                      scope="col"
                      aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined}
                      className={`${pad} whitespace-nowrap text-xs font-medium text-muted ${alignCls(c.align)}`}
                    >
                      {canSort ? (
                        <button
                          type="button"
                          onClick={() => toggleSort(c.key)}
                          className={`inline-flex items-center gap-1 hover:text-ink ${c.align === "right" ? "flex-row-reverse" : ""}`}
                        >
                          {c.header}
                          {active ? (
                            sort!.dir === "asc" ? (
                              <ArrowUp className="h-3 w-3" aria-hidden />
                            ) : (
                              <ArrowDown className="h-3 w-3" aria-hidden />
                            )
                          ) : (
                            <ArrowUpDown className="h-3 w-3 opacity-40" aria-hidden />
                          )}
                        </button>
                      ) : (
                        c.header
                      )}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {visible.map((r) => {
                const href = rowHref?.(r);
                const clickable = Boolean(href || onRowClick);
                return (
                  <tr
                    key={rowKey(r)}
                    onClick={onRowClick ? () => onRowClick(r) : undefined}
                    className={`border-t border-line ${clickable ? "cursor-pointer hover:bg-surface-2" : ""}`}
                  >
                    {columns.map((c, ci) => {
                      const content = c.render ? c.render(r) : (cellValue(r, c) ?? "—");
                      return (
                        <td key={c.key} className={`${pad} tabular text-ink ${c.className?.includes("whitespace-") ? "" : "whitespace-nowrap"} ${alignCls(c.align)} ${c.className ?? ""}`}>
                          {ci === 0 && href ? (
                            <Link href={href} className="font-medium text-accent hover:underline">
                              {content}
                            </Link>
                          ) : ci === 0 && onRowClick ? (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onRowClick(r);
                              }}
                              className="font-medium text-accent hover:underline"
                            >
                              {content}
                            </button>
                          ) : (
                            content
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {total > size && (
        <nav aria-label={`${caption} pagination`} className="mt-3 flex items-center justify-between gap-2 text-xs text-muted">
          <span className="tabular">
            {fmtInt(current * size + 1)}–{fmtInt(Math.min(total, current * size + size))} of {fmtInt(total)}
          </span>
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label="Previous page"
              onClick={() => go(current - 1)}
              disabled={current === 0}
              className="rounded-md border border-line p-1.5 text-ink hover:bg-surface-2 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
            </button>
            <span className="tabular px-2">
              Page {current + 1} / {pages}
            </span>
            <button
              type="button"
              aria-label="Next page"
              onClick={() => go(current + 1)}
              disabled={current >= pages - 1}
              className="rounded-md border border-line p-1.5 text-ink hover:bg-surface-2 disabled:opacity-40"
            >
              <ChevronRight className="h-3.5 w-3.5" aria-hidden />
            </button>
          </div>
        </nav>
      )}
    </div>
  );
}
