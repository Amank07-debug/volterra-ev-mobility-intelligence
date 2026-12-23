"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { ChartCard } from "@/components/charts/ChartCard";
import { HBars, SegmentedBar, TimeChart } from "@/components/charts/Charts";
import { Grid } from "@/components/app/PageHeader";
import { Card } from "@/components/ui/Card";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { RiskBadge } from "@/components/ui/Badge";
import { ErrorState } from "@/components/ui/States";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { fmtInt, fmtKwhKm, fmtPct, fmtPeriod, fmtProb, fmtUsdCompact, fmtUsdKm, titleCase } from "@/lib/format";
import type { BusRow, MaintenanceRisk, MonthlyOverview, OverviewKpis, RoutePerformance, StatusCount } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { bandColor, useStatusColors } from "./shared";

const KPI_TILES: { key: string; label: string; fmt: (v: number) => string; good: "up" | "down" | "neutral" }[] = [
  { key: "total_revenue", label: "Revenue", fmt: fmtUsdCompact, good: "up" },
  { key: "total_trips", label: "Total trips", fmt: fmtInt, good: "up" },
  { key: "total_passengers", label: "Passengers", fmt: fmtInt, good: "up" },
  { key: "avg_occupancy", label: "Average occupancy", fmt: (v) => fmtPct(v), good: "up" },
  { key: "on_time_rate_pct", label: "On-time rate (reliability)", fmt: (v) => fmtPct(v), good: "up" },
  { key: "profitability_pct", label: "Profitability", fmt: (v) => fmtPct(v), good: "up" },
  { key: "revenue_per_km", label: "Revenue per km", fmt: fmtUsdKm, good: "up" },
  { key: "contribution", label: "Contribution", fmt: fmtUsdCompact, good: "up" },
  { key: "avg_energy_per_km", label: "Energy per km", fmt: fmtKwhKm, good: "down" },
  { key: "cancellation_rate_pct", label: "Booking cancellation rate", fmt: (v) => fmtPct(v), good: "down" },
  { key: "total_km", label: "Kilometres operated", fmt: fmtInt, good: "neutral" },
];

export function OverviewView() {
  const { query, ready, search } = useFilters();
  const status = useStatusColors();
  const kpis = useApi<OverviewKpis, { period: string; previous_period: string }>(ready ? "/overview/kpis" : null, query);
  const monthly = useApi<MonthlyOverview[]>(ready ? "/overview/monthly" : null, query);
  const statuses = useApi<StatusCount[]>(ready ? "/operations/status-breakdown" : null, query);
  const routes = useApi<RoutePerformance[]>(ready ? "/routes/performance" : null, { ...query, sort: "total_revenue", order: "desc" });
  const bands = useApi<BusRow[], { bands: Record<string, number> }>(ready ? "/fleet/buses" : null, { ...query, limit: 1 });
  const risk = useApi<MaintenanceRisk[]>("/ml/maintenance-risk", { threshold: 0, limit: 5 });

  const k = kpis.data?.kpis;
  const statusColor = (s: string) => (s === "completed" ? status.good : s === "delayed" ? status.warning : s === "cancelled" ? status.critical : "#9e9e9e");

  return (
    <div className="space-y-5">
      {kpis.error ? (
        <Card>
          <ErrorState error={kpis.error} onRetry={kpis.retry} />
        </Card>
      ) : (
        <KpiGrid cols={6}>
          {KPI_TILES.map((t) => (
            <KpiCard
              key={t.key}
              label={t.label}
              loading={kpis.isLoading}
              value={k?.[t.key]?.value != null ? t.fmt(k[t.key].value as number) : "—"}
              change={k?.[t.key]?.change_pct}
              goodWhen={t.good}
              previousLabel="vs prev. period"
            />
          ))}
          <KpiCard
            label="Fleet availability"
            loading={kpis.isLoading}
            value={fmtPct(kpis.data?.fleet.fleet_availability_pct)}
            hint={kpis.data ? `${kpis.data.fleet.active_buses} of ${kpis.data.fleet.total_buses} buses active` : undefined}
          />
        </KpiGrid>
      )}
      {kpis.meta?.previous_period && <p className="-mt-2 text-xs text-muted">Changes compare {kpis.meta.period} with {kpis.meta.previous_period}.</p>}

      <Grid>
        <ChartCard
          title="Revenue vs operating cost by month"
          subtitle="Both in USD on one axis; the gap is contribution"
          summary={`Monthly revenue and operating cost for ${monthly.data?.length ?? 0} months.`}
          loading={monthly.isLoading}
          error={monthly.error}
          onRetry={monthly.retry}
          empty={!monthly.data?.length}
          dimmed={monthly.isValidating}
          table={{
            rows: monthly.data ?? [],
            rowKey: (r) => r.period,
            csvName: "monthly-revenue-cost",
            columns: [
              { key: "period", header: "Month" },
              { key: "total_revenue", header: "Revenue", align: "right", render: (r) => fmtUsdCompact(r.total_revenue) },
              { key: "total_operating_cost", header: "Operating cost", align: "right", render: (r) => fmtUsdCompact(r.total_operating_cost) },
            ],
          }}
        >
          <TimeChart
            data={monthly.data ?? []}
            xKey="period"
            xFormat={fmtPeriod}
            yFormat={fmtUsdCompact}
            series={[
              { key: "total_revenue", label: "Revenue", slot: 0, kind: "area" },
              { key: "total_operating_cost", label: "Operating cost", slot: 1 },
            ]}
          />
        </ChartCard>
        <ChartCard
          title="Trips by month"
          summary={`Monthly trip counts for ${monthly.data?.length ?? 0} months.`}
          loading={monthly.isLoading}
          error={monthly.error}
          onRetry={monthly.retry}
          empty={!monthly.data?.length}
          dimmed={monthly.isValidating}
          table={{
            rows: monthly.data ?? [],
            rowKey: (r) => r.period,
            columns: [
              { key: "period", header: "Month" },
              { key: "total_trips", header: "Trips", align: "right", render: (r) => fmtInt(r.total_trips) },
              { key: "total_passengers", header: "Passengers", align: "right", render: (r) => fmtInt(r.total_passengers) },
              { key: "on_time_rate_pct", header: "On-time rate", align: "right", render: (r) => fmtPct(r.on_time_rate_pct) },
            ],
          }}
        >
          <TimeChart data={monthly.data ?? []} xKey="period" xFormat={fmtPeriod} yFormat={fmtInt} series={[{ key: "total_trips", label: "Trips", slot: 0, kind: "bar" }]} />
        </ChartCard>
      </Grid>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ChartCard
          title="Trip status"
          summary={(statuses.data ?? []).map((s) => `${s.status}: ${s.trips}`).join(", ")}
          loading={statuses.isLoading}
          error={statuses.error}
          onRetry={statuses.retry}
          empty={!statuses.data?.length}
          height={90}
        >
          <SegmentedBar
            format={fmtInt}
            items={(statuses.data ?? []).map((s) => ({ label: titleCase(s.status), value: s.trips, color: statusColor(s.status) }))}
          />
          <Link href={`/app/operations${search}`} className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
            Operations detail <ArrowRight className="h-3 w-3" aria-hidden />
          </Link>
        </ChartCard>
        <ChartCard
          title="Fleet health bands"
          subtitle="Composite health score per bus"
          summary={Object.entries(bands.meta?.bands ?? {})
            .map(([b, n]) => `${b}: ${n}`)
            .join(", ")}
          loading={bands.isLoading}
          error={bands.error}
          onRetry={bands.retry}
          height={90}
        >
          <SegmentedBar
            format={fmtInt}
            items={(["healthy", "attention", "action_required"] as const).map((b) => ({
              label: titleCase(b),
              value: bands.meta?.bands?.[b] ?? 0,
              color: bandColor(b, status),
            }))}
          />
          <Link href={`/app/fleet${search}`} className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
            Fleet detail <ArrowRight className="h-3 w-3" aria-hidden />
          </Link>
        </ChartCard>
        <Card title="Maintenance risk — top 5" subtitle="Probability of a maintenance event in the next 30 days">
          {risk.error ? (
            <ErrorState error={risk.error} onRetry={risk.retry} compact />
          ) : risk.isLoading ? (
            <TableSkeleton rows={5} />
          ) : (
            <ul className="divide-y divide-line">
              {(risk.data ?? []).map((r) => (
                <li key={r.bus_id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <Link href={`/app/fleet/${r.bus_id}${search}`} className="font-medium text-accent hover:underline">
                    {r.bus_code}
                  </Link>
                  <span className="hidden truncate text-xs text-muted sm:inline">{r.bus_type}</span>
                  <span className="tabular ml-auto font-medium">{fmtProb(r.probability)}</span>
                  <RiskBadge level={r.maintenance_risk} />
                </li>
              ))}
            </ul>
          )}
          <Link href={`/app/ml${search}`} className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
            ML Intelligence <ArrowRight className="h-3 w-3" aria-hidden />
          </Link>
        </Card>
      </div>

      <ChartCard
        title="Top routes by revenue"
        summary={(routes.data ?? [])
          .slice(0, 8)
          .map((r) => `${r.route_code}: ${fmtUsdCompact(r.total_revenue)}`)
          .join(", ")}
        loading={routes.isLoading}
        error={routes.error}
        onRetry={routes.retry}
        empty={!routes.data?.length}
        dimmed={routes.isValidating}
        actions={
          <Link href={`/app/routes${search}`} className="text-xs font-medium text-accent hover:underline">
            All routes
          </Link>
        }
      >
        <div className="grid grid-cols-1 gap-x-10 gap-y-2.5 md:grid-cols-2">
          <HBars
            format={fmtUsdCompact}
            max={routes.data?.[0]?.total_revenue}
            rows={(routes.data ?? []).slice(0, 4).map((r) => ({
              key: r.route_id,
              label: r.route_code,
              sub: r.route_name,
              value: r.total_revenue,
              href: `/app/routes/${r.route_id}${search}`,
            }))}
          />
          <HBars
            format={fmtUsdCompact}
            max={routes.data?.[0]?.total_revenue}
            rows={(routes.data ?? []).slice(4, 8).map((r) => ({
              key: r.route_id,
              label: r.route_code,
              sub: r.route_name,
              value: r.total_revenue,
              href: `/app/routes/${r.route_id}${search}`,
            }))}
          />
        </div>
      </ChartCard>
    </div>
  );
}
