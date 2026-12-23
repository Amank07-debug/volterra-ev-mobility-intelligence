#!/usr/bin/env python
"""
Validate generated VOLTERRA CSVs before loading (docs/TESTING.md §2).

Checks: required columns, nullability, value domains & ranges, primary-key
uniqueness (grain), referential integrity, cross-table consistency, KPI sanity
ranges and the presence of the behavioural patterns the platform relies on
(rush hours, weekday/weekend, seasonality, wear -> maintenance).

    python scripts/validate_data.py                 # validates ./data
    python scripts/validate_data.py --data-dir data_test --json report.json
Exit code 0 = all checks passed, 1 = at least one failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

SCHEMA: dict[str, dict] = {
    "dim_depot": {"pk": "depot_id", "not_null": ["depot_id", "depot_code", "depot_name", "location_lat", "location_lng", "capacity", "current_bus_count", "has_charging", "charging_ports", "operational"]},
    "dim_bus": {"pk": "bus_id", "not_null": ["bus_id", "bus_code", "bus_type", "manufacturer", "purchase_date", "battery_capacity_kwh", "current_mileage", "battery_health", "status", "depot_id"]},
    "dim_route": {"pk": "route_id", "not_null": ["route_id", "route_code", "route_name", "origin", "destination", "distance_km", "difficulty_level", "typical_demand", "is_active"]},
    "dim_customer": {"pk": "customer_id", "not_null": ["customer_id", "first_name", "last_name", "email", "customer_segment", "registration_date", "total_bookings", "total_spent", "lifetime_value", "repeat_customer", "churn_risk"]},
    "dim_date": {"pk": "date_id", "not_null": ["date_id", "full_date", "day_of_week", "day_of_week_num", "week_of_year", "month", "month_name", "quarter", "year", "is_weekend", "is_peak_hour", "season", "holiday_flag"]},
    "dim_time": {"pk": "time_id", "not_null": ["time_id", "hour", "minute", "period", "is_peak"]},
    "fact_trips": {"pk": "trip_id", "not_null": ["trip_id", "route_id", "bus_id", "depot_id", "date_id", "time_id", "distance_km", "duration_minutes", "passengers_count", "occupancy_rate", "status", "delay_minutes", "revenue", "operating_cost", "fuel_energy_kwh"]},
    "fact_energy": {"pk": "energy_id", "not_null": ["energy_id", "trip_id", "bus_id", "date_id", "time_id", "kwh_consumed", "energy_per_km", "charging_status", "battery_level_before", "battery_level_after"]},
    "fact_maintenance": {"pk": "maintenance_id", "not_null": ["maintenance_id", "bus_id", "date_id", "issue_type", "severity", "description", "cost", "hours_downtime", "resolution_status"]},
    "fact_bookings": {"pk": "booking_id", "not_null": ["booking_id", "trip_id", "customer_id", "bus_id", "route_id", "depot_id", "date_id", "time_id", "booking_value", "booking_status", "booking_timestamp", "seats_booked", "payment_method"]},
}
DOMAINS = {
    ("dim_bus", "status"): {"active", "maintenance", "retired"},
    ("dim_route", "difficulty_level"): {"easy", "moderate", "hard"},
    ("dim_route", "typical_demand"): {"low", "medium", "high", "very_high"},
    ("dim_customer", "customer_segment"): {"frequent", "occasional", "new", "corporate"},
    ("dim_customer", "churn_risk"): {"low", "medium", "high"},
    ("dim_date", "season"): {"spring", "summer", "autumn", "winter"},
    ("dim_time", "period"): {"morning_rush", "midday", "evening_rush", "off_peak"},
    ("fact_trips", "status"): {"completed", "in_progress", "cancelled", "delayed"},
    ("fact_energy", "charging_status"): {"charging", "discharging", "idle"},
    ("fact_maintenance", "issue_type"): {"brake", "battery", "motor", "tire", "electrical", "other"},
    ("fact_maintenance", "severity"): {"low", "medium", "high", "critical"},
    ("fact_maintenance", "resolution_status"): {"pending", "in_progress", "resolved", "escalated"},
    ("fact_bookings", "booking_status"): {"confirmed", "cancelled", "completed"},
    ("fact_bookings", "payment_method"): {"card", "cash", "digital_wallet"},
}
RANGES = {
    ("dim_bus", "battery_health"): (0, 100),
    ("dim_date", "month"): (1, 12),
    ("dim_time", "hour"): (0, 23),
    ("fact_trips", "occupancy_rate"): (0, 100),
    ("fact_trips", "distance_km"): (0, 200),
    ("fact_trips", "delay_minutes"): (0, 600),
    ("fact_trips", "revenue"): (0, None),
    ("fact_trips", "operating_cost"): (0, None),
    ("fact_trips", "passengers_count"): (0, 200),
    ("fact_energy", "battery_level_before"): (0, 100),
    ("fact_energy", "battery_level_after"): (0, 100),
    ("fact_energy", "kwh_consumed"): (0, None),
    ("fact_energy", "energy_per_km"): (0, 10),
    ("fact_maintenance", "cost"): (0, None),
    ("fact_maintenance", "hours_downtime"): (0, 2000),
    ("fact_bookings", "booking_value"): (0, None),
    ("fact_bookings", "seats_booked"): (1, 10),
    ("dim_customer", "total_spent"): (0, None),
}
FOREIGN_KEYS = [
    ("dim_bus", "depot_id", "dim_depot"),
    ("fact_trips", "route_id", "dim_route"), ("fact_trips", "bus_id", "dim_bus"),
    ("fact_trips", "depot_id", "dim_depot"), ("fact_trips", "date_id", "dim_date"), ("fact_trips", "time_id", "dim_time"),
    ("fact_energy", "trip_id", "fact_trips"), ("fact_energy", "bus_id", "dim_bus"),
    ("fact_energy", "date_id", "dim_date"), ("fact_energy", "time_id", "dim_time"),
    ("fact_maintenance", "bus_id", "dim_bus"), ("fact_maintenance", "date_id", "dim_date"),
    ("fact_bookings", "trip_id", "fact_trips"), ("fact_bookings", "customer_id", "dim_customer"),
    ("fact_bookings", "bus_id", "dim_bus"), ("fact_bookings", "route_id", "dim_route"),
    ("fact_bookings", "depot_id", "dim_depot"), ("fact_bookings", "date_id", "dim_date"),
    ("fact_bookings", "time_id", "dim_time"),
]
BOOKING_COLS = ["booking_id", "trip_id", "customer_id", "bus_id", "route_id", "depot_id", "date_id", "time_id",
                "booking_value", "booking_status", "seats_booked", "payment_method", "booking_timestamp"]


@dataclass
class Check:
    category: str
    name: str
    passed: bool
    detail: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)

    def add(self, category: str, name: str, passed: bool, detail: str = "") -> None:
        self.checks.append(Check(category, name, bool(passed), detail))

    @property
    def ok(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def failures(self) -> list[Check]:
        return [c for c in self.checks if not c.passed]


class DataValidator:
    def __init__(self, data_dir: str | Path = "data"):
        self.data_dir = Path(data_dir)
        self.report = Report()
        self.df: dict[str, pd.DataFrame] = {}

    # ---------------------------------------------------------------- loading
    def load(self) -> None:
        for table in SCHEMA:
            path = self.data_dir / f"{table}.csv"
            if not path.exists():
                self.report.add("files", f"{table}.csv exists", False, f"missing {path}")
                continue
            if table == "fact_bookings":
                self.df[table] = pd.read_csv(path, usecols=BOOKING_COLS, dtype={"booking_status": "category", "payment_method": "category"})
            else:
                self.df[table] = pd.read_csv(path)
            self.report.add("files", f"{table}.csv exists", True, f"{len(self.df[table]):,} rows")

    # ---------------------------------------------------------------- checks
    def check_structure(self) -> None:
        for table, spec in SCHEMA.items():
            df = self.df.get(table)
            if df is None:
                continue
            missing = [c for c in spec["not_null"] if c not in df.columns]
            self.report.add("columns", f"{table} required columns", not missing, f"missing: {missing}" if missing else "")
            present = [c for c in spec["not_null"] if c in df.columns]
            nulls = {c: int(n) for c, n in df[present].isna().sum().items() if n}
            self.report.add("nullability", f"{table} NOT NULL columns", not nulls, str(nulls) if nulls else "")
            pk = spec["pk"]
            dup = int(df[pk].duplicated().sum()) if pk in df else -1
            self.report.add("grain", f"{table} one row per {pk}", dup == 0, f"{dup} duplicates" if dup else "")
            self.report.add("grain", f"{table} non-empty", len(df) > 0, f"{len(df)} rows")

    def check_domains_and_ranges(self) -> None:
        for (table, col), allowed in DOMAINS.items():
            df = self.df.get(table)
            if df is None or col not in df:
                continue
            bad = set(df[col].dropna().astype(str).unique()) - allowed
            self.report.add("domain", f"{table}.{col} in allowed set", not bad, f"unexpected {sorted(bad)}" if bad else "")
        for (table, col), (lo, hi) in RANGES.items():
            df = self.df.get(table)
            if df is None or col not in df:
                continue
            s = df[col].dropna()
            bad = int(((s < lo) | ((s > hi) if hi is not None else False)).sum())
            self.report.add("range", f"{table}.{col} within [{lo}, {hi if hi is not None else '∞'}]", bad == 0, f"{bad} out of range" if bad else "")

    def check_referential_integrity(self) -> None:
        for child, col, parent in FOREIGN_KEYS:
            c, p = self.df.get(child), self.df.get(parent)
            if c is None or p is None:
                continue
            pk = SCHEMA[parent]["pk"]
            orphans = int((~c[col].isin(p[pk])).sum())
            self.report.add("referential", f"{child}.{col} -> {parent}.{pk}", orphans == 0, f"{orphans} orphans" if orphans else "")

    def check_consistency(self) -> None:
        t, e, b = self.df.get("fact_trips"), self.df.get("fact_energy"), self.df.get("fact_bookings")
        c, d, bus = self.df.get("dim_customer"), self.df.get("dim_date"), self.df.get("dim_bus")
        if t is not None:
            canc = t[t.status == "cancelled"]
            self.report.add("consistency", "cancelled trips carry no passengers/revenue",
                            bool((canc.passengers_count == 0).all() and (canc.revenue == 0).all()))
            delayed = t[t.status == "delayed"]
            self.report.add("consistency", "delayed trips have delay_minutes > 5", bool((delayed.delay_minutes > 5).all()))
        if t is not None and e is not None:
            dis = e[e.charging_status == "discharging"].merge(t[["trip_id", "fuel_energy_kwh"]], on="trip_id")
            diff = float((dis.kwh_consumed - dis.fuel_energy_kwh).abs().max()) if len(dis) else 0.0
            self.report.add("consistency", "discharge kWh equals trip fuel_energy_kwh", diff < 0.011, f"max diff {diff:.3f}")
            chg = e[e.charging_status == "charging"]
            self.report.add("consistency", "charging rows raise battery level",
                            bool((chg.battery_level_after >= chg.battery_level_before).all()))
            self.report.add("consistency", "only charging rows have a station / session",
                            bool(e.loc[e.charging_status != "charging", "station_id"].isna().all()))
        if b is not None and c is not None:
            live = b[b.booking_status != "cancelled"]
            per_c = live.groupby("customer_id").size()
            merged = c.set_index("customer_id")["total_bookings"].reindex(per_c.index)
            self.report.add("consistency", "dim_customer.total_bookings matches fact_bookings",
                            bool((merged == per_c).all()))
            first = live.merge(d[["date_id", "full_date"]], on="date_id").groupby("customer_id")["full_date"].min()
            reg = c.set_index("customer_id")["registration_date"].reindex(first.index)
            self.report.add("consistency", "no booking before customer registration", bool((reg <= first).all()))
            self.report.add("consistency", "repeat_customer == total_bookings > 1",
                            bool((c.repeat_customer == (c.total_bookings > 1)).all()))
        if b is not None and t is not None:
            seats = b[b.booking_status != "cancelled"].groupby("trip_id").seats_booked.count()
            pax = t.set_index("trip_id").passengers_count.reindex(seats.index)
            self.report.add("consistency", "bookings per trip <= passengers on running trips",
                            bool((seats <= pax.where(pax > 0, np.inf)).all()))
        if d is not None:
            dates = pd.to_datetime(d.full_date)
            contiguous = bool((dates.diff().dropna() == pd.Timedelta(days=1)).all())
            self.report.add("coverage", "dim_date is contiguous", contiguous, f"{dates.min().date()} -> {dates.max().date()}")
        if self.df.get("dim_time") is not None:
            self.report.add("coverage", "dim_time has 24 hourly slots", len(self.df["dim_time"]) == 24)
        if t is not None and d is not None:
            covered = t.date_id.nunique() / len(d)
            self.report.add("coverage", "trips on >= 95% of dates", covered >= 0.95, f"{covered:.1%}")
        if bus is not None:
            self.report.add("coverage", "fleet has active buses", bool((bus.status == "active").any()))

    def check_kpis_and_patterns(self) -> None:
        """KPI sanity ranges per DATA_DICTIONARY.md + expected behavioural signals."""
        t, d, e, m, bus = (self.df.get(k) for k in ("fact_trips", "dim_date", "fact_energy", "fact_maintenance", "dim_bus"))
        if t is None or d is None:
            return
        tt = t.merge(d[["date_id", "is_weekend", "season", "holiday_flag"]], on="date_id")
        run = tt[tt.status != "cancelled"]
        occ = run.occupancy_rate.mean()
        self.report.add("kpi", "avg occupancy between 20% and 85%", 20 <= occ <= 85, f"{occ:.1f}%")
        on_time = (t.delay_minutes == 0).mean() * 100
        self.report.add("kpi", "on-time rate between 60% and 98%", 60 <= on_time <= 98, f"{on_time:.1f}%")
        cancel = (t.status == "cancelled").mean() * 100
        self.report.add("kpi", "trip cancellation rate below 10%", cancel < 10, f"{cancel:.2f}%")
        rev, cost = t.revenue.sum(), t.operating_cost.sum()
        margin = (rev - cost) / rev * 100 if rev else 0
        self.report.add("kpi", "profitability between -20% and 60%", -20 <= margin <= 60, f"{margin:.1f}%")
        if e is not None:
            epk = e.loc[e.charging_status == "discharging", "energy_per_km"].mean()
            self.report.add("kpi", "energy/km between 0.8 and 2.5 kWh/km", 0.8 <= epk <= 2.5, f"{epk:.2f}")
        hour = run.time_id // 100
        rush = run[hour.isin([7, 8, 17, 18])].occupancy_rate.mean()
        off = run[hour.isin([5, 11, 14, 22, 23])].occupancy_rate.mean()
        self.report.add("pattern", "rush-hour occupancy > off-peak", rush > off * 1.3, f"rush {rush:.1f} vs off {off:.1f}")
        wk = run.groupby("is_weekend").passengers_count.mean()
        if len(wk) == 2:
            self.report.add("pattern", "weekday demand > weekend", wk[False] > wk[True], f"{wk[False]:.1f} vs {wk[True]:.1f}")
        if tt.season.nunique() > 1:
            s = run.groupby("season").passengers_count.mean()
            self.report.add("pattern", "seasonality present (season means differ > 3%)", s.max() / s.min() > 1.03, s.round(1).to_dict().__str__())
        if m is not None and bus is not None and len(m) >= 10:
            per_bus = m.groupby("bus_id").size().reindex(bus.bus_id, fill_value=0)
            weak = bus.set_index("bus_id").battery_health < bus.battery_health.median()
            self.report.add("pattern", "weaker batteries -> more maintenance",
                            per_bus[weak.values].mean() > per_bus[~weak.values].mean(),
                            f"{per_bus[weak.values].mean():.2f} vs {per_bus[~weak.values].mean():.2f} events/bus")

    # ---------------------------------------------------------------- run
    def validate_all(self) -> bool:
        self.load()
        if any(not c.passed for c in self.report.checks):
            return False
        self.check_structure()
        self.check_domains_and_ranges()
        self.check_referential_integrity()
        self.check_consistency()
        self.check_kpis_and_patterns()
        return self.report.ok

    def print_report(self) -> None:
        by_cat: dict[str, list[Check]] = {}
        for c in self.report.checks:
            by_cat.setdefault(c.category, []).append(c)
        for cat, checks in by_cat.items():
            passed = sum(c.passed for c in checks)
            print(f"\n[{cat}] {passed}/{len(checks)} passed")
            for c in checks:
                if not c.passed or cat in ("kpi", "pattern"):
                    mark = "PASS" if c.passed else "FAIL"
                    print(f"  {mark}  {c.name}" + (f"  - {c.detail}" if c.detail else ""))
        total, failed = len(self.report.checks), len(self.report.failures)
        print(f"\n{total - failed}/{total} checks passed" + ("" if not failed else f" - {failed} FAILED"))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Validate VOLTERRA synthetic data")
    p.add_argument("--data-dir", default="data")
    p.add_argument("--json", help="write the report as JSON to this path")
    a = p.parse_args(argv)
    v = DataValidator(a.data_dir)
    ok = v.validate_all()
    v.print_report()
    out = Path(a.json) if a.json else v.data_dir / "validation_report.json"
    out.write_text(json.dumps({"passed": ok, "checks": [asdict(c) for c in v.report.checks]}, indent=2), encoding="utf-8")
    print("Data validation", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
