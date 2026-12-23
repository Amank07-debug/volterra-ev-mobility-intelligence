"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useSyncExternalStore, type ReactNode } from "react";
import { CHART_THEMES, type ChartTheme, type ThemeName } from "@/lib/theme";

const STORAGE_KEY = "volterra-theme";
const EVENT = "volterra-theme-change";

interface ThemeCtx {
  theme: ThemeName;
  toggle: () => void;
  chart: ChartTheme;
}
const Ctx = createContext<ThemeCtx | null>(null);

/** Inline script (runs before paint) that applies the persisted theme to <html>. */
export const themeInitScript = `(function(){try{var t=localStorage.getItem('${STORAGE_KEY}');if(!t){t=window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}document.documentElement.classList.toggle('dark',t==='dark');document.documentElement.style.colorScheme=t}catch(e){}})();`;

function subscribe(cb: () => void) {
  window.addEventListener(EVENT, cb);
  return () => window.removeEventListener(EVENT, cb);
}
const getSnapshot = (): ThemeName => (document.documentElement.classList.contains("dark") ? "dark" : "light");
const getServerSnapshot = (): ThemeName => "light";

export function ThemeProvider({ children }: { children: ReactNode }) {
  const theme = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  // Leaving the app (e.g. to the always-dark landing page) should not leak the class.
  // On mount (also after client-side navigation from the landing page) re-apply the stored theme.
  useEffect(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      const t = stored ?? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      document.documentElement.classList.toggle("dark", t === "dark");
      document.documentElement.style.colorScheme = t;
      window.dispatchEvent(new Event(EVENT));
    } catch {
      /* storage blocked */
    }
    return () => {
      document.documentElement.classList.remove("dark");
      document.documentElement.style.colorScheme = "";
    };
  }, []);

  const toggle = useCallback(() => {
    const next: ThemeName = getSnapshot() === "dark" ? "light" : "dark";
    document.documentElement.classList.toggle("dark", next === "dark");
    document.documentElement.style.colorScheme = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* storage blocked */
    }
    window.dispatchEvent(new Event(EVENT));
  }, []);

  const value = useMemo(() => ({ theme, toggle, chart: CHART_THEMES[theme] }), [theme, toggle]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useTheme(): ThemeCtx {
  const v = useContext(Ctx);
  if (!v) return { theme: "light", toggle: () => {}, chart: CHART_THEMES.light };
  return v;
}
