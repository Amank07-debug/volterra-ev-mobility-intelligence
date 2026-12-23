// =============================================================================
// VOLTERRA — Power Query (M) source queries
// Home → Transform data → New source → Blank query → Advanced editor, paste one
// block per query and name the query after the table. Set the two parameters
// first (Manage parameters): VolterraServer (e.g. "localhost:5432") and
// VolterraDatabase ("volterra"). Requires the Npgsql provider that ships with
// Power BI Desktop (PostgreSQL connector).
// Mode: Import for dims + ML tables; DirectQuery or Import for facts (see README).
// =============================================================================

// ---- dim_date
let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "dim_date"]}[Data],
    Typed = Table.TransformColumnTypes(T, {{"full_date", type date}})
in
    Typed

// ---- dim_time / dim_bus / dim_route / dim_depot / dim_customer
// Same pattern — change Item:
let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "dim_bus"]}[Data]
in
    T

// ---- fact_trips (drop audit columns to keep the model lean)
let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "fact_trips"]}[Data],
    Slim = Table.RemoveColumns(T, {"created_at"})
in
    Slim

// ---- fact_bookings (largest table: keep only what reports use)
let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "fact_bookings"]}[Data],
    Slim = Table.SelectColumns(T, {"booking_id", "trip_id", "customer_id", "bus_id", "route_id", "depot_id",
                                   "date_id", "time_id", "booking_value", "booking_status", "seats_booked", "payment_method"})
in
    Slim

// ---- fact_energy / fact_maintenance: same pattern as fact_trips

// ---- aggregates and ML outputs (Import)
let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "mv_route_performance"]}[Data]
in
    T

let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "ml_maintenance_risk"]}[Data],
    // top_factors is JSON text → readable list
    Factors = Table.TransformColumns(T, {{"top_factors", each Text.Combine(Json.Document(_), " · "), type text}})
in
    Factors

let
    Source = PostgreSQL.Database(VolterraServer, VolterraDatabase),
    T = Source{[Schema = "public", Item = "ml_energy_anomalies"]}[Data]
in
    T
