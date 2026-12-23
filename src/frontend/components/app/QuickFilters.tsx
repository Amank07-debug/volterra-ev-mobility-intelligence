"use client";

import { Select } from "@/components/ui/Select";
import type { FilterValues } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useFilters } from "@/lib/useFilters";

/** Depot / route quick filters (stored in the URL like the date range). */
export function QuickFilters() {
  const { depotId, routeId, setDepot, setRoute } = useFilters();
  const { data } = useApi<FilterValues>("/meta/filters");
  return (
    <>
      <Select
        label="Depot"
        value={depotId ?? ""}
        onChange={(v) => setDepot(v || null)}
        allLabel="All depots"
        options={(data?.depots ?? []).map((d) => ({ value: d.depot_id, label: d.depot_name }))}
      />
      <Select
        label="Route"
        value={routeId ?? ""}
        onChange={(v) => setRoute(v || null)}
        allLabel="All routes"
        options={(data?.routes ?? []).map((r) => ({ value: r.route_id, label: `${r.route_code} ${r.route_name}` }))}
      />
    </>
  );
}
