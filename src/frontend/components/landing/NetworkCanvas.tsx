"use client";

import { useEffect, useRef } from "react";
import { layoutNetwork, quadAt, hash01 } from "@/lib/network";
import type { RouteNetwork } from "@/lib/types";
import { useReducedMotion } from "./hooks";

/** Animated route network: glowing arcs from depots, passenger particles flowing along them. */
export function NetworkCanvas({ net }: { net: RouteNetwork }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    let raf = 0;
    let visible = true;
    let w = 0;
    let h = 0;
    let layout = layoutNetwork(net.depots, net.routes, 1, 1);
    const maxTrips = Math.max(1, ...net.routes.map((r) => r.total_trips));
    const occ = net.routes.map((r) => r.avg_occupancy ?? 0);
    const oMin = Math.min(...occ);
    const oMax = Math.max(...occ);
    type Particle = { arc: number; t: number; v: number };
    let particles: Particle[] = [];

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = c.clientWidth;
      h = c.clientHeight;
      c.width = w * dpr;
      c.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      layout = layoutNetwork(net.depots, net.routes, w, h, 30);
      particles = layout.arcs.flatMap((a, i) => {
        const n = 2 + Math.round((a.route.total_trips / maxTrips) * 7);
        return Array.from({ length: n }, (_, k) => ({ arc: i, t: (k / n + hash01(a.route.route_id, k)) % 1, v: 0.0018 + hash01(a.route.route_id, 31 + k) * 0.0022 }));
      });
    };

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      // faint grid
      ctx.strokeStyle = "rgba(255,255,255,0.035)";
      ctx.lineWidth = 1;
      for (let x = 0; x < w; x += 40) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = 0; y < h; y += 40) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }
      // arcs
      layout.arcs.forEach((a) => {
        const k = oMax === oMin ? 0.5 : ((a.route.avg_occupancy ?? 0) - oMin) / (oMax - oMin);
        ctx.strokeStyle = `rgba(0,${Math.round(200 + 55 * k)},${Math.round(255 - 119 * k)},${0.25 + 0.55 * k})`;
        ctx.lineWidth = 1.2 + k * 1.6;
        ctx.shadowColor = "rgba(0,255,136,0.6)";
        ctx.shadowBlur = 6 + k * 10;
        ctx.beginPath();
        ctx.moveTo(a.from.x, a.from.y);
        ctx.quadraticCurveTo(a.ctrl.x, a.ctrl.y, a.to.x, a.to.y);
        ctx.stroke();
        ctx.shadowBlur = 0;
        ctx.fillStyle = "rgba(0,255,255,0.8)";
        ctx.beginPath();
        ctx.arc(a.to.x, a.to.y, 2.2, 0, Math.PI * 2);
        ctx.fill();
      });
      // particles
      for (const p of particles) {
        const a = layout.arcs[p.arc];
        const pt = quadAt(a.from, a.ctrl, a.to, p.t);
        ctx.fillStyle = "#ccff33";
        ctx.shadowColor = "#ccff33";
        ctx.shadowBlur = 8;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 1.8, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.shadowBlur = 0;
      // depots
      ctx.font = "11px ui-monospace, monospace";
      for (const d of layout.depots) {
        ctx.fillStyle = "#050505";
        ctx.strokeStyle = "#00ff88";
        ctx.lineWidth = 1.5;
        ctx.shadowColor = "#00ff88";
        ctx.shadowBlur = 14;
        ctx.beginPath();
        ctx.rect(d.x - 6, d.y - 6, 12, 12);
        ctx.fill();
        ctx.stroke();
        ctx.shadowBlur = 0;
        ctx.fillStyle = "rgba(248,248,248,0.7)";
        ctx.fillText(d.depot_name.replace(" Depot", "").toUpperCase(), d.x + 10, d.y - 9);
      }
    };

    const tick = () => {
      for (const p of particles) p.t = (p.t + p.v) % 1;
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
  }, [net, reduced]);

  const top = [...net.routes].sort((a, b) => b.total_trips - a.total_trips).slice(0, 5);
  return (
    <>
      <canvas
        ref={canvas}
        className="absolute inset-0 h-full w-full"
        role="img"
        aria-label={`Route network: ${net.routes.length} routes radiating from ${net.depots.length} depots. Busiest: ${top.map((r) => r.route_code).join(", ")}.`}
      />
    </>
  );
}
