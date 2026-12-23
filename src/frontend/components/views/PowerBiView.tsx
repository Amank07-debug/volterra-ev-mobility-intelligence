"use client";

import { BarChart3, Database, FolderGit2, GitFork, Plug } from "lucide-react";
import { PageIntro } from "@/components/app/PageHeader";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { ErrorState } from "@/components/ui/States";
import type { KpiDefinition } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

const REPORT_PAGES = [
  ["Executive Overview", "Top-level KPIs with YoY and trends"],
  ["Operations", "Trip volume, passengers, occupancy, delays, cancellations"],
  ["Routes", "Route demand, revenue, occupancy, profitability"],
  ["Fleet", "Utilization, energy efficiency, downtime, maintenance frequency"],
  ["Customers", "New vs repeat, booking value, retention, CLV, RFM"],
  ["Finance", "Revenue, operating cost, contribution, profitability"],
  ["Energy", "Charging sessions, consumption, cost per km, anomalies"],
  ["ML Intelligence", "Forecast accuracy, maintenance risk, anomaly detection"],
];

const RELATIONSHIPS = [
  ["fact_trips", "dim_bus · dim_route · dim_date · dim_time"],
  ["fact_bookings", "dim_customer · dim_bus · dim_route · dim_date · dim_time · fact_trips"],
  ["fact_energy", "dim_bus · dim_date"],
  ["fact_maintenance", "dim_bus · dim_date"],
];

const DAX = [
  ["Revenue", "SUM(fact_trips[revenue])"],
  ["Revenue YoY %", "DIVIDE([Revenue] - [Revenue PY], [Revenue PY])"],
  ["On-Time Rate %", "DIVIDE(CALCULATE([Trip Count], fact_trips[delay_minutes] = 0), [Trip Count])"],
  ["Revenue per KM", "DIVIDE(SUM(fact_trips[revenue]), SUM(fact_trips[distance_km]))"],
  ["Profitability %", "DIVIDE([Contribution], [Revenue])"],
];

export function PowerBiView() {
  const { meta } = useFilters();
  const kpis = useApi<KpiDefinition[]>("/meta/kpis");
  const url = process.env.NEXT_PUBLIC_POWERBI_URL || meta?.powerbi_report_url || "";

  if (url) {
    return (
      <div className="space-y-4">
        <PageIntro>Embedded Power BI report. Measures follow the same KPI catalog as this app and the API.</PageIntro>
        <div className="overflow-hidden rounded-xl border border-line bg-surface">
          <iframe title="VOLTERRA Power BI report" src={url} className="h-[calc(100vh-12rem)] min-h-[600px] w-full" allowFullScreen />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageIntro>
        The Power BI layer is the deep-BI companion to this app: a star-schema semantic model over the same PostgreSQL warehouse, DAX measures that match
        the API&apos;s KPI definitions, and eight report pages. No report URL is configured, so here is what it contains and how to connect.
      </PageIntro>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card title="Semantic model">
          <div className="flex gap-3">
            <Database className="h-5 w-5 shrink-0 text-accent" aria-hidden />
            <p className="text-sm text-ink">
              6 dimensions (date, time, bus, route, depot, customer), 4 facts (trips, bookings, energy, maintenance) and 3 aggregate materialized views
              (mv_daily_ops, mv_route_performance, mv_fleet_health). DirectQuery for facts, Import for small dimensions.
            </p>
          </div>
        </Card>
        <Card title="Where the files live">
          <div className="flex gap-3">
            <FolderGit2 className="h-5 w-5 shrink-0 text-accent" aria-hidden />
            <p className="text-sm text-ink">
              The report, model definition and DAX live in <code className="rounded bg-surface-2 px-1 font-mono text-xs">src/powerbi/</code> of the repository;
              the specification is <code className="rounded bg-surface-2 px-1 font-mono text-xs">docs/POWER_BI.md</code>.
            </p>
          </div>
        </Card>
        <Card title="Embed it here">
          <div className="flex gap-3">
            <Plug className="h-5 w-5 shrink-0 text-accent" aria-hidden />
            <p className="text-sm text-ink">
              Set <code className="rounded bg-surface-2 px-1 font-mono text-xs">NEXT_PUBLIC_POWERBI_URL</code> (frontend) or{" "}
              <code className="rounded bg-surface-2 px-1 font-mono text-xs">POWERBI_REPORT_URL</code> (backend) to a Publish-to-web or embed URL and this page
              shows the live report.
            </p>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card title="Report pages" subtitle="8 pages aligned with the app sections">
          <ol className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {REPORT_PAGES.map(([t, d], i) => (
              <li key={t} className="flex gap-2.5 rounded-lg bg-surface-2 p-3">
                <span className="tabular grid h-6 w-6 shrink-0 place-items-center rounded-md bg-surface text-xs font-semibold text-muted">{i + 1}</span>
                <span>
                  <span className="flex items-center gap-1.5 text-sm font-medium text-ink">
                    <BarChart3 className="h-3.5 w-3.5 text-accent" aria-hidden />
                    {t}
                  </span>
                  <span className="text-xs text-muted">{d}</span>
                </span>
              </li>
            ))}
          </ol>
        </Card>
        <div className="space-y-4">
          <Card title="Star-schema relationships" subtitle="All many-to-one, single direction, active">
            <ul className="space-y-2 text-sm">
              {RELATIONSHIPS.map(([f, d]) => (
                <li key={f} className="flex flex-wrap items-center gap-2">
                  <GitFork className="h-4 w-4 text-muted" aria-hidden />
                  <code className="font-mono text-xs font-semibold text-ink">{f}</code>
                  <span className="text-xs text-muted">→ {d}</span>
                </li>
              ))}
            </ul>
          </Card>
          <Card title="Connect from Power BI Desktop">
            <ol className="list-decimal space-y-1.5 pl-5 text-sm text-ink">
              <li>Get Data → PostgreSQL database.</li>
              <li>
                Server <code className="rounded bg-surface-2 px-1 font-mono text-xs">localhost:55432</code> (or your host), database{" "}
                <code className="rounded bg-surface-2 px-1 font-mono text-xs">volterra</code>.
              </li>
              <li>Choose DirectQuery; select the dim_*, fact_* tables and mv_* views.</li>
              <li>Open the .pbip / template from src/powerbi to get relationships and measures.</li>
            </ol>
          </Card>
        </div>
      </div>

      <Card title="Sample DAX measures">
        <ul className="grid grid-cols-1 gap-2 lg:grid-cols-2">
          {DAX.map(([n, f]) => (
            <li key={n} className="rounded-lg border border-line p-3">
              <p className="text-xs font-medium text-ink">{n}</p>
              <code className="mt-1 block break-words font-mono text-[11px] text-muted">{f}</code>
            </li>
          ))}
        </ul>
      </Card>

      <Card title="KPI catalog — measure parity" subtitle="Live from /v1/meta/kpis: every Power BI measure uses these names, definitions and source columns">
        {kpis.error ? (
          <ErrorState error={kpis.error} onRetry={kpis.retry} />
        ) : (
          <DataTable
            caption="KPI catalog"
            loading={kpis.isLoading}
            rows={kpis.data}
            rowKey={(k) => k.key}
            csvName="kpi-catalog"
            pageSize={12}
            columns={[
              { key: "label", header: "Measure" },
              { key: "key", header: "API key", render: (k) => <code className="font-mono text-xs">{k.key}</code> },
              { key: "unit", header: "Unit" },
              { key: "definition", header: "Definition", className: "whitespace-normal min-w-[280px]" },
              { key: "source", header: "Source", value: (k) => `${k.source_table}.${k.source_column}`, render: (k) => <code className="font-mono text-xs text-muted">{k.source_table}.{k.source_column}</code> },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
