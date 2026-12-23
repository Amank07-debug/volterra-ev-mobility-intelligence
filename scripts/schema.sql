-- =============================================================================
-- VOLTERRA PostgreSQL schema (star schema) — see docs/DATABASE_SCHEMA.md
--
-- Idempotent: drops and recreates every VOLTERRA object. Running it against a
-- populated database DELETES ALL DATA (scripts/load_to_db.py --reset runs it).
-- Tables are created in dependency order so every FOREIGN KEY target exists.
-- =============================================================================

SET timezone = 'UTC';
SET client_min_messages = WARNING;

DROP MATERIALIZED VIEW IF EXISTS mv_fleet_health, mv_route_performance, mv_daily_ops CASCADE;
DROP TABLE IF EXISTS
    ml_energy_anomalies, ml_maintenance_risk, ml_model_registry,
    fact_bookings, fact_energy, fact_maintenance, fact_trips,
    dim_customer, dim_bus, dim_route, dim_depot, dim_date, dim_time
CASCADE;
DROP FUNCTION IF EXISTS refresh_materialized_views() CASCADE;

-- -----------------------------------------------------------------------------
-- Dimensions
-- -----------------------------------------------------------------------------

-- Grain: one row per depot facility
CREATE TABLE dim_depot (
    depot_id          UUID PRIMARY KEY,
    depot_code        VARCHAR(20)  NOT NULL UNIQUE,
    depot_name        VARCHAR(200) NOT NULL,
    location_lat      DECIMAL(10,7) NOT NULL,
    location_lng      DECIMAL(10,7) NOT NULL,
    capacity          INTEGER NOT NULL CHECK (capacity > 0),
    current_bus_count INTEGER NOT NULL DEFAULT 0 CHECK (current_bus_count >= 0),
    has_charging      BOOLEAN NOT NULL DEFAULT FALSE,
    charging_ports    INTEGER NOT NULL DEFAULT 0 CHECK (charging_ports >= 0),
    operational       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row per bus in the fleet
CREATE TABLE dim_bus (
    bus_id               UUID PRIMARY KEY,
    bus_code             VARCHAR(20)  NOT NULL UNIQUE,
    bus_type             VARCHAR(50)  NOT NULL,
    manufacturer         VARCHAR(100) NOT NULL,
    purchase_date        DATE NOT NULL,
    battery_capacity_kwh DECIMAL(8,2) NOT NULL CHECK (battery_capacity_kwh > 0),
    current_mileage      DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (current_mileage >= 0),
    battery_health       DECIMAL(5,2) NOT NULL CHECK (battery_health BETWEEN 0 AND 100),
    status               VARCHAR(20) NOT NULL CHECK (status IN ('active', 'maintenance', 'retired')),
    depot_id             UUID NOT NULL REFERENCES dim_depot(depot_id),
    created_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row per route definition
CREATE TABLE dim_route (
    route_id         UUID PRIMARY KEY,
    route_code       VARCHAR(20)  NOT NULL UNIQUE,
    route_name       VARCHAR(200) NOT NULL,
    origin           VARCHAR(100) NOT NULL,
    destination      VARCHAR(100) NOT NULL,
    distance_km      DECIMAL(8,2) NOT NULL CHECK (distance_km > 0),
    difficulty_level VARCHAR(20) NOT NULL CHECK (difficulty_level IN ('easy', 'moderate', 'hard')),
    typical_demand   VARCHAR(20) NOT NULL CHECK (typical_demand IN ('low', 'medium', 'high', 'very_high')),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row per unique customer account
CREATE TABLE dim_customer (
    customer_id       UUID PRIMARY KEY,
    first_name        VARCHAR(100) NOT NULL,
    last_name         VARCHAR(100) NOT NULL,
    email             VARCHAR(255) NOT NULL UNIQUE,
    customer_segment  VARCHAR(50)  NOT NULL CHECK (customer_segment IN ('frequent', 'occasional', 'new', 'corporate')),
    registration_date DATE NOT NULL,
    total_bookings    INTEGER NOT NULL DEFAULT 0 CHECK (total_bookings >= 0),
    total_spent       DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (total_spent >= 0),
    lifetime_value    DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (lifetime_value >= 0),
    repeat_customer   BOOLEAN NOT NULL DEFAULT FALSE,
    churn_risk        VARCHAR(20) NOT NULL CHECK (churn_risk IN ('low', 'medium', 'high')),
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row per calendar date
CREATE TABLE dim_date (
    date_id         INTEGER PRIMARY KEY,               -- YYYYMMDD
    full_date       DATE NOT NULL UNIQUE,
    day_of_week     VARCHAR(20) NOT NULL,
    day_of_week_num INTEGER NOT NULL CHECK (day_of_week_num BETWEEN 1 AND 7),
    week_of_year    INTEGER NOT NULL CHECK (week_of_year BETWEEN 1 AND 53),
    month           INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      VARCHAR(20) NOT NULL,
    quarter         INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    year            INTEGER NOT NULL,
    is_weekend      BOOLEAN NOT NULL,
    is_peak_hour    BOOLEAN NOT NULL,                  -- peak *season* flag (Jun-Aug, Dec)
    season          VARCHAR(20) NOT NULL CHECK (season IN ('spring', 'summer', 'autumn', 'winter')),
    holiday_flag    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row per hour of the day (24 rows)
CREATE TABLE dim_time (
    time_id    INTEGER PRIMARY KEY,                    -- HHMM, e.g. 800 = 08:00
    hour       INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    minute     INTEGER NOT NULL CHECK (minute BETWEEN 0 AND 59),
    period     VARCHAR(20) NOT NULL CHECK (period IN ('morning_rush', 'midday', 'evening_rush', 'off_peak')),
    is_peak    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- Facts
-- -----------------------------------------------------------------------------

-- Grain: one row = one trip instance (a bus running a route once)
CREATE TABLE fact_trips (
    trip_id          UUID PRIMARY KEY,
    route_id         UUID NOT NULL REFERENCES dim_route(route_id),
    bus_id           UUID NOT NULL REFERENCES dim_bus(bus_id),
    depot_id         UUID NOT NULL REFERENCES dim_depot(depot_id),
    date_id          INTEGER NOT NULL REFERENCES dim_date(date_id),
    time_id          INTEGER NOT NULL REFERENCES dim_time(time_id),
    distance_km      DECIMAL(8,2) NOT NULL CHECK (distance_km >= 0),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 0),
    passengers_count INTEGER NOT NULL CHECK (passengers_count >= 0),
    occupancy_rate   DECIMAL(5,2) NOT NULL CHECK (occupancy_rate BETWEEN 0 AND 100),
    status           VARCHAR(20) NOT NULL CHECK (status IN ('completed', 'in_progress', 'cancelled', 'delayed')),
    delay_minutes    INTEGER NOT NULL DEFAULT 0 CHECK (delay_minutes >= 0),
    revenue          DECIMAL(10,2) NOT NULL CHECK (revenue >= 0),
    operating_cost   DECIMAL(10,2) NOT NULL CHECK (operating_cost >= 0),
    fuel_energy_kwh  DECIMAL(8,2) NOT NULL CHECK (fuel_energy_kwh >= 0),
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row = one energy reading (a trip's discharge, a charging session, or idle draw)
CREATE TABLE fact_energy (
    energy_id                 UUID PRIMARY KEY,
    trip_id                   UUID NOT NULL REFERENCES fact_trips(trip_id),
    bus_id                    UUID NOT NULL REFERENCES dim_bus(bus_id),
    date_id                   INTEGER NOT NULL REFERENCES dim_date(date_id),
    time_id                   INTEGER NOT NULL REFERENCES dim_time(time_id),
    charging_session_id       UUID,
    kwh_consumed              DECIMAL(8,2) NOT NULL CHECK (kwh_consumed >= 0),
    energy_per_km             DECIMAL(8,2) NOT NULL CHECK (energy_per_km >= 0),
    charging_status           VARCHAR(20) NOT NULL CHECK (charging_status IN ('charging', 'discharging', 'idle')),
    battery_level_before      DECIMAL(5,2) NOT NULL CHECK (battery_level_before BETWEEN 0 AND 100),
    battery_level_after       DECIMAL(5,2) NOT NULL CHECK (battery_level_after BETWEEN 0 AND 100),
    charging_duration_minutes INTEGER CHECK (charging_duration_minutes >= 0),
    station_id                VARCHAR(50),
    created_at                TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((charging_status = 'charging') = (charging_session_id IS NOT NULL))
);

-- Grain: one row = one maintenance event on one bus
CREATE TABLE fact_maintenance (
    maintenance_id    UUID PRIMARY KEY,
    bus_id            UUID NOT NULL REFERENCES dim_bus(bus_id),
    date_id           INTEGER NOT NULL REFERENCES dim_date(date_id),
    issue_type        VARCHAR(50) NOT NULL CHECK (issue_type IN ('brake', 'battery', 'motor', 'tire', 'electrical', 'other')),
    severity          VARCHAR(20) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    description       TEXT NOT NULL,
    cost              DECIMAL(10,2) NOT NULL CHECK (cost >= 0),
    hours_downtime    INTEGER NOT NULL CHECK (hours_downtime >= 0),
    resolved_at       DATE,
    resolution_status VARCHAR(20) NOT NULL CHECK (resolution_status IN ('pending', 'in_progress', 'resolved', 'escalated')),
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Grain: one row = one booking transaction (many bookings per trip)
CREATE TABLE fact_bookings (
    booking_id        UUID PRIMARY KEY,
    trip_id           UUID NOT NULL REFERENCES fact_trips(trip_id),
    customer_id       UUID NOT NULL REFERENCES dim_customer(customer_id),
    bus_id            UUID NOT NULL REFERENCES dim_bus(bus_id),
    route_id          UUID NOT NULL REFERENCES dim_route(route_id),
    depot_id          UUID NOT NULL REFERENCES dim_depot(depot_id),
    date_id           INTEGER NOT NULL REFERENCES dim_date(date_id),
    time_id           INTEGER NOT NULL REFERENCES dim_time(time_id),
    booking_value     DECIMAL(10,2) NOT NULL CHECK (booking_value >= 0),
    booking_status    VARCHAR(20) NOT NULL CHECK (booking_status IN ('confirmed', 'cancelled', 'completed')),
    booking_timestamp TIMESTAMP NOT NULL,
    seats_booked      INTEGER NOT NULL CHECK (seats_booked > 0),
    payment_method    VARCHAR(50) NOT NULL CHECK (payment_method IN ('card', 'cash', 'digital_wallet')),
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- ML output tables (written by src/ml/train.py, read by the API and Power BI)
-- -----------------------------------------------------------------------------
CREATE TABLE ml_model_registry (
    model_name    VARCHAR(100) NOT NULL,
    model_version VARCHAR(100) NOT NULL,
    trained_at    TIMESTAMP NOT NULL,
    metrics       JSONB NOT NULL,
    is_current    BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (model_name, model_version)
);

CREATE TABLE ml_maintenance_risk (
    bus_id         UUID PRIMARY KEY REFERENCES dim_bus(bus_id),
    as_of_date     DATE NOT NULL,
    probability    DECIMAL(6,4) NOT NULL CHECK (probability BETWEEN 0 AND 1),
    risk_level     VARCHAR(10) NOT NULL CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    health_score   INTEGER NOT NULL CHECK (health_score BETWEEN 0 AND 100),
    top_factors    JSONB NOT NULL,
    model_version  VARCHAR(100) NOT NULL
);

CREATE TABLE ml_energy_anomalies (
    anomaly_id             BIGSERIAL PRIMARY KEY,
    energy_id              UUID NOT NULL REFERENCES fact_energy(energy_id),
    bus_id                 UUID NOT NULL REFERENCES dim_bus(bus_id),
    route_id               UUID NOT NULL REFERENCES dim_route(route_id),
    date_id                INTEGER NOT NULL REFERENCES dim_date(date_id),
    energy_per_km          DECIMAL(8,2) NOT NULL,
    expected_energy_per_km DECIMAL(8,2) NOT NULL,
    anomaly_factor         DECIMAL(6,3) NOT NULL,
    zscore                 DECIMAL(8,3) NOT NULL,
    severity               VARCHAR(10) NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH')),
    model_version          VARCHAR(100) NOT NULL
);

-- -----------------------------------------------------------------------------
-- Indexes: every FK, frequent filters, and common aggregation keys
-- -----------------------------------------------------------------------------
CREATE INDEX idx_dim_bus_depot_id            ON dim_bus(depot_id);
CREATE INDEX idx_dim_bus_status              ON dim_bus(status);
CREATE INDEX idx_dim_date_full_date          ON dim_date(full_date);

CREATE INDEX idx_fact_trips_route_id         ON fact_trips(route_id);
CREATE INDEX idx_fact_trips_bus_id           ON fact_trips(bus_id);
CREATE INDEX idx_fact_trips_depot_id         ON fact_trips(depot_id);
CREATE INDEX idx_fact_trips_date_id          ON fact_trips(date_id);
CREATE INDEX idx_fact_trips_time_id          ON fact_trips(time_id);
CREATE INDEX idx_fact_trips_status           ON fact_trips(status);
CREATE INDEX idx_fact_trips_route_date       ON fact_trips(route_id, date_id);
CREATE INDEX idx_fact_trips_bus_date         ON fact_trips(bus_id, date_id);

CREATE INDEX idx_fact_energy_trip_id         ON fact_energy(trip_id);
CREATE INDEX idx_fact_energy_bus_id          ON fact_energy(bus_id);
CREATE INDEX idx_fact_energy_date_id         ON fact_energy(date_id);
CREATE INDEX idx_fact_energy_time_id         ON fact_energy(time_id);
CREATE INDEX idx_fact_energy_station_id      ON fact_energy(station_id);
CREATE INDEX idx_fact_energy_status_date     ON fact_energy(charging_status, date_id);

CREATE INDEX idx_fact_maintenance_bus_id     ON fact_maintenance(bus_id);
CREATE INDEX idx_fact_maintenance_date_id    ON fact_maintenance(date_id);
CREATE INDEX idx_fact_maintenance_issue_type ON fact_maintenance(issue_type);
CREATE INDEX idx_fact_maintenance_severity   ON fact_maintenance(severity);

CREATE INDEX idx_fact_bookings_trip_id       ON fact_bookings(trip_id);
CREATE INDEX idx_fact_bookings_customer_id   ON fact_bookings(customer_id);
CREATE INDEX idx_fact_bookings_bus_id        ON fact_bookings(bus_id);
CREATE INDEX idx_fact_bookings_route_id      ON fact_bookings(route_id);
CREATE INDEX idx_fact_bookings_depot_id      ON fact_bookings(depot_id);
CREATE INDEX idx_fact_bookings_date_id       ON fact_bookings(date_id);
CREATE INDEX idx_fact_bookings_time_id       ON fact_bookings(time_id);
CREATE INDEX idx_fact_bookings_status        ON fact_bookings(booking_status);

CREATE INDEX idx_ml_energy_anomalies_bus     ON ml_energy_anomalies(bus_id);
CREATE INDEX idx_ml_energy_anomalies_date    ON ml_energy_anomalies(date_id);
CREATE INDEX idx_ml_energy_anomalies_energy  ON ml_energy_anomalies(energy_id);
CREATE INDEX idx_ml_energy_anomalies_route   ON ml_energy_anomalies(route_id);

-- -----------------------------------------------------------------------------
-- Materialized views (refreshed after each load and nightly at 03:00 UTC)
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW mv_daily_ops AS
SELECT
    d.date_id,
    d.full_date,
    COUNT(t.trip_id)                                        AS total_trips,
    COUNT(t.trip_id) FILTER (WHERE t.status = 'completed')  AS completed_trips,
    COALESCE(SUM(t.passengers_count), 0)                    AS total_passengers,
    AVG(t.occupancy_rate)                                   AS avg_occupancy,
    COUNT(t.trip_id) FILTER (WHERE t.delay_minutes > 0)     AS delayed_trips,
    AVG(t.delay_minutes)                                    AS avg_delay_minutes,
    COALESCE(SUM(t.revenue), 0)                             AS total_revenue,
    COALESCE(SUM(t.operating_cost), 0)                      AS total_operating_cost,
    COALESCE(SUM(t.distance_km), 0)                         AS total_km
FROM dim_date d
JOIN fact_trips t ON t.date_id = d.date_id
GROUP BY d.date_id, d.full_date;
CREATE UNIQUE INDEX ux_mv_daily_ops ON mv_daily_ops(date_id);

CREATE MATERIALIZED VIEW mv_route_performance AS
SELECT
    r.route_id,
    r.route_code,
    r.route_name,
    COUNT(t.trip_id)                                                   AS total_trips,
    COALESCE(SUM(t.revenue), 0)                                        AS total_revenue,
    COALESCE(SUM(t.operating_cost), 0)                                 AS total_operating_cost,
    AVG(t.occupancy_rate)                                              AS avg_occupancy,
    AVG(t.distance_km)                                                 AS avg_distance,
    COALESCE(SUM(t.distance_km), 0)                                    AS total_km,
    100.0 * COUNT(t.trip_id) FILTER (WHERE t.delay_minutes = 0) / NULLIF(COUNT(t.trip_id), 0) AS on_time_rate_pct
FROM dim_route r
LEFT JOIN fact_trips t ON t.route_id = r.route_id
GROUP BY r.route_id, r.route_code, r.route_name;
CREATE UNIQUE INDEX ux_mv_route_performance ON mv_route_performance(route_id);

CREATE MATERIALIZED VIEW mv_fleet_health AS
SELECT
    b.bus_id,
    b.bus_code,
    b.status,
    b.current_mileage,
    b.battery_health,
    COUNT(t.trip_id)                        AS total_trips,
    COALESCE(SUM(t.distance_km), 0)         AS total_km,
    AVG(t.occupancy_rate)                   AS avg_occupancy,
    SUM(t.fuel_energy_kwh) / NULLIF(SUM(t.distance_km), 0) AS energy_per_km
FROM dim_bus b
LEFT JOIN fact_trips t ON t.bus_id = b.bus_id
GROUP BY b.bus_id, b.bus_code, b.status, b.current_mileage, b.battery_health;
CREATE UNIQUE INDEX ux_mv_fleet_health ON mv_fleet_health(bus_id);

-- Call after bulk loads / from a nightly scheduler (pg_cron or CI runner).
-- A per-row trigger is deliberately NOT used: refreshing three aggregates on
-- every insert would make bulk loading quadratic.
CREATE FUNCTION refresh_materialized_views() RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_ops;
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_route_performance;
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_fleet_health;
END;
$$ LANGUAGE plpgsql;

-- -----------------------------------------------------------------------------
-- Documentation
-- -----------------------------------------------------------------------------
COMMENT ON TABLE dim_customer      IS 'Grain: one row per unique customer account';
COMMENT ON TABLE dim_bus           IS 'Grain: one row per bus in the fleet';
COMMENT ON TABLE dim_route         IS 'Grain: one row per route definition';
COMMENT ON TABLE dim_depot         IS 'Grain: one row per depot facility';
COMMENT ON TABLE dim_date          IS 'Grain: one row per calendar date';
COMMENT ON TABLE dim_time          IS 'Grain: one row per hour of the day';
COMMENT ON TABLE fact_bookings     IS 'Grain: one row = one booking transaction';
COMMENT ON TABLE fact_trips        IS 'Grain: one row = one trip instance';
COMMENT ON TABLE fact_energy       IS 'Grain: one row = one energy reading (discharge per trip, charging session, idle draw)';
COMMENT ON TABLE fact_maintenance  IS 'Grain: one row = one maintenance event on one bus';
COMMENT ON MATERIALIZED VIEW mv_daily_ops         IS 'Daily operational summary';
COMMENT ON MATERIALIZED VIEW mv_route_performance IS 'Route performance summary';
COMMENT ON MATERIALIZED VIEW mv_fleet_health      IS 'Fleet health summary';
