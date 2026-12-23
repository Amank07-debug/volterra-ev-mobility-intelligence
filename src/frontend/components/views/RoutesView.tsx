"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { PageIntro } from "@/components/app/PageHeader";
import { QuickFilters } from "@/components/app/QuickFilters";
import { useTheme } from "@/components/app/ThemeProvider";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { Skeleton } from "@/components/ui/Skeleton";
import { ErrorState } from "@/components/ui/States";
import { Tabs } from "@/components/ui/Tabs";
import { fmtInt, fmtKm, fmtMin, fmtPct, fmtUsd, fmtUsdCompact, fmtUsdKm, titleCase } from "@/lib/format";
import { layoutNetwork } from "@/lib/network";
import { rampColor } from "@/lib/theme";
import type { NetworkRoute, RouteNetwork, RoutePerformance } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

type ColorBy = "on_time_rate_pct" | "avg_occupancy";
const W = 900;
const H = 520;

function NetworkMap({ net, colorBy, search }: { net: RouteNetwork; colorBy: ColorBy; search: string }) {
  const router = useRouter();
  const { chart, theme } = useTheme();
  const [hover, setHover] = useState<NetworkRoute | null>(null);
  const layout = useMemo(() => layoutNetwork(net.depots, net.routes, W, H, 36), [net]);
  const vals = net.routes.map((r) => r[colorBy]).filter((v): v is number => v != null);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  // start the ramp a step in so the lowest route still clears the surface
  const low = theme === "light" ? "#9fd9bb" : "#2c5a43";
  const color = (v: number | null) => (v == null ? chart.axis : rampColor(low, chart.seqHigh, hi === lo ? 0.5 : (v - lo) / (hi - lo)));
  const fmt = (v: number | null) => fmtPct(v);
  const go = (r: NetworkRoute) => router.push(`/app/routes/${r.route_id}${search}`);

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="group" aria-label="Route network map. Each route is a link to its detail page.">
        <rect width={W} height={H} rx={12} fill={chart.surface} />
        {layout.arcs.map((a) => {
          const on = hover?.route_id === a.route.route_id;
          return (
            <g
              key={a.route.route_id}
              role="link"
              tabIndex={0}
              aria-label={`${a.route.route_code} ${a.route.route_name}: on-time ${fmtPct(a.route.on_time_rate_pct)}, occupancy ${fmtPct(a.route.avg_occupancy)}`}
              onMouseEnter={() => setHover(a.route)}
              onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(a.route)}
              onBlur={() => setHover(null)}
              onClick={() => go(a.route)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), go(a.route))}
              className="cursor-pointer outline-none"
            >
              <path d={a.d} fill="none" stroke="transparent" strokeWidth={14} />
              <path
                d={a.d}
                fill="none"
                stroke={color(a.route[colorBy])}
                strokeWidth={on ? 4.5 : 2.5}
                strokeLinecap="round"
                opacity={hover && !on ? 0.3 : 1}
              />
              <circle cx={a.to.x} cy={a.to.y} r={on ? 5 : 3.5} fill={color(a.route[colorBy])} stroke={chart.surface} strokeWidth={2} />
              {on && (
                <text x={a.to.x + 8} y={a.to.y + 4} fontSize={12} fontWeight={600} fill={chart.ink}>
                  {a.route.route_code}
                </text>
              )}
            </g>
          );
        })}
        {layout.depots.map((d) => (
          <g key={d.depot_id} aria-hidden>
            <rect x={d.x - 7} y={d.y - 7} width={14} height={14} rx={3} fill={chart.ink} stroke={chart.surface} strokeWidth={2} />
            <text x={d.x + 11} y={d.y - 9} fontSize={11} fill={chart.muted}>
              {d.depot_name.replace(" Depot", "")}
            </text>
          </g>
        ))}
      </svg>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-muted">
        <div className="flex items-center gap-2" aria-hidden>
          <span>{colorBy === "on_time_rate_pct" ? "On-time rate" : "Average occupancy"}</span>
          <span className="tabular">{fmt(lo)}</span>
          <span className="h-2 w-28 rounded-full" style={{ background: `linear-gradient(90deg, ${low}, ${chart.seqHigh})` }} />
          <span className="tabular">{fmt(hi)}</span>
          <span className="ml-3 inline-flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-[2px]" style={{ background: chart.ink }} /> Depot
          </span>
        </div>
        <p className="min-h-4" aria-live="polite">
          {hover
            ? `${hover.route_code} ${hover.route_name} · ${fmtInt(hover.total_trips)} trips · on-time ${fmtPct(hover.on_time_rate_pct)} · occupancy ${fmtPct(hover.avg_occupancy)} · ${fmtUsdCompact(hover.total_revenue)}`
            : "Hover or focus a route; click to open its detail. Endpoints are schematic."}
        </p>
      </div>
    </div>
  );
}

export function RoutesView() {
  const { query, ready, search } = useFilters();
  const [colorBy, setColorBy] = useState<ColorBy>("on_time_rate_pct");
  const net = useApi<RouteNetwork>(ready ? "/routes/network" : null, query);
  const perf = useApi<RoutePerformance[]>(ready ? "/routes/performance" : null, { ...query, sort: "total_revenue", order: "desc" });

  return (
    <div className="space-y-5">
      <PageIntro actions={<QuickFilters />}>
        Route-level demand, revenue, profitability and reliability. The map shows each route leaving its primary depot, colored by performance.
      </PageIntro>
      <Card
        title="Route network"
        subtitle={`${net.data?.routes.length ?? "…"} routes across ${net.data?.depots.length ?? "…"} depots`}
        actions={
          <Tabs
            label="Color routes by"
            size="sm"
            value={colorBy}
            onChange={setColorBy}
            tabs={[
              { key: "on_time_rate_pct", label: "On-time rate" },
              { key: "avg_occupancy", label: "Occupancy" },
            ]}
          />
        }
      >
        {net.error ? (
          <ErrorState error={net.error} onRetry={net.retry} />
        ) : !net.data ? (
          <Skeleton className="aspect-[900/520] w-full" label="Loading network" />
        ) : (
          <div className={net.isValidating ? "opacity-60 transition-opacity" : ""}>
            <NetworkMap net={net.data} colorBy={colorBy} search={search} />
          </div>
        )}
      </Card>

      <Card title="Route performance" subtitle="Click a column to sort; click a route to drill in">
        {perf.error ? (
          <ErrorState error={perf.error} onRetry={perf.retry} />
        ) : (
          <DataTable
            caption="Route performance"
            loading={perf.isLoading}
            rows={perf.data}
            rowKey={(r) => r.route_id}
            rowHref={(r) => `/app/routes/${r.route_id}${search}`}
            csvName="route-performance"
            pageSize={15}
            defaultSort={{ key: "total_revenue", dir: "desc" }}
            columns={[
              { key: "route_code", header: "Route" },
              { key: "route_name", header: "Name", className: "max-w-[260px] truncate" },
              { key: "distance_km", header: "Distance", align: "right", render: (r) => fmtKm(r.distance_km) },
              { key: "typical_demand", header: "Demand tier", render: (r) => titleCase(r.typical_demand) },
              { key: "total_trips", header: "Trips", align: "right", render: (r) => fmtInt(r.total_trips) },
              { key: "total_passengers", header: "Passengers", align: "right", render: (r) => fmtInt(r.total_passengers) },
              { key: "avg_occupancy", header: "Avg occupancy", align: "right", render: (r) => fmtPct(r.avg_occupancy) },
              { key: "total_revenue", header: "Revenue", align: "right", render: (r) => fmtUsd(r.total_revenue) },
              { key: "contribution", header: "Contribution", align: "right", render: (r) => fmtUsd(r.contribution) },
              { key: "profitability_pct", header: "Profitability", align: "right", render: (r) => fmtPct(r.profitability_pct) },
              { key: "revenue_per_km", header: "Revenue/km", align: "right", render: (r) => fmtUsdKm(r.revenue_per_km) },
              { key: "cost_per_km", header: "Cost/km", align: "right", render: (r) => fmtUsdKm(r.cost_per_km) },
              { key: "on_time_rate_pct", header: "On-time", align: "right", render: (r) => fmtPct(r.on_time_rate_pct) },
              { key: "avg_delay_minutes", header: "Avg delay", align: "right", render: (r) => fmtMin(r.avg_delay_minutes) },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
