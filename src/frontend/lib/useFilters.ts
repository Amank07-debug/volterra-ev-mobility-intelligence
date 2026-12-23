"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo } from "react";
import { DEFAULT_PRESET, isPreset, resolveRange, type DateRange, type PresetKey } from "./dates";
import type { Meta } from "./types";
import { useApi } from "./useApi";

export interface Filters {
  ready: boolean;
  meta: Meta | undefined;
  preset: PresetKey;
  range: DateRange | null;
  depotId: string | null;
  routeId: string | null;
  /** start_date / end_date (+ depot_id / route_id) ready to spread into API queries */
  query: { start_date?: string; end_date?: string; depot_id?: string; route_id?: string };
  /** query string to carry the global filters across sidebar navigation */
  search: string;
  setPreset: (p: PresetKey) => void;
  setCustom: (start: string, end: string) => void;
  setDepot: (id: string | null) => void;
  setRoute: (id: string | null) => void;
}

export function useMeta() {
  return useApi<Meta>("/meta");
}

/** Global filters live in the URL (?range=90d&start=&end=&depot=&route=) so views are shareable. */
export function useFilters(): Filters {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const { data: meta } = useMeta();

  const rawPreset = params.get("range");
  const preset: PresetKey = isPreset(rawPreset) ? rawPreset : DEFAULT_PRESET;
  const customStart = params.get("start") ?? undefined;
  const customEnd = params.get("end") ?? undefined;
  const depotId = params.get("depot");
  const routeId = params.get("route");

  const range = useMemo(
    () =>
      meta ? resolveRange(preset, { start: meta.data_start, end: meta.data_end }, { start: customStart, end: customEnd }) : null,
    [meta, preset, customStart, customEnd],
  );

  const update = useCallback(
    (patch: Record<string, string | null>) => {
      const next = new URLSearchParams(params.toString());
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === "") next.delete(k);
        else next.set(k, v);
      }
      const s = next.toString();
      router.replace(`${pathname}${s ? `?${s}` : ""}`, { scroll: false });
    },
    [params, router, pathname],
  );

  const query = useMemo(() => {
    const q: Filters["query"] = {};
    if (range) {
      q.start_date = range.start;
      q.end_date = range.end;
    }
    if (depotId) q.depot_id = depotId;
    if (routeId) q.route_id = routeId;
    return q;
  }, [range, depotId, routeId]);

  const search = useMemo(() => {
    const keep = new URLSearchParams();
    for (const k of ["range", "start", "end"]) {
      const v = params.get(k);
      if (v) keep.set(k, v);
    }
    const s = keep.toString();
    return s ? `?${s}` : "";
  }, [params]);

  return {
    ready: Boolean(range),
    meta,
    preset,
    range,
    depotId,
    routeId,
    query,
    search,
    setPreset: (p) => update(p === "custom" ? { range: p } : { range: p === DEFAULT_PRESET ? null : p, start: null, end: null }),
    setCustom: (start, end) => update({ range: "custom", start, end }),
    setDepot: (id) => update({ depot: id }),
    setRoute: (id) => update({ route: id }),
  };
}
