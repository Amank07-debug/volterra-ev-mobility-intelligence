"use client";

import { Info } from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";
import { Grid, PageIntro } from "@/components/app/PageHeader";
import { useTheme } from "@/components/app/ThemeProvider";
import { ChartCard } from "@/components/charts/ChartCard";
import { BandChart, HBars, SegmentedBar, TimeChart } from "@/components/charts/Charts";
import { RiskBadge, StatusBadge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { Select } from "@/components/ui/Select";
import { ErrorState } from "@/components/ui/States";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Tabs } from "@/components/ui/Tabs";
import { addDays } from "@/lib/dates";
import { fmtDate, fmtHour, fmtInt, fmtNum, fmtPct, fmtPeriod, fmtProb, titleCase } from "@/lib/format";
import type { Anomaly, BacktestPoint, DailyForecast, FilterValues, HourlyForecast, MaintenanceRisk, MetricSet, ModelCard, ModelsResponse } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";
import { anomalyTimeline } from "./EnergyView";

type Tab = "demand" | "maintenance" | "anomaly";

function ModelHeader({ card, trainedAt }: { card?: ModelCard; trainedAt?: string }) {
  if (!card) return <div className="skeleton h-16" />;
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl border border-line bg-surface px-4 py-3 text-sm">
      <div>
        <p className="text-[11px] text-muted">Selected model</p>
        <p className="font-semibold text-ink">{titleCase(card.selected)}</p>
      </div>
      <div>
        <p className="text-[11px] text-muted">Version</p>
        <p className="font-mono text-xs text-ink">{card.version}</p>
      </div>
      <div>
        <p className="text-[11px] text-muted">Last trained</p>
        <p className="text-ink">{trainedAt ? `${fmtDate(trainedAt)} ${trainedAt.slice(11, 16)}` : "—"}</p>
      </div>
      {(card.target || card.scope) && (
        <div className="min-w-0 flex-1">
          <p className="text-[11px] text-muted">{card.target ? "Target" : "Scope"}</p>
          <p className="text-ink">{card.target ?? card.scope}</p>
        </div>
      )}
    </div>
  );
}

function Limitations({ items, extra }: { items?: string[]; extra?: ReactNode }) {
  return (
    <Card title="Limitations & assumptions">
      <ul className="space-y-2 text-sm text-ink">
        {(items ?? []).map((l) => (
          <li key={l} className="flex gap-2">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden />
            {l}
          </li>
        ))}
      </ul>
      {extra}
    </Card>
  );
}

const num = (v: unknown, d = 3) => (typeof v === "number" ? fmtNum(v, d > 2 ? 2 : (d as 0 | 1 | 2)) : "—");
const metricName = (k: string) => titleCase(k.replace(/^baseline_/, "baseline: ").replace(/_pct$/, " %"));

/** Rows = models, columns = metrics. */
function MetricsTable({ caption, rows, metrics, highlight }: { caption: string; rows: [string, MetricSet][]; metrics: string[]; highlight?: string }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full min-w-max text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-surface-2 text-xs text-muted">
          <tr>
            <th scope="col" className="px-3 py-2 text-left font-medium">
              Model
            </th>
            {metrics.map((m) => (
              <th key={m} scope="col" className="px-3 py-2 text-right font-medium">
                {m.toUpperCase().replace("_PCT", " %").replace("MAPE_NONZERO", "MAPE (non-zero)").replace("_", " ")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, m]) => (
            <tr key={name} className={`border-t border-line ${name === highlight ? "bg-accent-soft font-medium" : ""}`}>
              <th scope="row" className="px-3 py-2 text-left font-normal text-ink">
                {metricName(name)}
                {name === highlight && <span className="ml-2 text-[11px] text-accent">selected</span>}
              </th>
              {metrics.map((k) => (
                <td key={k} className="tabular px-3 py-2 text-right text-ink">
                  {num(m[k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DemandTab({ card, trainedAt }: { card?: ModelCard; trainedAt?: string }) {
  const { meta } = useFilters();
  const filters = useApi<FilterValues>("/meta/filters");
  const [days, setDays] = useState(14);
  const nextDay = meta ? addDays(meta.data_end, 1) : "";
  const [pickDate, setPickDate] = useState("");
  const [routeId, setRouteId] = useState("");
  const date = pickDate || nextDay;
  const route = routeId || filters.data?.routes[0]?.route_id || "";
  const daily = useApi<DailyForecast[], { model_version: string }>("/ml/demand-forecast/daily", { days });
  const hourly = useApi<HourlyForecast[]>(date && route ? "/ml/demand-forecast" : null, { date, route_id: route, limit: 24 });
  const backtest = useApi<BacktestPoint[], { note: string }>("/ml/demand-forecast/backtest");
  const test = card?.test ?? {};
  const sel = test.selected_model as MetricSet | undefined;
  const testRows: [string, MetricSet][] = Object.entries(test).filter((e): e is [string, MetricSet] => typeof e[1] === "object");
  const valRows: [string, MetricSet][] = Object.entries(card?.validation ?? {}).map(([k, v]) => [k, v.validation]);

  return (
    <div className="space-y-5">
      <ModelHeader card={card} trainedAt={trainedAt} />
      <KpiGrid cols={4}>
        <KpiCard label="Test MAE (passengers/route-hour)" value={num(sel?.mae)} hint={`seasonal-naive ${num((test.baseline_seasonal_naive_7d as MetricSet | undefined)?.mae)}`} />
        <KpiCard label="MAE improvement vs persistence" value={fmtPct(test.mae_improvement_vs_persistence_pct as number)} hint={`target ${card?.targets?.mae_improvement_vs_persistence_pct ?? "—"}`} />
        <KpiCard label="Daily network forecast accuracy" value={fmtPct(test.daily_network_forecast_accuracy_pct as number)} hint="1 − WAPE at network/day level" />
        <KpiCard label="95% interval coverage" value={fmtPct(test.interval_95_coverage_pct as number)} hint="share of actuals inside the band" />
      </KpiGrid>

      <ChartCard
        title="Network demand forecast"
        subtitle={`Next ${days} days after the last day of data · passengers per day`}
        summary={`Daily forecast passengers for ${daily.data?.length ?? 0} days with a 95% interval.`}
        loading={daily.isLoading}
        error={daily.error}
        onRetry={daily.retry}
        empty={!daily.data?.length}
        dimmed={daily.isValidating}
        actions={
          <Tabs
            label="Forecast horizon"
            size="sm"
            value={String(days) as "7" | "14" | "30"}
            onChange={(v) => setDays(Number(v))}
            tabs={[
              { key: "7", label: "7d" },
              { key: "14", label: "14d" },
              { key: "30", label: "30d" },
            ]}
          />
        }
        table={{
          rows: daily.data ?? [],
          rowKey: (r) => r.date,
          csvName: "demand-forecast-daily",
          columns: [
            { key: "date", header: "Date" },
            { key: "forecasted_demand", header: "Forecast", align: "right", render: (r) => fmtInt(r.forecasted_demand) },
            { key: "lower_bound", header: "Lower 95%", align: "right", render: (r) => fmtInt(r.lower_bound) },
            { key: "upper_bound", header: "Upper 95%", align: "right", render: (r) => fmtInt(r.upper_bound) },
          ],
        }}
      >
        <BandChart
          data={daily.data ?? []}
          xKey="date"
          lowKey="lower_bound"
          highKey="upper_bound"
          xFormat={fmtPeriod}
          yFormat={fmtInt}
          lines={[{ key: "forecasted_demand", label: "Forecast", slot: 0 }]}
        />
        <p className="mt-2 text-xs text-muted">
          Daily bands are the sum of route-hour quantile bounds, so they are deliberately conservative (wide).
        </p>
      </ChartCard>

      <Grid>
        <ChartCard
          title="Hourly forecast for a route"
          subtitle="Pick any date and route"
          summary={`Hourly forecast passengers on the selected route for ${date}.`}
          loading={hourly.isLoading}
          error={hourly.error}
          onRetry={hourly.retry}
          empty={!hourly.data?.length}
          dimmed={hourly.isValidating}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex items-center gap-1.5 text-xs text-muted">
                Date
                <input
                  type="date"
                  value={date}
                  onChange={(e) => setPickDate(e.target.value)}
                  className="h-8 rounded-md border border-line bg-surface px-1.5 text-xs text-ink"
                />
              </label>
              <Select
                label="Route"
                hideLabel
                value={route}
                onChange={setRouteId}
                options={(filters.data?.routes ?? []).map((r) => ({ value: r.route_id, label: `${r.route_code} ${r.route_name}` }))}
              />
            </div>
          }
          table={{
            rows: hourly.data ?? [],
            rowKey: (r) => String(r.hour),
            columns: [
              { key: "hour", header: "Hour", render: (r) => fmtHour(r.hour) },
              { key: "forecasted_demand", header: "Forecast", align: "right" },
              { key: "lower_bound", header: "Lower 95%", align: "right" },
              { key: "upper_bound", header: "Upper 95%", align: "right" },
            ],
          }}
        >
          <BandChart
            data={hourly.data ?? []}
            xKey="hour"
            lowKey="lower_bound"
            highKey="upper_bound"
            xFormat={(h) => fmtHour(Number(h))}
            yFormat={fmtInt}
            height={240}
            lines={[{ key: "forecasted_demand", label: "Forecast passengers", slot: 0 }]}
          />
        </ChartCard>
        <ChartCard
          title="Backtest: forecast vs actual vs baseline"
          subtitle={backtest.meta?.note}
          summary={`Daily network actuals, model forecast and seasonal-naive baseline over ${backtest.data?.length ?? 0} test days.`}
          loading={backtest.isLoading}
          error={backtest.error}
          onRetry={backtest.retry}
          empty={!backtest.data?.length}
          table={{
            rows: backtest.data ?? [],
            rowKey: (r) => r.date,
            csvName: "demand-backtest",
            columns: [
              { key: "date", header: "Date" },
              { key: "actual", header: "Actual", align: "right", render: (r) => fmtInt(r.actual) },
              { key: "forecast", header: "Forecast", align: "right", render: (r) => fmtInt(r.forecast) },
              { key: "baseline", header: "Baseline", align: "right", render: (r) => fmtInt(r.baseline) },
            ],
          }}
        >
          <TimeChart
            data={backtest.data ?? []}
            xKey="date"
            xFormat={fmtPeriod}
            yFormat={fmtInt}
            height={240}
            series={[
              { key: "actual", label: "Actual", slot: 1 },
              { key: "forecast", label: "Forecast", slot: 0 },
              { key: "baseline", label: "Seasonal-naive baseline", slot: 2, dashed: true },
            ]}
          />
        </ChartCard>
      </Grid>

      <Grid>
        <Card title="Test metrics vs baselines" subtitle="Held-out test split (never seen in training)">
          {card ? <MetricsTable caption="Demand test metrics" rows={testRows} metrics={["mae", "rmse", "wape_pct", "mape_nonzero_pct"]} highlight="selected_model" /> : <TableSkeleton rows={3} />}
          <p className="mt-4 mb-2 text-xs font-medium text-muted">Candidate comparison (validation split)</p>
          {card ? <MetricsTable caption="Demand validation metrics" rows={valRows} metrics={["mae", "rmse", "wape_pct", "mape_nonzero_pct"]} highlight={card.selected} /> : null}
        </Card>
        <Card title="Features" subtitle={card?.feature_importance?.length ? "Importance" : "Feature importance not reported for the linear model; inputs used:"}>
          {card?.feature_importance?.length ? (
            <HBars format={(v) => fmtNum(v, 2)} rows={card.feature_importance.map((f) => ({ key: f.feature, label: f.feature, value: f.importance }))} />
          ) : (
            <ul className="flex flex-wrap gap-1.5">
              {(card?.features ?? []).map((f) => (
                <li key={f} className="rounded-md bg-surface-2 px-2 py-1 font-mono text-xs text-ink">
                  {f}
                </li>
              ))}
            </ul>
          )}
          {card?.split && (
            <p className="mt-4 text-xs text-muted">
              Split: train ≤ {card.split.train_end}, validation ≤ {card.split.validation_end}, test from {card.split.test_start ?? "after validation"} (
              {Object.entries(card.split.rows ?? {})
                .map(([k, v]) => `${k} ${fmtInt(v)} rows`)
                .join(", ")}
              ).
            </p>
          )}
        </Card>
      </Grid>
      <Limitations items={card?.limitations} />
    </div>
  );
}

function MaintenanceTab({ card, trainedAt }: { card?: ModelCard; trainedAt?: string }) {
  const { search } = useFilters();
  const { chart } = useTheme();
  const [level, setLevel] = useState("");
  const risk = useApi<MaintenanceRisk[], { distribution: Record<string, number> }>("/ml/maintenance-risk", { threshold: 0, limit: 1000 });
  const test = card?.test ?? {};
  const sel = test.selected_model as MetricSet | undefined;
  const base = test.baseline_km_since_maintenance as MetricSet | undefined;
  const rows = useMemo(() => (risk.data ?? []).filter((r) => !level || r.maintenance_risk === level), [risk.data, level]);
  const hist = useMemo(() => {
    const bins = Array.from({ length: 10 }, (_, i) => ({ bin: `${i * 10}–${i * 10 + 10}%`, buses: 0 }));
    for (const r of risk.data ?? []) bins[Math.min(9, Math.floor(r.probability * 10))].buses += 1;
    return bins;
  }, [risk.data]);
  const dist = risk.meta?.distribution ?? card?.current_distribution ?? {};
  const testRows: [string, MetricSet][] = Object.entries(test).filter((e): e is [string, MetricSet] => typeof e[1] === "object");

  return (
    <div className="space-y-5">
      <ModelHeader card={card} trainedAt={trainedAt} />
      <KpiGrid cols={4}>
        <KpiCard label="Test ROC-AUC" value={num(sel?.roc_auc)} hint={`baseline ${num(base?.roc_auc)} · lift ${num(test.roc_auc_lift_vs_baseline)}`} />
        <KpiCard label="Test PR-AUC" value={num(sel?.pr_auc)} hint={`baseline ${num(base?.pr_auc)}`} />
        <KpiCard label="Recall @ 0.5" value={fmtProb(sel?.recall as number)} hint={`baseline ${fmtProb(base?.recall as number)}`} />
        <KpiCard label="Brier score" value={num(sel?.brier)} hint={`baseline ${num(base?.brier)} (lower is better)`} />
      </KpiGrid>

      <Grid cols={3}>
        <Card title="Risk distribution" subtitle={card?.risk_thresholds ? Object.entries(card.risk_thresholds).map(([k, v]) => `${k} ${v}`).join(" · ") : undefined}>
          <SegmentedBar
            format={fmtInt}
            items={(["LOW", "MEDIUM", "HIGH"] as const).map((k) => ({
              label: titleCase(k.toLowerCase()),
              value: dist[k] ?? 0,
              color: k === "LOW" ? chart.status.good : k === "MEDIUM" ? chart.status.warning : chart.status.critical,
            }))}
          />
        </Card>
        <ChartCard
          title="Probability histogram"
          summary={hist.map((h) => `${h.bin}: ${h.buses}`).join(", ")}
          loading={risk.isLoading}
          error={risk.error}
          height={180}
          table={{ rows: hist, rowKey: (h) => h.bin, columns: [{ key: "bin", header: "Probability" }, { key: "buses", header: "Buses", align: "right" }] }}
        >
          <TimeChart data={hist} xKey="bin" yFormat={fmtInt} height={180} series={[{ key: "buses", label: "Buses", slot: 0, kind: "bar" }]} />
        </ChartCard>
        <Card title="Feature importance">
          {card?.feature_importance?.length ? (
            <HBars format={(v) => fmtNum(v, 2)} rows={card.feature_importance.slice(0, 8).map((f) => ({ key: f.feature, label: f.feature, value: f.importance }))} />
          ) : (
            <TableSkeleton rows={6} />
          )}
        </Card>
      </Grid>

      <Card title="Maintenance risk by bus" subtitle="Probability of a maintenance event within 30 days, with the top contributing factors">
        {risk.error ? (
          <ErrorState error={risk.error} onRetry={risk.retry} />
        ) : (
          <DataTable
            caption="Maintenance risk by bus"
            loading={risk.isLoading}
            rows={rows}
            rowKey={(r) => r.bus_id}
            rowHref={(r) => `/app/fleet/${r.bus_id}${search}`}
            csvName="maintenance-risk"
            pageSize={10}
            defaultSort={{ key: "probability", dir: "desc" }}
            toolbar={
              <Select
                label="Risk level"
                value={level}
                onChange={setLevel}
                allLabel="All"
                options={["HIGH", "MEDIUM", "LOW"].map((s) => ({ value: s, label: titleCase(s.toLowerCase()) }))}
              />
            }
            columns={[
              { key: "bus_code", header: "Bus" },
              { key: "bus_type", header: "Type" },
              { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
              { key: "probability", header: "Probability", align: "right", render: (r) => fmtProb(r.probability) },
              { key: "maintenance_risk", header: "Risk", render: (r) => <RiskBadge level={r.maintenance_risk} /> },
              { key: "health_score", header: "Health", align: "right" },
              {
                key: "top_factors",
                header: "Top factors",
                sortable: false,
                value: (r) => r.top_factors.join("; "),
                render: (r) => <span className="block max-w-[420px] truncate text-xs text-muted" title={r.top_factors.join(" · ")}>{r.top_factors.slice(0, 2).join(" · ")}</span>,
              },
            ]}
          />
        )}
      </Card>

      <Grid>
        <Card title="Test metrics vs baseline" subtitle="Baseline: rank by km since last maintenance">
          {card ? <MetricsTable caption="Maintenance test metrics" rows={testRows} metrics={["roc_auc", "pr_auc", "f1", "precision", "recall", "brier", "threshold"]} highlight="selected_model" /> : <TableSkeleton rows={3} />}
          {card?.imbalance_handling && <p className="mt-3 text-xs text-muted">{card.imbalance_handling}</p>}
        </Card>
        <Limitations items={card?.limitations} />
      </Grid>
    </div>
  );
}

function AnomalyTab({ card, trainedAt }: { card?: ModelCard; trainedAt?: string }) {
  const { query, ready, search } = useFilters();
  const an = useApi<Anomaly[], { by_severity: Record<string, number> }>(ready ? "/energy/anomalies" : null, { start_date: query.start_date, end_date: query.end_date, limit: 1000 });
  const timeline = useMemo(() => anomalyTimeline(an.data ?? []), [an.data]);
  const evalRows: [string, MetricSet][] = Object.entries(card?.evaluation ?? {}).map(([k, v]) => [k, { ...v.all_injected, spikes_only_recall: v.spikes_only_recall ?? NaN }]);
  const selEval = card?.evaluation?.[card.selected]?.all_injected;

  return (
    <div className="space-y-5">
      <ModelHeader card={card} trainedAt={trainedAt} />
      <KpiGrid cols={4}>
        <KpiCard label="Readings scored" value={fmtInt(card?.readings_scored)} />
        <KpiCard label="Flagged" value={fmtInt(card?.flagged)} hint={`flag rate ${fmtPct(card?.flag_rate_pct, 2)}`} />
        <KpiCard label="Precision (injected anomalies)" value={fmtProb(selEval?.precision as number)} />
        <KpiCard label="Recall (injected anomalies)" value={fmtProb(selEval?.recall as number)} />
      </KpiGrid>
      <ChartCard
        title="Anomalies over time"
        subtitle="Selected date range, stacked by severity"
        summary="Daily count of flagged readings by severity."
        loading={an.isLoading}
        error={an.error}
        onRetry={an.retry}
        empty={!timeline.length}
        dimmed={an.isValidating}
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
        <Card title="Detector comparison" subtitle={card?.evaluation_note}>
          {card ? (
            <MetricsTable caption="Anomaly detector comparison" rows={evalRows} metrics={["precision", "recall", "f1", "flag_rate_pct", "spikes_only_recall"]} highlight={card.selected} />
          ) : (
            <TableSkeleton rows={4} />
          )}
          {card?.severity_rules && (
            <ul className="mt-3 flex flex-wrap gap-2 text-xs">
              {Object.entries(card.severity_rules).map(([k, v]) => (
                <li key={k} className="inline-flex items-center gap-1.5">
                  <RiskBadge level={k} /> <span className="text-muted">{v}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Limitations items={card?.limitations} />
      </Grid>
      <Card title="Flagged readings">
        <DataTable
          caption="Flagged energy readings"
          loading={an.isLoading}
          rows={an.data}
          rowKey={(x) => String(x.anomaly_id)}
          csvName="anomalies"
          pageSize={10}
          defaultSort={{ key: "zscore", dir: "desc" }}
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
            { key: "energy_per_km", header: "Actual kWh/km", align: "right", render: (x) => fmtNum(x.energy_per_km, 2) },
            { key: "expected_energy_per_km", header: "Expected kWh/km", align: "right", render: (x) => fmtNum(x.expected_energy_per_km, 2) },
            { key: "anomaly_factor", header: "Factor", align: "right", render: (x) => `${fmtNum(x.anomaly_factor, 2)}×` },
            { key: "zscore", header: "z-score", align: "right", render: (x) => fmtNum(x.zscore, 1) },
            { key: "severity", header: "Severity", render: (x) => <RiskBadge level={x.severity} /> },
          ]}
        />
      </Card>
    </div>
  );
}

export function MlView() {
  const [tab, setTab] = useState<Tab>("demand");
  const models = useApi<ModelsResponse>("/ml/models");
  const cards = models.data?.cards;
  const trained = (name: string) => models.data?.registry.find((r) => r.model_name === name)?.trained_at;

  return (
    <div className="space-y-5">
      <PageIntro
        actions={
          <Tabs
            label="Model"
            value={tab}
            onChange={setTab}
            tabs={[
              { key: "demand", label: "Demand Forecast" },
              { key: "maintenance", label: "Predictive Maintenance" },
              { key: "anomaly", label: "Energy Anomaly" },
            ]}
          />
        }
      >
        Three production models, each shown with its metrics against a naive baseline, feature importance and known limitations.
      </PageIntro>
      {models.error && (
        <Card>
          <ErrorState error={models.error} onRetry={models.retry} />
        </Card>
      )}
      <div role="tabpanel" aria-label={titleCase(tab)}>
        {tab === "demand" && <DemandTab card={cards?.demand} trainedAt={trained("demand")} />}
        {tab === "maintenance" && <MaintenanceTab card={cards?.maintenance} trainedAt={trained("maintenance")} />}
        {tab === "anomaly" && <AnomalyTab card={cards?.anomaly} trainedAt={trained("anomaly")} />}
      </div>
    </div>
  );
}
