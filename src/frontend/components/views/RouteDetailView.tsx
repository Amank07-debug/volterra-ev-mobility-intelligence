"use client";

import { useState } from "react";
import { Breadcrumbs, Grid } from "@/components/app/PageHeader";
import { ChartCard } from "@/components/charts/ChartCard";
import { Heatmap, HBars, TimeChart } from "@/components/charts/Charts";
import { useTheme } from "@/components/app/ThemeProvider";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { StatusBadge } from "@/components/ui/Badge";
import { ErrorState } from "@/components/ui/States";
import { Tabs } from "@/components/ui/Tabs";
import { fmtDate, fmtHour, fmtInt, fmtKm, fmtMin, fmtPct, fmtPeriod, fmtUsd, fmtUsd2, fmtUsdCompact, fmtUsdKm, titleCase } from "@/lib/format";
import type { DelayedTrip, HeatCell, RouteAnalytics, RouteTrend } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { HOURS_5_23, weekHourCells } from "./shared";

type Grain = "day" | "week" | "month";
type Measure = "total_passengers" | "total_revenue" | "avg_occupancy" | "on_time_rate_pct";

export function RouteDetailView({ routeId }: { routeId: string }) {
  const { query, ready, search } = useFilters();
  const { chart } = useTheme();
  const [grain, setGrain] = useState<Grain>("week");
  const [measure, setMeasure] = useState<Measure>("total_passengers");
  const [offset, setOffset] = useState(0);
  const period = { start_date: query.start_date, end_date: query.end_date };
  const a = useApi<RouteAnalytics>(ready ? `/routes/${routeId}/analytics` : null, period);
  const trends = useApi<RouteTrend[]>(ready ? `/routes/${routeId}/trends` : null, { ...period, grain });
  const hourly = useApi<HeatCell[]>(ready ? `/routes/${routeId}/hourly` : null, period);
  const delays = useApi<DelayedTrip[]>(ready ? `/routes/${routeId}/delays` : null, { ...period, limit: 15, offset });
  const r = a.data;
  const L = a.isLoading;

  const fmtMeasure: Record<Measure, (v: number) => string> = {
    total_passengers: fmtInt,
    total_revenue: fmtUsdCompact,
    avg_occupancy: (v) => fmtPct(v),
    on_time_rate_pct: (v) => fmtPct(v),
  };

  if (a.error) {
    return (
      <div>
        <Breadcrumbs items={[{ label: "Routes", href: `/app/routes${search}` }, { label: "Route" }]} />
        <Card>
          <ErrorState error={a.error} onRetry={a.retry} />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <Breadcrumbs items={[{ label: "Routes", href: `/app/routes${search}` }, { label: r ? `${r.route_code} ${r.route_name}` : "Loading…" }]} />
        <h2 className="text-xl font-semibold text-ink">{r ? `${r.route_code} · ${r.route_name}` : "\u00a0"}</h2>
        {r && (
          <p className="mt-1 text-sm text-muted">
            {r.origin} → {r.destination} · {fmtKm(r.distance_km)} · {titleCase(r.difficulty_level)} difficulty · {titleCase(r.typical_demand)} demand
          </p>
        )}
      </div>

      <KpiGrid cols={5}>
        <KpiCard label="Total trips" loading={L} value={fmtInt(r?.total_trips)} hint={r ? `${fmtKm(r.total_km)} operated` : undefined} />
        <KpiCard label="Passengers" loading={L} value={fmtInt(r?.total_passengers)} />
        <KpiCard label="Revenue" loading={L} value={fmtUsdCompact(r?.total_revenue)} />
        <KpiCard label="Profitability" loading={L} value={fmtPct(r?.profitability_pct)} hint={r ? `${fmtUsdCompact(r.contribution)} contribution` : undefined} />
        <KpiCard label="Average occupancy" loading={L} value={fmtPct(r?.avg_occupancy)} />
        <KpiCard label="On-time rate (reliability)" loading={L} value={fmtPct(r?.on_time_rate_pct)} hint={r ? `delay rate ${fmtPct(r.delay_rate_pct)}` : undefined} />
        <KpiCard label="Average delay" loading={L} value={fmtMin(r?.avg_delay_minutes)} />
        <KpiCard label="Bookings" loading={L} value={fmtInt(r?.total_bookings)} hint={r ? `avg value ${fmtUsd2(r.avg_booking_value)}` : undefined} />
        <KpiCard label="Booking cancellation rate" loading={L} value={fmtPct(r?.cancellation_rate_pct)} />
        <KpiCard label="Revenue per km" loading={L} value={fmtUsdKm(r?.revenue_per_km)} hint={r ? `cost ${fmtUsdKm(r.cost_per_km)}` : undefined} />
      </KpiGrid>

      <ChartCard
        title="Trend"
        summary={`${titleCase(measure)} by ${grain} for this route.`}
        loading={trends.isLoading}
        error={trends.error}
        onRetry={trends.retry}
        empty={!trends.data?.length}
        dimmed={trends.isValidating}
        actions={
          <div className="flex flex-wrap gap-2">
            <Tabs
              label="Trend measure"
              size="sm"
              value={measure}
              onChange={setMeasure}
              tabs={[
                { key: "total_passengers", label: "Passengers" },
                { key: "total_revenue", label: "Revenue" },
                { key: "avg_occupancy", label: "Occupancy" },
                { key: "on_time_rate_pct", label: "On-time" },
              ]}
            />
            <Tabs
              label="Time grain"
              size="sm"
              value={grain}
              onChange={setGrain}
              tabs={[
                { key: "day", label: "Day" },
                { key: "week", label: "Week" },
                { key: "month", label: "Month" },
              ]}
            />
          </div>
        }
        table={{
          rows: trends.data ?? [],
          rowKey: (t) => t.period,
          csvName: "route-trend",
          columns: [
            { key: "period", header: "Period" },
            { key: "total_trips", header: "Trips", align: "right", render: (t) => fmtInt(t.total_trips) },
            { key: "total_passengers", header: "Passengers", align: "right", render: (t) => fmtInt(t.total_passengers) },
            { key: "total_revenue", header: "Revenue", align: "right", render: (t) => fmtUsd(t.total_revenue) },
            { key: "avg_occupancy", header: "Occupancy", align: "right", render: (t) => fmtPct(t.avg_occupancy) },
            { key: "on_time_rate_pct", header: "On-time", align: "right", render: (t) => fmtPct(t.on_time_rate_pct) },
          ],
        }}
      >
        <TimeChart
          data={trends.data ?? []}
          xKey="period"
          xFormat={fmtPeriod}
          yFormat={fmtMeasure[measure]}
          series={[{ key: measure, label: titleCase(measure.replace("_pct", "")), slot: 0, kind: grain === "month" ? "bar" : "area" }]}
        />
      </ChartCard>

      <Grid>
        <ChartCard
          title="Occupancy by weekday × hour"
          summary="Average occupancy on this route for each weekday and hour."
          loading={hourly.isLoading}
          error={hourly.error}
          onRetry={hourly.retry}
          empty={!hourly.data?.length}
          table={{
            rows: hourly.data ?? [],
            rowKey: (c) => `${c.dow}-${c.hour}`,
            columns: [
              { key: "dow", header: "Weekday (1=Mon)" },
              { key: "hour", header: "Hour", render: (c) => fmtHour(c.hour) },
              { key: "avg_occupancy", header: "Avg occupancy", align: "right", render: (c) => fmtPct(c.avg_occupancy) },
              { key: "total_trips", header: "Trips", align: "right", render: (c) => fmtInt(c.total_trips) },
              { key: "delay_rate_pct", header: "Delay rate", align: "right", render: (c) => fmtPct(c.delay_rate_pct) },
            ],
          }}
        >
          <Heatmap
            valueLabel="avg occupancy"
            colLabels={HOURS_5_23.map((h) => String(h).padStart(2, "0"))}
            describe={(d, h) => `${d} ${h}:00`}
            cells={weekHourCells(hourly.data ?? [], (c) => c.avg_occupancy, (c) => `${fmtInt(c.total_trips)} trips · delay rate ${fmtPct(c.delay_rate_pct)}`)}
          />
        </ChartCard>
        <Card title="Unit economics" subtitle="Revenue per km vs cost per km">
          {r ? (
            <div className="space-y-5">
              <HBars
                format={fmtUsdKm}
                rows={[
                  { key: "rev", label: "Revenue per km", value: r.revenue_per_km },
                  { key: "cost", label: "Cost per km", value: r.cost_per_km },
                ]}
                max={Math.max(r.revenue_per_km, r.cost_per_km) * 1.1}
                color={chart.series[0]}
              />
              <dl className="grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-lg bg-surface-2 p-3">
                  <dt className="text-xs text-muted">Contribution per km</dt>
                  <dd className="mt-1 text-lg font-semibold text-ink">{fmtUsdKm(r.revenue_per_km - r.cost_per_km)}</dd>
                </div>
                <div className="rounded-lg bg-surface-2 p-3">
                  <dt className="text-xs text-muted">Operating cost</dt>
                  <dd className="mt-1 text-lg font-semibold text-ink">{fmtUsdCompact(r.total_operating_cost)}</dd>
                </div>
              </dl>
              <p className="text-xs text-muted">
                Revenue per km = trip revenue ÷ kilometres operated; cost per km = operating cost (energy, crew, upkeep) ÷ kilometres operated.
              </p>
            </div>
          ) : (
            <div className="skeleton h-40" />
          )}
        </Card>
      </Grid>

      <Card title="Delayed trips" subtitle="Most delayed first">
        {delays.error ? (
          <ErrorState error={delays.error} onRetry={delays.retry} />
        ) : (
          <DataTable
            caption="Delayed trips on this route"
            loading={delays.isLoading}
            rows={delays.data}
            rowKey={(t) => t.trip_id}
            csvName="route-delayed-trips"
            server={delays.pagination ? { ...delays.pagination, onOffset: setOffset } : undefined}
            emptyMessage="No delayed trips in this period."
            columns={[
              { key: "date", header: "Date", render: (t) => fmtDate(t.date) },
              { key: "hour", header: "Hour", render: (t) => fmtHour(t.hour) },
              { key: "bus_code", header: "Bus" },
              { key: "delay_minutes", header: "Delay", align: "right", render: (t) => fmtMin(t.delay_minutes) },
              { key: "occupancy_rate", header: "Occupancy", align: "right", render: (t) => fmtPct(t.occupancy_rate) },
              { key: "status", header: "Status", render: (t) => <StatusBadge status={t.status} /> },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
