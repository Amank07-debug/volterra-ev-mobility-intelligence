"use client";

import type { ReactNode } from "react";
import { useInView } from "./hooks";

export function Section({
  id,
  index,
  label,
  title,
  lede,
  children,
}: {
  id: string;
  index: string;
  label: string;
  title: ReactNode;
  lede?: ReactNode;
  children: ReactNode;
}) {
  const { ref, seen } = useInView<HTMLElement>();
  return (
    <section id={id} ref={ref} aria-labelledby={`${id}-title`} className="relative scroll-mt-20 px-5 py-24 sm:px-8 md:py-36">
      <div className="mx-auto max-w-7xl">
        <p className={`reveal ${seen ? "in" : ""} font-mono text-xs tracking-[0.3em] text-[#00ff88]`}>
          {index} — {label}
        </p>
        <h2
          id={`${id}-title`}
          className={`reveal ${seen ? "in" : ""} mt-5 max-w-4xl font-display text-4xl font-semibold leading-[1.05] tracking-tight text-[#f8f8f8] sm:text-6xl`}
          style={{ animationDelay: "80ms" }}
        >
          {title}
        </h2>
        {lede && (
          <p className={`reveal ${seen ? "in" : ""} mt-6 max-w-2xl text-lg leading-relaxed text-[#a3aba7]`} style={{ animationDelay: "160ms" }}>
            {lede}
          </p>
        )}
        <div className={`reveal ${seen ? "in" : ""} mt-14`} style={{ animationDelay: "240ms" }}>
          {children}
        </div>
      </div>
    </section>
  );
}

export function Stat({ label, value, sub, accent = "#00ff88" }: { label: string; value: ReactNode; sub?: ReactNode; accent?: string }) {
  return (
    <div className="border-l border-white/10 pl-5">
      <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#8a938f]">{label}</p>
      <p className="mt-2 font-display text-4xl font-semibold tracking-tight sm:text-5xl" style={{ color: accent, textShadow: `0 0 28px ${accent}55` }}>
        {value}
      </p>
      {sub && <p className="mt-1 text-sm text-[#8a938f]">{sub}</p>}
    </div>
  );
}
