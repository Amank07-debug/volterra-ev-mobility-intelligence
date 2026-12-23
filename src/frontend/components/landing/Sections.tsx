"use client";

import { ArrowRight, Loader2, Send } from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type FormEvent } from "react";
import { askAnalyst } from "@/lib/api";
import { addDays } from "@/lib/dates";
import { fmtByUnit, fmtCompact, fmtDate, fmtHour, fmtInt, fmtPct, fmtUsdCompact } from "@/lib/format";
import type {
  AnalystAnswer,
  BusRow,
  Composition,
  DailyForecast,
  HeatCell,
  HourlyProfile,
  Meta,
  ModelsResponse,
  MetricSet,
  OverviewKpis,
  RouteNetwork,
} from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { NetworkCanvas } from "./NetworkCanvas";
import { useCountUp, useInView } from "./hooks";
import { Section, Stat } from "./Section";

function useLandingRange() {
  const meta = useApi<Meta>("/meta");
  const end = meta.data?.data_end;
  return { meta: meta.data, q: end ? { start_date: addDays(end, -89), end_date: end } : null };
}

function Counter({ value, format, start }: { value: number | undefined; format: (v: number) => string; start: boolean }) {
  const v = useCountUp(value, start);
  return <span className="tabular">{value === undefined ? "—" : format(v)}</span>;
}

/* ---------------------------------- 01 FLEET ---------------------------------- */
export function FleetSection() {
  const { meta, q } = useLandingRange();
  const kpis = useApi<OverviewKpis>(q ? "/overview/kpis" : null, q ?? undefined);
  const comp = useApi<Composition[]>("/fleet/composition");
  const { ref, seen } = useInView<HTMLDivElement>();
  const k = kpis.data?.kpis;
  const total = (comp.data ?? []).reduce((a, c) => a + c.buses, 0);
  return (
    <Section
      id="fleet"
      index="01"
      label="THE FLEET"
      title={
        <>
          {meta ? meta.counts.buses : "120"} electric buses.
          <br />
          <span className="text-[#00ff88]">Zero tailpipe.</span>
        </>
      }
      lede="Every vehicle streams trips, energy, charging and maintenance into one warehouse. These are the last 90 days, computed live."
    >
      <div ref={ref} className="grid grid-cols-2 gap-x-6 gap-y-12 lg:grid-cols-3">
        <Stat label="Fleet availability" value={<Counter start={seen} value={kpis.data?.fleet.fleet_availability_pct} format={(v) => `${v.toFixed(1)}%`} />} sub={kpis.data ? `${kpis.data.fleet.active_buses} buses in service` : " "} />
        <Stat label="Kilometres · 90d" value={<Counter start={seen} value={k?.total_km?.value ?? undefined} format={fmtCompact} />} sub="all-electric operation" accent="#00ffff" />
        <Stat label="Energy per km" value={<Counter start={seen} value={k?.avg_energy_per_km?.value ?? undefined} format={(v) => v.toFixed(2)} />} sub="kWh/km fleet average" accent="#ccff33" />
        <Stat label="Trips · 90d" value={<Counter start={seen} value={k?.total_trips?.value ?? undefined} format={fmtInt} />} sub={meta ? `${fmtInt(meta.counts.trips)} trips since ${fmtDate(meta.data_start)}` : " "} />
        <Stat label="Passengers · 90d" value={<Counter start={seen} value={k?.total_passengers?.value ?? undefined} format={fmtCompact} />} sub="boardings counted per trip" accent="#00ffff" />
        <Stat label="On-time rate" value={<Counter start={seen} value={k?.on_time_rate_pct?.value ?? undefined} format={(v) => `${v.toFixed(1)}%`} />} sub="trips departing with zero delay" accent="#ccff33" />
      </div>
      {comp.data && (
        <div className="mt-16">
          <p className="mb-3 font-mono text-[11px] uppercase tracking-[0.2em] text-[#8a938f]">Fleet composition</p>
          <div className="flex h-3 w-full gap-[2px] overflow-hidden rounded-full" aria-hidden>
            {comp.data.map((c, i) => (
              <div key={c.bus_type} style={{ width: `${(c.buses / total) * 100}%`, background: ["#00ff88", "#00ffff", "#ccff33", "#00b36b", "#00a3a3"][i % 5] }} />
            ))}
          </div>
          <ul className="mt-4 flex flex-wrap gap-x-8 gap-y-2 text-sm text-[#c9d0cc]">
            {comp.data.map((c, i) => (
              <li key={c.bus_type} className="inline-flex items-center gap-2">
                <span className="h-2 w-2 rounded-full" style={{ background: ["#00ff88", "#00ffff", "#ccff33", "#00b36b", "#00a3a3"][i % 5] }} aria-hidden />
                {c.bus_type} <span className="tabular text-[#8a938f]">{c.buses}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Section>
  );
}

/* --------------------------------- 02 NETWORK --------------------------------- */
export function NetworkSection() {
  const { q } = useLandingRange();
  const net = useApi<RouteNetwork>(q ? "/routes/network" : null, q ?? undefined);
  const top = useMemo(() => [...(net.data?.routes ?? [])].sort((a, b) => (b.total_revenue ?? 0) - (a.total_revenue ?? 0)).slice(0, 3), [net.data]);
  return (
    <Section
      id="network"
      index="02"
      label="THE NETWORK"
      title={
        <>
          {net.data?.routes.length ?? 30} routes. {net.data?.depots.length ?? 12} depots.
          <br />
          <span className="text-[#00ffff]">One living graph.</span>
        </>
      }
      lede="Each arc is a route leaving its home depot; particles flow in proportion to trips operated. Brighter arcs run fuller buses."
    >
      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1fr_280px]">
        <div className="relative h-[420px] overflow-hidden rounded-2xl border border-white/10 bg-[#070908] sm:h-[540px]">
          {net.data ? <NetworkCanvas net={net.data} /> : <div className="grid h-full place-items-center text-sm text-[#8a938f]">Loading network…</div>}
        </div>
        <div className="space-y-8">
          <Stat label="Depots with charging" value={net.data ? net.data.depots.filter((d) => d.has_charging).length : "—"} sub="overnight + opportunity charging" accent="#00ffff" />
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#8a938f]">Top routes · 90d revenue</p>
            <ol className="mt-3 space-y-3">
              {top.map((r, i) => (
                <li key={r.route_id} className="flex items-baseline gap-3">
                  <span className="font-mono text-xs text-[#00ff88]">0{i + 1}</span>
                  <span className="min-w-0">
                    <span className="block truncate text-[#f8f8f8]">{r.route_name}</span>
                    <span className="tabular text-sm text-[#8a938f]">
                      {r.route_code} · {fmtUsdCompact(r.total_revenue)} · {fmtPct(r.avg_occupancy)} full
                    </span>
                  </span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
    </Section>
  );
}

/* -------------------------------- 03 PASSENGER -------------------------------- */
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
export function PassengerSection() {
  const { q } = useLandingRange();
  const heat = useApi<HeatCell[]>(q ? "/operations/heatmap" : null, q ?? undefined);
  const hourly = useApi<HourlyProfile[]>(q ? "/operations/hourly-profile" : null, q ?? undefined);
  const cells = heat.data ?? [];
  const max = Math.max(1, ...cells.map((c) => c.avg_occupancy));
  const min = Math.min(max, ...cells.map((c) => c.avg_occupancy));
  const map = new Map(cells.map((c) => [`${c.dow}:${c.hour}`, c]));
  const peak = [...(hourly.data ?? [])].sort((a, b) => b.avg_occupancy - a.avg_occupancy)[0];
  const hours = Array.from({ length: 19 }, (_, i) => i + 5);
  const maxPax = Math.max(1, ...(hourly.data ?? []).map((h) => h.total_passengers));
  return (
    <Section
      id="passenger"
      index="03"
      label="THE PASSENGER"
      title={
        <>
          The city breathes
          <br />
          <span className="text-[#ccff33]">twice a day.</span>
        </>
      }
      lede="Occupancy by weekday and hour: two commuter peaks on weekdays, a softer, later rhythm at weekends."
    >
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[1fr_300px]">
        <div>
          <div className="overflow-x-auto">
            <div
              className="grid min-w-[560px] gap-[3px]"
              style={{ gridTemplateColumns: `40px repeat(${hours.length}, minmax(0,1fr))` }}
              role="img"
              aria-label={`Occupancy heatmap by weekday and hour; peak ${peak ? `${fmtHour(peak.hour)} at ${fmtPct(peak.avg_occupancy)}` : ""}.`}
            >
              <span />
              {hours.map((h) => (
                <span key={h} className="tabular text-center font-mono text-[10px] text-[#6c7571]">
                  {h % 3 === 0 ? String(h).padStart(2, "0") : ""}
                </span>
              ))}
              {DAYS.map((d, di) => (
                <div key={d} className="contents">
                  <span className="self-center font-mono text-[11px] text-[#8a938f]">{d}</span>
                  {hours.map((h) => {
                    const c = map.get(`${di + 1}:${h}`);
                    const t = c ? (c.avg_occupancy - min) / (max - min || 1) : 0;
                    return (
                      <div
                        key={h}
                        title={c ? `${d} ${fmtHour(h)} · ${fmtPct(c.avg_occupancy)}` : undefined}
                        className="aspect-square rounded-[3px]"
                        style={{
                          background: `rgba(0,255,136,${0.06 + t * 0.9})`,
                          boxShadow: t > 0.75 ? `0 0 ${8 + t * 10}px rgba(0,255,136,${t * 0.55})` : undefined,
                        }}
                      />
                    );
                  })}
                </div>
              ))}
            </div>
          </div>
          <div className="mt-10">
            <p className="mb-3 font-mono text-[11px] uppercase tracking-[0.2em] text-[#8a938f]">Hourly passengers</p>
            <div className="flex h-28 items-end gap-[3px]" aria-hidden>
              {hours.map((h) => {
                const row = hourly.data?.find((x) => x.hour === h);
                const v = row ? row.total_passengers / maxPax : 0;
                return <div key={h} className="flex-1 rounded-t-[3px] bg-gradient-to-t from-[#00ffff]/20 to-[#00ffff]" style={{ height: `${Math.max(3, v * 100)}%`, opacity: 0.35 + v * 0.65 }} />;
              })}
            </div>
            <div className="mt-1 flex justify-between font-mono text-[10px] text-[#6c7571]">
              <span>05:00</span>
              <span>14:00</span>
              <span>23:00</span>
            </div>
          </div>
        </div>
        <div className="space-y-10">
          <Stat label="Peak hour" value={peak ? fmtHour(peak.hour) : "—"} sub={peak ? `${fmtPct(peak.avg_occupancy)} average occupancy` : " "} accent="#ccff33" />
          <Stat
            label="Passengers · 90d"
            value={hourly.data ? fmtCompact(hourly.data.reduce((a, h) => a + h.total_passengers, 0)) : "—"}
            sub="from 680k+ bookings over two years"
          />
        </div>
      </div>
    </Section>
  );
}

/* ------------------------------- 04 FLEET HEALTH ------------------------------- */
const BAND_COLOR: Record<string, string> = { healthy: "#00ff88", attention: "#ffd23f", action_required: "#ff4d4d" };
export function HealthSection() {
  const { q } = useLandingRange();
  const buses = useApi<BusRow[], { bands: Record<string, number> }>(q ? "/fleet/buses" : null, q ? { ...q, limit: 500, sort: "health_score", order: "desc" } : undefined);
  const bands = buses.meta?.bands ?? {};
  const high = (buses.data ?? []).filter((b) => b.maintenance_risk === "HIGH").length;
  return (
    <Section
      id="health"
      index="04"
      label="THE FLEET HEALTH"
      title={
        <>
          Every bus has a pulse.
          <br />
          <span className="text-[#00ff88]">We read all of them.</span>
        </>
      }
      lede="A transparent health score blends battery health, mileage, downtime and energy efficiency. The maintenance model flags who needs the workshop next."
    >
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[1fr_320px]">
        <div>
          <ul className="grid gap-2" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(22px, 1fr))" }} aria-label="One dot per bus, colored by health band">
            {(buses.data ?? []).map((b) => (
              <li
                key={b.bus_id}
                title={`${b.bus_code} · health ${b.health_score} · ${b.health_band.replace("_", " ")}`}
                className="aspect-square rounded-full"
                style={{ background: BAND_COLOR[b.health_band], opacity: 0.35 + (b.health_score / 100) * 0.65, boxShadow: `0 0 10px ${BAND_COLOR[b.health_band]}66` }}
              >
                <span className="sr-only">
                  {b.bus_code}: {b.health_band}
                </span>
              </li>
            ))}
          </ul>
          <ul className="mt-8 flex flex-wrap gap-x-8 gap-y-2 text-sm text-[#c9d0cc]">
            {(["healthy", "attention", "action_required"] as const).map((k) => (
              <li key={k} className="inline-flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: BAND_COLOR[k] }} aria-hidden />
                {k === "action_required" ? "Action required" : k[0].toUpperCase() + k.slice(1)}
                <span className="tabular text-[#8a938f]">{bands[k] ?? 0}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="space-y-10">
          <Stat label="Healthy buses" value={bands.healthy ?? "—"} sub={`of ${buses.pagination?.total ?? "…"} in the fleet`} />
          <Stat label="High maintenance risk" value={high} sub="≥ 70% chance of a workshop visit in 30 days" accent="#ff6b6b" />
        </div>
      </div>
    </Section>
  );
}

/* -------------------------------- 05 PREDICTION -------------------------------- */
function ForecastSvg({ data }: { data: DailyForecast[] }) {
  const W = 760;
  const H = 300;
  const P = { l: 52, r: 12, t: 16, b: 30 };
  const hi = Math.max(...data.map((d) => d.upper_bound), 1);
  const x = (i: number) => P.l + (i / Math.max(1, data.length - 1)) * (W - P.l - P.r);
  const y = (v: number) => P.t + (1 - v / hi) * (H - P.t - P.b);
  const band = `${data.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(d.upper_bound)}`).join(" ")} ${data
    .map((_, i) => data.length - 1 - i)
    .map((i) => `L${x(i)},${y(data[i].lower_bound)}`)
    .join(" ")} Z`;
  const line = data.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(d.forecasted_demand)}`).join(" ");
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((k) => hi * k);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`Forecast passengers per day for the next ${data.length} days, with a 95% interval band.`}>
      <defs>
        <linearGradient id="fc-band" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="#00ff88" stopOpacity="0.28" />
          <stop offset="1" stopColor="#00ff88" stopOpacity="0.04" />
        </linearGradient>
      </defs>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} stroke="#ffffff" strokeOpacity="0.07" />
          <text x={P.l - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#6c7571" fontFamily="monospace">
            {fmtCompact(t)}
          </text>
        </g>
      ))}
      <path d={band} fill="url(#fc-band)" />
      <path d={line} fill="none" stroke="#00ff88" strokeWidth="2.5" style={{ filter: "drop-shadow(0 0 6px rgba(0,255,136,0.7))" }} />
      {data.map((d, i) => (
        <g key={d.date}>
          <circle cx={x(i)} cy={y(d.forecasted_demand)} r="3.5" fill="#050505" stroke="#00ff88" strokeWidth="2">
            <title>{`${fmtDate(d.date)}: ${fmtInt(d.forecasted_demand)} passengers (95% ${fmtInt(d.lower_bound)}–${fmtInt(d.upper_bound)})`}</title>
          </circle>
          {(i % 3 === 0 || i === data.length - 1) && (
            <text x={x(i)} y={H - 8} textAnchor="middle" fontSize="11" fill="#6c7571" fontFamily="monospace">
              {fmtDate(d.date).replace(/ \d{4}$/, "")}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

export function PredictionSection() {
  const daily = useApi<DailyForecast[]>("/ml/demand-forecast/daily", { days: 14 });
  const models = useApi<ModelsResponse>("/ml/models");
  const demand = models.data?.cards.demand;
  const maint = models.data?.cards.maintenance;
  const test = demand?.test ?? {};
  const sel = test.selected_model as MetricSet | undefined;
  const base = test.baseline_seasonal_naive_7d as MetricSet | undefined;
  return (
    <Section
      id="prediction"
      index="05"
      label="THE PREDICTION"
      title={
        <>
          Tomorrow&apos;s riders,
          <br />
          <span className="text-[#00ffff]">forecast today.</span>
        </>
      }
      lede="Passenger demand for every route and hour, 14 days ahead, with honest 95% intervals — benchmarked against naive baselines on a held-out test period."
    >
      <div className="grid grid-cols-1 gap-12 lg:grid-cols-[1fr_300px]">
        <div className="rounded-2xl border border-white/10 bg-[#070908] p-4 sm:p-6">
          <div className="mb-3 flex flex-wrap items-center gap-x-6 gap-y-1 text-xs text-[#8a938f]">
            <span className="inline-flex items-center gap-2">
              <span className="h-0.5 w-5 bg-[#00ff88]" aria-hidden /> Forecast passengers / day
            </span>
            <span className="inline-flex items-center gap-2">
              <span className="h-2.5 w-5 rounded-sm bg-[#00ff88]/25" aria-hidden /> 95% interval
            </span>
            {demand && <span className="font-mono">{demand.version}</span>}
          </div>
          {daily.data ? <ForecastSvg data={daily.data} /> : <div className="grid h-[300px] place-items-center text-sm text-[#8a938f]">Loading forecast…</div>}
        </div>
        <div className="space-y-10">
          <Stat
            label="Error vs baseline"
            value={typeof test.mae_improvement_vs_seasonal_naive_pct === "number" ? `−${(test.mae_improvement_vs_seasonal_naive_pct as number).toFixed(0)}%` : "—"}
            sub={sel && base ? `MAE ${Number(sel.mae).toFixed(1)} vs ${Number(base.mae).toFixed(1)} (seasonal naive)` : " "}
          />
          <Stat
            label="Daily accuracy"
            value={typeof test.daily_network_forecast_accuracy_pct === "number" ? fmtPct(test.daily_network_forecast_accuracy_pct as number) : "—"}
            sub="network-level, held-out test days"
            accent="#00ffff"
          />
          <Stat
            label="Maintenance ROC-AUC"
            value={maint ? Number((maint.test?.selected_model as MetricSet | undefined)?.roc_auc ?? 0).toFixed(2) : "—"}
            sub={maint ? `vs ${Number((maint.test?.baseline_km_since_maintenance as MetricSet | undefined)?.roc_auc ?? 0).toFixed(2)} km-since-service baseline` : " "}
            accent="#ccff33"
          />
        </div>
      </div>
    </Section>
  );
}

/* ------------------------------- 06 INTELLIGENCE ------------------------------- */
export function IntelligenceSection() {
  const sugg = useApi<string[]>("/ai-analyst/suggestions");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [ans, setAns] = useState<AnalystAnswer | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const ask = async (q: string) => {
    if (q.trim().length < 3 || busy) return;
    setInput(q);
    setBusy(true);
    setErr(null);
    try {
      setAns(await askAnalyst(q.trim()));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(input);
  };
  return (
    <Section
      id="intelligence"
      index="06"
      label="INTELLIGENCE"
      title={
        <>
          Ask VOLTERRA.
          <br />
          <span className="text-[#00ff88]">Get evidence, not guesses.</span>
        </>
      }
      lede="Natural-language questions become read-only SQL over the warehouse. Every answer ships with its numbers, their source columns and the exact query."
    >
      <div className="mx-auto max-w-4xl">
        <form onSubmit={onSubmit} className="flex items-center gap-2 rounded-2xl border border-white/15 bg-white/[0.03] p-2 shadow-[0_0_60px_rgba(0,255,136,0.08)] focus-within:border-[#00ff88]/60">
          <label htmlFor="ask-landing" className="sr-only">
            Ask VOLTERRA a question
          </label>
          <input
            id="ask-landing"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Which route has the highest delay rate?"
            autoComplete="off"
            maxLength={500}
            className="h-12 min-w-0 flex-1 bg-transparent px-3 text-lg text-[#f8f8f8] placeholder:text-[#5f6864] focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || input.trim().length < 3}
            className="inline-flex h-12 items-center gap-2 rounded-xl bg-[#00ff88] px-5 font-semibold text-[#050505] transition hover:bg-[#5dffb0] disabled:opacity-40"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Send className="h-4 w-4" aria-hidden />}
            Ask
          </button>
        </form>
        <div className="mt-4 flex flex-wrap gap-2">
          {(sugg.data ?? []).slice(0, 6).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => void ask(s)}
              className="rounded-full border border-white/15 px-3 py-1.5 text-sm text-[#c9d0cc] transition hover:border-[#00ff88]/60 hover:text-[#00ff88]"
            >
              {s}
            </button>
          ))}
        </div>
        <div aria-live="polite" className="mt-8">
          {err && <p className="text-[#ff8a8a]">{err}</p>}
          {ans && (
            <div className="rounded-2xl border border-white/10 bg-[#070908] p-6">
              <p className="text-lg leading-relaxed text-[#f8f8f8]">{ans.answer}</p>
              <p className="mt-3 font-mono text-xs text-[#8a938f]">
                confidence {Math.round(ans.confidence * 100)}% · {String(ans.interpretation?.interpreter ?? "rules")} interpreter
              </p>
              {ans.evidence.length > 0 && (
                <div className="mt-5 overflow-x-auto">
                  <table className="w-full min-w-[520px] text-sm">
                    <caption className="sr-only">Evidence</caption>
                    <thead>
                      <tr className="text-left font-mono text-[11px] uppercase tracking-wider text-[#6c7571]">
                        <th scope="col" className="pb-2 font-normal">Metric</th>
                        <th scope="col" className="pb-2 text-right font-normal">Value</th>
                        <th scope="col" className="pb-2 pl-6 font-normal">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ans.evidence.slice(0, 5).map((e, i) => (
                        <tr key={i} className="border-t border-white/10">
                          <td className="py-2 text-[#c9d0cc]">{e.label}</td>
                          <td className="tabular py-2 text-right text-[#00ff88]">{typeof e.value === "number" ? fmtByUnit(e.value, e.unit) : String(e.value ?? "—")}</td>
                          <td className="py-2 pl-6 font-mono text-xs text-[#8a938f]">
                            {e.source_table}.{e.source_column}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {ans.query_executed && (
                <details className="mt-4">
                  <summary className="cursor-pointer font-mono text-xs text-[#8a938f] hover:text-[#f8f8f8]">Query executed</summary>
                  <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-lg bg-black/60 p-3 font-mono text-[11px] text-[#9fe8c4]">{ans.query_executed}</pre>
                </details>
              )}
              <Link href="/app/analyst" className="mt-5 inline-flex items-center gap-1.5 text-sm font-medium text-[#00ffff] hover:underline">
                Continue in the analyst <ArrowRight className="h-4 w-4" aria-hidden />
              </Link>
            </div>
          )}
        </div>
      </div>
    </Section>
  );
}

/* --------------------------------- hero ticker --------------------------------- */
export function HeroTicker() {
  const { meta } = useLandingRange();
  const items = meta
    ? [
        `${fmtInt(meta.counts.buses)} buses`,
        `${fmtInt(meta.counts.routes)} routes`,
        `${fmtInt(meta.counts.depots)} depots`,
        `${fmtInt(meta.counts.trips)} trips`,
        `${fmtInt(meta.counts.bookings)} bookings`,
        `${fmtInt(meta.counts.energy_readings)} energy readings`,
        `${meta.models.length} ML models`,
      ]
    : [];
  return (
    <div className="flex flex-wrap items-center gap-x-6 gap-y-2 font-mono text-[11px] uppercase tracking-[0.18em] text-[#8a938f]">
      <span className="inline-flex items-center gap-2 text-[#00ff88]">
        <span className="pulse-dot h-1.5 w-1.5 rounded-full bg-[#00ff88]" aria-hidden /> Live warehouse
      </span>
      {items.map((t) => (
        <span key={t}>{t}</span>
      ))}
      {meta && <span>through {fmtDate(meta.data_end)}</span>}
    </div>
  );
}

