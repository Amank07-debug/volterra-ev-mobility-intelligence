#!/usr/bin/env python3
"""
VOLTERRA Synthetic Data Generator

Generates deterministic synthetic data for VOLTERRA analytics platform.
Follows ADR-003: Synthetic Data Generation - uses seeded randomness
for reproducible, realistic mobility data simulation.
"""

import uuid
import random
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import json
import os
from pathlib import Path

# Set deterministic seed for reproducibility
random.seed(42)
np.random.seed(42)


class SyntheticDataGenerator:
    def __init__(self, config_path="config.yaml"):
        self.config = self._load_config(config_path)
        self.data_dir = Path("data")
        self.data_dir.mkdir(exist_ok=True)

        # Data containers for writing
        self.dim_customers = []
        self.dim_buses = []
        self.dim_routes = []
        self.dim_depots = []
        self.dim_dates = []
        self.dim_times = []
        self.fact_trips = []
        self.fact_energy = []
        self.fact_maintenance = []
        self.fact_bookings = []

        # Reference data for relationships
        self.customer_segments = ['frequent', 'occasional', 'new', 'corporate']
        self.bus_types = ['BYD K9', 'Proterra Catalyst', 'Volvo Electric', 'New Flyer XE40']
        self.manufacturers = ['BYD', 'Proterra', 'Volvo', 'New Flyer']
        self.difficulty_levels = ['easy', 'moderate', 'hard']
        self.typical_demands = ['low', 'medium', 'high', 'very_high']
        self.issue_types = ['brake', 'battery', 'motor', 'tire', 'electrical', 'other']
        self.severities = ['low', 'medium', 'high', 'critical']
        self.resolution_statuses = ['pending', 'in_progress', 'resolved', 'escalated']
        self.payment_methods = ['card', 'cash', 'digital_wallet']
        self.booking_statuses = ['confirmed', 'cancelled', 'completed']
        self.trip_statuses = ['completed', 'in_progress', 'cancelled', 'delayed']
        self.energy_statuses = ['charging', 'discharging', 'idle']
        self.churn_risks = ['low', 'medium', 'high']

        # Day of week mapping
        self.days_of_week = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        self.month_names = ['January', 'February', 'March', 'April', 'May', 'June',
                           'July', 'August', 'September', 'October', 'November', 'December']

    def _load_config(self, config_path):
        """Load configuration from file or use defaults."""
        config = {
            "num_customers": 89420,
            "num_buses": 250,
            "num_routes": 60,
            "num_depots": 20,
            "start_date": "2024-01-01",
            "end_date": "2026-12-31",
            "bookings_per_day": 5000,
            "trips_per_bus_daily": 3.5,
            "energy_readings_per_bus_daily": 24,
            "maintenance_events_per_100_buses_annual": 8,
            "seasonality_factors": {
                "peak_summer": 1.4,
                "peak_winter": 1.2,
                "regular": 1.0
            },
            "hourly_demand_patterns": {
                "morning_rush": 3.0,
                "midday": 0.8,
                "evening_rush": 2.5,
                "off_peak": 0.5
            }
        }
        if os.path.exists(config_path):
            import yaml
            with open(config_path, 'r') as f:
                file_config = yaml.safe_load(f)
                config.update(file_config)
        return config

    def generate_all_data(self):
        """Generate all synthetic data for VOLTERRA."""
        print("Generating VOLTERRA synthetic data...")

        # Step 1: Generate dimension tables
        print("1. Generating dimension tables...")
        self._generate_dim_customers()
        self._generate_dim_buses()
        self._generate_dim_routes()
        self._generate_dim_depots()
        self._generate_dim_date()
        self._generate_dim_time()

        # Step 2: Generate fact tables with realistic relationships
        print("2. Generating fact tables...")
        self._generate_fact_trips()
        self._generate_fact_energy()
        self._generate_fact_maintenance()

        # Step 3: Generate fact_bookings (dependent on trips)
        print("3. Generating fact_bookings...")
        self._generate_fact_bookings()

        # Step 4: Create validation dataframes
        print("4. Creating validation dataframes...")
        dataframes = {
            'dim_customer': pd.DataFrame(self.dim_customers),
            'dim_bus': pd.DataFrame(self.dim_buses),
            'dim_route': pd.DataFrame(self.dim_routes),
            'dim_depot': pd.DataFrame(self.dim_depots),
            'dim_date': pd.DataFrame(self.dim_dates),
            'dim_time': pd.DataFrame(self.dim_times),
            'fact_trip': pd.DataFrame(self.fact_trips),
            'fact_energy': pd.DataFrame(self.fact_energy),
            'fact_maintenance': pd.DataFrame(self.fact_maintenance),
            'fact_booking': pd.DataFrame(self.fact_bookings)
        }

        return dataframes

    def _generate_dim_customers(self):
        """Generate dimension customers with realistic lifecycle and behavior."""
        print(f"   Generating {self.config['num_customers']} customers...")

        segment_weights = {'frequent': 0.15, 'occasional': 0.35, 'new': 0.30, 'corporate': 0.20}

        for i in range(self.config['num_customers']):
            registration_date = self._random_date(self.config['start_date'], self.config['end_date'])

            if random.random() < 0.5:
                segment = 'new'
                repeat_flag = False
                lifetime_value = round(random.uniform(50, 200), 2)
            else:
                segment = random.choices(list(segment_weights.keys()), weights=list(segment_weights.values()))[0]
                repeat_flag = random.random() < 0.6
                lifetime_value = round(random.uniform(200, 800), 2)

            if years_registered := (datetime.now() - registration_date).days / 365 > 3 and random.random() < 0.15:
                churn_risk = 'high'
            elif years_registered > 1.5:
                churn_risk = 'medium'
            else:
                churn_risk = 'low'

            total_bookings = int(lifetime_value * random.uniform(0.5, 3.0) / 5.0)

            customer = {
                'customer_id': str(uuid.uuid4()),
                'first_name': self._get_random_name(),
                'last_name': self._get_random_name(),
                'email': f"{self._get_random_name().lower()}.{i:04d}@email.com",
                'customer_segment': segment,
                'registration_date': registration_date.strftime('%Y-%m-%d'),
                'total_bookings': total_bookings,
                'total_spent': round(lifetime_value, 2),
                'lifetime_value': lifetime_value,
                'repeat_customer': repeat_flag,
                'churn_risk': churn_risk,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.dim_customers.append(customer)

    def _generate_dim_buses(self):
        """Generate dimension buses with realistic fleet composition."""
        print(f"   Generating {self.config['num_buses']} buses...")

        bus_statuses = ['active', 'active', 'active', 'maintenance', 'retired']

        for i in range(self.config['num_buses']):
            depot_id = f"depot-{random.randint(1, self.config['num_depots']):03d}"

            bus_type_idx = random.randint(0, len(self.bus_types) - 1)
            bus_type = self.bus_types[bus_type_idx]
            manufacturer = self.manufacturers[bus_type_idx]

            purchase_year = random.randint(2020, 2025)
            purchase_date = f"{purchase_year}-{random.randint(1,12):02d}-{random.randint(1,28):02d}"

            purchase_dt = datetime.strptime(purchase_date, '%Y-%m-%d')
            age_years = (datetime.now() - purchase_dt).days / 365
            current_mileage = round(random.uniform(50000, 150000) * (1 + age_years * 0.15), 2)

            battery_health = max(0, round(100 - (age_years * 0.02 * 100), 2))
            if battery_health < 50 and random.random() < 0.1:
                battery_health = max(0, battery_health - 20)

            status = random.choices(['active', 'maintenance', 'retired'], weights=[0.8, 0.15, 0.05])[0]
            if status == 'retired':
                current_mileage = round(current_mileage * 1.5, 2)
                battery_health = max(0, battery_health - 10)

            bus = {
                'bus_id': str(uuid.uuid4()),
                'bus_code': f"EV-{i+1:03d}",
                'bus_type': bus_type,
                'manufacturer': manufacturer,
                'purchase_date': purchase_date,
                'battery_capacity_kwh': round(random.uniform(200, 550), 2),
                'current_mileage': current_mileage,
                'battery_health': battery_health,
                'status': status,
                'depot_id': depot_id,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.dim_buses.append(bus)

    def _generate_dim_routes(self):
        """Generate dimension routes with realistic characteristics."""
        print(f"   Generating {self.config['num_routes']} routes...")

        route_names = [
            'Downtown Loop', 'Airport Express', 'University Route', 'Medical Center Shuttle',
            'Shopping District', 'Industrial Park Loop', 'Residential Connector', 'Business District',
            'Park Avenue', 'Harbor Route', 'Mountain Road', 'Valley Transit', 'Desert Line',
            'Coastal Route', 'Forest Road', 'Desert Express', 'Lake Shore Line', 'Canyon Trail'
        ]

        origins = ['Central Station', 'Airport', 'University', 'Medical District', 'Downtown', 'Mall']
        destinations = ['Business District', 'Residential', 'Industrial', 'Shopping', 'Suburb', 'Campus']

        for i in range(self.config['num_routes']):
            distance = round(random.uniform(5, 60), 2)
            typical_demand = random.choices(self.typical_demands, weights=[0.2, 0.3, 0.3, 0.2])[0]

            if distance < 10:
                difficulty = 'easy'
            elif distance < 30:
                difficulty = 'moderate'
            else:
                difficulty = random.choices(['moderate', 'hard'], weights=[0.7, 0.3])[0]

            route = {
                'route_id': str(uuid.uuid4()),
                'route_code': f"R-{i+1:03d}",
                'route_name': route_names[i % len(route_names)],
                'origin': random.choice(origins),
                'destination': random.choice(destinations),
                'distance_km': distance,
                'difficulty_level': difficulty,
                'typical_demand': typical_demand,
                'is_active': random.random() < 0.9,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.dim_routes.append(route)

    def _generate_dim_depots(self):
        """Generate dimension depots with charging infrastructure."""
        print(f"   Generating {self.config['num_depots']} depots...")

        depot_names = [
            'Central Depot', 'North Depot', 'South Depot', 'East Depot', 'West Depot',
            'Airport Depot', 'University Depot', 'Medical Depot', 'Industrial Depot', 'Mall Depot',
            'Park Depot', 'Harbor Depot', 'Mountain Depot', 'Desert Depot', 'Lake Depot'
        ]

        for i in range(self.config['num_depots']):
            has_charging = random.random() < 0.8
            charging_ports = random.randint(2, 10) if has_charging else 0
            capacity = random.randint(15, 80)
            current_count = random.randint(0, capacity)

            lat_offset = (i * 7) % 180 / 10000
            lng_offset = (i * 13) % 360 / 10000
            location_lat = round(37.7749 + lat_offset - 0.1, 7)
            location_lng = round(-122.4194 + lng_offset, 7)

            depot = {
                'depot_id': str(uuid.uuid4()),
                'depot_code': f"DEP-{i+1:03d}",
                'depot_name': depot_names[i % len(depot_names)],
                'location_lat': location_lat,
                'location_lng': location_lng,
                'capacity': capacity,
                'current_bus_count': current_count,
                'has_charging': has_charging,
                'charging_ports': charging_ports,
                'operational': random.random() < 0.95,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.dim_depots.append(depot)

    def _generate_dim_date(self):
        """Generate dimension dates for 2+ years of historical data."""
        print("   Generating dimension dates...")

        start_dt = datetime.strptime(self.config['start_date'], '%Y-%m-%d')
        end_dt = datetime.strptime(self.config['end_date'], '%Y-%m-%d')

        current_dt = start_dt
        date_id = int(start_dt.strftime('%Y%m%d'))

        while current_dt <= end_dt:
            is_peak_hour = current_dt.month in [6, 7, 8]

            month = current_dt.month
            if month in [12, 1, 2]:
                season = 'winter'
            elif month in [3, 4, 5]:
                season = 'spring'
            elif month in [6, 7, 8]:
                season = 'summer'
            else:
                season = 'autumn'

            day_idx = current_dt.weekday()
            day_name = self.days_of_week[day_idx]
            is_weekend = day_idx >= 5

            week_of_year = current_dt.isocalendar()[1]
            quarter = (month - 1) // 3 + 1

            is_holiday = current_dt.day == 1 and month == 1

            date_record = {
                'date_id': date_id,
                'full_date': current_dt.strftime('%Y-%m-%d'),
                'day_of_week': day_name,
                'day_of_week_num': day_idx + 1,
                'week_of_year': week_of_year,
                'month': month,
                'month_name': self.month_names[month - 1],
                'quarter': quarter,
                'year': current_dt.year,
                'is_weekend': is_weekend,
                'is_peak_hour': is_peak_hour,
                'season': season,
                'holiday_flag': is_holiday,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.dim_dates.append(date_record)

            current_dt += timedelta(days=1)
            date_id += 1

            if date_id > 20260931:
                break

    def _generate_dim_time(self):
        """Generate dimension times for all 24 hours of day."""
        print("   Generating dimension times...")

        for hour in range(24):
            for minute in [0, 30]:
                time_id = hour * 100 + minute
                hour_24 = hour if hour != 0 else 24

                if 7 <= hour_24 <= 9:
                    period = 'morning_rush'
                    is_peak = True
                elif 10 <= hour_24 <= 16:
                    period = 'midday'
                    is_peak = False
                elif 17 <= hour_24 <= 20:
                    period = 'evening_rush'
                    is_peak = True
                else:
                    period = 'off_peak'
                    is_peak = False

                time_record = {
                    'time_id': time_id,
                    'hour': hour_24,
                    'minute': minute,
                    'period': period,
                    'is_peak': is_peak,
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }

                self.dim_times.append(time_record)

    def _generate_fact_trips(self):
        """Generate fact_trips with realistic patterns."""
        print(f"   Generating fact_trips...")

        buses_df = pd.DataFrame(self.dim_buses)
        routes_df = pd.DataFrame(self.dim_routes)
        dates_df = pd.DataFrame(self.dim_dates)
        times_df = pd.DataFrame(self.dim_times)

        total_trips_target = int(self.config['num_buses'] * self.config['trips_per_bus_daily'] *
                                len(self.dim_dates) / 365)

        for trip_num in range(total_trips_target):
            bus_id = random.choices(buses_df['bus_id'].tolist(),
                                   weights=buses_df['current_mileage'].tolist(),
                                   k=1)[0]

            bus = next((b for b in self.dim_buses if b['bus_id'] == bus_id), None)
            if bus:
                possible_routes = self.dim_routes
                route_id = random.choice(possible_routes['route_id'].tolist()) if len(possible_routes) > 0 else random.choice(routes_df['route_id'].tolist())
            else:
                route_id = random.choice(routes_df['route_id'].tolist())

            season_weights = {'summer': 1.4, 'winter': 1.2, 'spring': 1.0, 'autumn': 1.1}
            date_date = random.choices(self.dim_dates, weights=season_weights, k=1)[0]

            time_record = random.choice(self.dim_times)

            route = next((r for r in self.dim_routes if r['route_id'] == route_id), None)
            distance = route['distance_km'] if route else round(random.uniform(5, 60), 2)

            base_passengers = random.randint(15, 60)
            if time_record['period'] == 'morning_rush':
                passenger_multiplier = 2.5
            elif time_record['period'] == 'evening_rush':
                passenger_multiplier = 1.8
            elif time_record['period'] == 'midday':
                passenger_multiplier = 0.7
            else:
                passenger_multiplier = 0.4

            passengers = int(base_passengers * passenger_multiplier *
                           date_date['is_peak_hour'] + 10)

            occupancy_rate = min(100, round((passengers / distance) * 10, 2))

            base_minutes = int(distance * 2.5)
            traffic_multiplier = 1.5 if time_record['period'] in ['morning_rush', 'evening_rush'] else 1.0
            duration_minutes = int(base_minutes * traffic_multiplier)

            revenue = round(passengers * 3.50, 2)

            energy_per_km = round(random.uniform(1.0, 3.0), 2)
            fuel_energy_kwh = round(distance * energy_per_km, 2)

            status_weights = [0.85, 0.1, 0.03, 0.02]
            status = random.choices(['completed', 'in_progress', 'cancelled', 'delayed'], weights=status_weights)[0]

            delay_minutes = 0
            if status == 'delayed':
                delay_minutes = int(random.uniform(5, 60))

            trip = {
                'trip_id': str(uuid.uuid4()),
                'route_id': route_id,
                'bus_id': bus_id,
                'depot_id': next((b for b in self.dim_buses if b['bus_id'] == bus_id), None)['depot_id'],
                'date_id': date_date['date_id'],
                'time_id': time_record['time_id'],
                'distance_km': distance,
                'duration_minutes': duration_minutes,
                'passengers_count': passengers,
                'occupancy_rate': occupancy_rate,
                'status': status,
                'delay_minutes': delay_minutes,
                'revenue': revenue,
                'fuel_energy_kwh': fuel_energy_kwh,
                'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }

            self.fact_trips.append(trip)

    def _generate_fact_energy(self):
        """Generate fact_energy with realistic charging patterns."""
        print(f"   Generating fact_energy...")

        completed_trips = [t for t in self.fact_trips if t['status'] == 'completed']

        for trip in completed_trips:
            num_readings = random.randint(1, 3)

            base_energy_per_km = random.uniform(1.2, 2.8)

            bus = next((b for b in self.dim_buses if b['bus_id'] == trip['bus_id']), None)
            if bus:
                battery_health_factor = bus['battery_health'] / 100.0
                energy_efficiency_factor = 1.0 + (1.0 - battery_health_factor) * 0.3
                base_energy_per_km *= energy_efficiency_factor

            for reading_num in range(num_readings):
                charging_status = random.choices(['discharging', 'charging'], weights=[0.85, 0.15])[0]

                if charging_status == 'charging':
                    kwh_consumed = round(random.uniform(50, 200), 2)
                    battery_level_before = round(random.uniform(20, 60), 2)
                    battery_level_after = round(min(100, battery_level_before + kwh_consumed / 10), 2)
                else:
                    energy_per_km = round(random.uniform(base_energy_per_km * 0.8,
                                                        base_energy_per_km * 1.5), 2)
                    kwh_consumed = round(trip['distance_km'] * energy_per_km, 2)

                    bus = next((b for b in self.dim_buses if b['bus_id'] == trip['bus_id']), None)
                    if bus:
                        current_battery = bus['battery_health']
                        discharge_amount = min(30, kwh_consumed / 10)
                        battery_level_before = round(random.uniform(current_battery, 100), 2)
                        battery_level_after = round(max(20, battery_level_before - discharge_amount), 2)
                    else:
                        battery_level_before = round(random.uniform(30, 80), 2)
                        battery_level_after = round(max(20, battery_level_before - kwh_consumed / 10), 2)

                energy_per_km = round(kwh_consumed / trip['distance_km'], 2) if trip['distance_km'] > 0 else 0

                station_id = None
                if charging_status == 'charging':
                    station_id = f"CS-{random.randint(1, 50):03d}"

                energy_record = {
                    'energy_id': str(uuid.uuid4()),
                    'trip_id': trip['trip_id'],
                    'bus_id': trip['bus_id'],
                    'date_id': trip['date_id'],
                    'time_id': trip['time_id'],
                    'charging_session_id': str(uuid.uuid4()) if charging_status == 'charging' else None,
                    'kwh_consumed': kwh_consumed,
                    'energy_per_km': energy_per_km,
                    'charging_status': charging_status,
                    'battery_level_before': battery_level_before,
                    'battery_level_after': battery_level_after,
                    'station_id': station_id,
                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                }

                self.fact_energy.append(energy_record)

    def _generate_fact_maintenance(self):
        """Generate fact_maintenance with realistic patterns."""
        print(f"   Generating fact_maintenance...")

        buses_df = pd.DataFrame(self.dim_buses)

        for bus in buses_df.to_dict('records'):
            num_maintenance = int(np.random.binomial(1, 0.15))

            if num_maintenance > 0:
                num_events = random.randint(1, 3)

                for event_num in range(num_events):
                    event_date = datetime.strptime(bus['purchase_date'], '%Y-%m-%d') + \
                               timedelta(days=random.randint(0, 365))

                    date_record = next((d for d in self.dim_dates
                                      if d['full_date'] == event_date.strftime('%Y-%m-%d')), None)
                    if not date_record:
                        continue

                    issue_types = random.choices(self.issue_types, weights=[0.3, 0.25, 0.2, 0.15, 0.05, 0.05])[0]

                    if bus['battery_health'] < 60 and issue_types == 'battery':
                        severity = 'critical'
                    elif bus['current_mileage'] > 150000 and issue_types == 'brake':
                        severity = 'high'
                    else:
                        severity = random.choices(self.severities, weights=[0.4, 0.3, 0.2, 0.1])[0]

                    cost_map = {'low': (100, 500), 'medium': (500, 2000),
                               'high': (2000, 10000), 'critical': (10000, 50000)}
                    min_cost, max_cost = cost_map[severity]
                    cost = round(random.uniform(min_cost, max_cost), 2)

                    if severity == 'low':
                        hours_downtime = random.randint(2, 4)
                    elif severity == 'medium':
                        hours_downtime = random.randint(8, 16)
                    elif severity == 'high':
                        hours_downtime = random.randint(24, 48)
                    else:
                        hours_downtime = random.randint(72, 96)

                    if severity in ['critical', 'high']:
                        resolution_status = 'resolved'
                    elif severity == 'medium':
                        resolution_status = random.choices(['resolved', 'in_progress'], weights=[0.7, 0.3])[0]
                    else:
                        resolution_status = random.choices(['resolved', 'pending'], weights=[0.8, 0.2])[0]

                    if resolution_status in ['resolved', 'in_progress']:
                        resolved_days = int(random.uniform(1, 30 if resolution_status == 'resolved' else 7))
                        resolved_at = (event_date + timedelta(days=resolved_days)).strftime('%Y-%m-%d')
                    else:
                        resolved_at = None

                    maintenance_record = {
                        'maintenance_id': str(uuid.uuid4()),
                        'bus_id': bus['bus_id'],
                        'date_id': date_record['date_id'],
                        'issue_type': issue_types,
                        'severity': severity,
                        'description': f"{severity.title()} {issue_types.replace('_', ' ')} maintenance issue",
                        'cost': cost,
                        'hours_downtime': hours_downtime,
                        'resolved_at': resolved_at,
                        'resolution_status': resolution_status,
                        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }

                    self.fact_maintenance.append(maintenance_record)

    def _get_random_name(self):
        """Generate a random name for testing."""
        first_names = ['James', 'Mary', 'John', 'Patricia', 'Robert', 'Jennifer', 'Michael', 'Linda',
                       'William', 'Elizabeth', 'David', 'Barbara', 'Richard', 'Susan', 'Joseph', 'Jessica',
                       'Thomas', 'Sarah', 'Charles', 'Karen', 'Daniel', 'Nancy', 'Matthew', 'Lisa']
        last_names = ['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis',
                      'Rodriguez', 'Martinez', 'Hernandez', 'Lopez', 'Gonzalez', 'Wilson', 'Anderson',
                      'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin', 'Lee', 'Perez', 'Thompson']

        return f"{random.choice(first_names)} {random.choice(last_names)}"

    def _random_date(self, start_date, end_date):
        """Generate a random date within the range."""
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        days_between = (end - start).days
        random_days = random.randint(0, days_between)
        return start + timedelta(days=random_days)

    def generate_all_data_to_csv(self):
        """Generate all synthetic data and write to CSV files."""
        print("=" * 60)
        print("VOLTERRA SYNTHETIC DATA GENERATOR")
        print("=" * 60)
        print(f"Target: {self.config['num_customers']:,} customers, {self.config['num_buses']} buses")
        print(f"Date range: {self.config['start_date']} to {self.config['end_date']}")
        print()

        dataframes = self.generate_all_data()
        self.write_to_files(dataframes)

        print()
        print("=" * 60)
        print("GENERATION COMPLETE")
        print("=" * 60)
        print(f"Data saved to: {self.data_dir}")

    def write_to_files(self, dataframes):
        """Write generated data to CSV files for database loading."""
        print("Writing data to CSV files...")

        for table_name, df in dataframes.items():
            output_path = self.data_dir / f"{table_name}.csv"
            df.to_csv(output_path, index=False)
            print(f"   Saved {len(df)} rows to {output_path}")

        summary = {
            'generation_timestamp': datetime.now().isoformat(),
            'config': self.config,
            'record_counts': {
                'dim_customer': len(dataframes['dim_customer']),
                'dim_bus': len(dataframes['dim_bus']),
                'dim_route': len(dataframes['dim_route']),
                'dim_depot': len(dataframes['dim_depot']),
                'dim_date': len(dataframes['dim_date']),
                'dim_time': len(dataframes['dim_time']),
                'fact_trip': len(dataframes['fact_trip']),
                'fact_energy': len(dataframes['fact_energy']),
                'fact_maintenance': len(dataframes['fact_maintenance']),
                'fact_booking': len(dataframes['fact_booking'])
            },
            'total_records': sum([
                len(dataframes['dim_customer']),
                len(dataframes['dim_bus']),
                len(dataframes['dim_route']),
                len(dataframes['dim_depot']),
                len(dataframes['dim_date']),
                len(dataframes['dim_time']),
                len(dataframes['fact_trip']),
                len(dataframes['fact_energy']),
                len(dataframes['fact_maintenance']),
                len(dataframes['fact_booking'])
            ])
        }

        with open(self.data_dir / 'generation_summary.json', 'w') as f:
            json.dump(summary, f, indent=2)

        print(f"   Generated summary: {summary['total_records']:,} total records")