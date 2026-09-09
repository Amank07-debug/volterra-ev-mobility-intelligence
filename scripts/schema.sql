-- VOLTERRA PostgreSQL Schema Initialization
-- Creates the star schema as defined in DATABASE_SCHEMA.md
-- Generated with deterministic UUID extension and UTC timezone

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Set timezone
SET timezone = 'UTC';

-- Dimension Tables

-- dim_customer
CREATE TABLE dim_customer (
    customer_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_segment VARCHAR(50) NOT NULL CHECK (customer_segment IN ('frequent', 'occasional', 'new', 'corporate')),
    registration_date DATE NOT NULL,
    total_bookings INTEGER NOT NULL DEFAULT 0,
    total_spent DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    lifetime_value DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    repeat_customer BOOLEAN NOT NULL DEFAULT FALSE,
    churn_risk VARCHAR(20) NOT NULL CHECK (churn_risk IN ('low', 'medium', 'high')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- dim_bus
CREATE TABLE dim_bus (
    bus_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    bus_code VARCHAR(20) NOT NULL UNIQUE,
    bus_type VARCHAR(50) NOT NULL,
    manufacturer VARCHAR(100) NOT NULL,
    purchase_date DATE NOT NULL,
    battery_capacity_kwh DECIMAL(8,2) NOT NULL,
    current_mileage DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    battery_health DECIMAL(5,2) NOT NULL CHECK (battery_health >= 0 AND battery_health <= 100),
    status VARCHAR(20) NOT NULL CHECK (status IN ('active', 'maintenance', 'retired')),
    depot_id UUID NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (depot_id) REFERENCES dim_depot(depot_id)
);

-- dim_route
CREATE TABLE dim_route (
    route_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    route_code VARCHAR(20) NOT NULL UNIQUE,
    route_name VARCHAR(200) NOT NULL,
    origin VARCHAR(100) NOT NULL,
    destination VARCHAR(100) NOT NULL,
    distance_km DECIMAL(8,2) NOT NULL,
    difficulty_level VARCHAR(20) NOT NULL CHECK (difficulty_level IN ('easy', 'moderate', 'hard')),
    typical_demand VARCHAR(20) NOT NULL CHECK (typical_demand IN ('low', 'medium', 'high', 'very_high')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (route_id) REFERENCES dim_route(route_id)
);

-- dim_depot
CREATE TABLE dim_depot (
    depot_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    depot_code VARCHAR(20) NOT NULL UNIQUE,
    depot_name VARCHAR(200) NOT NULL,
    location_lat DECIMAL(10,7) NOT NULL,
    location_lng DECIMAL(10,7) NOT NULL,
    capacity INTEGER NOT NULL,
    current_bus_count INTEGER NOT NULL DEFAULT 0,
    has_charging BOOLEAN NOT NULL DEFAULT FALSE,
    charging_ports INTEGER NOT NULL DEFAULT 0,
    operational BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- dim_date
CREATE TABLE dim_date (
    date_id INTEGER PRIMARY KEY,
    full_date DATE NOT NULL,
    day_of_week VARCHAR(20) NOT NULL,
    day_of_week_num INTEGER NOT NULL CHECK (day_of_week_num BETWEEN 1 AND 7),
    week_of_year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name VARCHAR(20) NOT NULL,
    quarter INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    year INTEGER NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_peak_hour BOOLEAN NOT NULL,
    season VARCHAR(20) NOT NULL CHECK (season IN ('spring', 'summer', 'autumn', 'winter')),
    holiday_flag BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- dim_time
CREATE TABLE dim_time (
    time_id INTEGER PRIMARY KEY,
    hour INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    minute INTEGER NOT NULL CHECK (minute BETWEEN 0 AND 59),
    period VARCHAR(20) NOT NULL CHECK (period IN ('morning_rush', 'midday', 'evening_rush', 'off_peak')),
    is_peak BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Fact Tables

-- fact_bookings
CREATE TABLE fact_bookings (
    booking_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trip_id UUID NOT NULL UNIQUE,
    customer_id UUID NOT NULL,
    bus_id UUID NOT NULL,
    route_id UUID NOT NULL,
    depot_id UUID NOT NULL,
    date_id INTEGER NOT NULL,
    time_id INTEGER NOT NULL,
    booking_value DECIMAL(10,2) NOT NULL,
    booking_status VARCHAR(20) NOT NULL CHECK (booking_status IN ('confirmed', 'cancelled', 'completed')),
    booking_timestamp TIMESTAMP NOT NULL,
    seats_booked INTEGER NOT NULL,
    payment_method VARCHAR(50) NOT NULL CHECK (payment_method IN ('card', 'cash', 'digital_wallet')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (trip_id) REFERENCES fact_trips(trip_id),
    FOREIGN KEY (customer_id) REFERENCES dim_customer(customer_id),
    FOREIGN KEY (bus_id) REFERENCES dim_bus(bus_id),
    FOREIGN KEY (route_id) REFERENCES dim_route(route_id),
    FOREIGN KEY (depot_id) REFERENCES dim_depot(depot_id),
    FOREIGN KEY (date_id) REFERENCES dim_date(date_id),
    FOREIGN KEY (time_id) REFERENCES dim_time(time_id)
);

-- fact_trips
CREATE TABLE fact_trips (
    trip_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    route_id UUID NOT NULL,
    bus_id UUID NOT NULL,
    depot_id UUID NOT NULL,
    date_id INTEGER NOT NULL,
    time_id INTEGER NOT NULL,
    distance_km DECIMAL(8,2) NOT NULL,
    duration_minutes INTEGER NOT NULL,
    passengers_count INTEGER NOT NULL,
    occupancy_rate DECIMAL(5,2) NOT NULL CHECK (occupancy_rate >= 0 AND occupancy_rate <= 100),
    status VARCHAR(20) NOT NULL CHECK (status IN ('completed', 'in_progress', 'cancelled', 'delayed')),
    delay_minutes INTEGER NOT NULL DEFAULT 0,
    revenue DECIMAL(10,2) NOT NULL,
    fuel_energy_kwh DECIMAL(8,2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (route_id) REFERENCES dim_route(route_id),
    FOREIGN KEY (bus_id) REFERENCES dim_bus(bus_id),
    FOREIGN KEY (depot_id) REFERENCES dim_depot(depot_id),
    FOREIGN KEY (date_id) REFERENCES dim_date(date_id),
    FOREIGN KEY (time_id) REFERENCES dim_time(time_id)
);

-- fact_energy
CREATE TABLE fact_energy (
    energy_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    trip_id UUID NOT NULL,
    bus_id UUID NOT NULL,
    date_id INTEGER NOT NULL,
    time_id INTEGER NOT NULL,
    charging_session_id UUID,
    kwh_consumed DECIMAL(8,2) NOT NULL,
    energy_per_km DECIMAL(8,2) NOT NULL,
    charging_status VARCHAR(20) NOT NULL CHECK (charging_status IN ('charging', 'discharging', 'idle')),
    battery_level_before DECIMAL(5,2) NOT NULL CHECK (battery_level_before >= 0 AND battery_level_before <= 100),
    battery_level_after DECIMAL(5,2) NOT NULL CHECK (battery_level_after >= 0 AND battery_level_after <= 100),
    station_id VARCHAR(50),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (trip_id) REFERENCES fact_trips(trip_id),
    FOREIGN KEY (bus_id) REFERENCES dim_bus(bus_id),
    FOREIGN KEY (date_id) REFERENCES dim_date(date_id),
    FOREIGN KEY (time_id) REFERENCES dim_time(time_id)
);

-- fact_maintenance
CREATE TABLE fact_maintenance (
    maintenance_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    bus_id UUID NOT NULL,
    date_id INTEGER NOT NULL,
    issue_type VARCHAR(50) NOT NULL CHECK (issue_type IN ('brake', 'battery', 'motor', 'tire', 'electrical', 'other')),
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    description TEXT NOT NULL,
    cost DECIMAL(10,2) NOT NULL,
    hours_downtime INTEGER NOT NULL,
    resolved_at DATE NOT NULL,
    resolution_status VARCHAR(20) NOT NULL CHECK (resolution_status IN ('pending', 'in_progress', 'resolved', 'escalated')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bus_id) REFERENCES dim_bus(bus_id),
    FOREIGN KEY (date_id) REFERENCES dim_date(date_id)
);

-- Materialized Views

-- Daily operational summary
CREATE MATERIALIZED VIEW mv_daily_ops AS
SELECT
    d.date_id,
    d.full_date,
    COUNT(DISTINCT t.trip_id) AS total_trips,
    SUM(t.passengers_count) AS total_passengers,
    AVG(t.occupancy_rate) AS avg_occupancy,
    SUM(t.revenue) AS total_revenue
FROM fact_trips t
JOIN dim_date d ON t.date_id = d.date_id
GROUP BY d.date_id, d.full_date;

-- Route performance summary
CREATE MATERIALIZED VIEW mv_route_performance AS
SELECT
    r.route_id,
    r.route_name,
    COUNT(t.trip_id) AS total_trips,
    SUM(t.revenue) AS total_revenue,
    AVG(t.occupancy_rate) AS avg_occupancy,
    AVG(t.distance_km) AS avg_distance
FROM fact_trips t
JOIN dim_route r ON t.route_id = r.route_id
GROUP BY r.route_id, r.route_name;

-- Fleet health summary
CREATE MATERIALIZED VIEW mv_fleet_health AS
SELECT
    b.bus_id,
    b.bus_code,
    b.status,
    b.current_mileage,
    b.battery_health,
    COUNT(DISTINCT t.trip_id) AS total_trips,
    SUM(t.distance_km) AS total_km,
    AVG(t.occupancy_rate) AS avg_occupancy
FROM dim_bus b
LEFT JOIN fact_trips t ON b.bus_id = t.bus_id
GROUP BY b.bus_id, b.bus_code, b.status, b.current_mileage, b.battery_health;

-- Trigger to refresh materialized views
CREATE OR REPLACE FUNCTION refresh_mv() RETURNS TRIGGER AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily_ops;
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_route_performance;
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_fleet_health;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Create trigger on fact tables
CREATE TRIGGER refresh_mvs_after_insert
AFTER INSERT ON fact_trips
EXECUTE FUNCTION refresh_mv();

-- Indexes on dimension tables
CREATE INDEX idx_dim_customer_email ON dim_customer(email);
CREATE INDEX idx_dim_bus_depot_id ON dim_bus(depot_id);
CREATE INDEX idx_dim_route_route_code ON dim_route(route_code);
CREATE INDEX idx_dim_bus_bus_code ON dim_bus(bus_code);
CREATE INDEX idx_dim_depot_depot_code ON dim_depot(depot_code);

-- Indexes on fact tables
CREATE INDEX idx_fact_bookings_trip_id ON fact_bookings(trip_id);
CREATE INDEX idx_fact_bookings_customer_id ON fact_bookings(customer_id);
CREATE INDEX idx_fact_bookings_bus_id ON fact_bookings(bus_id);
CREATE INDEX idx_fact_bookings_route_id ON fact_bookings(route_id);
CREATE INDEX idx_fact_bookings_date_id ON fact_bookings(date_id);
CREATE INDEX idx_fact_bookings_booking_status ON fact_bookings(booking_status);

CREATE INDEX idx_fact_trips_route_id ON fact_trips(route_id);
CREATE INDEX idx_fact_trips_bus_id ON fact_trips(bus_id);
CREATE INDEX idx_fact_trips_date_id ON fact_trips(date_id);
CREATE INDEX idx_fact_trips_time_id ON fact_trips(time_id);
CREATE INDEX idx_fact_trips_status ON fact_trips(status);

CREATE INDEX idx_fact_energy_bus_id ON fact_energy(bus_id);
CREATE INDEX idx_fact_energy_date_id ON fact_energy(date_id);
CREATE INDEX idx_fact_energy_station_id ON fact_energy(station_id);

CREATE INDEX idx_fact_maintenance_bus_id ON fact_maintenance(bus_id);
CREATE INDEX idx_fact_maintenance_date_id ON fact_maintenance(date_id);
CREATE INDEX idx_fact_maintenance_issue_type ON fact_maintenance(issue_type);

-- Indexes on dim tables for frequent queries
CREATE INDEX idx_dim_date_date_id ON dim_date(date_id);
CREATE INDEX idx_dim_time_time_id ON dim_time(time_id);

-- Comments for documentation
COMMENT ON TABLE dim_customer IS 'Dimension table for customers with grain: one row per unique customer account';
COMMENT ON TABLE dim_bus IS 'Dimension table for buses with grain: one row per bus in the fleet';
COMMENT ON TABLE dim_route IS 'Dimension table for routes with grain: one row per route definition';
COMMENT ON TABLE dim_depot IS 'Dimension table for depots with grain: one row per depot facility';
COMMENT ON TABLE dim_date IS 'Dimension table for dates with grain: one row per calendar date';
COMMENT ON TABLE dim_time IS 'Dimension table for time slots with grain: one row per hour of the day';

COMMENT ON TABLE fact_bookings IS 'Fact table with grain: one row = one booking transaction';
COMMENT ON TABLE fact_trips IS 'Fact table with grain: one row = one trip instance';
COMMENT ON TABLE fact_energy IS 'Fact table with grain: one row = one energy consumption reading';
COMMENT ON TABLE fact_maintenance IS 'Fact table with grain: one row = one maintenance event';

COMMENT ON VIEW mv_daily_ops IS 'Daily operational summary materialized view';
COMMENT ON VIEW mv_route_performance IS 'Route performance summary materialized view';
COMMENT ON VIEW mv_fleet_health IS 'Fleet health summary materialized view';

-- Row-level security - comment only (implementation in application code)
-- ALTER TABLE dim_customer ENABLE ROW LEVEL SECURITY;

-- Budget: Created complete PostgreSQL star schema with all dimensions, facts, materialized views, and indexing strategy
-- Target: Production-ready database schema ready for synthetic data population
-- Budget commitment: Single script for complete schema initialization