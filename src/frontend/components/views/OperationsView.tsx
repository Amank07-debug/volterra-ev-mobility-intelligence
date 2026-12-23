"use client";

import { useState } from "react";
import { ChartCard } from "@/components/charts/ChartCard";
import { Heatmap, SegmentedBar, TimeChart, type Series } from "@/components/charts/Charts";
import { Grid, PageIntro } from "@/components/app/PageHeader";
import { QuickFilters } from "@/components/app/QuickFilters";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { Tabs } from "@/components/ui/Tabs";
import { fmtHour, fmtInt, fmtMin, fmtNum, fmtPct, fmtPeriod, fmtUsd, titleCase } from "@/lib/format";
import type { DailyTrend, DelayBucket, HeatCell, HourlyProfile, OperationsSummary, StatusCount } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { HOURS_5_23, useStatusColors, weekHourCells } from "./shared";

type TrendMetric = "total_trips" | "total_passengers" | "avg_occupancy" | "delay_rate_pct";
const TREND_TABS: { key: TrendMetric; label: string }[] = [
  { key: "total_trips", label: "Trips" },
  { key: "total_passengers", label: "Passengers" },
  { key: "avg_occupancy", label: "Occupancy" },
  { key: "delay_rate_pct", label: "Delay rate" },
];

export function OperationsView() {
  const { query, ready } = useFilters();
  const status = useStatusColors();
  const [metric, setMetric] = useState<TrendMetric>("total_trips");
  const summary = useApi<OperationsSummary>(ready ? "/operations/summary" : null, query);
  const daily = useApi<DailyTrend[]>(ready ? "/operations/daily-trends" : null, { ...query, limit: 1000 });
  const hourly = useApi<HourlyProfile[]>(ready ? "/operations/hourly-profile" : null, query);
  const heat = useApi<HeatCell[]>(ready ? "/operations/heatmap" : null, query);
  const statuses = useApi<StatusCount[]>(ready ? "/operations/status-breakdown" : null, query);
  const delays = useApi<DelayBucket[]>(ready ? "/operations/delay-distribution" : null, query);
  const s = summary.data;
  const L = summary.isLoading;

  const metricFmt: Record<TrendMetric, (v: number) => string> = {
    total_trips: fmtInt,
    total_passengers: fmtInt,
    avg_occupancy: (v) => fmtPct(v),
    delay_rate_pct: (v) => fmtPct(v),
  };
  const trendSeries: Series<DailyTrend>[] = [
    { key: metric, label: TREND_TABS.find((t) => t.key === metric)!.label, slot: 0, kind: metric === "total_trips" ? "bar" : "line", format: metricFmt[metric] },
  ];
  const statusColor = (st: string) => (st === "completed" ? status.good : st === "delayed" ? status.warning : st === "cancelled" ? status.critical : "#9e9e9e");

  return (
    <div className="space-y-5">
      <PageIntro actions={<QuickFilters />}>Trip volume, passengers, occupancy, punctuality and cancellations for the selected period.</PageIntro>
      <KpiGrid cols={6}>
        <KpiCard label="Total trips" loading={L} value={fmtInt(s?.total_trips)} hint={s ? `${fmtInt(s.completed_trips)} completed` : undefined} />
        <KpiCard label="Passengers" loading={L} value={fmtInt(s?.total_passengers)} />
        <KpiCard label="Average occupancy" loading={L} value={fmtPct(s?.avg_occupancy)} />
        <KpiCard label="On-time rate (reliability)" loading={L} value={fmtPct(s?.on_time_rate_pct)} hint={s ? `${fmtInt(s.delayed_trips)} delayed trips` : undefined} />
        <KpiCard label="Average delay" loading={L} value={fmtMin(s?.avg_delay_minutes)} hint="across all trips" />
        <KpiCard label="Booking cancellation rate" loading={L} value={fmtPct(s?.cancellation_rate_pct)} hint={s ? `${fmtInt(s.cancelled_trips)} trips cancelled` : undefined} />
      </KpiGrid>

      <ChartCard
        title="Daily trends"
        subtitle="Pick a measure — each is plotted on its own axis"
        summary={`Daily ${metric.replace(/_/g, " ")} over ${daily.data?.length ?? 0} days.`}
        loading={daily.isLoading}
        error={daily.error}
        onRetry={daily.retry}
        empty={!daily.data?.length}
        dimmed={daily.isValidating}
        actions={<Tabs label="Daily trend measure" size="sm" tabs={TREND_TABS} value={metric} onChange={setMetric} />}
        table={{
          rows: daily.data ?? [],
          rowKey: (r) => r.date,
          csvName: "operations-daily-trends",
          columns: [
            { key: "date", header: "Date" },
            { key: "total_trips", header: "Trips", align: "right", render: (r) => fmtInt(r.total_trips) },
            { key: "total_passengers", header: "Passengers", align: "right", render: (r) => fmtInt(r.total_passengers) },
            { key: "avg_occupancy", header: "Avg occupancy", align: "right", render: (r) => fmtPct(r.avg_occupancy) },
            { key: "delay_rate_pct", header: "Delay rate", align: "right", render: (r) => fmtPct(r.delay_rate_pct) },
            { key: "avg_delay_minutes", header: "Avg delay", align: "right", render: (r) => fmtMin(r.avg_delay_minutes) },
            { key: "total_revenue", header: "Revenue", align: "right", render: (r) => fmtUsd(r.total_revenue) },
          ],
        }}
      >
        <TimeChart data={daily.data ?? []} xKey="date" xFormat={fmtPeriod} yFormat={metricFmt[metric]} series={trendSeries} height={280} />
      </ChartCard>

      <Grid>
        <ChartCard
          title="Hourly profile"
          subtitle="Average occupancy by hour of day"
          summary={`Peak occupancy hour: ${
            hourly.data?.length ? fmtHour([...hourly.data].sort((a, b) => b.avg_occupancy - a.avg_occupancy)[0].hour) : "n/a"
          }.`}
          loading={hourly.isLoading}
          error={hourly.error}
          onRetry={hourly.retry}
          empty={!hourly.data?.length}
          dimmed={hourly.isValidating}
          table={{
            rows: hourly.data ?? [],
            rowKey: (r) => String(r.hour),
            columns: [
              { key: "hour", header: "Hour", render: (r) => fmtHour(r.hour) },
              { key: "period", header: "Period", render: (r) => titleCase(r.period) },
              { key: "total_trips", header: "Trips", align: "right", render: (r) => fmtInt(r.total_trips) },
              { key: "total_passengers", header: "Passengers", align: "right", render: (r) => fmtInt(r.total_passengers) },
              { key: "avg_occupancy", header: "Avg occupancy", align: "right", render: (r) => fmtPct(r.avg_occupancy) },
              { key: "delay_rate_pct", header: "Delay rate", align: "right", render: (r) => fmtPct(r.delay_rate_pct) },
            ],
          }}
        >
          <TimeChart
            data={hourly.data ?? []}
            xKey="hour"
            xFormat={(h) => fmtHour(Number(h))}
            yFormat={(v) => fmtPct(v, 0)}
            series={[{ key: "avg_occupancy", label: "Average occupancy", slot: 0, kind: "bar", format: (v) => fmtPct(v) }]}
          />
        </ChartCard>
        <ChartCard
          title="Occupancy heatmap"
          subtitle="Weekday × hour, average occupancy"
          summary="Average occupancy for each weekday and hour between 05:00 and 23:00."
          loading={heat.isLoading}
          error={heat.error}
          onRetry={heat.retry}
          empty={!heat.data?.length}
          dimmed={heat.isValidating}
          table={{
            rows: heat.data ?? [],
            rowKey: (r) => `${r.dow}-${r.hour}`,
            columns: [
              { key: "day", header: "Day" },
              { key: "hour", header: "Hour", render: (r) => fmtHour(r.hour) },
              { key: "avg_occupancy", header: "Avg occupancy", align: "right", render: (r) => fmtPct(r.avg_occupancy) },
              { key: "total_trips", header: "Trips", align: "right", render: (r) => fmtInt(r.total_trips) },
            ],
          }}
        >
          <Heatmap
            valueLabel="avg occupancy"
            colLabels={HOURS_5_23.map((h) => String(h).padStart(2, "0"))}
            describe={(d, h) => `${d} ${h}:00`}
            cells={weekHourCells(heat.data ?? [], (r) => r.avg_occupancy, (r) => `${fmtInt(r.total_trips)} trips`)}
          />
        </ChartCard>
      </Grid>

      <Grid>
        <ChartCard
          title="Delay distribution"
          subtitle="Delayed trips by minutes late"
          summary={(delays.data ?? []).map((d) => `${d.bucket} min: ${d.trips}`).join(", ")}
          loading={delays.isLoading}
          error={delays.error}
          onRetry={delays.retry}
          empty={!delays.data?.length}
          table={{
            rows: delays.data ?? [],
            rowKey: (r) => r.bucket,
            columns: [
              { key: "bucket", header: "Minutes late" },
              { key: "trips", header: "Trips", align: "right", render: (r) => fmtInt(r.trips) },
            ],
          }}
        >
          <TimeChart
            data={delays.data ?? []}
            xKey="bucket"
            xFormat={(b) => `${b} min`}
            yFormat={fmtInt}
            series={[{ key: "trips", label: "Delayed trips", slot: 0, kind: "bar" }]}
          />
        </ChartCard>
        <Card title="Trip status breakdown" subtitle="All trips in the period">
          {statuses.data ? (
            <SegmentedBar format={fmtInt} items={statuses.data.map((x) => ({ label: titleCase(x.status), value: x.trips, color: statusColor(x.status) }))} />
          ) : null}
          <div className="mt-5">
            <DataTable
              caption="Trip status counts"
              loading={statuses.isLoading}
              rows={statuses.data}
              rowKey={(r) => r.status}
              csvName="trip-status"
              dense
              columns={[
                { key: "status", header: "Status", render: (r) => titleCase(r.status) },
                { key: "trips", header: "Trips", align: "right", render: (r) => fmtInt(r.trips) },
                {
                  key: "share",
                  header: "Share",
                  align: "right",
                  value: (r) => r.trips,
                  render: (r) => fmtPct((r.trips / (statuses.data ?? []).reduce((a, b) => a + b.trips, 0)) * 100),
                },
              ]}
            />
          </div>
          {s && (
            <p className="mt-3 text-xs text-muted">
              {fmtInt(s.total_bookings)} bookings, {fmtInt(s.cancelled_bookings)} cancelled ({fmtNum(s.cancellation_rate_pct)}%).
            </p>
          )}
        </Card>
      </Grid>
    </div>
  );
}
