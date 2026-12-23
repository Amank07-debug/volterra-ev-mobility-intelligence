"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "./hooks";

/** Lightweight 2D-canvas telemetry particles (background). Pauses off-screen. */
export function TelemetryField({ density = 0.00009, className = "" }: { density?: number; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    let w = 0;
    let h = 0;
    let raf = 0;
    let visible = true;
    type P = { x: number; y: number; v: number; r: number; hue: number; a: number };
    let ps: P[] = [];
    const seed = (i: number) => {
      const s = Math.sin(i * 91.17) * 10000;
      return s - Math.floor(s);
    };
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = c.clientWidth;
      h = c.clientHeight;
      c.width = w * dpr;
      c.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.round(w * h * density);
      ps = Array.from({ length: n }, (_, i) => ({
        x: seed(i) * w,
        y: seed(i + 999) * h,
        v: 0.15 + seed(i + 77) * 0.5,
        r: 0.6 + seed(i + 5) * 1.2,
        hue: seed(i + 3),
        a: 0.25 + seed(i + 11) * 0.6,
      }));
    };
    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      for (const p of ps) {
        ctx.fillStyle = p.hue < 0.6 ? `rgba(0,255,136,${p.a})` : p.hue < 0.85 ? `rgba(0,255,255,${p.a})` : `rgba(204,255,51,${p.a})`;
        ctx.fillRect(p.x, p.y, p.r, p.r * 3);
      }
    };
    const tick = () => {
      for (const p of ps) {
        p.y -= p.v;
        if (p.y < -6) {
          p.y = h + 6;
        }
      }
      draw();
      if (visible) raf = requestAnimationFrame(tick);
    };
    resize();
    draw();
    const ro = new ResizeObserver(() => {
      resize();
      draw();
    });
    ro.observe(c);
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible && !reduced) raf = requestAnimationFrame(tick);
    });
    io.observe(c);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
    };
  }, [density, reduced]);

  return <canvas ref={canvas} aria-hidden className={`pointer-events-none absolute inset-0 h-full w-full ${className}`} />;
}
