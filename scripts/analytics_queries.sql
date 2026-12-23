-- =============================================================================
-- VOLTERRA reference analytics queries
-- Each query implements a KPI exactly as defined in docs/DATA_DICTIONARY.md.
-- The API (src/backend/app/kpis.py), Power BI measures (src/powerbi/measures.dax)
-- and these queries must agree. tests/integration/test_database.py runs every
-- query below (statements are separated by ';' and each starts with a -- name: tag).
-- Date filters use date_id (YYYYMMDD) ranges so the dim_date index is used.
-- =============================================================================

-- name: operations_summary
SELECT
    COUNT(*)                                                   AS total_trips,
    COUNT(*) FILTER (WHERE status = 'completed')               AS completed_trips,
    SUM(passengers_count)                                      AS total_passengers,
    ROUND(AVG(occupancy_rate), 2)                              AS avg_occupancy,
    COUNT(*) FILTER (WHERE delay_minutes > 0)                  AS delayed_trips,
    ROUND(100.0 * COUNT(*) FILTER (WHERE delay_minutes > 0) / NULLIF(COUNT(*), 0), 2) AS delay_rate_pct
FROM fact_trips
WHERE date_id BETWEEN 20250101 AND 20261231;

-- name: booking_cancellations
SELECT
    COUNT(*) FILTER (WHERE booking_status = 'cancelled')       AS cancelled_bookings,
    ROUND(100.0 * COUNT(*) FILTER (WHERE booking_status = 'cancelled') / NULLIF(COUNT(*), 0), 2) AS cancellation_rate_pct
FROM fact_bookings;

-- name: fleet_kpis
SELECT
    (SELECT COUNT(*) FROM dim_bus)                                             AS total_buses,
    (SELECT COUNT(*) FROM dim_bus WHERE status = 'active')                     AS active_buses,
    ROUND(100.0 * (SELECT COUNT(*) FROM dim_bus WHERE status = 'active') / (SELECT COUNT(*) FROM dim_bus), 2) AS availability_pct,
    (SELECT ROUND(SUM(distance_km), 0) FROM fact_trips)                        AS total_km,
    (SELECT ROUND(SUM(distance_km) / NULLIF(COUNT(DISTINCT bus_id), 0), 0) FROM fact_trips) AS km_per_bus,
    (SELECT ROUND(AVG(energy_per_km), 3) FROM fact_energy WHERE charging_status = 'discharging') AS energy_per_km,
    (SELECT SUM(hours_downtime) FROM fact_maintenance)                         AS downtime_hours,
    ROUND(100.0 * (SELECT COUNT(*) FROM fact_maintenance) / (SELECT COUNT(*) FROM dim_bus), 1) AS maintenance_per_100_buses;

-- name: route_performance
SELECT
    r.route_code,
    r.route_name,
    COUNT(t.trip_id)                                                      AS demand_trips,
    ROUND(SUM(t.revenue), 2)                                              AS revenue,
    ROUND(AVG(t.occupancy_rate), 2)                                       AS occupancy,
    ROUND(SUM(t.revenue) / NULLIF(SUM(t.distance_km), 0), 3)              AS revenue_per_km,
    ROUND(SUM(t.operating_cost) / NULLIF(SUM(t.distance_km), 0), 3)       AS cost_per_km,
    ROUND(SUM(t.revenue - t.operating_cost), 2)                           AS profitability,
    ROUND(100.0 * COUNT(*) FILTER (WHERE t.delay_minutes = 0) / NULLIF(COUNT(*), 0), 2) AS reliability_pct
FROM dim_route r
JOIN fact_trips t ON t.route_id = r.route_id
GROUP BY r.route_code, r.route_name
ORDER BY revenue DESC;

-- name: customer_kpis
SELECT
    COUNT(*)                                                              AS total_customers,
    COUNT(*) FILTER (WHERE customer_segment = 'new')                      AS new_customers,
    COUNT(*) FILTER (WHERE repeat_customer)                               AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE repeat_customer) / NULLIF(COUNT(*), 0), 2) AS retention_pct,
    ROUND(AVG(total_bookings), 2)                                         AS trip_frequency,
    ROUND(AVG(total_spent), 2)                                            AS revenue_per_customer,
    ROUND(AVG(lifetime_value), 2)                                         AS avg_clv
FROM dim_customer;

-- name: customer_rfm
WITH last_booking AS (
    SELECT b.customer_id, MAX(d.full_date) AS last_date
    FROM fact_bookings b JOIN dim_date d ON d.date_id = b.date_id
    WHERE b.booking_status <> 'cancelled'
    GROUP BY b.customer_id
), scored AS (
    SELECT c.customer_id,
           NTILE(5) OVER (ORDER BY lb.last_date)      AS r_score,
           NTILE(5) OVER (ORDER BY c.total_bookings)  AS f_score,
           NTILE(5) OVER (ORDER BY c.total_spent)     AS m_score
    FROM dim_customer c JOIN last_booking lb ON lb.customer_id = c.customer_id
)
SELECT r_score, f_score, m_score, COUNT(*) AS customers
FROM scored GROUP BY r_score, f_score, m_score ORDER BY r_score DESC, f_score DESC, m_score DESC;

-- name: finance_summary
SELECT
    ROUND(SUM(revenue), 2)                                                AS revenue,
    ROUND(SUM(operating_cost), 2)                                         AS operating_cost,
    ROUND(SUM(revenue) / NULLIF(SUM(distance_km), 0), 3)                  AS revenue_per_km,
    ROUND(SUM(operating_cost) / NULLIF(SUM(distance_km), 0), 3)           AS cost_per_km,
    ROUND(SUM(revenue - operating_cost), 2)                               AS contribution,
    ROUND(100.0 * SUM(revenue - operating_cost) / NULLIF(SUM(revenue), 0), 2) AS profitability_pct
FROM fact_trips;

-- name: revenue_yoy_monthly
WITH m AS (
    SELECT d.year, d.month, SUM(t.revenue) AS revenue
    FROM fact_trips t JOIN dim_date d ON d.date_id = t.date_id
    GROUP BY d.year, d.month
)
SELECT cur.year, cur.month, ROUND(cur.revenue, 2) AS revenue,
       ROUND(100.0 * (cur.revenue - prev.revenue) / NULLIF(prev.revenue, 0), 2) AS revenue_yoy_pct
FROM m cur LEFT JOIN m prev ON prev.year = cur.year - 1 AND prev.month = cur.month
ORDER BY cur.year, cur.month;

-- name: energy_kpis
SELECT
    ROUND(SUM(kwh_consumed) FILTER (WHERE charging_status = 'discharging'), 0) AS total_energy_kwh,
    ROUND(AVG(energy_per_km) FILTER (WHERE charging_status = 'discharging'), 3) AS energy_per_km,
    COUNT(*) FILTER (WHERE charging_status = 'charging')                    AS charging_sessions,
    ROUND(AVG(charging_duration_minutes) FILTER (WHERE charging_status = 'charging'), 1) AS avg_charging_minutes,
    ROUND(SUM(kwh_consumed) FILTER (WHERE charging_status = 'charging') * 0.14, 2) AS energy_cost
FROM fact_energy;

-- name: peak_demand_hours
SELECT tm.hour, tm.period, COUNT(*) AS trips, ROUND(AVG(t.occupancy_rate), 2) AS avg_occupancy
FROM fact_trips t JOIN dim_time tm ON tm.time_id = t.time_id
GROUP BY tm.hour, tm.period
ORDER BY avg_occupancy DESC;

-- name: depot_performance
SELECT dp.depot_code, dp.depot_name, dp.current_bus_count, dp.capacity,
       COUNT(t.trip_id) AS trips, ROUND(SUM(t.revenue), 2) AS revenue,
       ROUND(AVG(t.occupancy_rate), 2) AS avg_occupancy
FROM dim_depot dp LEFT JOIN fact_trips t ON t.depot_id = dp.depot_id
GROUP BY dp.depot_code, dp.depot_name, dp.current_bus_count, dp.capacity
ORDER BY revenue DESC NULLS LAST;
