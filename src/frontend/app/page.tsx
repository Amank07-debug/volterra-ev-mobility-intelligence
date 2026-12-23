import { ArrowDown, ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { BusStage } from "@/components/landing/BusStage";
import { LandingNav } from "@/components/landing/Nav";
import {
  FleetSection,
  HealthSection,
  HeroTicker,
  IntelligenceSection,
  NetworkSection,
  PassengerSection,
  PredictionSection,
} from "@/components/landing/Sections";
import { TelemetryField } from "@/components/landing/Telemetry";

export default function Home() {
  return (
    <div className="landing min-h-screen overflow-x-clip bg-[#050505] text-[#f8f8f8] selection:bg-[#00ff88] selection:text-[#050505]">
      <noscript>
        <style>{`.reveal{opacity:1!important}`}</style>
      </noscript>
      <a href="#fleet" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-20 focus:z-50 focus:rounded-md focus:bg-[#050505] focus:px-3 focus:py-2">
        Skip to content
      </a>
      <LandingNav />

      <main>
        {/* HERO */}
        <section aria-labelledby="hero-title" className="relative isolate flex min-h-[100svh] items-center overflow-hidden px-5 pb-16 pt-28 sm:px-8">
          <div className="pointer-events-none absolute inset-0 -z-10">
            <div className="absolute -left-40 top-1/4 h-[520px] w-[520px] rounded-full bg-[#00ff88]/10 blur-[120px]" />
            <div className="absolute -right-32 top-10 h-[420px] w-[420px] rounded-full bg-[#00ffff]/10 blur-[120px]" />
            <div className="grain absolute inset-0" />
            <TelemetryField />
          </div>
          <div className="mx-auto grid w-full max-w-7xl grid-cols-1 items-center gap-10 lg:grid-cols-[1.05fr_1fr]">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.35em] text-[#00ff88]">EV Mobility Intelligence Platform</p>
              <h1 id="hero-title" className="mt-6 font-display text-5xl font-semibold leading-[0.98] tracking-tight sm:text-7xl xl:text-[5.2rem]">
                Every Trip.
                <br />
                Every Bus.
                <br />
                <span className="glow-text bg-gradient-to-r from-[#00ff88] via-[#00ffff] to-[#ccff33] bg-clip-text text-transparent">One Intelligent View.</span>
              </h1>
              <p className="mt-8 max-w-xl text-lg leading-relaxed text-[#a3aba7]">
                VOLTERRA unifies operations, routes, fleet health, energy, customers and finance for an electric-bus network — then forecasts demand, predicts
                maintenance and answers questions in plain English, with the evidence.
              </p>
              <div className="mt-10 flex flex-wrap items-center gap-4">
                <Link
                  href="/app"
                  className="inline-flex items-center gap-2 rounded-full bg-[#00ff88] px-6 py-3 font-semibold text-[#050505] shadow-[0_0_40px_rgba(0,255,136,0.35)] transition hover:bg-[#5dffb0]"
                >
                  Open the platform <ArrowUpRight className="h-4 w-4" aria-hidden />
                </Link>
                <a href="#fleet" className="inline-flex items-center gap-2 rounded-full border border-white/20 px-6 py-3 text-[#f8f8f8] transition hover:border-[#00ff88]/60">
                  Explore the story <ArrowDown className="h-4 w-4" aria-hidden />
                </a>
              </div>
              <div className="mt-12">
                <HeroTicker />
              </div>
            </div>
            <div className="relative h-[340px] sm:h-[460px] lg:h-[560px]">
              <BusStage />
            </div>
          </div>
        </section>

        <FleetSection />
        <NetworkSection />
        <PassengerSection />
        <HealthSection />
        <PredictionSection />
        <IntelligenceSection />

        {/* CTA */}
        <section aria-labelledby="cta-title" className="relative overflow-hidden px-5 py-32 text-center sm:px-8">
          <div className="pointer-events-none absolute left-1/2 top-1/2 -z-0 h-[420px] w-[720px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#00ff88]/10 blur-[140px]" />
          <div className="relative mx-auto max-w-3xl">
            <h2 id="cta-title" className="font-display text-4xl font-semibold tracking-tight sm:text-6xl">
              See every number behind the story.
            </h2>
            <p className="mx-auto mt-6 max-w-xl text-lg text-[#a3aba7]">
              Eleven analytics workspaces, three production ML models, an evidence-first AI analyst and a Power BI semantic layer.
            </p>
            <Link
              href="/app"
              className="mt-10 inline-flex items-center gap-2 rounded-full bg-[#00ff88] px-8 py-4 text-lg font-semibold text-[#050505] shadow-[0_0_48px_rgba(0,255,136,0.4)] transition hover:bg-[#5dffb0]"
            >
              Open VOLTERRA Analytics <ArrowUpRight className="h-5 w-5" aria-hidden />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-white/10 px-5 py-10 sm:px-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 font-mono text-[11px] uppercase tracking-[0.18em] text-[#6c7571]">
          <span>VOLTERRA · synthetic data · portfolio project</span>
          <span>PostgreSQL · FastAPI · scikit-learn · Next.js · Power BI</span>
        </div>
      </footer>
    </div>
  );
}
