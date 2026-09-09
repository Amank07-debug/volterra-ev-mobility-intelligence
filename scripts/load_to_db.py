#!/usr/bin/env python3
"""
VOLTERRA Data Loading Script

Loads synthetic data from CSV files into PostgreSQL database.
Handles schema creation, data loading, and verification.
"""

import os
import sys
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from pathlib import Path
import json
from datetime import datetime
import argparse


class DataLoader:
    def __init__(self, db_config: dict, data_dir: str = "data"):
        self.db_config = db_config
        self.data_dir = Path(data_dir)
        self.conn = None
        self.cursor = None

        # Define table loading order (respecting foreign keys)
        self.load_order = [
            'dim_customer',
            'dim_bus',
            'dim_route',
            'dim_depot',
            'dim_date',
            'dim_time',
            'fact_trip',
            'fact_energy',
            'fact_maintenance',
            'fact_booking'
        ]

        # Define column mappings for CSV to DB
        self.column_mappings = {
            'dim_customer': [
                'customer_id', 'first_name', 'last_name', 'email', 'customer_segment',
                'registration_date', 'total_bookings', 'total_spent', 'lifetime_value',
                'repeat_customer', 'churn_risk', 'created_at', 'updated_at'
            ],
            'dim_bus': [
                'bus_id', 'bus_code', 'bus_type', 'manufacturer', 'purchase_date',
                'battery_capacity_kwh', 'current_mileage', 'battery_health', 'status',
                'depot_id', 'created_at', 'updated_at'
            ],
            'dim_route': [
                'route_id', 'route_code', 'route_name', 'origin', 'destination',
                'distance_km', 'difficulty_level', 'typical_demand', 'is_active',
                'created_at'
            ],
            'dim_depot': [
                'depot_id', 'depot_code', 'depot_name', 'location_lat', 'location_lng',
                'capacity', 'current_bus_count', 'has_charging', 'charging_ports',
                'operational', 'created_at'
            ],
            'dim_date': [
                'date_id', 'full_date', 'day_of_week', 'day_of_week_num', 'week_of_year',
                'month', 'month_name', 'quarter', 'year', 'is_weekend', 'is_peak_hour',
                'season', 'holiday_flag', 'created_at'
            ],
            'dim_time': [
                'time_id', 'hour', 'minute', 'period', 'is_peak', 'created_at'
            ],
            'fact_trip': [
                'trip_id', 'route_id', 'bus_id', 'depot_id', 'date_id', 'time_id',
                'distance_km', 'duration_minutes', 'passengers_count', 'occupancy_rate',
                'status', 'delay_minutes', 'revenue', 'fuel_energy_kwh', 'created_at'
            ],
            'fact_energy': [
                'energy_id', 'trip_id', 'bus_id', 'date_id', 'time_id',
                'charging_session_id', 'kwh_consumed', 'energy_per_km', 'charging_status',
                'battery_level_before', 'battery_level_after', 'station_id', 'created_at'
            ],
            'fact_maintenance': [
                'maintenance_id', 'bus_id', 'date_id', 'issue_type', 'severity',
                'description', 'cost', 'hours_downtime', 'resolved_at', 'resolution_status',
                'created_at'
            ],
            'fact_booking': [
                'booking_id', 'trip_id', 'customer_id', 'bus_id', 'route_id',
                'depot_id', 'date_id', 'time_id', 'booking_value', 'booking_status',
                'booking_timestamp', 'seats_booked', 'payment_method', 'created_at'
            ]
        }

    def connect(self):
        """Establish database connection."""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            print(f"Connected to database: {self.db_config['database']}")
            return True
        except Exception as e:
            print(f"Failed to connect to database: {e}")
            return False

    def disconnect(self):
        """Close database connection."""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        print("Database connection closed")

    def execute_sql_file(self, sql_file_path: str):
        """Execute SQL file (for schema creation)."""
        try:
            with open(sql_file_path, 'r') as f:
                sql_content = f.read()

            self.cursor.execute(sql_content)
            self.conn.commit()
            print(f"Executed SQL file: {sql_file_path}")
            return True
        except Exception as e:
            print(f"Failed to execute SQL file {sql_file_path}: {e}")
            self.conn.rollback()
            return False

    def load_table_from_csv(self, table_name: str):
        """Load a single table from CSV file."""
        csv_path = self.data_dir / f"{table_name}.csv"

        if not csv_path.exists():
            print(f"Warning: CSV file not found: {csv_path}")
            return False

        try:
            # Read CSV
            df = pd.read_csv(csv_path)

            if df.empty:
                print(f"Warning: Empty dataframe for {table_name}")
                return True

            # Get column order
            columns = self.column_mappings.get(table_name, list(df.columns))

            # Ensure we only use columns that exist in the dataframe
            available_columns = [col for col in columns if col in df.columns]
            df = df[available_columns]

            # Prepare data for insertion
            tuples = [tuple(x) for x in df.to_numpy()]

            # Create INSERT statement
            cols_str = ', '.join(available_columns)
            query = f"INSERT INTO {table_name} ({cols_str}) VALUES %s"

            # Execute batch insert
            execute_values(self.cursor, query, tuples)
            self.conn.commit()

            print(f"Loaded {len(tuples)} rows into {table_name}")
            return True

        except Exception as e:
            print(f"Failed to load table {table_name}: {e}")
            self.conn.rollback()
            return False

    def load_all_data(self, schema_file: str = None):
        """Load all data in correct order."""
        print("=" * 60)
        print("VOLTERRA DATA LOADER")
        print("=" * 60)

        # Execute schema file if provided
        if schema_file:
            if not self.execute_sql_file(schema_file):
                return False

        # Load tables in order
        success = True
        for table_name in self.load_order:
            print(f"\nLoading {table_name}...")
            if not self.load_table_from_csv(table_name):
                success = False
                break

        if success:
            print("\n" + "=" * 60)
            print("DATA LOADING COMPLETE")
            print("=" * 60)
            self.verify_load()
        else:
            print("\n" + "=" * 60)
            print("DATA LOADING FAILED")
            print("=" * 60)

        return success

    def verify_load(self):
        """Verify that data was loaded correctly."""
        print("\nVerifying data load...")

        verification_queries = [
            ("Customers", "SELECT COUNT(*) FROM dim_customer"),
            ("Buses", "SELECT COUNT(*) FROM dim_bus"),
            ("Routes", "SELECT COUNT(*) FROM dim_route"),
            ("Depots", "SELECT COUNT(*) FROM dim_depot"),
            ("Dates", "SELECT COUNT(*) FROM dim_date"),
            ("Times", "SELECT COUNT(*) FROM dim_time"),
            ("Trips", "SELECT COUNT(*) FROM fact_trip"),
            ("Energy Records", "SELECT COUNT(*) FROM fact_energy"),
            ("Maintenance Events", "SELECT COUNT(*) FROM fact_maintenance"),
            ("Bookings", "SELECT COUNT(*) FROM fact_booking")
        ]

        total_records = 0
        for label, query in verification_queries:
            try:
                self.cursor.execute(query)
                count = self.cursor.fetchone()[0]
                total_records += count
                print(f"  {label}: {count:,} rows")
            except Exception as e:
                print(f"  {label}: Error - {e}")

        print(f"\nTotal records loaded: {total_records:,}")

        # Check referential integrity
        print("\nChecking referential integrity...")
        integrity_checks = [
            ("fact_trip -> dim_bus", "SELECT COUNT(*) FROM fact_trip ft LEFT JOIN dim_bus b ON ft.bus_id = b.bus_id WHERE b.bus_id IS NULL"),
            ("fact_trip -> dim_route", "SELECT COUNT(*) FROM fact_trip ft LEFT JOIN dim_route r ON ft.route_id = r.route_id WHERE r.route_id IS NULL"),
            ("fact_booking -> dim_customer", "SELECT COUNT(*) FROM fact_booking fb LEFT JOIN dim_customer c ON fb.customer_id = c.customer_id WHERE c.customer_id IS NULL"),
            ("fact_energy -> fact_trip", "SELECT COUNT(*) FROM fact_energy fe LEFT JOIN fact_trip ft ON fe.trip_id = ft.trip_id WHERE ft.trip_id IS NULL"),
        ]

        for label, query in integrity_checks:
            try:
                self.cursor.execute(query)
                orphaned = self.cursor.fetchone()[0]
                if orphaned == 0:
                    print(f"  {label}: OK (no orphaned records)")
                else:
                    print(f"  {label}: WARNING - {orphaned} orphaned records")
            except Exception as e:
                print(f"  {label}: Error - {e}")

    def get_load_summary(self):
        """Get summary of loaded data."""
        summary = {}
        for table_name in self.load_order:
            try:
                self.cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = self.cursor.fetchone()[0]
                summary[table_name] = count
            except Exception:
                summary[table_name] = 0
        return summary


def main():
    parser = argparse.ArgumentParser(description='Load VOLTERRA synthetic data into PostgreSQL')
    parser.add_argument('--host', default='localhost', help='Database host')
    parser.add_argument('--port', type=int, default=5432, help='Database port')
    parser.add_argument('--database', default='volterra', help='Database name')
    parser.add_argument('--user', default='postgres', help='Database user')
    parser.add_argument('--password', default='postgres', help='Database password')
    parser.add_argument('--data-dir', default='data', help='Directory containing CSV files')
    parser.add_argument('--schema-file', default='scripts/schema.sql', help='SQL schema file to execute')
    parser.add_argument('--load-only', action='store_true', help='Skip schema execution, only load data')

    args = parser.parse_args()

    db_config = {
        'host': args.host,
        'port': args.port,
        'database': args.database,
        'user': args.user,
        'password': args.password
    }

    loader = DataLoader(db_config, args.data_dir)

    try:
        if not loader.connect():
            sys.exit(1)

        success = loader.load_all_data(
            schema_file=None if args.load_only else args.schema_file
        )

        if success:
            print("\n🎉 Data loading completed successfully!")
            sys.exit(0)
        else:
            print("\n❌ Data loading failed!")
            sys.exit(1)

    finally:
        loader.disconnect()


if __name__ == "__main__":
    main()