"use client";

import { Grid, PageIntro } from "@/components/app/PageHeader";
import { QuickFilters } from "@/components/app/QuickFilters";
import { ChartCard } from "@/components/charts/ChartCard";
import { HBars, TimeChart } from "@/components/charts/Charts";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { ErrorState } from "@/components/ui/States";
import { fmtKm, fmtPct, fmtPeriod, fmtSigned, fmtUsd, fmtUsdCompact, fmtUsdKm, titleCase } from "@/lib/format";
import type { FinanceMonthly, FinanceSegment, FinanceSummary, OverviewKpis, RevenueYoy, RoutePerformance } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

export function FinanceView() {
  const { query, ready, search } = useFilters();
  const sum = useApi<FinanceSummary, { note: string; energy_rate_per_kwh: number }>(ready ? "/finance/summary" : null, query);
  const deltas = useApi<OverviewKpis>(ready ? "/overview/kpis" : null, query);
  const monthly = useApi<FinanceMonthly[]>(ready ? "/finance/monthly" : null, query);
  const yoy = useApi<RevenueYoy[]>(ready ? "/finance/revenue-yoy" : null, query);
  const seg = useApi<FinanceSegment[]>(ready ? "/finance/by-segment" : null, query);
  const routes = useApi<RoutePerformance[]>(ready ? "/routes/performance" : null, { ...query, sort: "profitability_pct", order: "desc" });
  const s = sum.data;
  const L = sum.isLoading;
  const d = deltas.data?.kpis;

  return (
    <div className="space-y-5">
      <PageIntro actions={<QuickFilters />}>Revenue, operating cost, contribution and profitability. {sum.meta?.note ? `Note: ${sum.meta.note}.` : ""}</PageIntro>
      <KpiGrid cols={4}>
        <KpiCard label="Revenue" loading={L} value={fmtUsdCompact(s?.total_revenue)} change={d?.total_revenue?.change_pct} />
        <KpiCard label="Operating cost" loading={L} value={fmtUsdCompact(s?.total_operating_cost)} goodWhen="down" />
        <KpiCard label="Contribution" loading={L} value={fmtUsdCompact(s?.contribution)} change={d?.contribution?.change_pct} />
        <KpiCard label="Profitability" loading={L} value={fmtPct(s?.profitability_pct)} change={d?.profitability_pct?.change_pct} />
        <KpiCard label="Revenue per km" loading={L} value={fmtUsdKm(s?.revenue_per_km)} change={d?.revenue_per_km?.change_pct} />
        <KpiCard label="Cost per km" loading={L} value={fmtUsdKm(s?.cost_per_km)} hint={s ? `${fmtKm(s.total_km)} operated` : undefined} />
        <KpiCard label="Maintenance cost" loading={L} value={fmtUsdCompact(s?.maintenance_cost)} hint="reported separately" />
        <KpiCard label="Energy cost" loading={L} value={fmtUsdCompact(s?.energy_cost)} hint={sum.meta ? `at $${sum.meta.energy_rate_per_kwh}/kWh` : undefined} />
      </KpiGrid>

      <Grid>
        <ChartCard
          title="Revenue vs operating cost"
          subtitle="Monthly, USD"
          summary={`Monthly revenue and operating cost over ${monthly.data?.length ?? 0} months.`}
          loading={monthly.isLoading}
          error={monthly.error}
          onRetry={monthly.retry}
          empty={!monthly.data?.length}
          dimmed={monthly.isValidating}
          table={{
            rows: monthly.data ?? [],
            rowKey: (m) => m.period,
            csvName: "finance-monthly",
            columns: [
              { key: "period", header: "Month" },
              { key: "total_revenue", header: "Revenue", align: "right", render: (m) => fmtUsd(m.total_revenue) },
              { key: "total_operating_cost", header: "Operating cost", align: "right", render: (m) => fmtUsd(m.total_operating_cost) },
              { key: "contribution", header: "Contribution", align: "right", render: (m) => fmtUsd(m.contribution) },
              { key: "profitability_pct", header: "Profitability", align: "right", render: (m) => fmtPct(m.profitability_pct) },
              { key: "revenue_per_km", header: "Revenue/km", align: "right", render: (m) => fmtUsdKm(m.revenue_per_km) },
              { key: "cost_per_km", header: "Cost/km", align: "right", render: (m) => fmtUsdKm(m.cost_per_km) },
            ],
          }}
        >
          <TimeChart
            data={monthly.data ?? []}
            xKey="period"
            xFormat={fmtPeriod}
            yFormat={fmtUsdCompact}
            series={[
              { key: "total_revenue", label: "Revenue", slot: 0 },
              { key: "total_operating_cost", label: "Operating cost", slot: 1 },
            ]}
          />
        </ChartCard>
        <ChartCard
          title="Contribution by month"
          subtitle="Revenue minus operating cost"
          summary={`Monthly contribution over ${monthly.data?.length ?? 0} months.`}
          loading={monthly.isLoading}
          error={monthly.error}
          onRetry={monthly.retry}
          empty={!monthly.data?.length}
          dimmed={monthly.isValidating}
        >
          <TimeChart data={monthly.data ?? []} xKey="period" xFormat={fmtPeriod} yFormat={fmtUsdCompact} series={[{ key: "contribution", label: "Contribution", slot: 0, kind: "bar" }]} />
        </ChartCard>
      </Grid>

      <Grid>
        <ChartCard
          title="Revenue year over year"
          subtitle="Each month vs the same month a year earlier"
          summary={(yoy.data ?? []).map((y) => `${y.period}: ${fmtSigned(y.revenue_yoy_pct)}`).join(", ")}
          loading={yoy.isLoading}
          error={yoy.error}
          onRetry={yoy.retry}
          empty={!yoy.data?.length}
          dimmed={yoy.isValidating}
          table={{
            rows: yoy.data ?? [],
            rowKey: (y) => y.period,
            csvName: "revenue-yoy",
            columns: [
              { key: "period", header: "Month" },
              { key: "revenue", header: "Revenue", align: "right", render: (y) => fmtUsd(y.revenue) },
              { key: "revenue_prev_year", header: "Prior year", align: "right", render: (y) => fmtUsd(y.revenue_prev_year) },
              { key: "revenue_yoy_pct", header: "Revenue YoY %", align: "right", render: (y) => fmtSigned(y.revenue_yoy_pct) },
            ],
          }}
        >
          <TimeChart
            data={yoy.data ?? []}
            xKey="period"
            xFormat={fmtPeriod}
            yFormat={fmtUsdCompact}
            series={[
              { key: "revenue", label: "Revenue", slot: 0 },
              { key: "revenue_prev_year", label: "Same month, prior year", slot: 1, dashed: true },
            ]}
          />
        </ChartCard>
        <ChartCard
          title="Profitability by demand tier × difficulty"
          summary={(seg.data ?? []).map((x) => `${x.typical_demand}/${x.difficulty_level}: ${fmtPct(x.profitability_pct)}`).join(", ")}
          loading={seg.isLoading}
          error={seg.error}
          onRetry={seg.retry}
          empty={!seg.data?.length}
          dimmed={seg.isValidating}
          table={{
            rows: seg.data ?? [],
            rowKey: (x) => `${x.typical_demand}-${x.difficulty_level}`,
            csvName: "profitability-by-segment",
            columns: [
              { key: "typical_demand", header: "Demand tier", render: (x) => titleCase(x.typical_demand) },
              { key: "difficulty_level", header: "Difficulty", render: (x) => titleCase(x.difficulty_level) },
              { key: "total_revenue", header: "Revenue", align: "right", render: (x) => fmtUsd(x.total_revenue) },
              { key: "contribution", header: "Contribution", align: "right", render: (x) => fmtUsd(x.contribution) },
              { key: "profitability_pct", header: "Profitability", align: "right", render: (x) => fmtPct(x.profitability_pct) },
              { key: "revenue_per_km", header: "Revenue/km", align: "right", render: (x) => fmtUsdKm(x.revenue_per_km) },
              { key: "cost_per_km", header: "Cost/km", align: "right", render: (x) => fmtUsdKm(x.cost_per_km) },
            ],
          }}
        >
          <HBars
            format={(v) => fmtPct(v)}
            max={100}
            rows={[...(seg.data ?? [])]
              .sort((a, b) => b.profitability_pct - a.profitability_pct)
              .map((x) => ({
                key: `${x.typical_demand}-${x.difficulty_level}`,
                label: `${titleCase(x.typical_demand)} demand`,
                sub: `${titleCase(x.difficulty_level)} · ${fmtUsdCompact(x.total_revenue)}`,
                value: x.profitability_pct,
              }))}
          />
        </ChartCard>
      </Grid>

      <Card title="Route profitability ranking" subtitle="Sorted by profitability; click a route for detail">
        {routes.error ? (
          <ErrorState error={routes.error} onRetry={routes.retry} />
        ) : (
          <DataTable
            caption="Route profitability ranking"
            loading={routes.isLoading}
            rows={routes.data}
            rowKey={(r) => r.route_id}
            rowHref={(r) => `/app/routes/${r.route_id}${search}`}
            csvName="route-profitability"
            pageSize={10}
            defaultSort={{ key: "profitability_pct", dir: "desc" }}
            columns={[
              { key: "route_code", header: "Route" },
              { key: "route_name", header: "Name" },
              { key: "total_revenue", header: "Revenue", align: "right", render: (r) => fmtUsd(r.total_revenue) },
              { key: "total_operating_cost", header: "Operating cost", align: "right", render: (r) => fmtUsd(r.total_operating_cost) },
              { key: "contribution", header: "Contribution", align: "right", render: (r) => fmtUsd(r.contribution) },
              { key: "profitability_pct", header: "Profitability", align: "right", render: (r) => fmtPct(r.profitability_pct) },
              { key: "revenue_per_km", header: "Revenue/km", align: "right", render: (r) => fmtUsdKm(r.revenue_per_km) },
              { key: "cost_per_km", header: "Cost/km", align: "right", render: (r) => fmtUsdKm(r.cost_per_km) },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
