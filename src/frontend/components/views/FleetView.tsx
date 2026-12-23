"use client";

import { LayoutGrid, Search, Table2 } from "lucide-react";
import Link from "next/link";
import { useDeferredValue, useState } from "react";
import { Grid, PageIntro } from "@/components/app/PageHeader";
import { ChartCard } from "@/components/charts/ChartCard";
import { HBars, SegmentedBar, TimeChart } from "@/components/charts/Charts";
import { BandBadge, RiskBadge, StatusBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { Select } from "@/components/ui/Select";
import { ErrorState, EmptyState } from "@/components/ui/States";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { fmtDate, fmtHours, fmtInt, fmtKm, fmtKwhKm, fmtNum, fmtPct, fmtPeriod, fmtProb, fmtUsdCompact, titleCase } from "@/lib/format";
import type { BusRow, Composition, FleetAvailability, MaintenanceSummary } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { bandColor, useStatusColors } from "./shared";

function BusTile({ b, href }: { b: BusRow; href: string }) {
  const status = useStatusColors();
  return (
    <Link
      href={href}
      className="block rounded-xl border border-line bg-surface p-3.5 transition-shadow hover:shadow-md"
      style={{ borderLeft: `4px solid ${bandColor(b.health_band, status)}` }}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-ink">{b.bus_code}</span>
        <StatusBadge status={b.status} />
      </div>
      <p className="mt-0.5 truncate text-xs text-muted">
        {b.bus_type} · {b.depot_name ?? "No depot"}
      </p>
      <div className="mt-3 flex items-end justify-between">
        <div>
          <p className="text-[11px] text-muted">Health score</p>
          <p className="text-2xl font-semibold text-ink">{b.health_score}</p>
        </div>
        <BandBadge band={b.health_band} />
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
        <div>
          <dt className="text-muted">Battery</dt>
          <dd className="tabular font-medium text-ink">{fmtPct(b.battery_health)}</dd>
        </div>
        <div>
          <dt className="text-muted">Mileage</dt>
          <dd className="tabular font-medium text-ink">{fmtNum(b.current_mileage / 1000, 0)}k km</dd>
        </div>
        <div>
          <dt className="text-muted">Risk</dt>
          <dd className="tabular font-medium text-ink">{fmtProb(b.maintenance_probability)}</dd>
        </div>
      </dl>
    </Link>
  );
}

export function FleetView() {
  const { query, ready, search: carry } = useFilters();
  const status = useStatusColors();
  const [view, setView] = useState<"table" | "grid">("table");
  const [busStatus, setBusStatus] = useState("");
  const [band, setBand] = useState("");
  const [text, setText] = useState("");
  const q = useDeferredValue(text);
  const period = { start_date: query.start_date, end_date: query.end_date, depot_id: query.depot_id };
  const avail = useApi<FleetAvailability>(ready ? "/fleet/availability" : null, period);
  const buses = useApi<BusRow[], { bands: Record<string, number> }>(ready ? "/fleet/buses" : null, {
    ...period,
    status: busStatus,
    band,
    search: q.trim(),
    limit: 500,
    sort: "bus_code",
  });
  const comp = useApi<Composition[]>("/fleet/composition");
  const maint = useApi<MaintenanceSummary>(ready ? "/fleet/maintenance/summary" : null, period);
  const a = avail.data;
  const L = avail.isLoading;
  const bands = buses.meta?.bands;

  return (
    <div className="space-y-5">
      <PageIntro>Availability, utilization, health and maintenance for every bus. Health bands: green healthy, yellow attention, red action required.</PageIntro>
      <KpiGrid cols={6}>
        <KpiCard label="Fleet availability" loading={L} value={fmtPct(a?.fleet_availability_pct)} hint={a ? `${a.active_buses} active · ${a.in_maintenance} in maintenance · ${a.retired} retired` : undefined} />
        <KpiCard label="Fleet utilization" loading={L} value={fmtPct(a?.avg_utilization_pct)} hint="bus-days with ≥1 trip" />
        <KpiCard label="Kilometres operated" loading={L} value={fmtKm(a?.total_km)} hint={a ? `${fmtInt(a.km_per_bus)} km per bus` : undefined} />
        <KpiCard label="Energy per km" loading={L} value={fmtKwhKm(a?.avg_energy_per_km)} />
        <KpiCard label="Maintenance events" loading={L} value={fmtInt(a?.maintenance_events)} hint={a ? `${fmtNum(a.maintenance_per_100_buses)} per 100 buses` : undefined} />
        <KpiCard label="Downtime" loading={L} value={fmtHours(a?.downtime_hours)} hint={a ? `${fmtUsdCompact(a.maintenance_cost)} maintenance cost` : undefined} />
      </KpiGrid>

      <Grid cols={3}>
        <Card title="Health bands" subtitle="Buses matching the current filters">
          {bands ? (
            <SegmentedBar
              format={fmtInt}
              items={(["healthy", "attention", "action_required"] as const).map((b) => ({ label: titleCase(b), value: bands[b] ?? 0, color: bandColor(b, status) }))}
            />
          ) : (
            <div className="skeleton h-24" />
          )}
        </Card>
        <ChartCard
          title="Composition by bus type"
          summary={(comp.data ?? []).map((c) => `${c.bus_type}: ${c.buses} buses`).join(", ")}
          loading={comp.isLoading}
          error={comp.error}
          onRetry={comp.retry}
          height={160}
          table={{
            rows: comp.data ?? [],
            rowKey: (c) => c.bus_type,
            columns: [
              { key: "bus_type", header: "Bus type" },
              { key: "buses", header: "Buses", align: "right" },
              { key: "active", header: "Active", align: "right" },
              { key: "avg_battery_health", header: "Avg battery health", align: "right", render: (c) => fmtPct(c.avg_battery_health) },
              { key: "battery_capacity_kwh", header: "Battery (kWh)", align: "right", render: (c) => fmtInt(c.battery_capacity_kwh) },
            ],
          }}
        >
          <HBars rows={(comp.data ?? []).map((c) => ({ key: c.bus_type, label: c.bus_type, sub: `${c.active} active`, value: c.buses }))} format={(v) => `${v} buses`} />
        </ChartCard>
        <ChartCard
          title="Maintenance by month"
          summary={(maint.data?.by_month ?? []).map((m) => `${m.period}: ${m.maintenance_events} events`).join(", ")}
          loading={maint.isLoading}
          error={maint.error}
          onRetry={maint.retry}
          height={180}
          table={{
            rows: maint.data?.by_issue_type ?? [],
            rowKey: (m) => m.issue_type,
            csvName: "maintenance-by-issue",
            columns: [
              { key: "issue_type", header: "Issue type", render: (m) => titleCase(m.issue_type) },
              { key: "maintenance_events", header: "Events", align: "right" },
              { key: "severe_events", header: "Severe", align: "right" },
              { key: "downtime_hours", header: "Downtime", align: "right", render: (m) => fmtHours(m.downtime_hours) },
              { key: "maintenance_cost", header: "Cost", align: "right", render: (m) => fmtUsdCompact(m.maintenance_cost) },
            ],
          }}
        >
          <TimeChart data={maint.data?.by_month ?? []} xKey="period" xFormat={fmtPeriod} yFormat={fmtInt} height={180} series={[{ key: "maintenance_events", label: "Maintenance events", slot: 0, kind: "bar" }]} />
        </ChartCard>
      </Grid>

      <Card
        title="Buses"
        subtitle={buses.pagination ? `${buses.pagination.total} buses` : undefined}
        actions={
          <div className="inline-flex rounded-lg border border-line p-0.5" role="group" aria-label="Layout">
            <button
              type="button"
              aria-pressed={view === "table"}
              aria-label="Table view"
              onClick={() => setView("table")}
              className={`rounded-md p-1.5 ${view === "table" ? "bg-surface-2 text-ink" : "text-muted"}`}
            >
              <Table2 className="h-4 w-4" aria-hidden />
            </button>
            <button
              type="button"
              aria-pressed={view === "grid"}
              aria-label="Grid view"
              onClick={() => setView("grid")}
              className={`rounded-md p-1.5 ${view === "grid" ? "bg-surface-2 text-ink" : "text-muted"}`}
            >
              <LayoutGrid className="h-4 w-4" aria-hidden />
            </button>
          </div>
        }
      >
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <label className="relative">
            <span className="sr-only">Search buses</span>
            <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-muted" aria-hidden />
            <input
              type="search"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Search code, type, depot…"
              className="h-8 w-60 rounded-md border border-line bg-surface pl-8 pr-2 text-sm text-ink placeholder:text-muted"
            />
          </label>
          <Select
            label="Status"
            value={busStatus}
            onChange={setBusStatus}
            allLabel="All"
            options={["active", "maintenance", "retired"].map((s) => ({ value: s, label: titleCase(s) }))}
          />
          <Select
            label="Health band"
            value={band}
            onChange={setBand}
            allLabel="All"
            options={["healthy", "attention", "action_required"].map((s) => ({ value: s, label: titleCase(s) }))}
          />
        </div>
        {buses.error ? (
          <ErrorState error={buses.error} onRetry={buses.retry} />
        ) : view === "grid" ? (
          buses.isLoading ? (
            <TableSkeleton />
          ) : !buses.data?.length ? (
            <EmptyState message="No buses match these filters." />
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
              {buses.data.map((b) => (
                <BusTile key={b.bus_id} b={b} href={`/app/fleet/${b.bus_id}${carry}`} />
              ))}
            </div>
          )
        ) : (
          <DataTable
            caption="Buses"
            loading={buses.isLoading}
            rows={buses.data}
            rowKey={(b) => b.bus_id}
            rowHref={(b) => `/app/fleet/${b.bus_id}${carry}`}
            csvName="fleet-buses"
            pageSize={15}
            defaultSort={{ key: "health_score", dir: "asc" }}
            emptyMessage="No buses match these filters."
            columns={[
              { key: "bus_code", header: "Bus" },
              { key: "bus_type", header: "Type" },
              { key: "depot_name", header: "Depot" },
              { key: "status", header: "Status", render: (b) => <StatusBadge status={b.status} /> },
              { key: "health_score", header: "Health", align: "right" },
              { key: "health_band", header: "Band", render: (b) => <BandBadge band={b.health_band} /> },
              { key: "battery_health", header: "Battery", align: "right", render: (b) => fmtPct(b.battery_health) },
              { key: "current_mileage", header: "Mileage", align: "right", render: (b) => fmtKm(b.current_mileage) },
              { key: "energy_per_km_30d", header: "Energy/km (30d)", align: "right", render: (b) => fmtKwhKm(b.energy_per_km_30d) },
              { key: "last_maintenance", header: "Last maintenance", render: (b) => fmtDate(b.last_maintenance) },
              { key: "maintenance_probability", header: "Risk prob.", align: "right", render: (b) => fmtProb(b.maintenance_probability) },
              { key: "maintenance_risk", header: "Risk", render: (b) => <RiskBadge level={b.maintenance_risk} /> },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
