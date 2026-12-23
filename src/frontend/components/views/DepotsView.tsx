"use client";

import { BatteryCharging, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageIntro } from "@/components/app/PageHeader";
import { ChartCard } from "@/components/charts/ChartCard";
import { HBars, TimeChart } from "@/components/charts/Charts";
import { StatusBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { ErrorState } from "@/components/ui/States";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { fmtCompact, fmtHour, fmtInt, fmtKwh, fmtMin, fmtPct, fmtUsd, fmtUsdCompact } from "@/lib/format";
import type { DepotDetail, DepotRow } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

function DepotDrawer({ depotId, onClose }: { depotId: string; onClose: () => void }) {
  const { query, search } = useFilters();
  const d = useApi<DepotDetail>(`/depots/${depotId}`, { start_date: query.start_date, end_date: query.end_date });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const x = d.data;
  return (
    <div className="fixed inset-0 z-50">
      <button type="button" aria-label="Close depot detail" onClick={onClose} className="absolute inset-0 bg-black/40" />
      <div role="dialog" aria-modal="true" aria-label={x ? x.depot_name : "Depot detail"} className="absolute inset-y-0 right-0 flex w-full max-w-2xl flex-col bg-bg shadow-2xl">
        <div className="flex h-14 items-center justify-between border-b border-line bg-surface px-4">
          <p className="text-sm font-semibold text-ink">{x ? `${x.depot_code} · ${x.depot_name}` : "Loading depot…"}</p>
          <button type="button" autoFocus onClick={onClose} aria-label="Close depot detail" className="rounded-md p-2 text-muted hover:bg-surface-2">
            <X className="h-4 w-4" aria-hidden />
          </button>
        </div>
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {d.error ? (
            <ErrorState error={d.error} onRetry={d.retry} />
          ) : !x ? (
            <TableSkeleton rows={8} />
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <KpiCard label="Capacity used" value={fmtPct(x.capacity_used_pct)} hint={`${x.current_bus_count} / ${x.capacity} bays`} />
                <KpiCard label="Total trips" value={fmtInt(x.total_trips)} />
                <KpiCard label="Revenue" value={fmtUsdCompact(x.total_revenue)} />
                <KpiCard label="Charging sessions" value={fmtInt(x.total_charging_sessions)} hint={`${x.charging_ports} ports`} />
                <KpiCard label="Energy charged" value={fmtKwh(x.energy_charged_kwh)} />
                <KpiCard label="Avg charging duration" value={fmtMin(x.avg_charging_duration_min)} />
              </div>
              <ChartCard
                title="Charging by hour"
                summary={`Charging sessions per hour of day at ${x.depot_name}.`}
                empty={!x.charging_by_hour.length}
                height={200}
                table={{
                  rows: x.charging_by_hour,
                  rowKey: (r) => String(r.hour),
                  columns: [
                    { key: "hour", header: "Hour", render: (r) => fmtHour(r.hour) },
                    { key: "sessions", header: "Sessions", align: "right" },
                    { key: "kwh", header: "Energy", align: "right", render: (r) => fmtKwh(r.kwh) },
                  ],
                }}
              >
                <TimeChart
                  data={x.charging_by_hour}
                  xKey="hour"
                  xFormat={(h) => fmtHour(Number(h))}
                  yFormat={fmtInt}
                  height={200}
                  series={[{ key: "sessions", label: "Charging sessions", slot: 1, kind: "bar" }]}
                />
              </ChartCard>
              <Card title="Routes served" subtitle="Trips from buses based at this depot">
                <HBars
                  format={fmtUsdCompact}
                  rows={x.routes.slice(0, 10).map((r) => ({
                    key: r.route_id,
                    label: r.route_code,
                    sub: `${fmtInt(r.total_trips)} trips · ${fmtPct(r.avg_occupancy)}`,
                    value: r.total_revenue,
                    href: `/app/routes/${r.route_id}${search}`,
                  }))}
                />
              </Card>
              <Card title={`Buses (${x.buses.length})`}>
                <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {x.buses.map((b) => (
                    <li key={b.bus_id} className="rounded-lg border border-line p-2.5 text-xs">
                      <Link href={`/app/fleet/${b.bus_id}${search}`} className="font-semibold text-accent hover:underline">
                        {b.bus_code}
                      </Link>
                      <p className="truncate text-muted">{b.bus_type}</p>
                      <div className="mt-1 flex items-center justify-between">
                        <StatusBadge status={b.status} />
                        <span className="tabular text-ink">{fmtPct(b.battery_health)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function DepotsView() {
  const { query, ready } = useFilters();
  const [open, setOpen] = useState<string | null>(null);
  const depots = useApi<DepotRow[]>(ready ? "/depots" : null, { start_date: query.start_date, end_date: query.end_date });
  const list = depots.data ?? [];
  const sum = (k: keyof DepotRow) => list.reduce((a, d) => a + (Number(d[k]) || 0), 0);
  const L = depots.isLoading;

  return (
    <div className="space-y-5">
      <PageIntro>Depot-level operations: bus allocation against capacity, trips and revenue from based buses, and charging activity.</PageIntro>
      <KpiGrid cols={5}>
        <KpiCard label="Depots" loading={L} value={fmtInt(list.length)} hint={`${list.filter((d) => d.has_charging).length} with charging`} />
        <KpiCard label="Buses based / capacity" loading={L} value={`${fmtInt(sum("current_bus_count"))} / ${fmtInt(sum("capacity"))}`} />
        <KpiCard label="Total trips" loading={L} value={fmtInt(sum("total_trips"))} />
        <KpiCard label="Revenue" loading={L} value={fmtUsdCompact(sum("total_revenue"))} />
        <KpiCard label="Energy charged" loading={L} value={`${fmtCompact(sum("energy_charged_kwh"))} kWh`} hint={`${fmtInt(sum("total_charging_sessions"))} sessions`} />
      </KpiGrid>

      {depots.error ? (
        <Card>
          <ErrorState error={depots.error} onRetry={depots.retry} />
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
            {(L ? [] : list).map((d) => (
              <button
                key={d.depot_id}
                type="button"
                onClick={() => setOpen(d.depot_id)}
                className="rounded-xl border border-line bg-surface p-4 text-left transition-shadow hover:shadow-md"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{d.depot_name}</span>
                  {d.has_charging && <BatteryCharging className="h-4 w-4 text-accent" aria-label="Has charging" />}
                </div>
                <p className="text-xs text-muted">
                  {d.depot_code} · {d.charging_ports} charging ports
                </p>
                <div className="mt-3">
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="text-muted">Capacity used</span>
                    <span className="tabular font-medium text-ink">
                      {d.current_bus_count}/{d.capacity} · {fmtPct(d.capacity_used_pct)}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-surface-2">
                    <div className="h-2 rounded-full bg-[var(--accent)]" style={{ width: `${Math.min(100, d.capacity_used_pct)}%` }} />
                  </div>
                </div>
                <dl className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
                  <div>
                    <dt className="text-muted">Trips</dt>
                    <dd className="tabular font-medium text-ink">{fmtInt(d.total_trips)}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">Revenue</dt>
                    <dd className="tabular font-medium text-ink">{fmtUsdCompact(d.total_revenue)}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">Charging</dt>
                    <dd className="tabular font-medium text-ink">{fmtInt(d.total_charging_sessions)}</dd>
                  </div>
                </dl>
              </button>
            ))}
            {L && Array.from({ length: 8 }, (_, i) => <div key={i} className="skeleton h-40" />)}
          </div>

          <Card title="All depots" subtitle="Click a depot for charging profile, routes and buses">
            <DataTable
              caption="Depots"
              loading={L}
              rows={depots.data}
              rowKey={(d) => d.depot_id}
              onRowClick={(d) => setOpen(d.depot_id)}
              csvName="depots"
              pageSize={12}
              defaultSort={{ key: "total_revenue", dir: "desc" }}
              columns={[
                { key: "depot_name", header: "Depot" },
                { key: "depot_code", header: "Code" },
                { key: "capacity_used_pct", header: "Capacity used", align: "right", render: (d) => fmtPct(d.capacity_used_pct) },
                { key: "current_bus_count", header: "Buses", align: "right" },
                { key: "total_trips", header: "Trips", align: "right", render: (d) => fmtInt(d.total_trips) },
                { key: "total_passengers", header: "Passengers", align: "right", render: (d) => fmtInt(d.total_passengers) },
                { key: "total_revenue", header: "Revenue", align: "right", render: (d) => fmtUsd(d.total_revenue) },
                { key: "contribution", header: "Contribution", align: "right", render: (d) => fmtUsd(d.contribution) },
                { key: "on_time_rate_pct", header: "On-time", align: "right", render: (d) => fmtPct(d.on_time_rate_pct) },
                { key: "total_charging_sessions", header: "Charging sessions", align: "right", render: (d) => fmtInt(d.total_charging_sessions) },
                { key: "energy_charged_kwh", header: "Energy charged", align: "right", render: (d) => fmtKwh(d.energy_charged_kwh) },
              ]}
            />
          </Card>
        </>
      )}
      {open && <DepotDrawer depotId={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
