"use client";

import { AlertTriangle, Sparkles, Wrench } from "lucide-react";
import { useState } from "react";
import { useAsk } from "@/components/app/AskContext";
import { Breadcrumbs, Grid } from "@/components/app/PageHeader";
import { ChartCard } from "@/components/charts/ChartCard";
import { TimeChart } from "@/components/charts/Charts";
import { BandBadge, RiskBadge, StatusBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { ErrorState, EmptyState } from "@/components/ui/States";
import { TableSkeleton } from "@/components/ui/Skeleton";
import {
  fmtDate,
  fmtHour,
  fmtHours,
  fmtInt,
  fmtKm,
  fmtKwhKm,
  fmtMin,
  fmtNum,
  fmtPct,
  fmtPeriod,
  fmtProb,
  fmtUsd2,
  fmtUsdCompact,
  titleCase,
} from "@/lib/format";
import type { BusHealth, BusTimeseries, BusTrip, MaintenanceEvent } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { bandColor, useStatusColors } from "./shared";

function HealthGauge({ score, band }: { score: number; band: string }) {
  const status = useStatusColors();
  const r = 52;
  const c = Math.PI * r;
  return (
    <svg viewBox="0 0 130 76" className="w-40" role="img" aria-label={`Health score ${score} of 100`}>
      <path d={`M13,68 A${r},${r} 0 0 1 117,68`} fill="none" stroke="var(--line)" strokeWidth={10} strokeLinecap="round" />
      <path
        d={`M13,68 A${r},${r} 0 0 1 117,68`}
        fill="none"
        stroke={bandColor(band, status)}
        strokeWidth={10}
        strokeLinecap="round"
        strokeDasharray={`${(score / 100) * c} ${c}`}
      />
      <text x={65} y={62} textAnchor="middle" fontSize={26} fontWeight={600} fill="var(--ink)">
        {score}
      </text>
    </svg>
  );
}

export function BusDetailView({ busId }: { busId: string }) {
  const { query, ready, search } = useFilters();
  const { openAsk } = useAsk();
  const [offset, setOffset] = useState(0);
  const period = { start_date: query.start_date, end_date: query.end_date };
  const h = useApi<BusHealth, { period: string }>(ready ? `/fleet/${busId}/health` : null, period);
  const ts = useApi<BusTimeseries[]>(ready ? `/fleet/${busId}/timeseries` : null, period);
  const trips = useApi<BusTrip[]>(ready ? `/fleet/${busId}/trips` : null, { ...period, limit: 10, offset });
  const maint = useApi<MaintenanceEvent[]>(`/fleet/maintenance`, { bus_id: busId, limit: 50 });
  const b = h.data;
  const L = h.isLoading;

  if (h.error) {
    return (
      <div>
        <Breadcrumbs items={[{ label: "Fleet", href: `/app/fleet${search}` }, { label: "Bus" }]} />
        <Card>
          <ErrorState error={h.error} onRetry={h.retry} />
        </Card>
      </div>
    );
  }

  const questions = b
    ? [`What is the energy per km of bus ${b.bus_code}?`, `How much energy did bus ${b.bus_code} consume?`, "Which buses are most likely to need maintenance?"]
    : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <Breadcrumbs items={[{ label: "Fleet", href: `/app/fleet${search}` }, { label: b?.bus_code ?? "Loading…" }]} />
          <h2 className="flex flex-wrap items-center gap-2 text-xl font-semibold text-ink">
            {b?.bus_code ?? "\u00a0"} {b && <StatusBadge status={b.status} />} {b && <BandBadge band={b.health_band} />}
          </h2>
          {b && (
            <p className="mt-1 text-sm text-muted">
              {b.bus_type} ({b.manufacturer}) · {b.depot_name ?? "No depot"} · in service since {fmtDate(b.purchase_date)}
            </p>
          )}
        </div>
        {b && (
          <button
            type="button"
            onClick={() => openAsk(questions[0])}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-2 text-sm font-medium text-ink hover:bg-surface-2"
          >
            <Sparkles className="h-4 w-4 text-accent" aria-hidden /> Ask VOLTERRA about this bus
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Health report" subtitle={b?.risk_model_version ? `Risk model ${b.risk_model_version}` : undefined}>
          {!b ? (
            <TableSkeleton rows={4} />
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex items-center gap-4">
                <HealthGauge score={b.health_score} band={b.health_band} />
                <div>
                  <p className="text-xs text-muted">Maintenance probability (30 days)</p>
                  <p className="text-2xl font-semibold text-ink">{fmtProb(b.maintenance_probability)}</p>
                  <RiskBadge level={b.maintenance_risk} prefix="Risk: " />
                </div>
              </div>
              <dl className="grid w-full grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
                {[
                  ["Battery health", fmtPct(b.battery_health)],
                  ["Lifetime mileage", fmtKm(b.current_mileage)],
                  ["Energy/km (30d)", fmtKwhKm(b.energy_per_km_30d)],
                  ["vs type average", b.energy_ratio != null ? `${fmtNum(b.energy_ratio, 2)}×` : "—"],
                  ["Km since maintenance", fmtKm(b.km_since_maintenance)],
                  ["Downtime (90d)", fmtHours(b.downtime_hours_90d)],
                  ["Last maintenance", fmtDate(b.last_maintenance)],
                  ["Maintenance events", fmtInt(b.maintenance_events)],
                ].map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2 border-b border-line pb-1.5">
                    <dt className="text-muted">{k}</dt>
                    <dd className="tabular font-medium text-ink">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
          )}
        </Card>
        <Card title="Top risk factors" subtitle="What drives this bus's maintenance probability">
          {!b ? (
            <TableSkeleton rows={4} />
          ) : b.top_factors.length ? (
            <ol className="space-y-2">
              {b.top_factors.map((f, i) => (
                <li key={f} className="flex items-start gap-2.5 rounded-lg bg-surface-2 px-3 py-2 text-sm text-ink">
                  <span className="tabular mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-surface text-[11px] font-semibold text-muted">{i + 1}</span>
                  {f}
                </li>
              ))}
            </ol>
          ) : (
            <EmptyState message="No risk factors reported." />
          )}
          {b && (
            <div className="mt-4">
              <p className="mb-2 text-xs font-medium text-muted">Quick questions</p>
              <div className="flex flex-wrap gap-1.5">
                {questions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => openAsk(q)}
                    className="rounded-full border border-line px-2.5 py-1 text-left text-xs text-ink hover:border-accent hover:text-accent"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
        </Card>
      </div>
      <KpiGrid cols={4}>
          <KpiCard label="Total trips" loading={L} value={fmtInt(b?.total_trips)} />
          <KpiCard label="Kilometres operated" loading={L} value={fmtKm(b?.total_km)} />
          <KpiCard label="Average occupancy" loading={L} value={fmtPct(b?.avg_occupancy)} />
          <KpiCard label="On-time rate (reliability)" loading={L} value={fmtPct(b?.on_time_rate_pct)} />
          <KpiCard label="Revenue" loading={L} value={fmtUsdCompact(b?.total_revenue)} />
          <KpiCard label="Energy per km" loading={L} value={fmtKwhKm(b?.energy_per_km)} />
          <KpiCard label="Charging sessions" loading={L} value={fmtInt(b?.charging_sessions)} />
          <KpiCard label="Maintenance cost" loading={L} value={fmtUsdCompact(b?.maintenance_cost)} hint={b ? `${fmtHours(b.hours_downtime)} downtime` : undefined} />
      </KpiGrid>
      {h.meta?.period && <p className="-mt-2 text-xs text-muted">Period KPIs cover {h.meta.period}.</p>}

      <Grid>
        <ChartCard
          title="Daily kilometres"
          summary={`Kilometres driven per day over ${ts.data?.length ?? 0} days.`}
          loading={ts.isLoading}
          error={ts.error}
          onRetry={ts.retry}
          empty={!ts.data?.length}
          dimmed={ts.isValidating}
          table={{
            rows: ts.data ?? [],
            rowKey: (r) => r.date,
            csvName: "bus-timeseries",
            columns: [
              { key: "date", header: "Date" },
              { key: "total_trips", header: "Trips", align: "right" },
              { key: "total_km", header: "Km", align: "right", render: (r) => fmtKm(r.total_km) },
              { key: "energy_per_km", header: "Energy/km", align: "right", render: (r) => fmtKwhKm(r.energy_per_km) },
              { key: "avg_occupancy", header: "Occupancy", align: "right", render: (r) => fmtPct(r.avg_occupancy) },
            ],
          }}
        >
          <TimeChart data={ts.data ?? []} xKey="date" xFormat={fmtPeriod} yFormat={fmtInt} series={[{ key: "total_km", label: "Km", slot: 0, kind: "bar", format: fmtKm }]} />
        </ChartCard>
        <ChartCard
          title="Energy per km"
          summary={`Daily energy per km; lifetime average ${fmtKwhKm(b?.energy_per_km)}.`}
          loading={ts.isLoading}
          error={ts.error}
          onRetry={ts.retry}
          empty={!ts.data?.length}
          dimmed={ts.isValidating}
        >
          <TimeChart
            data={ts.data ?? []}
            xKey="date"
            xFormat={fmtPeriod}
            yFormat={(v) => fmtNum(v, 2)}
            yDomain={["auto", "auto"]}
            series={[{ key: "energy_per_km", label: "Energy per km (kWh/km)", slot: 1, format: fmtKwhKm }]}
            referenceY={b?.energy_per_km ? { y: b.energy_per_km, label: "period avg" } : undefined}
          />
        </ChartCard>
      </Grid>

      <Grid>
        <Card title="Maintenance history" subtitle="All recorded events, newest first">
          {maint.error ? (
            <ErrorState error={maint.error} onRetry={maint.retry} />
          ) : maint.isLoading ? (
            <TableSkeleton />
          ) : !maint.data?.length ? (
            <EmptyState message="No maintenance recorded." />
          ) : (
            <div className="max-h-[440px] overflow-y-auto pl-2 pt-1">
            <ol className="relative space-y-4 border-l border-line pl-5">
              {maint.data.map((m) => (
                <li key={m.maintenance_id} className="relative">
                  <span className="absolute -left-[27px] top-0.5 grid h-3.5 w-3.5 place-items-center rounded-full border-2 border-surface bg-line-strong" aria-hidden />
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="tabular text-xs text-muted">{fmtDate(m.date)}</span>
                    <span className="inline-flex items-center gap-1 text-sm font-medium text-ink">
                      {m.severity === "high" || m.severity === "critical" ? (
                        <AlertTriangle className="h-3.5 w-3.5 text-bad" aria-hidden />
                      ) : (
                        <Wrench className="h-3.5 w-3.5 text-muted" aria-hidden />
                      )}
                      {titleCase(m.issue_type)}
                    </span>
                    <StatusBadge status={m.severity} />
                    <StatusBadge status={m.resolution_status} />
                  </div>
                  <p className="mt-0.5 text-xs text-muted">
                    {m.description} · {fmtHours(m.hours_downtime)} downtime · {fmtUsd2(m.cost)}
                  </p>
                </li>
              ))}
            </ol>
            </div>
          )}
        </Card>
        <Card title="Recent trips">
          {trips.error ? (
            <ErrorState error={trips.error} onRetry={trips.retry} />
          ) : (
            <DataTable
              caption="Recent trips for this bus"
              loading={trips.isLoading}
              rows={trips.data}
              rowKey={(t) => t.trip_id}
              csvName="bus-trips"
              dense
              server={trips.pagination ? { ...trips.pagination, onOffset: setOffset } : undefined}
              columns={[
                { key: "date", header: "Date", render: (t) => fmtDate(t.date) },
                { key: "hour", header: "Hour", render: (t) => fmtHour(t.hour) },
                { key: "route_code", header: "Route" },
                { key: "status", header: "Status", render: (t) => <StatusBadge status={t.status} /> },
                { key: "passengers_count", header: "Pax", align: "right" },
                { key: "occupancy_rate", header: "Occ.", align: "right", render: (t) => fmtPct(t.occupancy_rate) },
                { key: "delay_minutes", header: "Delay", align: "right", render: (t) => fmtMin(t.delay_minutes) },
                { key: "revenue", header: "Revenue", align: "right", render: (t) => fmtUsd2(t.revenue) },
              ]}
            />
          )}
        </Card>
      </Grid>
    </div>
  );
}
