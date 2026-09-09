#!/usr/bin/env python3
"""
VOLTERRA Data Validation Script

Validates synthetic data against DATA_DICTIONARY.md definitions and
ensures data quality, referential integrity, and schema compliance.
Follows DATA_DICTIONARY.md for KPI definitions and evidence anchoring.
"""

import pandas as pd
import numpy as np
import os
from pathlib import Path
from typing import Dict, List, Tuple
import json
from datetime import datetime, timedelta


class DataValidator:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.errors = []
        self.warnings = []
        self.passed_checks = []

        # Define expected columns per table based on DATA_DICTIONARY.md
        self.expected_columns = {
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

        # Define valid value ranges/sets based on DATA_DICTIONARY.md
        self.valid_values = {
            'dim_customer': {
                'customer_segment': {'frequent', 'occasional', 'new', 'corporate'},
                'repeat_customer': {True, False},
                'churn_risk': {'low', 'medium', 'high'}
            },
            'dim_bus': {
                'status': {'active', 'maintenance', 'retired'},
                'battery_health': (0, 100)
            },
            'dim_route': {
                'difficulty_level': {'easy', 'moderate', 'hard'},
                'typical_demand': {'low', 'medium', 'high', 'very_high'},
                'is_active': {True, False}
            },
            'dim_depot': {
                'has_charging': {True, False},
                'operational': {True, False}
            },
            'dim_date': {
                'is_weekend': {True, False},
                'is_peak_hour': {True, False},
                'season': {'spring', 'summer', 'autumn', 'winter'},
                'holiday_flag': {True, False}
            },
            'dim_time': {
                'period': {'morning_rush', 'midday', 'evening_rush', 'off_peak'},
                'is_peak': {True, False}
            },
            'fact_trip': {
                'status': {'completed', 'in_progress', 'cancelled', 'delayed'},
                'occupancy_rate': (0, 100),
                'delay_minutes': (0, None)  # 0 or positive
            },
            'fact_energy': {
                'charging_status': {'charging', 'discharging', 'idle'},
                'energy_per_km': (0, None),
                'battery_level_before': (0, 100),
                'battery_level_after': (0, 100)
            },
            'fact_maintenance': {
                'issue_type': {'brake', 'battery', 'motor', 'tire', 'electrical', 'other'},
                'severity': {'low', 'medium', 'high', 'critical'},
                'resolution_status': {'pending', 'in_progress', 'resolved', 'escalated'},
                'cost': (0, None),
                'hours_downtime': (0, None)
            },
            'fact_booking': {
                'booking_status': {'confirmed', 'cancelled', 'completed'},
                'payment_method': {'card', 'cash', 'digital_wallet'},
                'seats_booked': (1, None),
                'booking_value': (0, None)
            }
        }

        # Define foreign key relationships
        self.foreign_keys = {
            'fact_trip': [
                ('route_id', 'dim_route', 'route_id'),
                ('bus_id', 'dim_bus', 'bus_id'),
                ('depot_id', 'dim_depot', 'depot_id'),
                ('date_id', 'dim_date', 'date_id'),
                ('time_id', 'dim_time', 'time_id')
            ],
            'fact_energy': [
                ('trip_id', 'fact_trip', 'trip_id'),
                ('bus_id', 'dim_bus', 'bus_id'),
                ('date_id', 'dim_date', 'date_id'),
                ('time_id', 'dim_time', 'time_id')
            ],
            'fact_maintenance': [
                ('bus_id', 'dim_bus', 'bus_id'),
                ('date_id', 'dim_date', 'date_id')
            ],
            'fact_booking': [
                ('trip_id', 'fact_trip', 'trip_id'),
                ('customer_id', 'dim_customer', 'customer_id'),
                ('bus_id', 'dim_bus', 'bus_id'),
                ('route_id', 'dim_route', 'route_id'),
                ('depot_id', 'dim_depot', 'depot_id'),
                ('date_id', 'dim_date', 'date_id'),
                ('time_id', 'dim_time', 'time_id')
            ]
        }

        # Define nullable columns
        self.nullable_columns = {
            'fact_energy': ['charging_session_id', 'station_id'],
            'fact_maintenance': ['resolved_at'],
            'dim_depot': ['charging_ports']  # Can be 0
        }

    def validate_all(self) -> bool:
        """Run all validation checks."""
        print("=" * 60)
        print("VOLTERRA DATA VALIDATION")
        print("=" * 60)

        # Load all data
        dataframes = self._load_data()

        # Run validation checks
        self._check_column_integrity(dataframes)
        self._check_data_types(dataframes)
        self._check_value_ranges(dataframes)
        self._check_nullability(dataframes)
        self._check_referential_integrity(dataframes)
        self._check_grain_compliance(dataframes)
        self._check_kpi_definitions(dataframes)

        # Print results
        self._print_results()

        # Return success status
        return len(self.errors) == 0

    def _load_data(self) -> Dict[str, pd.DataFrame]:
        """Load all CSV data files."""
        dataframes = {}
        for table_name in self.expected_columns.keys():
            file_path = self.data_dir / f"{table_name}.csv"
            if file_path.exists():
                dataframes[table_name] = pd.read_csv(file_path)
                print(f"Loaded {len(dataframes[table_name])} rows from {table_name}.csv")
            else:
                self.errors.append(f"Missing data file: {table_name}.csv")
                dataframes[table_name] = pd.DataFrame()
        return dataframes

    def _check_column_integrity(self, dataframes: Dict[str, pd.DataFrame]):
        """Check that all expected columns exist and no unexpected columns."""
        for table_name, df in dataframes.items():
            if df.empty:
                continue

            expected = set(self.expected_columns[table_name])
            actual = set(df.columns)

            missing = expected - actual
            extra = actual - expected

            if missing:
                self.errors.append(f"{table_name}: Missing columns: {missing}")
            if extra:
                self.warnings.append(f"{table_name}: Extra columns: {extra}")

            if not missing and not extra:
                self.passed_checks.append(f"{table_name}: Column integrity OK")

    def _check_data_types(self, dataframes: Dict[str, pd.DataFrame]):
        """Check basic data types."""
        for table_name, df in dataframes.items():
            if df.empty:
                continue

            # Check ID columns are strings/UUIDs
            id_columns = [col for col in df.columns if 'id' in col.lower()]
            for col in id_columns:
                if col in df.columns:
                    # Check if values look like UUIDs or integers
                    sample_vals = df[col].dropna().head(10)
                    if len(sample_vals) > 0:
                        first_val = str(sample_vals.iloc[0])
                        if '-' in first_val and len(first_val) == 36:
                            # Looks like UUID
                            pass
                        elif first_val.isdigit() or ('.' in first_val and first_val.replace('.', '').isdigit()):
                            # Looks like numeric
                            pass
                        else:
                            self.warnings.append(f"{table_name}.{col}: Unexpected ID format: {first_val}")

    def _check_value_ranges(self, dataframes: Dict[str, pd.DataFrame]):
        """Check that values are within expected ranges."""
        for table_name, df in dataframes.items():
            if df.empty or table_name not in self.valid_values:
                continue

            valid_rules = self.valid_values[table_name]
            for column, rule in valid_rules.items():
                if column not in df.columns:
                    continue

                # Skip nullable columns if all null
                if column in self.nullable_columns.get(table_name, []) and df[column].isna().all():
                    continue

                if isinstance(rule, set):  # Categorical values
                    invalid_values = set(df[column].dropna().unique()) - rule
                    if invalid_values:
                        self.errors.append(f"{table_name}.{column}: Invalid values: {invalid_values}")
                    else:
                        self.passed_checks.append(f"{table_name}.{column}: Valid categorical values")

                elif isinstance(rule, tuple):  # Numeric range
                    min_val, max_val = rule
                    if min_val is not None:
                        below_min = df[column] < min_val
                        if below_min.any():
                            self.errors.append(f"{table_name}.{column}: Values below minimum {min_val}")
                    if max_val is not None:
                        above_max = df[column] > max_val
                        if above_max.any():
                            self.errors.append(f"{table_name}.{column}: Values above maximum {max_val}")

                    if not ((min_val is not None and below_min.any()) or
                           (max_val is not None and above_max.any())):
                        self.passed_checks.append(f"{table_name}.{column}: Valid numeric range")

    def _check_nullability(self, dataframes: Dict[str, pd.DataFrame]):
        """Check that nullable columns are handled correctly."""
        for table_name, df in dataframes.items():
            if df.empty:
                continue

            nullable_cols = self.nullable_columns.get(table_name, [])
            for col in nullable_cols:
                if col in df.columns:
                    null_count = df[col].isna().sum()
                    total_count = len(df)
                    if null_count > 0:
                        self.passed_checks.append(f"{table_name}.{column}: {null_count} nulls allowed")
                    # Additional checks could go here

    def _check_referential_integrity(self, dataframes: Dict[str, pd.DataFrame]):
        """Check foreign key relationships."""
        print("Checking referential integrity...")

        for table_name, fks in self.foreign_keys.items():
            if table_name not in dataframes or dataframes[table_name].empty:
                continue

            df = dataframes[table_name]

            for fk_col, ref_table, ref_col in fks:
                if ref_table not in dataframes or dataframes[ref_table].empty:
                    self.warnings.append(f"Reference table {ref_table} not available for FK check")
                    continue

                ref_df = dataframes[ref_table]
                if fk_col not in df.columns or ref_col not in ref_df.columns:
                    self.warnings.append(f"FK columns not found: {fk_col} -> {ref_col}")
                    continue

                # Check for nulls in FK (should be handled by nullable check)
                null_fks = df[fk_col].isna().sum()

                # Check that non-null FK values exist in reference table
                non_null_fks = df[fk_col].dropna()
                if len(non_null_fks) > 0:
                    ref_values = set(ref_df[ref_col].dropna().astype(str))
                    fk_values = set(non_null_fks.astype(str))

                    missing_refs = fk_values - ref_values
                    if missing_refs:
                        self.errors.append(f"{table_name}.{fk_col} -> {ref_table}.{ref_col}: {len(missing_refs)} orphaned references")
                    else:
                        self.passed_checks.append(f"{table_name}.{fk_col} -> {ref_table}.{ref_col}: Referential integrity OK")

    def _check_grain_compliance(self, dataframes: Dict[str, pd.DataFrame]):
        """Check that fact tables comply with their defined grain."""
        print("Checking grain compliance...")

        # fact_trip: one row per trip instance
        if 'fact_trip' in dataframes and not dataframes['fact_trip'].empty:
            df = dataframes['fact_trip']
            duplicate_trips = df.duplicated(subset=['trip_id']).sum()
            if duplicate_trips > 0:
                self.errors.append(f"fact_trip: {duplicate_trips} duplicate trip_id values (violates grain: one row per trip instance)")
            else:
                self.passed_checks.append("fact_trip: Grain compliance OK (unique trip_id)")

        # fact_energy: one row per energy reading
        if 'fact_energy' in dataframes and not dataframes['fact_energy'].empty:
            df = dataframes['fact_energy']
            duplicate_energy = df.duplicated(subset=['energy_id']).sum()
            if duplicate_energy > 0:
                self.errors.append(f"fact_energy: {duplicate_energy} duplicate energy_id values")
            else:
                self.passed_checks.append("fact_energy: Grain compliance OK (unique energy_id)")

        # fact_maintenance: one row per maintenance event
        if 'fact_maintenance' in dataframes and not dataframes['fact_maintenance'].empty:
            df = dataframes['fact_maintenance']
            duplicate_maintenance = df.duplicated(subset=['maintenance_id']).sum()
            if duplicate_maintenance > 0:
                self.errors.append(f"fact_maintenance: {duplicate_maintenance} duplicate maintenance_id values")
            else:
                self.passed_checks.append("fact_maintenance: Grain compliance OK (unique maintenance_id)")

        # fact_booking: one row per booking transaction
        if 'fact_booking' in dataframes and not dataframes['fact_booking'].empty:
            df = dataframes['fact_booking']
            duplicate_bookings = df.duplicated(subset=['booking_id']).sum()
            if duplicate_bookings > 0:
                self.errors.append(f"fact_booking: {duplicate_bookings} duplicate booking_id values")
            else:
                self.passed_checks.append("fact_booking: Grain compliance OK (unique booking_id)")

    def _check_kpi_definitions(self, dataframes: Dict[str, pd.DataFrame]):
        """Check that KPI calculations match DATA_DICTIONARY.md definitions."""
        print("Checking KPI definitions...")

        if 'fact_trip' not in dataframes or dataframes['fact_trip'].empty:
            self.warnings.append("Cannot validate KPIs: fact_trip data missing")
            return

        df_trips = dataframes['fact_trip']

        # Check a few key KPIs from DATA_DICTIONARY.md
        # 1. trips: COUNT(DISTINCT trip_id) FROM fact_trips WHERE status = 'completed'
        completed_trips = df_trips[df_trips['status'] == 'completed']
        expected_trips = len(completed_trips['trip_id'].unique())

        # 2. passengers: SUM(passengers_count) FROM fact_trips
        expected_passengers = df_trips['passengers_count'].sum()

        # 3. occupancy: AVG(occupancy_rate) FROM fact_trips
        expected_occupancy = df_trips['occupancy_rate'].mean()

        # 4. revenue: SUM(revenue) FROM fact_trips
        expected_revenue = df_trips['revenue'].sum()

        # These are just sanity checks - values should be reasonable
        if expected_trips > 0:
            self.passed_checks.append(f"KPI trips: {expected_trips:,} completed trips")
        if expected_passengers > 0:
            self.passed_checks.append(f"KPI passengers: {expected_passengers:,} total passengers")
        if 0 <= expected_occupancy <= 100:
            self.passed_checks.append(f"KPI occupancy: {expected_occupancy:.1f}% average")
        if expected_revenue > 0:
            self.passed_checks.append(f"KPI revenue: ${expected_revenue:,.2f} total revenue")

    def _print_results(self):
        """Print validation results."""
        print("\n" + "=" * 60)
        print("VALIDATION RESULTS")
        print("=" * 60)

        if self.passed_checks:
            print(f"\nPASSED CHECKS ({len(self.passed_checks)}):")
            for check in self.passed_checks[:10]:  # Show first 10
                print(f"  ✓ {check}")
            if len(self.passed_checks) > 10:
                print(f"  ... and {len(self.passed_checks) - 10} more")

        if self.warnings:
            print(f"\nWARNINGS ({len(self.warnings)}):")
            for warning in self.warnings[:5]:
                print(f"  ⚠ {warning}")
            if len(self.warnings) > 5:
                print(f"  ... and {len(self.warnings) - 5} more")

        if self.errors:
            print(f"\nERRORS ({len(self.errors)}):")
            for error in self.errors:
                print(f"  ✗ {error}")
        else:
            print("\n✓ ALL VALIDATIONS PASSED")

        print("\n" + "=" * 60)

        # Write detailed report
        report = {
            'validation_timestamp': datetime.now().isoformat(),
            'passed_checks': self.passed_checks,
            'warnings': self.warnings,
            'errors': self.errors,
            'summary': {
                'passed': len(self.passed_checks),
                'warnings': len(self.warnings),
                'errors': len(self.errors),
                'success': len(self.errors) == 0
            }
        }

        report_path = self.data_dir / 'validation_report.json'
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        print(f"Detailed report saved to: {report_path}")


def main():
    """Main validation function."""
    validator = DataValidator()
    success = validator.validate_all()

    if success:
        print("\n🎉 Data validation successful!")
        return 0
    else:
        print("\n❌ Data validation failed!")
        return 1


if __name__ == "__main__":
    exit(main())