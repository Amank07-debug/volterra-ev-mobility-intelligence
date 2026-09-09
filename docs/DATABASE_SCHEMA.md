# DATABASE SCHEMA — VOLTERRA

## Overview

The VOLTERRA database uses a **star schema** for analytical performance. All fact tables have a clearly documented grain. All relationships are explicitly defined with no ambiguous connections.

## Schema Diagram

```
dim_customer ──┐
dim_bus ───────┤
dim_route ─────┤
dim_depot ─────┤── fact_bookings ── dim_date, dim_time
               │── fact_trips ───── dim_date, dim_time, dim_bus, dim_route, dim_depot
               │── fact_energy ──── dim_date, dim_bus, fact_trips
               │── fact_maintenance─ dim_date, dim_bus
               │
               └── dim_date ────── fact_bookings, fact_trips, fact_energy, fact_maintenance
               └── dim_time ────── fact_bookings, fact_trips, fact_energy
```

## Dimension Tables

### dim_customer

| Column | Type | Description |
|--------|------|-------------|
| customer_id | UUID | Primary key |
| first_name | VARCHAR(100) | Customer first name |
| last_name | VARCHAR(100) | Customer last name |
| email | VARCHAR(255) | Email address (unique) |
| customer_segment | VARCHAR(50) | Segment: 'frequent', 'occasional', 'new', 'corporate' |
| registration_date | DATE | Date customer registered |
| total_bookings | INTEGER | Lifetime booking count |
| total_spent | DECIMAL(12,2) | Lifetime spending |
| lifetime_value | DECIMAL(12,2) | Calculated CLV |
| repeat_customer | BOOLEAN | Whether customer has booked more than once |
| churn_risk | VARCHAR(20) | 'low', 'medium', 'high' |
| created_at | TIMESTAMP | Record creation timestamp |
| updated_at | TIMESTAMP | Record last update timestamp |

**Grain**: One row per unique customer account

### dim_bus

| Column | Type | Description |
|--------|------|-------------|
| bus_id | UUID | Primary key |
| bus_code | VARCHAR(20) | Unique bus identifier (e.g., 'EV-001') |
| bus_type | VARCHAR(50) | Model type (e.g., 'BYD K9', 'Proterra Catalyst') |
| manufacturer | VARCHAR(100) | Manufacturer name |
| purchase_date | DATE | Date bus was purchased |
| battery_capacity_kwh | DECIMAL(8,2) | Total battery capacity in kWh |
| current_mileage | DECIMAL(10,2) | Current total mileage in km |
| battery_health | DECIMAL(5,2) | Battery health percentage (0-100) |
| status | VARCHAR(20) | 'active', 'maintenance', 'retired' |
| depot_id | UUID | Assigned depot (FK to dim_depot) |
| created_at | TIMESTAMP | Record creation timestamp |
| updated_at | TIMESTAMP | Record last update timestamp |

**Grain**: One row per bus in the fleet

### dim_route

| Column | Type | Description |
|--------|------|-------------|
| route_id | UUID | Primary key |
| route_code | VARCHAR(20) | Unique route identifier (e.g., 'R-001') |
| route_name | VARCHAR(200) | Display name |
| origin | VARCHAR(100) | Starting location |
| destination | VARCHAR(100) | Ending location |
| distance_km | DECIMAL(8,2) | Total route distance in km |
| difficulty_level | VARCHAR(20) | 'easy', 'moderate', 'hard' |
| typical_demand | VARCHAR(20) | 'low', 'medium', 'high', 'very_high' |
| is_active | BOOLEAN | Whether the route is currently operational |
| created_at | TIMESTAMP | Record creation timestamp |

**Grain**: One row per route definition

### dim_depot

| Column | Type | Description |
|--------|------|-------------|
| depot_id | UUID | Primary key |
| depot_code | VARCHAR(20) | Unique depot identifier (e.g., 'DEP-001') |
| depot_name | VARCHAR(200) | Display name |
| location_lat | DECIMAL(10,7) | Latitude |
| location_lng | DECIMAL(10,7) | Longitude |
| capacity | INTEGER | Number of buses it can accommodate |
| current_bus_count | INTEGER | Number of buses currently assigned |
| has_charging | BOOLEAN | Whether depot has charging infrastructure |
| charging_ports | INTEGER | Number of available charging ports |
| operational | BOOLEAN | Whether depot is operational |
| created_at | TIMESTAMP | Record creation timestamp |

**Grain**: One row per depot facility

### dim_date

| Column | Type | Description |
|--------|------|-------------|
| date_id | INTEGER | Primary key (YYYYMMDD format) |
| full_date | DATE | Calendar date |
| day_of_week | VARCHAR(20) | 'Monday', 'Tuesday', etc. |
| day_of_week_num | INTEGER | 1=Monday, 7=Sunday |
| week_of_year | INTEGER | ISO week number |
| month | INTEGER | Month number (1-12) |
| month_name | VARCHAR(20) | 'January', 'February', etc. |
| quarter | INTEGER | Quarter (1-4) |
| year | INTEGER | Year |
| is_weekend | BOOLEAN | Whether the day is Saturday or Sunday |
| is_peak_hour | BOOLEAN | Whether this date is in peak season |
| season | VARCHAR(20) | 'spring', 'summer', 'autumn', 'winter' |
| holiday_flag | BOOLEAN | Whether the day is a holiday |
| created_at | TIMESTAMP | Record creation timestamp |

**Grain**: One row per calendar date

### dim_time

| Column | Type | Description |
|--------|------|-------------|
| time_id | INTEGER | Primary key (HHMM format) |
| hour | INTEGER | Hour of day (0-23) |
| minute | INTEGER | Minute (0-59) |
| period | VARCHAR(20) | 'morning_rush', 'midday', 'evening_rush', 'off_peak' |
| is_peak | BOOLEAN | Whether this is a peak time slot |
| created_at | TIMESTAMP | Record creation timestamp |

**Grain**: One row per hour of the day (24 rows per day)

## Fact Tables

### fact_bookings

**Grain**: One row = one booking transaction

| Column | Type | Description |
|--------|------|-------------|
| booking_id | UUID | Primary key |
| trip_id | UUID | Foreign key to fact_trips |
| customer_id | UUID | Foreign key to dim_customer |
| bus_id | UUID | Foreign key to dim_bus |
| route_id | UUID | Foreign key to dim_route |
| depot_id | UUID | Foreign key to dim_depot |
| date_id | INTEGER | Foreign key to dim_date |
| time_id | INTEGER | Foreign key to dim_time |
| booking_value | DECIMAL(10,2) | Fare paid |
| booking_status | VARCHAR(20) | 'confirmed', 'cancelled', 'completed' |
| booking_timestamp | TIMESTAMP | When booking was made |
| seats_booked | INTEGER | Number of seats booked |
| payment_method | VARCHAR(50) | 'card', 'cash', 'digital_wallet' |
| created_at | TIMESTAMP | Record creation timestamp |

**Indexes**: `trip_id`, `customer_id`, `bus_id`, `route_id`, `date_id`, `booking_status`

### fact_trips

**Grain**: One row = one trip instance (a bus completing a route)

| Column | Type | Description |
|--------|------|-------------|
| trip_id | UUID | Primary key |
| route_id | UUID | Foreign key to dim_route |
| bus_id | UUID | Foreign key to dim_bus |
| depot_id | UUID | Foreign key to dim_depot |
| date_id | INTEGER | Foreign key to dim_date |
| time_id | INTEGER | Foreign key to dim_time |
| distance_km | DECIMAL(8,2) | Distance traveled in km |
| duration_minutes | INTEGER | Trip duration in minutes |
| passengers_count | INTEGER | Number of passengers on this trip |
| occupancy_rate | DECIMAL(5,2) | Percentage of capacity filled |
| status | VARCHAR(20) | 'completed', 'in_progress', 'cancelled', 'delayed' |
| delay_minutes | INTEGER | Minutes late (0 if on time) |
| revenue | DECIMAL(10,2) | Total revenue for this trip |
| fuel_energy_kwh | DECIMAL(8,2) | Energy consumed (for EV, this is electricity) |
| created_at | TIMESTAMP | Record creation timestamp |

**Indexes**: `route_id`, `bus_id`, `date_id`, `time_id`, `status`

### fact_energy

**Grain**: One row = one energy consumption reading per bus per time slot

| Column | Type | Description |
|--------|------|-------------|
| energy_id | UUID | Primary key |
| trip_id | UUID | Foreign key to fact_trips |
| bus_id | UUID | Foreign key to dim_bus |
| date_id | INTEGER | Foreign key to dim_date |
| time_id | INTEGER | Foreign key to dim_time |
| charging_session_id | UUID | Foreign key (nullable, for charging events) |
| kwh_consumed | DECIMAL(8,2) | Energy consumed in kWh |
| energy_per_km | DECIMAL(8,2) | Calculated: kwh_consumed / distance_km |
| charging_status | VARCHAR(20) | 'charging', 'discharging', 'idle' |
| battery_level_before | DECIMAL(5,2) | Battery % before session |
| battery_level_after | DECIMAL(5,2) | Battery % after session |
| station_id | VARCHAR(50) | Charging station identifier |
| created_at | TIMESTAMP | Record creation timestamp |

**Indexes**: `trip_id`, `bus_id`, `date_id`, `station_id`

### fact_maintenance

**Grain**: One row = one maintenance event per bus

| Column | Type | Description |
|--------|------|-------------|
| maintenance_id | UUID | Primary key |
| bus_id | UUID | Foreign key to dim_bus |
| date_id | INTEGER | Foreign key to dim_date |
| issue_type | VARCHAR(50) | 'brake', 'battery', 'motor', 'tire', 'electrical', 'other' |
| severity | VARCHAR(20) | 'low', 'medium', 'high', 'critical' |
| description | TEXT | Detailed description |
| cost | DECIMAL(10,2) | Maintenance cost |
| hours_downtime | INTEGER | Hours the bus was out of service |
| resolved_at | DATE | Date maintenance was completed |
| resolution_status | VARCHAR(20) | 'pending', 'in_progress', 'resolved', 'escalated' |
| created_at | TIMESTAMP | Record creation timestamp |

**Indexes**: `bus_id`, `date_id`, `issue_type`, `severity`

## Star Schema Relationships

```
dim_customer ── (1:N) ── fact_bookings
dim_bus ─────── (1:N) ── fact_bookings
dim_bus ─────── (1:N) ── fact_trips
dim_bus ─────── (1:N) ── fact_energy
dim_bus ─────── (1:N) ── fact_maintenance
dim_route ───── (1:N) ── fact_trips
dim_route ───── (1:N) ── fact_bookings
dim_depot ───── (1:N) ── fact_trips
dim_depot ───── (1:N) ── fact_maintenance
dim_date ────── (1:N) ── fact_bookings
dim_date ────── (1:N) ── fact_trips
dim_date ────── (1:N) ── fact_energy
dim_date ────── (1:N) ── fact_maintenance
dim_time ────── (1:N) ── fact_bookings
dim_time ────── (1:N) ── fact_trips
dim_time ────── (1:N) ── fact_energy
fact_trips ──── (1:N) ── fact_bookings
fact_trips ──── (1:N) ── fact_energy
```

## Indexing Strategy

| Table | Index Columns | Type | Purpose |
|-------|--------------|------|---------|
| fact_bookings | date_id | B-tree | Date range queries |
| fact_bookings | route_id | B-tree | Route analytics |
| fact_bookings | bus_id | B-tree | Fleet analytics |
| fact_bookings | customer_id | B-tree | Customer analytics |
| fact_trips | date_id | B-tree | Date range queries |
| fact_trips | route_id | B-tree | Route performance |
| fact_trips | bus_id | B-tree | Fleet utilization |
| fact_energy | bus_id | B-tree | Per-bus energy queries |
| fact_energy | date_id | B-tree | Time-series energy |
| fact_maintenance | bus_id | B-tree | Per-bus maintenance |
| fact_maintenance | date_id | B-tree | Maintenance trends |

## Materialized Views (Recommended)

For high-performance dashboards, the following materialized views should be created:

```sql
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
```

## Database Configuration

```sql
-- Ensure UUID extension is available
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Set timezone
SET timezone = 'UTC';

-- Table spaces for large tables (production)
-- fact_bookings: HIGH_IOPS tablespace
-- fact_trips: HIGH_IOPS tablespace
-- dim_*: DEFAULT tablespace
```

## Data Retention Policy

- **Raw data**: Retain for 5 years
- **Aggregated data**: Retain indefinitely
- **Materialized views**: Refreshed nightly, retained indefinitely
- **Deleted records**: Soft delete via status flags, retained for audit

## Last Updated

2026-09-09