import type { NetworkDepot, NetworkRoute } from "./types";

/** FNV-1a hash → [0,1). Deterministic so the map never reshuffles between renders. */
export function hash01(s: string, salt = 0): number {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 100000) / 100000;
}

export interface Pt {
  x: number;
  y: number;
}
export interface Arc {
  route: NetworkRoute;
  from: Pt;
  to: Pt;
  ctrl: Pt;
  d: string;
}
export interface Layout {
  depots: (NetworkDepot & Pt)[];
  arcs: Arc[];
}

/**
 * Project depots (lat/lng, equirectangular) into a width×height box and draw each route as a
 * curved arc from its primary depot to a deterministic hashed endpoint (length ∝ distance_km).
 */
export function layoutNetwork(depots: NetworkDepot[], routes: NetworkRoute[], width: number, height: number, pad = 48): Layout {
  if (!depots.length) return { depots: [], arcs: [] };
  const lats = depots.map((d) => d.lat);
  const lngs = depots.map((d) => d.lng);
  const latMid = (Math.min(...lats) + Math.max(...lats)) / 2;
  const kx = Math.cos((latMid * Math.PI) / 180);
  const minX = Math.min(...lngs) * kx;
  const maxX = Math.max(...lngs) * kx;
  const minY = Math.min(...lats);
  const maxY = Math.max(...lats);
  const spanX = maxX - minX || 1;
  const spanY = maxY - minY || 1;
  // keep inner pad so route arcs leaving edge depots stay inside the box
  const inner = pad + Math.min(width, height) * 0.14;
  const scale = Math.min((width - 2 * inner) / spanX, (height - 2 * inner) / spanY);
  const offX = (width - spanX * scale) / 2;
  const offY = (height - spanY * scale) / 2;
  const placed = depots.map((d) => ({ ...d, x: offX + (d.lng * kx - minX) * scale, y: offY + (maxY - d.lat) * scale }));
  const byId = new Map(placed.map((d) => [d.depot_id, d]));
  const maxKm = Math.max(...routes.map((r) => r.distance_km), 1);
  const reach = Math.min(width, height) * 0.36;

  const arcs = routes.map((r, i) => {
    const dep = (r.primary_depot_id && byId.get(r.primary_depot_id)) || placed[i % placed.length];
    const ang = hash01(r.route_id) * Math.PI * 2;
    const len = reach * (0.35 + 0.65 * (r.distance_km / maxKm));
    let tx = dep.x + Math.cos(ang) * len;
    let ty = dep.y + Math.sin(ang) * len;
    tx = Math.max(pad * 0.5, Math.min(width - pad * 0.5, tx));
    ty = Math.max(pad * 0.5, Math.min(height - pad * 0.5, ty));
    const mx = (dep.x + tx) / 2;
    const my = (dep.y + ty) / 2;
    const bend = (hash01(r.route_id, 7) - 0.5) * 0.9;
    const ctrl = { x: mx - (ty - dep.y) * bend, y: my + (tx - dep.x) * bend };
    const from = { x: dep.x, y: dep.y };
    const to = { x: tx, y: ty };
    return { route: r, from, to, ctrl, d: `M${from.x.toFixed(1)},${from.y.toFixed(1)} Q${ctrl.x.toFixed(1)},${ctrl.y.toFixed(1)} ${to.x.toFixed(1)},${to.y.toFixed(1)}` };
  });
  return { depots: placed, arcs };
}

/** Point on a quadratic bezier at t. */
export function quadAt(a: Pt, c: Pt, b: Pt, t: number): Pt {
  const u = 1 - t;
  return { x: u * u * a.x + 2 * u * t * c.x + t * t * b.x, y: u * u * a.y + 2 * u * t * c.y + t * t * b.y };
}
