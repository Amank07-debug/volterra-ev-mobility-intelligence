"use client";

import dynamic from "next/dynamic";
import { Component, type ReactNode } from "react";
import { useInView, useReducedMotion, useWebGL } from "./hooks";

/** Static SVG bus — used before WebGL loads, without WebGL, or if the 3D scene fails. */
export function BusFallback() {
  return (
    <svg viewBox="0 0 520 300" className="h-full w-full" role="img" aria-label="Electric bus illustration">
      <defs>
        <linearGradient id="bf-floor" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor="#00ff88" stopOpacity="0.25" />
          <stop offset="1" stopColor="#00ff88" stopOpacity="0" />
        </linearGradient>
        <filter id="bf-glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="3" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>
      <ellipse cx="260" cy="246" rx="210" ry="22" fill="url(#bf-floor)" />
      <g filter="url(#bf-glow)" fill="none" strokeLinejoin="round">
        <path d="M70 92 h360 q22 0 26 22 l10 98 h-406 z" stroke="#00ff88" strokeWidth="2" fill="#07100b" />
        <rect x="150" y="70" width="190" height="20" rx="4" stroke="#ccff33" strokeWidth="1.5" fill="rgba(204,255,51,0.12)" />
        <path d="M84 108 h300 v42 h-300 z" stroke="#00ffff" strokeWidth="1.5" fill="rgba(0,255,255,0.12)" />
        <path d="M400 108 h34 l10 54 h-44 z" stroke="#00ffff" strokeWidth="1.5" fill="rgba(0,255,255,0.18)" />
        {[134, 184, 234, 284, 334].map((x) => (
          <line key={x} x1={x} y1="108" x2={x} y2="150" stroke="#00ffff" strokeOpacity="0.5" />
        ))}
        <circle cx="140" cy="214" r="26" stroke="#00ff88" strokeWidth="2" fill="#050505" />
        <circle cx="380" cy="214" r="26" stroke="#00ff88" strokeWidth="2" fill="#050505" />
        <circle cx="140" cy="214" r="9" stroke="#00ff88" />
        <circle cx="380" cy="214" r="9" stroke="#00ff88" />
        <rect x="88" y="168" width="16" height="12" fill="#00ff88" />
      </g>
    </svg>
  );
}

const BusScene = dynamic(() => import("./BusScene"), { ssr: false, loading: () => <BusFallback /> });

class SceneBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? <BusFallback /> : this.props.children;
  }
}

/** Lazy-loads the WebGL bus only when visible, WebGL is available; otherwise the SVG. */
export function BusStage() {
  const webgl = useWebGL();
  const reduced = useReducedMotion();
  const { ref, seen } = useInView<HTMLDivElement>("200px");
  return (
    <div ref={ref} className="relative h-full w-full" aria-label="Animated low-poly electric bus" role="img">
      {webgl && seen ? (
        <SceneBoundary>
          <BusScene animate={!reduced} />
        </SceneBoundary>
      ) : (
        <BusFallback />
      )}
    </div>
  );
}
