/** Typed shapes of the VOLTERRA FastAPI responses (see src/backend/app/routers). */

export interface Pagination {
  limit: number;
  offset: number;
  total: number;
}

export interface Envelope<T, M = Record<string, unknown>> {
  data: T;
  pagination: Pagination | null;
  meta?: M;
}

/* ---------- meta ---------- */
export interface ModelRegistryEntry {
  model_name: string;
  model_version: string;
  trained_at: string;
  metrics?: Record<string, unknown>;
}
export interface Meta {
  data_start: string;
  data_end: string;
  counts: {
    buses: number;
    routes: number;
    depots: number;
    customers: number;
    trips: number;
    bookings: number;
    energy_readings: number;
    maintenance_events: number;
  };
  models: ModelRegistryEntry[];
  ai_analyst_mode: "claude" | "rules";
  powerbi_report_url: string | null;
}
export interface FilterValues {
  routes: { route_id: string; route_code: string; route_name: string }[];
  depots: { depot_id: string; depot_code: string; depot_name: string }[];
  bus_types: string[];
}
export interface KpiDefinition {
  key: string;
  label: string;
  unit: string;
  definition: string;
  source_table: string;
  source_column: string;
}

/* ---------- overview ---------- */
export interface KpiDelta {
  value: number | null;
  previous: number | null;
  change_pct: number | null;
}
export interface OverviewKpis {
  kpis: Record<string, KpiDelta>;
  fleet: { total_buses: number; active_buses: number; fleet_availability_pct: number };
}
export interface MonthlyOverview {
  period: string;
  total_revenue: number;
  total_operating_cost: number;
  total_trips: number;
  total_passengers: number;
  avg_occupancy: number;
  on_time_rate_pct: number;
}

/* ---------- operations ---------- */
export interface OperationsSummary {
  total_trips: number;
  completed_trips: number;
  total_passengers: number;
  avg_occupancy: number;
  delayed_trips: number;
  delay_rate_pct: number;
  on_time_rate_pct: number;
  avg_delay_minutes: number;
  cancelled_trips: number;
  total_bookings: number;
  cancelled_bookings: number;
  cancellation_rate_pct: number;
}
export interface DailyTrend {
  date: string;
  total_trips: number;
  total_passengers: number;
  avg_occupancy: number;
  avg_delay_minutes: number;
  delay_rate_pct: number;
  total_revenue: number;
}
export interface HourlyProfile {
  hour: number;
  period: string;
  total_trips: number;
  total_passengers: number;
  avg_occupancy: number;
  delay_rate_pct: number;
}
export interface HeatCell {
  dow: number;
  day?: string;
  hour: number;
  avg_occupancy: number;
  total_trips: number;
  delay_rate_pct?: number;
}
export interface StatusCount {
  status: string;
  trips: number;
}
export interface DelayBucket {
  bucket: string;
  trips: number;
}

/* ---------- routes ---------- */
export interface RouteRow {
  route_id: string;
  route_code: string;
  route_name: string;
  origin: string;
  destination: string;
  distance_km: number;
  difficulty_level: string;
  typical_demand: string;
  is_active: boolean;
}
export interface RoutePerformance {
  route_id: string;
  route_code: string;
  route_name: string;
  origin: string;
  destination: string;
  distance_km: number;
  difficulty_level: string;
  typical_demand: string;
  total_trips: number;
  total_passengers: number;
  total_revenue: number;
  total_operating_cost: number;
  contribution: number;
  profitability_pct: number;
  avg_occupancy: number;
  revenue_per_km: number;
  cost_per_km: number;
  on_time_rate_pct: number;
  avg_delay_minutes: number;
  delay_rate_pct: number;
  total_km: number;
}
export interface RouteAnalytics extends RoutePerformance {
  total_bookings: number;
  cancellation_rate_pct: number;
  avg_booking_value: number;
}
export interface NetworkDepot {
  depot_id: string;
  depot_code: string;
  depot_name: string;
  lat: number;
  lng: number;
  capacity: number;
  current_bus_count: number;
  has_charging: boolean;
}
export interface NetworkRoute {
  route_id: string;
  route_code: string;
  route_name: string;
  origin: string;
  destination: string;
  distance_km: number;
  typical_demand: string;
  primary_depot_id: string | null;
  total_trips: number;
  avg_occupancy: number | null;
  on_time_rate_pct: number | null;
  total_revenue: number | null;
}
export interface RouteNetwork {
  depots: NetworkDepot[];
  routes: NetworkRoute[];
}
export interface RouteTrend {
  period: string;
  total_trips: number;
  total_passengers: number;
  total_revenue: number;
  avg_occupancy: number;
  on_time_rate_pct: number;
}
export interface DelayedTrip {
  trip_id: string;
  date: string;
  hour: number;
  bus_code: string;
  delay_minutes: number;
  status: string;
  occupancy_rate: number;
}

/* ---------- fleet ---------- */
export type HealthBand = "healthy" | "attention" | "action_required";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";
export interface FleetAvailability {
  total_buses: number;
  active_buses: number;
  in_maintenance: number;
  retired: number;
  fleet_availability_pct: number;
  total_km: number;
  km_per_bus: number;
  avg_energy_per_km: number;
  avg_utilization_pct: number;
  maintenance_events: number;
  maintenance_per_100_buses: number;
  downtime_hours: number;
  maintenance_cost: number;
}
export interface BusRow {
  bus_id: string;
  bus_code: string;
  bus_type: string;
  manufacturer: string;
  status: string;
  battery_health: number;
  current_mileage: number;
  purchase_date: string;
  depot_code: string | null;
  depot_name: string | null;
  energy_per_km_30d: number | null;
  energy_ratio: number | null;
  downtime_hours_90d: number | null;
  maintenance_events: number;
  last_maintenance: string | null;
  km_since_maintenance: number | null;
  maintenance_probability: number | null;
  maintenance_risk: RiskLevel | null;
  health_score: number;
  health_band: HealthBand;
}
export interface BusHealth extends BusRow {
  total_trips: number;
  total_km: number;
  avg_occupancy: number;
  on_time_rate_pct: number;
  total_revenue: number;
  energy_per_km: number;
  charging_sessions: number;
  maintenance_events_period: number;
  hours_downtime: number;
  maintenance_cost: number;
  top_factors: string[];
  risk_model_version: string | null;
}
export interface BusTimeseries {
  date: string;
  total_trips: number;
  total_km: number;
  avg_occupancy: number;
  energy_per_km: number | null;
}
export interface BusTrip {
  trip_id: string;
  date: string;
  hour: number;
  route_code: string;
  route_name: string;
  status: string;
  distance_km: number;
  passengers_count: number;
  occupancy_rate: number;
  delay_minutes: number;
  revenue: number;
  fuel_energy_kwh: number;
}
export interface Composition {
  bus_type: string;
  manufacturer: string;
  buses: number;
  avg_battery_health: number;
  battery_capacity_kwh: number;
  active: number;
}
export interface MaintenanceEvent {
  maintenance_id: string;
  date: string;
  bus_code: string;
  bus_id: string;
  issue_type: string;
  severity: string;
  description: string;
  cost: number;
  hours_downtime: number;
  resolved_at: string | null;
  resolution_status: string;
}
export interface MaintenanceSummary {
  by_issue_type: {
    issue_type: string;
    maintenance_events: number;
    downtime_hours: number;
    maintenance_cost: number;
    severe_events: number;
  }[];
  by_month: { period: string; maintenance_events: number; downtime_hours: number; maintenance_cost: number }[];
}

/* ---------- depots ---------- */
export interface DepotRow {
  depot_id: string;
  depot_code: string;
  depot_name: string;
  lat: number;
  lng: number;
  capacity: number;
  current_bus_count: number;
  has_charging: boolean;
  charging_ports: number;
  operational: boolean;
  capacity_used_pct: number;
  total_trips: number;
  total_passengers: number;
  total_revenue: number;
  total_operating_cost: number;
  contribution: number;
  avg_occupancy: number;
  on_time_rate_pct: number;
  total_km: number;
  total_charging_sessions: number;
  energy_charged_kwh: number;
  avg_charging_duration_min: number;
}
export interface DepotDetail extends DepotRow {
  charging_by_hour: { hour: number; sessions: number; kwh: number }[];
  buses: { bus_id: string; bus_code: string; bus_type: string; status: string; battery_health: number }[];
  routes: { route_id: string; route_code: string; route_name: string; total_trips: number; total_revenue: number; avg_occupancy: number }[];
}

/* ---------- customers ---------- */
export interface CustomerAnalytics {
  total_customers: number;
  new_customers: number;
  repeat_customers: number;
  repeat_customer_pct: number;
  avg_lifetime_value: number;
  avg_trip_frequency: number;
  revenue_per_customer: number;
  high_churn_risk: number;
  total_bookings: number;
  avg_booking_value: number;
  cancellation_rate_pct: number;
  booking_revenue: number;
  active_customers: number;
  registered_in_period: number;
}
export interface CustomerSegments {
  segments: {
    segment: string;
    customers: number;
    avg_bookings: number;
    avg_spent: number;
    avg_clv: number;
    total_spent: number;
    repeat_pct: number;
    high_churn: number;
  }[];
  churn_risk: { churn_risk: string; customers: number }[];
}
export interface Rfm {
  segments: { rfm_segment: string; customers: number; avg_spent: number; avg_r: number; avg_f: number; avg_m: number }[];
  grid: { r: number; f: number; customers: number }[];
}
export interface CustomerMonthly {
  period: string;
  active_customers: number;
  first_time_customers: number;
  returning_customers: number;
  bookings: number;
  booking_value: number;
}
export interface PaymentMethod {
  payment_method: string;
  total_bookings: number;
  booking_revenue: number;
  avg_booking_value: number;
}
export interface TopCustomer {
  customer_id: string;
  name: string;
  customer_segment: string;
  registration_date: string;
  total_bookings: number;
  total_spent: number;
  lifetime_value: number;
  churn_risk: string;
}

/* ---------- finance ---------- */
export interface FinanceSummary {
  total_revenue: number;
  total_operating_cost: number;
  total_km: number;
  revenue_per_km: number;
  cost_per_km: number;
  contribution: number;
  profitability_pct: number;
  maintenance_cost: number;
  energy_cost: number;
}
export interface RevenueYoy {
  period: string;
  revenue: number;
  revenue_prev_year: number | null;
  revenue_yoy_pct: number | null;
}
export interface FinanceMonthly {
  period: string;
  total_revenue: number;
  total_operating_cost: number;
  total_km: number;
  revenue_per_km: number;
  cost_per_km: number;
  contribution: number;
  profitability_pct: number;
}
export interface FinanceSegment {
  typical_demand: string;
  difficulty_level: string;
  total_revenue: number;
  total_operating_cost: number;
  contribution: number;
  profitability_pct: number;
  revenue_per_km: number;
  cost_per_km: number;
}

/* ---------- energy ---------- */
export interface EnergyAnalytics {
  total_energy_kwh: number;
  avg_energy_per_km: number;
  total_charging_sessions: number;
  energy_charged_kwh: number;
  avg_charging_duration_min: number;
  peak_energy_hour: number | null;
  energy_cost: number;
}
export interface EnergyHourly {
  hour: number;
  charged_kwh: number | null;
  consumed_kwh: number | null;
  charging_sessions: number;
}
export interface EnergyDaily {
  date: string;
  total_energy_kwh: number;
  avg_energy_per_km: number;
  energy_charged_kwh: number;
  total_charging_sessions: number;
}
export interface EnergyByType {
  bus_type: string;
  buses: number;
  avg_energy_per_km: number;
  total_energy_kwh: number;
}
export interface Station {
  station_id: string;
  sessions: number;
  kwh: number;
  avg_duration_min: number;
  busy_hours: number;
}
export interface Anomaly {
  anomaly_id: number;
  bus_id: string;
  bus_code: string;
  route_code: string | null;
  date: string;
  energy_per_km: number;
  expected_energy_per_km: number;
  anomaly_factor: number;
  zscore: number;
  severity: RiskLevel;
  model_version: string;
}

/* ---------- ml ---------- */
export interface HourlyForecast {
  date: string;
  route_id: string;
  route_code: string;
  hour: number;
  forecasted_demand: number;
  lower_bound: number;
  upper_bound: number;
  model_version: string;
}
export interface DailyForecast {
  date: string;
  forecasted_demand: number;
  lower_bound: number;
  upper_bound: number;
}
export interface BacktestPoint {
  date: string;
  actual: number;
  forecast: number;
  baseline: number;
  lower_bound: number;
  upper_bound: number;
}
export interface MaintenanceRisk {
  bus_id: string;
  bus_code: string;
  bus_type: string;
  status: string;
  health_score: number;
  maintenance_risk: RiskLevel;
  probability: number;
  model_version: string;
  top_factors: string[];
  as_of_date: string;
}
export type MetricSet = Record<string, number | string>;
export interface ModelCard {
  model: string;
  version: string;
  selected: string;
  target?: string;
  scope?: string;
  split?: { train_end?: string; validation_end?: string; test_start?: string; rows?: Record<string, number> };
  validation?: Record<string, { validation: MetricSet }>;
  test?: Record<string, MetricSet | number>;
  targets?: Record<string, string>;
  feature_importance?: { feature: string; importance: number }[];
  features?: string[];
  limitations?: string[];
  risk_thresholds?: Record<string, string>;
  current_distribution?: Record<string, number>;
  imbalance_handling?: string;
  readings_scored?: number;
  flagged?: number;
  flag_rate_pct?: number;
  evaluation?: Record<string, { all_injected: MetricSet; spikes_only_recall?: number }>;
  evaluation_note?: string;
  severity_rules?: Record<string, string>;
  severity_distribution?: Record<string, number>;
}
export interface ModelsResponse {
  registry: ModelRegistryEntry[];
  cards: Record<string, ModelCard>;
}

/* ---------- AI analyst ---------- */
export interface Evidence {
  metric: string;
  label: string;
  value: number | string | null;
  unit: string;
  source_table: string;
  source_column: string;
  definition?: string;
  date_range: string;
}
export interface AnalystAnswer {
  question: string;
  answer: string;
  evidence: Evidence[];
  rows: Record<string, unknown>[];
  confidence: number;
  query_executed: string | null;
  interpretation: Record<string, unknown> | null;
}
