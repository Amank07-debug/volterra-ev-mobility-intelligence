"use client";

import { Sparkles, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { AnalystConsole } from "./AnalystConsole";
import { useAsk } from "./AskContext";

/** Global "Ask VOLTERRA" slide-over, reachable from every app page. */
export function AskDrawer() {
  const { open, closeAsk, seed } = useAsk();
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    panel.current?.querySelector<HTMLInputElement>("input[type=text], input:not([type])")?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeAsk();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      prev?.focus();
    };
  }, [open, closeAsk]);

  return (
    <div className={`fixed inset-0 z-50 ${open ? "" : "pointer-events-none"}`} aria-hidden={!open}>
      <button
        type="button"
        tabIndex={open ? 0 : -1}
        aria-label="Close Ask VOLTERRA"
        onClick={closeAsk}
        className={`absolute inset-0 bg-black/40 transition-opacity ${open ? "opacity-100" : "opacity-0"}`}
      />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-label="Ask VOLTERRA"
        inert={!open}
        className={`absolute inset-y-0 right-0 flex w-full max-w-xl flex-col bg-bg shadow-2xl transition-transform duration-300 ${
          open ? "translate-x-0" : "translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-line bg-surface px-4">
          <p className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Sparkles className="h-4 w-4 text-accent" aria-hidden /> Ask VOLTERRA
          </p>
          <button type="button" onClick={closeAsk} aria-label="Close Ask VOLTERRA" className="rounded-md p-2 text-muted hover:bg-surface-2 hover:text-ink">
            <X className="h-4 w-4" aria-hidden />
          </button>
        </div>
        <div className="min-h-0 flex-1 p-4">{open || seed ? <AnalystConsole seed={seed} compact /> : null}</div>
      </div>
    </div>
  );
}
