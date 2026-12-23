"use client";

import { ArrowUpRight, Zap } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

const LINKS = [
  ["#fleet", "Fleet"],
  ["#network", "Network"],
  ["#passenger", "Passenger"],
  ["#health", "Health"],
  ["#prediction", "Prediction"],
  ["#intelligence", "Intelligence"],
];

export function LandingNav() {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <header className={`fixed inset-x-0 top-0 z-40 transition-colors duration-300 ${scrolled ? "border-b border-white/10 bg-[#050505]/80 backdrop-blur-md" : ""}`}>
      <nav aria-label="Main" className="mx-auto flex h-16 max-w-7xl items-center gap-6 px-5 sm:px-8">
        <Link href="/" className="flex items-center gap-2.5 text-[#f8f8f8]" aria-label="VOLTERRA home">
          <span className="grid h-8 w-8 place-items-center rounded-lg border border-[#00ff88]/40 bg-[#00ff88]/10 text-[#00ff88]">
            <Zap className="h-4 w-4" aria-hidden />
          </span>
          <span className="font-display text-sm font-semibold tracking-[0.3em]">VOLTERRA</span>
        </Link>
        <ul className="ml-auto hidden items-center gap-6 lg:flex">
          {LINKS.map(([href, label]) => (
            <li key={href}>
              <a href={href} className="font-mono text-[11px] uppercase tracking-[0.2em] text-[#a3aba7] transition-colors hover:text-[#00ff88]">
                {label}
              </a>
            </li>
          ))}
        </ul>
        <Link
          href="/app"
          className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-[#00ff88] px-4 py-2 text-sm font-semibold text-[#050505] shadow-[0_0_24px_rgba(0,255,136,0.35)] transition hover:bg-[#5dffb0] lg:ml-0"
        >
          Open the app <ArrowUpRight className="h-4 w-4" aria-hidden />
        </Link>
      </nav>
    </header>
  );
}
