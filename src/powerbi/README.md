# VOLTERRA — Power BI layer

The Power BI report is the "executive BI" view of the same PostgreSQL star schema the API and web app use.
A `.pbix` is a binary authored in Power BI Desktop (Windows), so this folder ships everything needed to build
it reproducibly rather than the binary itself:

| File | What it is |
|---|---|
| `measures.dax` | All DAX measures (~60), one per KPI. Names and formulas mirror `docs/DATA_DICTIONARY.md` and `src/backend/app/kpis.py` (the API's single source of truth), so a number in Power BI equals the same number in the web app. |
| `queries.pq` | Power Query (M) source queries with `VolterraServer` / `VolterraDatabase` parameters. |
| `volterra-theme.json` | Report theme (VOLTERRA palette, accessible on light backgrounds). |

## Build the report (≈30 min)

1. **Data**: run the pipeline so PostgreSQL holds data (`docker compose up` or `python scripts/run_pipeline.py`).
   Default local connection: `localhost:5432`, database `volterra`, user `postgres`.
2. **Connect**: Power BI Desktop → Get data → PostgreSQL database → server `localhost:5432`, database `volterra`
   → Import. Select the 6 `dim_*`, 4 `fact_*`, 3 `mv_*` and 2 `ml_*` tables (or paste `queries.pq` blocks into blank queries).
3. **Model** (Model view):
   - Mark `dim_date` as the date table (`full_date`).
   - Relationships (single direction, many-to-one): every fact's `date_id`, `time_id`, `bus_id`, `route_id`,
     `depot_id`, `customer_id` → the matching dimension; `ml_maintenance_risk[bus_id]` and `ml_energy_anomalies[bus_id]` → `dim_bus`.
   - Make `fact_bookings[trip_id] → fact_trips[trip_id]` **inactive** (it creates an ambiguous second path to `dim_bus`/`dim_route`;
     use `USERELATIONSHIP` in the rare measure that needs it). This refines the table in `docs/POWER_BI.md`.
   - Hide all `*_id` columns and `created_at`/`updated_at`.
4. **Measures**: create a `_Measures` table, then paste `measures.dax` (one measure per line; Tabular Editor can bulk-import it
   with *Advanced Scripting* or by pasting into a new DAX script). Set formats: `%` measures as percentage, money as currency.
5. **Theme**: View → Themes → Browse → `volterra-theme.json`.
6. **Pages** (per `docs/POWER_BI.md`): Executive Overview, Operations, Routes, Fleet, Customers, Finance, Energy, ML Intelligence.
   Suggested visuals: KPI cards with `Revenue YoY %`; line of `Total Revenue` by `dim_date[full_date]`; matrix of routes × measures;
   fleet table with conditional formatting on `dim_bus[battery_health]`; `ml_maintenance_risk` table sorted by probability.
7. **Publish** (optional) to Power BI Service, configure an on-premises data gateway or cloud PostgreSQL, schedule refresh
   after the nightly pipeline (03:30 UTC), then put the embed URL in `POWERBI_REPORT_URL` — the web app's *Power BI* page embeds it.

## Parity check

`GET /v1/meta/kpis` lists every API KPI with its formula and source column. Compare a few against the report for the
same date range (e.g. Total Revenue, Avg Occupancy %, Delay Rate %) — they must match to the cent/decimal.
