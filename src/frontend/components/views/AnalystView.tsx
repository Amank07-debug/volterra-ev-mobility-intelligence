"use client";

import { Database, ShieldCheck, Sparkles } from "lucide-react";
import { AnalystConsole } from "@/components/app/AnalystConsole";
import { Card } from "@/components/ui/Card";
import { useFilters } from "@/lib/useFilters";

export function AnalystView() {
  const { meta } = useFilters();
  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_320px]">
      <Card className="flex h-[calc(100vh-11rem)] min-h-[560px] flex-col" bodyClassName="flex min-h-0 flex-1 flex-col">
        <AnalystConsole />
      </Card>
      <div className="space-y-4">
        <Card title="How Ask VOLTERRA works">
          <ul className="space-y-3 text-sm text-ink">
            <li className="flex gap-2.5">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden />
              <span>
                Your question is interpreted into an intent, metric, dimension and date range
                {meta ? ` (interpreter: ${meta.ai_analyst_mode === "claude" ? "Claude + rules" : "rules engine"})` : ""}.
              </span>
            </li>
            <li className="flex gap-2.5">
              <Database className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden />
              <span>A parameterised, read-only SQL query runs against the warehouse; the exact query is shown with every answer.</span>
            </li>
            <li className="flex gap-2.5">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden />
              <span>Every number in the answer is backed by an evidence row naming its source table and column. Unsupported questions get confidence 0 instead of a guess.</span>
            </li>
          </ul>
        </Card>
        <Card title="Tips">
          <ul className="list-disc space-y-1.5 pl-4 text-sm text-muted">
            <li>Mention a bus (EV-042) or route (R-007) to scope the answer.</li>
            <li>Say “last 30 days” or “this month”, or tick “Use selected date range” to reuse the global filter.</li>
            <li>Ask for rankings (“which route…”), totals, trends (“by month”) or thresholds (“below 80%”).</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
