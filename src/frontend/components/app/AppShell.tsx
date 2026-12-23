"use client";

import { ExternalLink, Menu, Moon, PanelLeftClose, PanelLeftOpen, Sparkles, Sun, X, Zap } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useFilters } from "@/lib/useFilters";
import { AskDrawer } from "./AskDrawer";
import { AskProvider, useAsk } from "./AskContext";
import { DateRangePicker } from "./DateRangePicker";
import { activeNav, NAV } from "./nav";
import { ThemeProvider, useTheme } from "./ThemeProvider";

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <AskProvider>
        <Shell>{children}</Shell>
        <AskDrawer />
      </AskProvider>
    </ThemeProvider>
  );
}

function Brand({ compact }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2 rounded-md px-1 py-1 text-ink" aria-label="VOLTERRA home">
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-[#050505] text-[#00ff88]">
        <Zap className="h-4 w-4" aria-hidden />
      </span>
      {!compact && <span className="font-display text-[15px] font-semibold tracking-[0.18em]">VOLTERRA</span>}
    </Link>
  );
}

function NavList({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const { search } = useFilters();
  const active = activeNav(pathname);
  return (
    <ul className="space-y-0.5">
      {NAV.map((n) => {
        const on = active?.href === n.href;
        const Icon = n.icon;
        return (
          <li key={n.href}>
            <Link
              href={`${n.href}${search}`}
              onClick={onNavigate}
              aria-current={on ? "page" : undefined}
              title={collapsed ? n.label : undefined}
              className={`group flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm transition-colors ${
                on ? "bg-accent-soft font-medium text-accent" : "text-muted hover:bg-surface-2 hover:text-ink"
              } ${collapsed ? "justify-center" : ""}`}
            >
              <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
              <span className={collapsed ? "sr-only" : "truncate"}>{n.label}</span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { theme, toggle } = useTheme();
  const { openAsk } = useAsk();
  const { meta } = useFilters();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const title = activeNav(pathname)?.label ?? "Analytics";

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMobileOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  return (
    <div className="min-h-screen bg-bg text-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>

      {/* Desktop / laptop sidebar: icons on laptops (1024–1439), full at ≥1440 unless collapsed */}
      <aside
        aria-label="Primary"
        className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-surface lg:flex ${
          collapsed ? "w-16" : "w-16 desk:w-60"
        }`}
      >
        <div className={`flex h-14 items-center border-b border-line px-3 ${collapsed ? "justify-center" : ""}`}>
          <span className={collapsed ? "" : "desk:hidden"}>
            <Brand compact />
          </span>
          {!collapsed && (
            <span className="hidden desk:block">
              <Brand />
            </span>
          )}
        </div>
        <nav className="flex-1 overflow-y-auto p-2" aria-label="Sections">
          <div className={collapsed ? "" : "desk:hidden"}>
            <NavList collapsed />
          </div>
          {!collapsed && (
            <div className="hidden desk:block">
              <NavList collapsed={false} />
            </div>
          )}
        </nav>
        <div className="hidden border-t border-line p-2 desk:block">
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex w-full items-center justify-center gap-2 rounded-lg px-2.5 py-2 text-xs text-muted hover:bg-surface-2 hover:text-ink"
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" aria-hidden /> : <PanelLeftClose className="h-4 w-4" aria-hidden />}
            {!collapsed && <span>Collapse</span>}
          </button>
        </div>
      </aside>

      {/* Mobile / tablet drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <div className="absolute inset-y-0 left-0 flex w-64 flex-col bg-surface shadow-xl">
            <div className="flex h-14 items-center justify-between border-b border-line px-3">
              <Brand />
              <button type="button" aria-label="Close navigation" onClick={() => setMobileOpen(false)} className="rounded-md p-2 text-muted hover:bg-surface-2">
                <X className="h-4 w-4" aria-hidden />
              </button>
            </div>
            <nav className="flex-1 overflow-y-auto p-2" aria-label="Sections">
              <NavList collapsed={false} onNavigate={() => setMobileOpen(false)} />
            </nav>
          </div>
        </div>
      )}

      <div className={`flex min-h-screen flex-col ${collapsed ? "lg:pl-16" : "lg:pl-16 desk:pl-60"}`}>
        <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-surface/90 px-3 backdrop-blur sm:gap-3 sm:px-5">
          <button
            type="button"
            aria-label="Open navigation"
            onClick={() => setMobileOpen(true)}
            className="rounded-md p-2 text-muted hover:bg-surface-2 lg:hidden"
          >
            <Menu className="h-5 w-5" aria-hidden />
          </button>
          <h1 className="min-w-0 truncate text-base font-semibold sm:text-lg">{title}</h1>
          <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
            <DateRangePicker />
            <button
              type="button"
              onClick={() => openAsk()}
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-[#050505] px-2.5 text-xs font-medium text-[#00ff88] hover:bg-[#1a1a1a] dark:bg-[#00ff88] dark:text-[#050505] dark:hover:bg-[#33ffa0]"
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden />
              <span className="hidden sm:inline">Ask VOLTERRA</span>
              <span className="sr-only sm:hidden">Ask VOLTERRA</span>
            </button>
            <button
              type="button"
              onClick={toggle}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              className="rounded-md p-2 text-muted hover:bg-surface-2 hover:text-ink"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden /> : <Moon className="h-4 w-4" aria-hidden />}
            </button>
            <Link href="/" aria-label="Back to the VOLTERRA website" className="hidden rounded-md p-2 text-muted hover:bg-surface-2 hover:text-ink sm:inline-flex">
              <ExternalLink className="h-4 w-4" aria-hidden />
            </Link>
          </div>
        </header>
        <main id="main" className="flex-1 px-3 py-4 sm:px-5 sm:py-6 desk:px-8">
          <div className="mx-auto w-full max-w-[1600px]">{children}</div>
        </main>
        <footer className="border-t border-line px-5 py-3 text-[11px] text-muted">
          Synthetic data {meta ? `${meta.data_start} → ${meta.data_end}` : ""} · VOLTERRA EV Mobility Intelligence
        </footer>
      </div>
    </div>
  );
}
