# POWER BI — VOLTERRA

## Overview

Power BI serves as the deep BI layer that complements the VOLTERRA analytics application. Power BI provides advanced analytical capabilities (DAX, drill-through, tooltips, slicers) that are valuable for executive and analytical users.

## Data Source Architecture

Power BI connects directly to the PostgreSQL database using DirectQuery mode for near-real-time data, with import mode used for small dimension tables and pre-computed aggregates for performance.

```
fact_bookings        fact_trips        fact_energy        fact_maintenance
       ↘               ↓                ↘                   ↘
     dim_customer   dim_bus          dim_date           dim_route
       ↓              dim_depot        dim_time           dim_customer
     dim_date      ←─────────────────────────────────────────────┐
     dim_time                                                    │
       ↓                                                         │
PostgreSQL (star schema) → Power BI → Semantic Model → Reports │
                                           (see DATABASE_SCHEMA.md for source)
```

## Semantic Model

### Tables in Model

| Power BI Table | Source | Type |
|----------------|--------|------|
| dim_date | PostgreSQL dim_date | Dimension |
| dim_time | PostgreSQL dim_time | Dimension |
| dim_bus | PostgreSQL dim_bus | Dimension |
| dim_route | PostgreSQL dim_route | Dimension |
| dim_depot | PostgreSQL dim_depot | Dimension |
| dim_customer | PostgreSQL dim_customer | Dimension |
| fact_bookings | PostgreSQL fact_bookings | Fact |
| fact_trips | PostgreSQL fact_trips | Fact |
| fact_energy | PostgreSQL fact_energy | Fact |
| fact_maintenance | PostgreSQL fact_maintenance | Fact |
| mv_daily_ops | PostgreSQL materialized view | Aggregate |
| mv_route_performance | PostgreSQL materialized view | Aggregate |
| mv_fleet_health | PostgreSQL materialized view | Aggregate |

### Relationships

| From | To | Cardinality | Active |
|------|----|-------------|--------|
| fact_bookings[customer_id] | dim_customer[customer_id] | Many to One | Yes |
| fact_bookings[bus_id] | dim_bus[bus_id] | Many to One | Yes |
| fact_bookings[route_id] | dim_route[route_id] | Many to One | Yes |
| fact_bookings[date_id] | dim_date[date_id] | Many to One | Yes |
| fact_bookings[time_id] | dim_time[time_id] | Many to One | Yes |
| fact_trips[trip_id] | fact_bookings[trip_id] | One to Many | Yes |
| fact_trips[bus_id] | dim_bus[bus_id] | Many to One | Yes |
| fact_trips[route_id] | dim_route[route_id] | Many to One | Yes |
| fact_trips[date_id] | dim_date[date_id] | Many to One | Yes |
| fact_trips[time_id] | dim_time[time_id] | Many to One | Yes |
| fact_energy[bus_id] | dim_bus[bus_id] | Many to One | Yes |
| fact_energy[date_id] | dim_date[date_id] | Many to One | Yes |
| fact_maintenance[bus_id] | dim_bus[bus_id] | Many to One | Yes |
| fact_maintenance[date_id] | dim_date[date_id] | Many to One | Yes |

## DAX Measures

All DAX measures follow the KPI definitions established in [DATA_DICTIONARY.md](./DATA_DICTIONARY.md). Measure names must be consistent across Power BI and the FastAPI endpoints.

### Executive Overview Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| Total Revenue | `SUM(fact_trips[revenue])` | Sum of all trip revenue |
| Revenue YoY % | `DIVIDE([Total Revenue] - CALCULATE([Total Revenue], SAMEPERIODLASTYEAR(dim_date[full_date])), CALCULATE([Total Revenue], SAMEPERIODLASTYEAR(dim_date[full_date])))` | Year-over-year revenue growth |
| Total Trips | `COUNTROWS(fact_trips)` | Count of all trip instances |
| Total Passengers | `SUM(fact_trips[passengers_count])` | Total passengers transported |
| Avg Occupancy | `AVERAGE(fact_trips[occupancy_rate])` | Average occupancy rate |

### Operations Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| Trip Count | `COUNTROWS(fact_trips)` | Total trip instances |
| Passenger Volume | `SUM(fact_trips[passengers_count])` | Sum of passengers across trips |
| Avg Occupancy Rate | `AVERAGE(fact_trips[occupancy_rate])` | Mean occupancy rate |
| Delayed Trips | `CALCULATE(COUNTROWS(fact_trips), fact_trips[delay_minutes] > 0)` | Trips with delay > 0 |
| Delay Rate % | `DIVIDE([Delayed Trips], [Trip Count])` | Percentage of delayed trips |
| Cancellation Rate % | `DIVIDE(CALCULATE(COUNTROWS(fact_bookings), fact_bookings[booking_status] = "cancelled"), COUNTROWS(fact_bookings))` | Cancelled booking percentage |

### Route Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| Route Revenue | `SUM(fact_trips[revenue])` | Revenue by route |
| Revenue per KM | `DIVIDE(SUM(fact_trips[revenue]), SUM(fact_trips[distance_km]))` | Revenue efficiency |
| Route Occupancy | `AVERAGE(fact_trips[occupancy_rate])` | Avg occupancy by route |
| On-Time Rate % | `DIVIDE(CALCULATE([Trip Count], fact_trips[delay_minutes] = 0), [Trip Count])` | Reliability metric |

### Fleet Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| Fleet Utilization % | `DIVIDE([Trip Count], COUNTROWS(dim_bus))` | Trips per bus |
| Fleet Availability % | `DIVIDE(CALCULATE(COUNTROWS(dim_bus), dim_bus[status] = "active"), COUNTROWS(dim_bus))` | Available buses |
| Total KM | `SUM(fact_trips[distance_km])` | Total kilometers operated |
| Energy per KM | `AVERAGE(fact_energy[energy_per_km])` | Average energy efficiency |
| Total Downtime (hrs) | `SUM(fact_maintenance[hours_downtime])` | Downtime hours |
| Maintenance Frequency | `DIVIDE(COUNTROWS(fact_maintenance), COUNTROWS(dim_bus) * 100)` | Events per 100 buses |

### Customer Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| New Customers | `CALCULATE(COUNTROWS(dim_customer), dim_customer[customer_segment] = "new")` | Count of new segment customers |
| Repeat Customers | `CALCULATE(COUNTROWS(dim_customer), dim_customer[repeat_customer] = TRUE())` | Repeat customer count |
| Repeat Customer % | `DIVIDE([Repeat Customers], COUNTROWS(dim_customer))` | Repeat customer ratio |
| Avg Booking Value | `AVERAGE(fact_bookings[booking_value])` | Mean booking value |
| Customer Lifetime Value | `AVERAGE(dim_customer[lifetime_value])` | Avg CLV |

### Finance Measures

| Measure Name | DAX | Description |
|--------------|-----|-------------|
| Operating Cost | `SUMX(fact_trips, [cost])` | Total operating cost |
| Cost per KM | `DIVIDE([Operating Cost], SUM(fact_trips[distance_km]))` | Cost efficiency |
| Contribution | `[Total Revenue] - [Operating Cost]` | Revenue minus cost |
| Profitability % | `DIVIDE([Contribution], [Total Revenue])` | Margin percentage |

## Reports

The following reports are planned, aligned with the PRD feature areas:

1. **Executive Overview** - Top-level dashboard with key metrics and trends
2. **Operations Report** - Trip volume, passenger counts, occupancy, delays, cancellations
3. **Routes Report** - Route-level demand, revenue, occupancy, profitability
4. **Fleet Report** - Bus utilization, energy efficiency, downtime, maintenance frequency
5. **Customers Report** - New vs. repeat, booking value, retention, CLV, RFM segmentation
6. **Finance Report** - Revenue, operating costs, contribution margins, profitability
7. **Energy Report** - Charging session analysis, energy consumption, cost per km, anomalies
8. **ML Intelligence Report** - Demand forecast accuracy, maintenance risk, anomaly detection

## Refresh Schedule

| Data | Refresh Frequency | Method |
|------|------------------|--------|
| Dimension tables | Daily | Scheduled refresh |
| Transaction facts | Daily | ETL pipeline + scheduled refresh |
| Materialized views | Daily at 03:00 UTC | PostgreSQL cron refresh |
| Power BI dataset | Daily at 04:00 UTC | Scheduled in Power BI Service |

## Security

- Power BI Service workspace access restricted to authorized analysts
- Data source credentials managed via service principal
- Row-level security (RLS) applied for regional/departmental data isolation (Phase 2)

## Last Updated

2026-09-09
