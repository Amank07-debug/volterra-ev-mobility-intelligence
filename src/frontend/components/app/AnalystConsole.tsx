"use client";

import { ChevronRight, Code2, Loader2, Send, Sparkles, Trash2 } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type FormEvent } from "react";
import { askAnalyst } from "@/lib/api";
import { fmtByUnit, fmtDate, titleCase } from "@/lib/format";
import type { AnalystAnswer, Evidence } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

interface Turn {
  id: number;
  question: string;
  answer?: AnalystAnswer;
  error?: string;
  pending: boolean;
  usedRange?: string;
}

function ConfidenceMeter({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const tone = value >= 0.8 ? "bg-good" : value >= 0.5 ? "bg-warn" : "bg-bad";
  const word = value >= 0.8 ? "High" : value >= 0.5 ? "Medium" : value > 0 ? "Low" : "None";
  return (
    <div className="flex items-center gap-2 text-xs" aria-label={`Confidence ${pct}% (${word})`}>
      <span className="text-muted">Confidence</span>
      <span className="h-1.5 w-20 overflow-hidden rounded-full bg-surface-2" aria-hidden>
        <span className={`block h-full ${tone}`} style={{ width: `${Math.max(pct, 3)}%` }} />
      </span>
      <span className="tabular font-medium text-ink">
        {pct}% · {word}
      </span>
    </div>
  );
}

function fmtEvidence(e: Evidence): string {
  if (typeof e.value === "number") return fmtByUnit(e.value, e.unit);
  return e.value == null ? "—" : String(e.value);
}

export function AnswerView({ a }: { a: AnalystAnswer }) {
  const interp = a.interpretation ?? {};
  const chips = ["intent", "metric", "dimension", "interpreter"]
    .map((k) => [k, interp[k]] as const)
    .filter(([, v]) => typeof v === "string" && v);
  return (
    <div className="space-y-3">
      <p className="text-sm leading-relaxed text-ink">{a.answer}</p>
      <ConfidenceMeter value={a.confidence} />
      {a.evidence.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full min-w-[520px] text-xs">
            <caption className="sr-only">Evidence supporting the answer</caption>
            <thead className="bg-surface-2 text-muted">
              <tr>
                <th scope="col" className="px-2.5 py-1.5 text-left font-medium">Metric</th>
                <th scope="col" className="px-2.5 py-1.5 text-right font-medium">Value</th>
                <th scope="col" className="px-2.5 py-1.5 text-left font-medium">Source</th>
                <th scope="col" className="px-2.5 py-1.5 text-left font-medium">Date range</th>
              </tr>
            </thead>
            <tbody>
              {a.evidence.map((e, i) => (
                <tr key={`${e.metric}-${i}`} className="border-t border-line align-top">
                  <td className="px-2.5 py-1.5 text-ink">
                    {e.label}
                    {e.definition && <span className="block text-[11px] text-muted">{e.definition}</span>}
                  </td>
                  <td className="tabular px-2.5 py-1.5 text-right font-medium text-ink">{fmtEvidence(e)}</td>
                  <td className="px-2.5 py-1.5 font-mono text-[11px] text-muted">
                    {e.source_table}.{e.source_column}
                  </td>
                  <td className="tabular px-2.5 py-1.5 text-muted">{e.date_range}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {chips.length > 0 && (
        <div className="flex flex-wrap gap-1.5 text-[11px]" aria-label="Interpretation">
          {chips.map(([k, v]) => (
            <span key={k} className="rounded-full border border-line px-2 py-0.5 text-muted">
              {titleCase(k)}: <span className="text-ink">{String(v)}</span>
            </span>
          ))}
          {typeof interp.start_date === "string" && (
            <span className="rounded-full border border-line px-2 py-0.5 text-muted">
              Range: <span className="text-ink">{fmtDate(interp.start_date)} – {fmtDate(String(interp.end_date ?? ""))}</span>
            </span>
          )}
        </div>
      )}
      {a.query_executed && (
        <details className="group rounded-lg border border-line bg-surface-2">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-muted hover:text-ink">
            <ChevronRight className="h-3.5 w-3.5 transition-transform group-open:rotate-90" aria-hidden />
            <Code2 className="h-3.5 w-3.5" aria-hidden /> Query executed
          </summary>
          <pre className="overflow-x-auto whitespace-pre-wrap break-words px-3 pb-3 font-mono text-[11px] leading-relaxed text-ink">{a.query_executed}</pre>
        </details>
      )}
    </div>
  );
}

/** Chat-style "Ask VOLTERRA" console. Used on /app/analyst and in the global slide-over. */
export function AnalystConsole({ seed, compact }: { seed?: { question: string; nonce: number } | null; compact?: boolean }) {
  const { range } = useFilters();
  const { data: suggestions } = useApi<string[]>("/ai-analyst/suggestions");
  const [input, setInput] = useState("");
  const [useRange, setUseRange] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const nextId = useRef(1);
  const endRef = useRef<HTMLDivElement>(null);
  const listId = useId();
  const lastSeed = useRef<number | null>(null);

  const ask = async (q: string) => {
    const question = q.trim();
    if (question.length < 3) return;
    const id = nextId.current++;
    const ctx = useRange && range ? { start_date: range.start, end_date: range.end } : undefined;
    setTurns((t) => [...t, { id, question, pending: true, usedRange: ctx ? `${fmtDate(ctx.start_date)} – ${fmtDate(ctx.end_date)}` : undefined }]);
    setInput("");
    try {
      const answer = await askAnalyst(question, ctx);
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, answer, pending: false } : x)));
    } catch (err) {
      setTurns((t) => t.map((x) => (x.id === id ? { ...x, error: err instanceof Error ? err.message : "Request failed", pending: false } : x)));
    }
  };

  useEffect(() => {
    if (seed && seed.nonce !== lastSeed.current) {
      lastSeed.current = seed.nonce;
      void ask(seed.question);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  const matches = useMemo(() => {
    const q = input.trim().toLowerCase();
    if (!suggestions) return [];
    if (!q) return suggestions.slice(0, compact ? 4 : 6);
    return suggestions.filter((s) => s.toLowerCase().includes(q)).slice(0, 5);
  }, [input, suggestions, compact]);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(input);
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto pb-4" aria-live="polite">
        {turns.length === 0 && (
          <div className="rounded-xl border border-dashed border-line p-5 text-center">
            <Sparkles className="mx-auto h-5 w-5 text-accent" aria-hidden />
            <p className="mt-2 text-sm font-medium text-ink">Ask a question about trips, revenue, fleet, energy or customers.</p>
            <p className="mt-1 text-xs text-muted">
              Answers are computed from VOLTERRA&apos;s database with the evidence and SQL shown — the analyst never invents a number.
            </p>
          </div>
        )}
        {turns.map((t) => (
          <article key={t.id} className="space-y-2">
            <div className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-sm bg-[#050505] px-3.5 py-2 text-sm text-[#f8f8f8] dark:bg-[#00ff88] dark:text-[#050505]">
              {t.question}
              {t.usedRange && <span className="mt-0.5 block text-[11px] opacity-70">Range: {t.usedRange}</span>}
            </div>
            <div className="rounded-2xl rounded-bl-sm border border-line bg-surface p-3.5">
              {t.pending ? (
                <p className="flex items-center gap-2 text-sm text-muted">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Querying the warehouse…
                </p>
              ) : t.error ? (
                <p role="alert" className="text-sm text-bad">
                  {t.error}
                </p>
              ) : t.answer ? (
                <AnswerView a={t.answer} />
              ) : null}
            </div>
          </article>
        ))}
        <div ref={endRef} />
      </div>

      <div className="border-t border-line pt-3">
        {matches.length > 0 && (
          <div className="mb-2 flex flex-wrap gap-1.5" id={listId} aria-label="Suggested questions">
            {matches.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => void ask(s)}
                className="rounded-full border border-line bg-surface px-2.5 py-1 text-left text-xs text-ink hover:border-accent hover:text-accent"
              >
                {s}
              </button>
            ))}
          </div>
        )}
        <form onSubmit={onSubmit} className="flex items-center gap-2">
          <label className="sr-only" htmlFor={`${listId}-input`}>
            Ask VOLTERRA a question
          </label>
          <input
            id={`${listId}-input`}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="e.g. Which route has the highest delay rate?"
            autoComplete="off"
            maxLength={500}
            className="h-10 min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 text-sm text-ink placeholder:text-muted"
          />
          <button
            type="submit"
            disabled={input.trim().length < 3}
            aria-label="Send question"
            className="grid h-10 w-10 place-items-center rounded-lg bg-accent text-white disabled:opacity-40 dark:text-[#050505]"
          >
            <Send className="h-4 w-4" aria-hidden />
          </button>
        </form>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-muted">
            <input type="checkbox" checked={useRange} onChange={(e) => setUseRange(e.target.checked)} className="h-3.5 w-3.5 accent-[var(--accent)]" />
            Use selected date range{range ? ` (${fmtDate(range.start)} – ${fmtDate(range.end)})` : ""}
          </label>
          {turns.length > 0 && (
            <button type="button" onClick={() => setTurns([])} className="inline-flex items-center gap-1 text-xs text-muted hover:text-ink">
              <Trash2 className="h-3.5 w-3.5" aria-hidden /> Clear
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
