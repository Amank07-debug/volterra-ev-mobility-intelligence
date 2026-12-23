"use client";

import { useState } from "react";
import { Grid, PageIntro } from "@/components/app/PageHeader";
import { useTheme } from "@/components/app/ThemeProvider";
import { ChartCard } from "@/components/charts/ChartCard";
import { Heatmap, HBars, SegmentedBar, TimeChart } from "@/components/charts/Charts";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { KpiCard, KpiGrid } from "@/components/ui/KpiCard";
import { Select } from "@/components/ui/Select";
import { ErrorState } from "@/components/ui/States";
import { fmtDate, fmtInt, fmtNum, fmtPct, fmtPeriod, fmtUsd, fmtUsd2, fmtUsdCompact, titleCase } from "@/lib/format";
import type { CustomerAnalytics, CustomerMonthly, CustomerSegments, PaymentMethod, Rfm, TopCustomer } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

export function CustomersView() {
  const { query, ready } = useFilters();
  const { chart } = useTheme();
  const [segment, setSegment] = useState("");
  const [offset, setOffset] = useState(0);
  const a = useApi<CustomerAnalytics, { note: string }>(ready ? "/customers/analytics" : null, query);
  const seg = useApi<CustomerSegments>("/customers/segments");
  const rfm = useApi<Rfm, { definition: string }>("/customers/rfm");
  const monthly = useApi<CustomerMonthly[]>(ready ? "/customers/monthly" : null, query);
  const pay = useApi<PaymentMethod[]>(ready ? "/customers/payment-methods" : null, query);
  const top = useApi<TopCustomer[]>("/customers/top", { segment, limit: 15, offset });
  const c = a.data;
  const L = a.isLoading;

  return (
    <div className="space-y-5">
      <PageIntro>New vs. repeat customers, lifetime value, RFM segmentation and booking behaviour. {a.meta?.note}</PageIntro>
      <KpiGrid cols={6}>
        <KpiCard label="Active customers" loading={L} value={fmtInt(c?.active_customers)} hint={c ? `of ${fmtInt(c.total_customers)} registered` : undefined} />
        <KpiCard label="Repeat customer %" loading={L} value={fmtPct(c?.repeat_customer_pct)} hint={c ? `${fmtInt(c.repeat_customers)} repeat customers` : undefined} />
        <KpiCard label="Customer lifetime value" loading={L} value={fmtUsd2(c?.avg_lifetime_value)} hint="average CLV" />
        <KpiCard label="Revenue per customer" loading={L} value={fmtUsd2(c?.revenue_per_customer)} hint={c ? `${fmtNum(c.avg_trip_frequency)} trips per customer` : undefined} />
        <KpiCard label="Average booking value" loading={L} value={fmtUsd2(c?.avg_booking_value)} hint={c ? `${fmtInt(c.total_bookings)} bookings` : undefined} />
        <KpiCard label="High churn risk" loading={L} value={fmtInt(c?.high_churn_risk)} hint={c ? `${fmtInt(c.registered_in_period)} registered in period` : undefined} />
      </KpiGrid>

      <Grid>
        <ChartCard
          title="Monthly customers"
          subtitle="Active customers split into first-time and returning"
          summary={`Monthly first-time and returning customers over ${monthly.data?.length ?? 0} months.`}
          loading={monthly.isLoading}
          error={monthly.error}
          onRetry={monthly.retry}
          empty={!monthly.data?.length}
          dimmed={monthly.isValidating}
          table={{
            rows: monthly.data ?? [],
            rowKey: (m) => m.period,
            csvName: "customers-monthly",
            columns: [
              { key: "period", header: "Month" },
              { key: "active_customers", header: "Active", align: "right", render: (m) => fmtInt(m.active_customers) },
              { key: "first_time_customers", header: "First-time", align: "right", render: (m) => fmtInt(m.first_time_customers) },
              { key: "returning_customers", header: "Returning", align: "right", render: (m) => fmtInt(m.returning_customers) },
              { key: "bookings", header: "Bookings", align: "right", render: (m) => fmtInt(m.bookings) },
              { key: "booking_value", header: "Booking value", align: "right", render: (m) => fmtUsd(m.booking_value) },
            ],
          }}
        >
          <TimeChart
            data={monthly.data ?? []}
            xKey="period"
            xFormat={fmtPeriod}
            yFormat={fmtInt}
            series={[
              { key: "returning_customers", label: "Returning", slot: 0, kind: "bar", stackId: "c" },
              { key: "first_time_customers", label: "First-time", slot: 1, kind: "bar", stackId: "c" },
            ]}
          />
        </ChartCard>
        <ChartCard
          title="RFM grid"
          subtitle="Customers by recency (rows, 5 = most recent) × frequency (columns, 5 = most frequent) quintile"
          summary={rfm.meta?.definition ?? "RFM quintile grid."}
          loading={rfm.isLoading}
          error={rfm.error}
          onRetry={rfm.retry}
          table={{
            rows: rfm.data?.grid ?? [],
            rowKey: (g) => `${g.r}-${g.f}`,
            columns: [
              { key: "r", header: "Recency (R)", align: "right" },
              { key: "f", header: "Frequency (F)", align: "right" },
              { key: "customers", header: "Customers", align: "right", render: (g) => fmtInt(g.customers) },
            ],
          }}
        >
          <Heatmap
            valueLabel="customers"
            format={fmtInt}
            rowLabels={["R5", "R4", "R3", "R2", "R1"]}
            colLabels={["F1", "F2", "F3", "F4", "F5"]}
            describe={(r, f) => `${r} × ${f}`}
            cells={(rfm.data?.grid ?? []).map((g) => ({ row: 5 - g.r, col: g.f - 1, value: g.customers }))}
          />
        </ChartCard>
      </Grid>

      <Grid cols={3}>
        <ChartCard
          title="RFM segments"
          summary={(rfm.data?.segments ?? []).map((s) => `${s.rfm_segment}: ${s.customers}`).join(", ")}
          loading={rfm.isLoading}
          error={rfm.error}
          table={{
            rows: rfm.data?.segments ?? [],
            rowKey: (s) => s.rfm_segment,
            csvName: "rfm-segments",
            columns: [
              { key: "rfm_segment", header: "Segment" },
              { key: "customers", header: "Customers", align: "right", render: (s) => fmtInt(s.customers) },
              { key: "avg_spent", header: "Avg spent", align: "right", render: (s) => fmtUsd2(s.avg_spent) },
              { key: "avg_r", header: "Avg R", align: "right", render: (s) => fmtNum(s.avg_r, 2) },
              { key: "avg_f", header: "Avg F", align: "right", render: (s) => fmtNum(s.avg_f, 2) },
              { key: "avg_m", header: "Avg M", align: "right", render: (s) => fmtNum(s.avg_m, 2) },
            ],
          }}
        >
          <HBars
            format={fmtInt}
            rows={(rfm.data?.segments ?? []).map((s) => ({ key: s.rfm_segment, label: s.rfm_segment, sub: `avg ${fmtUsd(s.avg_spent)}`, value: s.customers }))}
          />
        </ChartCard>
        <ChartCard
          title="Customer segments"
          subtitle="Lifetime spend by segment"
          summary={(seg.data?.segments ?? []).map((s) => `${s.segment}: ${s.customers} customers`).join(", ")}
          loading={seg.isLoading}
          error={seg.error}
          table={{
            rows: seg.data?.segments ?? [],
            rowKey: (s) => s.segment,
            csvName: "customer-segments",
            columns: [
              { key: "segment", header: "Segment", render: (s) => titleCase(s.segment) },
              { key: "customers", header: "Customers", align: "right", render: (s) => fmtInt(s.customers) },
              { key: "avg_bookings", header: "Avg bookings", align: "right", render: (s) => fmtNum(s.avg_bookings) },
              { key: "avg_clv", header: "Avg CLV", align: "right", render: (s) => fmtUsd2(s.avg_clv) },
              { key: "total_spent", header: "Total spent", align: "right", render: (s) => fmtUsd(s.total_spent) },
              { key: "repeat_pct", header: "Repeat %", align: "right", render: (s) => fmtPct(s.repeat_pct) },
              { key: "high_churn", header: "High churn", align: "right" },
            ],
          }}
        >
          <HBars
            format={fmtUsdCompact}
            rows={(seg.data?.segments ?? []).map((s) => ({
              key: s.segment,
              label: titleCase(s.segment),
              sub: `${fmtInt(s.customers)} · CLV ${fmtUsd(s.avg_clv)}`,
              value: s.total_spent,
            }))}
          />
          {seg.data && (
            <div className="mt-5">
              <p className="mb-2 text-xs font-medium text-muted">Churn risk</p>
              <SegmentedBar
                format={fmtInt}
                items={["low", "medium", "high"].map((k) => ({
                  label: titleCase(k),
                  value: seg.data!.churn_risk.find((c2) => c2.churn_risk === k)?.customers ?? 0,
                  color: k === "low" ? chart.status.good : k === "medium" ? chart.status.warning : chart.status.critical,
                }))}
              />
            </div>
          )}
        </ChartCard>
        <ChartCard
          title="Payment methods"
          summary={(pay.data ?? []).map((p) => `${p.payment_method}: ${p.total_bookings} bookings`).join(", ")}
          loading={pay.isLoading}
          error={pay.error}
          onRetry={pay.retry}
          empty={!pay.data?.length}
          table={{
            rows: pay.data ?? [],
            rowKey: (p) => p.payment_method,
            columns: [
              { key: "payment_method", header: "Method", render: (p) => titleCase(p.payment_method) },
              { key: "total_bookings", header: "Bookings", align: "right", render: (p) => fmtInt(p.total_bookings) },
              { key: "booking_revenue", header: "Booking value", align: "right", render: (p) => fmtUsd(p.booking_revenue) },
              { key: "avg_booking_value", header: "Avg booking value", align: "right", render: (p) => fmtUsd2(p.avg_booking_value) },
            ],
          }}
        >
          <SegmentedBar
            format={fmtInt}
            items={(pay.data ?? []).map((p, i) => ({ label: titleCase(p.payment_method), value: p.total_bookings, color: chart.series[i % 4] }))}
          />
          <p className="mt-4 text-xs text-muted">Bookings by payment method in the selected period.</p>
        </ChartCard>
      </Grid>

      <Card title="Top customers" subtitle="By lifetime spend (all time)">
        {top.error ? (
          <ErrorState error={top.error} onRetry={top.retry} />
        ) : (
          <DataTable
            caption="Top customers"
            loading={top.isLoading}
            rows={top.data}
            rowKey={(t) => t.customer_id}
            csvName="top-customers"
            server={top.pagination ? { ...top.pagination, onOffset: setOffset } : undefined}
            toolbar={
              <Select
                label="Segment"
                value={segment}
                onChange={(v) => {
                  setSegment(v);
                  setOffset(0);
                }}
                allLabel="All segments"
                options={["frequent", "occasional", "corporate", "new"].map((s) => ({ value: s, label: titleCase(s) }))}
              />
            }
            columns={[
              { key: "name", header: "Customer" },
              { key: "customer_segment", header: "Segment", render: (t) => titleCase(t.customer_segment) },
              { key: "registration_date", header: "Registered", render: (t) => fmtDate(t.registration_date) },
              { key: "total_bookings", header: "Bookings", align: "right", render: (t) => fmtInt(t.total_bookings) },
              { key: "total_spent", header: "Total spent", align: "right", render: (t) => fmtUsd2(t.total_spent) },
              { key: "lifetime_value", header: "Lifetime value", align: "right", render: (t) => fmtUsd2(t.lifetime_value) },
              {
                key: "churn_risk",
                header: "Churn risk",
                render: (t) => <Badge tone={t.churn_risk === "high" ? "critical" : t.churn_risk === "medium" ? "warning" : "good"}>{titleCase(t.churn_risk)}</Badge>,
              },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
