"use client";

import { Calendar, Check, ChevronDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PRESETS } from "@/lib/dates";
import { fmtDate } from "@/lib/format";
import { useFilters } from "@/lib/useFilters";

/** Global date-range control. Presets are relative to the dataset's last day (meta.data_end). */
export function DateRangePicker() {
  const { preset, range, meta, setPreset, setCustom } = useFilters();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<{ start: string; end: string } | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const btn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (root.current && !root.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        btn.current?.focus();
      }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const label = PRESETS.find((p) => p.key === preset)?.label ?? "Range";
  const start = draft?.start ?? range?.start ?? "";
  const end = draft?.end ?? range?.end ?? "";

  return (
    <div ref={root} className="relative">
      <button
        ref={btn}
        type="button"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => {
          setDraft(null);
          setOpen((o) => !o);
        }}
        className="inline-flex h-8 items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 text-xs font-medium text-ink hover:bg-surface-2"
      >
        <Calendar className="h-3.5 w-3.5 text-muted" aria-hidden />
        <span>{label}</span>
        {range && (
          <span className="tabular hidden text-muted md:inline">
            · {fmtDate(range.start)} – {fmtDate(range.end)}
          </span>
        )}
        <ChevronDown className="h-3.5 w-3.5 text-muted" aria-hidden />
      </button>
      {open && (
        <div role="dialog" aria-label="Select date range" className="absolute right-0 top-10 z-40 w-72 rounded-xl border border-line bg-surface p-1.5 shadow-xl">
          <p className="px-2.5 pb-1 pt-1.5 text-[11px] text-muted">
            Relative to the last day of data{meta ? ` (${fmtDate(meta.data_end)})` : ""}
          </p>
          <ul role="listbox" aria-label="Presets">
            {PRESETS.filter((p) => p.key !== "custom").map((p) => (
              <li key={p.key} role="option" aria-selected={preset === p.key}>
                <button
                  type="button"
                  onClick={() => {
                    setPreset(p.key);
                    setOpen(false);
                  }}
                  className="flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-sm text-ink hover:bg-surface-2"
                >
                  {p.label}
                  {preset === p.key && <Check className="h-4 w-4 text-accent" strokeWidth={3} aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
          <form
            className="mt-1 border-t border-line px-2.5 pb-2 pt-2.5"
            onSubmit={(e) => {
              e.preventDefault();
              if (start && end) {
                setCustom(start, end);
                setOpen(false);
              }
            }}
          >
            <p className="mb-2 flex items-center justify-between text-xs font-medium text-ink">
              Custom range {preset === "custom" && <Check className="h-4 w-4 text-accent" strokeWidth={3} aria-hidden />}
            </p>
            <div className="grid grid-cols-2 gap-2">
              <label className="text-[11px] text-muted">
                From
                <input
                  type="date"
                  value={start}
                  min={meta?.data_start}
                  max={meta?.data_end}
                  onChange={(e) => setDraft({ start: e.target.value, end })}
                  className="mt-0.5 h-8 w-full rounded-md border border-line bg-surface px-1.5 text-xs text-ink"
                />
              </label>
              <label className="text-[11px] text-muted">
                To
                <input
                  type="date"
                  value={end}
                  min={meta?.data_start}
                  max={meta?.data_end}
                  onChange={(e) => setDraft({ start, end: e.target.value })}
                  className="mt-0.5 h-8 w-full rounded-md border border-line bg-surface px-1.5 text-xs text-ink"
                />
              </label>
            </div>
            <button type="submit" className="mt-2 h-8 w-full rounded-md bg-accent text-xs font-semibold text-white dark:text-[#050505]">
              Apply custom range
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
