"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { Grid, PageIntro } from "@/components/app/PageHeader";
import { ChartCard } from "@/components/charts/ChartCard";
import { HBars, TimeChart } from "@/components/charts/Charts";
import { RiskBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { Select } from "@/components/ui/Select";
import { ErrorState } from "@/components/ui/States";
import { fmtCompact, fmtDate, fmtHour, fmtInt, fmtKwh, fmtKwhKm, fmtMin, fmtNum, fmtPeriod, fmtUsdCompact } from "@/lib/format";
import type { Anomaly, EnergyAnalytics, EnergyByType, EnergyDaily, EnergyHourly, Station } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

/** Daily anomaly counts by severity, for a stacked timeline. */
export function anomalyTimeline(rows: Anomaly[]) {
  const by = new Map<string, { date: string; HIGH: number; MEDIUM: number; LOW: number }>();
  for (const a of rows) {
    const d = by.get(a.date) ?? { date: a.date, HIGH: 0, MEDIUM: 0, LOW: 0 };
    d[a.severity] += 1;
    by.set(a.date, d);
  }
  return [...by.values()].sort((a, b) => a.date.localeCompare(b.date));
}

export function EnergyView() {
  const { query, ready, search } = useFilters();
  const [severity, setSeverity] = useState("");
  const [stOffset, setStOffset] = useState(0);
  const a = useApi<EnergyAnalytics, { energy_rate_per_kwh: number }>(ready ? "/energy/analytics" : null, query);
  const hourly = useApi<EnergyHourly[]>(ready ? "/energy/hourly" : null, query);
  const daily = useApi<EnergyDaily[]>(ready ? "/energy/daily" : null, query);
  const types = useApi<EnergyByType[]>(ready ? "/energy/by-bus-type" : null, query);
  const stations = useApi<Station[]>(ready ? "/energy/stations" : null, { ...query, limit: 12, offset: stOffset });
  const anomalies = useApi<Anomaly[], { by_severity: Record<string, number> }>(ready ? "/energy/anomalies" : null, { ...query, severity, limit: 1000 });
  const e = a.data;
  const L = a.isLoading;
  const timeline = useMemo(() => anomalyTimeline(anomalies.data ?? []), [anomalies.data]);
  const sev = anomalies.meta?.by_severity;

  return (
    <div className="space-y-5">
      <PageIntro>Charging sessions, consumption, efficiency and detected energy anomalies (statistical-threshold detector).</PageIntro>
      <KpiGrid cols={6}>
        <KpiCard label="Energy consumed" loading={L} value={e ? `${fmtCompact(e.total_energy_kwh)} kWh` : "—"} />
        <KpiCard label="Energy per km" loading={L} value={fmtKwhKm(e?.avg_energy_per_km)} />
        <KpiCard label="Energy charged" loading={L} value={e ? `${fmtCompact(e.energy_charged_kwh)} kWh` : "—"} />
        <KpiCard label="Charging sessions" loading={L} value={fmtInt(e?.total_charging_sessions)} hint={e ? `peak consumption hour ${e.peak_energy_hour != null ? fmtHour(e.peak_energy_hour) : "—"}` : undefined} />
        <KpiCard label="Avg charging duration" loading={L} value={fmtMin(e?.avg_charging_duration_min)} />
        <KpiCard label="Energy cost" loading={L} value={fmtUsdCompact(e?.energy_cost)} hint={a.meta ? `at $${a.meta.energy_rate_per_kwh}/kWh` : undefined} />
      </KpiGrid>

      <Grid>
        <ChartCard
          title="Charged vs consumed by hour"
          subtitle="kWh by hour of day. Overnight depot charging sessions start at 23:00, hence the late spike."
          summary="Energy charged and energy consumed for each hour of the day."
          loading={hourly.isLoading}
          error={hourly.error}
          onRetry={hourly.retry}
          empty={!hourly.data?.length}
          dimmed={hourly.isValidating}
          table={{
            rows: hourly.data ?? [],
            rowKey: (h) => String(h.hour),
            columns: [
              { key: "hour", header: "Hour", render: (h) => fmtHour(h.hour) },
              { key: "charged_kwh", header: "Charged", align: "right", render: (h) => fmtKwh(h.charged_kwh) },
              { key: "consumed_kwh", header: "Consumed", align: "right", render: (h) => fmtKwh(h.consumed_kwh) },
              { key: "charging_sessions", header: "Sessions", align: "right" },
            ],
          }}
        >
          <TimeChart
            data={hourly.data ?? []}
            xKey="hour"
            xFormat={(h) => fmtHour(Number(h))}
            yFormat={fmtCompact}
            series={[
              { key: "charged_kwh", label: "Charged (kWh)", slot: 0, kind: "bar", format: fmtKwh },
              { key: "consumed_kwh", label: "Consumed (kWh)", slot: 1, kind: "bar", format: fmtKwh },
            ]}
          />
        </ChartCard>
        <ChartCard
          title="Daily energy"
          subtitle="kWh consumed and charged per day"
          summary={`Daily consumption and charging over ${daily.data?.length ?? 0} days.`}
          loading={daily.isLoading}
          error={daily.error}
          onRetry={daily.retry}
          empty={!daily.data?.length}
          dimmed={daily.isValidating}
          table={{
            rows: daily.data ?? [],
            rowKey: (d) => d.date,
            csvName: "energy-daily",
            columns: [
              { key: "date", header: "Date" },
              { key: "total_energy_kwh", header: "Consumed", align: "right", render: (d) => fmtKwh(d.total_energy_kwh) },
              { key: "energy_charged_kwh", header: "Charged", align: "right", render: (d) => fmtKwh(d.energy_charged_kwh) },
              { key: "avg_energy_per_km", header: "Energy/km", align: "right", render: (d) => fmtKwhKm(d.avg_energy_per_km) },
              { key: "total_charging_sessions", header: "Sessions", align: "right" },
            ],
          }}
        >
          <TimeChart
            data={daily.data ?? []}
            xKey="date"
            xFormat={fmtPeriod}
            yFormat={fmtCompact}
            series={[
              { key: "total_energy_kwh", label: "Consumed (kWh)", slot: 1, format: fmtKwh },
              { key: "energy_charged_kwh", label: "Charged (kWh)", slot: 0, format: fmtKwh },
            ]}
          />
        </ChartCard>
      </Grid>

      <Grid>
        <ChartCard
          title="Energy per km"
          subtitle="Daily fleet average, kWh/km"
          summary={`Daily average energy per km; period average ${fmtKwhKm(e?.avg_energy_per_km)}.`}
          loading={daily.isLoading}
          error={daily.error}
          empty={!daily.data?.length}
          dimmed={daily.isValidating}
        >
          <TimeChart
            data={daily.data ?? []}
            xKey="date"
            xFormat={fmtPeriod}
            yFormat={(v) => fmtNum(v, 2)}
            yDomain={["auto", "auto"]}
            series={[{ key: "avg_energy_per_km", label: "Energy per km", slot: 0, format: fmtKwhKm }]}
          />
        </ChartCard>
        <ChartCard
          title="Efficiency by bus type"
          subtitle="Lower is better"
          summary={(types.data ?? []).map((t) => `${t.bus_type}: ${fmtKwhKm(t.avg_energy_per_km)}`).join(", ")}
          loading={types.isLoading}
          error={types.error}
          onRetry={types.retry}
          empty={!types.data?.length}
          table={{
            rows: types.data ?? [],
            rowKey: (t) => t.bus_type,
            columns: [
              { key: "bus_type", header: "Bus type" },
              { key: "buses", header: "Buses", align: "right" },
              { key: "avg_energy_per_km", header: "Energy/km", align: "right", render: (t) => fmtKwhKm(t.avg_energy_per_km) },
              { key: "total_energy_kwh", header: "Consumed", align: "right", render: (t) => fmtKwh(t.total_energy_kwh) },
            ],
          }}
        >
          <HBars
            format={fmtKwhKm}
            rows={[...(types.data ?? [])]
              .sort((x, y) => x.avg_energy_per_km - y.avg_energy_per_km)
              .map((t) => ({ key: t.bus_type, label: t.bus_type, sub: `${t.buses} buses`, value: t.avg_energy_per_km }))}
          />
        </ChartCard>
      </Grid>

      <ChartCard
        title="Energy anomalies over time"
        subtitle={sev ? `${fmtInt((sev.HIGH ?? 0) + (sev.MEDIUM ?? 0) + (sev.LOW ?? 0))} flagged readings · ${fmtInt(sev.HIGH ?? 0)} high · ${fmtInt(sev.MEDIUM ?? 0)} medium · ${fmtInt(sev.LOW ?? 0)} low` : undefined}
        summary="Daily count of flagged energy readings stacked by severity."
        loading={anomalies.isLoading}
        error={anomalies.error}
        onRetry={anomalies.retry}
        empty={!timeline.length}
        dimmed={anomalies.isValidating}
      >
        <TimeChart
          data={timeline}
          xKey="date"
          xFormat={fmtPeriod}
          yFormat={fmtInt}
          series={[
            { key: "HIGH", label: "High", color: "#dc3c3d", kind: "bar", stackId: "s" },
            { key: "MEDIUM", label: "Medium", color: "#f18a59", kind: "bar", stackId: "s" },
            { key: "LOW", label: "Low", color: "#fbb315", kind: "bar", stackId: "s" },
          ]}
        />
      </ChartCard>

      <Grid>
        <Card title="Anomalies" subtitle="Actual vs expected energy per km for the bus type and route">
          {anomalies.error ? (
            <ErrorState error={anomalies.error} onRetry={anomalies.retry} />
          ) : (
            <DataTable
              caption="Energy anomalies"
              loading={anomalies.isLoading}
              rows={anomalies.data}
              rowKey={(x) => String(x.anomaly_id)}
              csvName="energy-anomalies"
              pageSize={10}
              defaultSort={{ key: "date", dir: "desc" }}
              toolbar={
                <Select
                  label="Severity"
                  value={severity}
                  onChange={setSeverity}
                  allLabel="All"
                  options={["HIGH", "MEDIUM", "LOW"].map((s) => ({ value: s, label: s.charAt(0) + s.slice(1).toLowerCase() }))}
                />
              }
              columns={[
                { key: "date", header: "Date", render: (x) => fmtDate(x.date) },
                {
                  key: "bus_code",
                  header: "Bus",
                  render: (x) => (
                    <Link href={`/app/fleet/${x.bus_id}${search}`} className="font-medium text-accent hover:underline">
                      {x.bus_code}
                    </Link>
                  ),
                },
                { key: "route_code", header: "Route" },
                { key: "energy_per_km", header: "Actual", align: "right", render: (x) => fmtKwhKm(x.energy_per_km) },
                { key: "expected_energy_per_km", header: "Expected", align: "right", render: (x) => fmtKwhKm(x.expected_energy_per_km) },
                { key: "anomaly_factor", header: "Factor", align: "right", render: (x) => `${fmtNum(x.anomaly_factor, 2)}×` },
                { key: "severity", header: "Severity", render: (x) => <RiskBadge level={x.severity} /> },
              ]}
            />
          )}
        </Card>
        <Card title="Charging stations" subtitle="Busiest first">
          {stations.error ? (
            <ErrorState error={stations.error} onRetry={stations.retry} />
          ) : (
            <DataTable
              caption="Charging stations"
              loading={stations.isLoading}
              rows={stations.data}
              rowKey={(x) => x.station_id}
              csvName="charging-stations"
              server={stations.pagination ? { ...stations.pagination, onOffset: setStOffset } : undefined}
              columns={[
                { key: "station_id", header: "Station" },
                { key: "sessions", header: "Sessions", align: "right", render: (x) => fmtInt(x.sessions) },
                { key: "kwh", header: "Energy", align: "right", render: (x) => fmtKwh(x.kwh) },
                { key: "avg_duration_min", header: "Avg duration", align: "right", render: (x) => fmtMin(x.avg_duration_min) },
                { key: "busy_hours", header: "Busy hours", align: "right", render: (x) => fmtInt(x.busy_hours) },
              ]}
            />
          )}
        </Card>
      </Grid>
    </div>
  );
}
