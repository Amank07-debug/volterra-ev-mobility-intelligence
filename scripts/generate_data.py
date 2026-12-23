#!/usr/bin/env python
"""
VOLTERRA synthetic data generator.

Generates a deterministic, realistic star-schema dataset for a fictional
electric-bus operator (see docs/DATABASE_SCHEMA.md and ADR-003).

Design notes
------------
* Fully deterministic: every random draw comes from one seeded numpy Generator
  (seed 42 by default), and UUIDs are derived from that generator too, so two
  runs with the same profile produce byte-identical CSVs.
* Vectorised: the day loop is the only Python loop over time; everything inside
  it is numpy, so the PRD-scale "full" profile (1M+ trips, 5M+ bookings) runs in
  minutes rather than hours.
* Realistic structure the analytics and ML layers can find:
    - seasonality, weekday/weekend and holiday effects, morning/evening rush
    - route-level differences in demand, fare, difficulty and profitability
    - bus wear: older buses / weaker batteries use more energy, break down more
    - maintenance downtime removes buses from service
    - injected energy anomalies (single spikes + multi-day fault episodes) whose
      ground truth is written to data/_truth/ for detector evaluation
    - repeat customers, segments, registration-respecting bookings

Usage
-----
    python scripts/generate_data.py                 # 'dev' profile -> ./data
    python scripts/generate_data.py --profile full  # PRD scale
    python scripts/generate_data.py --profile test --out data_test
    python scripts/generate_data.py --config my.yaml  # override any setting
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------
BASE_CONFIG: dict = {
    "seed": 42,
    "start_date": "2025-01-01",
    "end_date": "2026-12-31",
    "num_customers": 20000,
    "num_buses": 120,
    "num_routes": 30,
    "num_depots": 12,
    "trips_per_bus_daily": 3.5,
    "bookings_per_trip": 2.5,          # advance (app) bookings per trip, mean
    "maintenance_events_per_bus_annual": 3.0,
    "energy_rate_per_kwh": 0.14,       # $ / kWh grid tariff
    "cost_per_km": 2.60,               # driver + upkeep $ / km
    "fixed_cost_per_trip": 8.0,
    "anomaly_spike_rate": 0.012,       # share of discharge readings with a spike
    "fault_episodes_per_bus_annual": 0.6,
    "seasonality_factors": {"summer": 1.15, "winter": 1.08, "spring": 1.0, "autumn": 1.04},
}

PROFILES: dict[str, dict] = {
    "test": {
        "start_date": "2025-01-01", "end_date": "2025-06-30",
        "num_customers": 800, "num_buses": 15, "num_routes": 8, "num_depots": 3,
        "bookings_per_trip": 2.0,
    },
    "dev": {},
    "full": {
        "start_date": "2024-01-01", "end_date": "2026-12-31",
        "num_customers": 89420, "num_buses": 300, "num_routes": 60, "num_depots": 20,
        "bookings_per_trip": 4.8,
    },
}

TABLE_ORDER = [
    "dim_depot", "dim_bus", "dim_route", "dim_customer", "dim_date", "dim_time",
    "fact_trips", "fact_energy", "fact_maintenance", "fact_bookings",
]

# ---------------------------------------------------------------------------
# Static reference data (all fictional)
# ---------------------------------------------------------------------------
BUS_MODELS = [
    # bus_type, manufacturer, battery_kwh, capacity, base kWh/km, weight
    ("BYD K9", "BYD", 324.0, 70, 1.10, 0.28),
    ("Proterra ZX5", "Proterra", 450.0, 75, 1.18, 0.14),
    ("Volvo 7900 Electric", "Volvo", 396.0, 80, 1.15, 0.18),
    ("Olectra K9", "Olectra", 324.0, 70, 1.12, 0.24),
    ("Solaris Urbino 12", "Solaris", 400.0, 72, 1.14, 0.16),
]

PLACES = [
    "Central Station", "Harbour Gate", "Tech Park", "University Circle", "Old Town",
    "Riverside", "Airport Terminal", "Market Square", "Northfield", "Southpoint",
    "Eastbrook", "Westmere", "Civic Centre", "Stadium", "Medical District",
    "Industrial Estate", "Lakeside", "Hillcrest", "Greenway", "Business District",
    "Museum Quarter", "Ferry Terminal", "Garden City", "Silverline Mall", "Cedar Heights",
    "Maple Junction", "Ironworks", "Bayview", "Summit Plaza", "Kingsway",
]
DEPOT_AREAS = [
    "Northgate", "Southbank", "Eastfield", "Westwood", "Central", "Harbourside",
    "Airport", "Riverbend", "Hilltop", "Lakeshore", "Parkview", "Ironbridge",
    "Meadowvale", "Stonecross", "Brookline", "Fairhaven", "Oakridge", "Ashford",
    "Pinecrest", "Redhill", "Clearwater", "Elmstead",
]
FIRST_NAMES = [
    "Aarav", "Maya", "Liam", "Priya", "Noah", "Ananya", "Ethan", "Sara", "Arjun", "Olivia",
    "Kabir", "Emma", "Rohan", "Ava", "Vihaan", "Isla", "Lucas", "Diya", "Mateo", "Zara",
    "Omar", "Leah", "Ishaan", "Nora", "Daniel", "Meera", "Leo", "Chloe", "Aditya", "Hana",
]
LAST_NAMES = [
    "Sharma", "Patel", "Smith", "Khan", "Garcia", "Iyer", "Brown", "Nair", "Lee", "Das",
    "Wilson", "Reddy", "Martin", "Gupta", "Silva", "Kapoor", "Taylor", "Rao", "Clark", "Mehta",
    "Lopez", "Bose", "Walker", "Menon", "Young", "Joshi", "King", "Pillai", "Wright", "Verma",
]
ISSUE_TYPES = ["brake", "battery", "motor", "tire", "electrical", "other"]
SEVERITIES = ["low", "medium", "high", "critical"]
ISSUE_DESCRIPTIONS = {
    "brake": "Brake pad wear / regenerative braking calibration",
    "battery": "Battery module imbalance or thermal management fault",
    "motor": "Traction motor vibration or inverter fault",
    "tire": "Tyre wear, puncture or alignment issue",
    "electrical": "Low-voltage electrical or sensor fault",
    "other": "Body, HVAC or door mechanism issue",
}
ISSUE_BASE_COST = {"brake": 650, "battery": 4200, "motor": 3100, "tire": 380, "electrical": 900, "other": 520}
SEVERITY_COST_MULT = {"low": 0.5, "medium": 1.0, "high": 2.2, "critical": 4.0}
SEVERITY_DOWNTIME = {"low": (2, 8), "medium": (6, 24), "high": (24, 72), "critical": (72, 240)}

# Hour-of-day structure (service runs 05:00-23:59)
SERVICE_HOURS = np.arange(5, 24)
TRIP_HOUR_WEIGHTS = np.array(
    # 5    6    7    8    9   10   11   12   13   14   15   16   17   18   19   20   21   22   23
    [0.4, 0.9, 1.6, 1.8, 1.3, 0.9, 0.8, 0.9, 0.9, 0.8, 0.9, 1.2, 1.7, 1.8, 1.3, 0.9, 0.7, 0.5, 0.3]
)
OCC_HOUR_FACTOR = np.array(
    [0.35, 0.70, 1.25, 1.35, 1.00, 0.70, 0.62, 0.70, 0.68, 0.62, 0.70, 0.95, 1.30, 1.35, 1.00, 0.70, 0.55, 0.42, 0.30]
)
DEMAND_LEVELS = ["low", "medium", "high", "very_high"]
DEMAND_BASE_OCC = {"low": 0.32, "medium": 0.45, "high": 0.58, "very_high": 0.70}


def period_for_hour(h: int) -> str:
    if 7 <= h <= 9:
        return "morning_rush"
    if 16 <= h <= 19:
        return "evening_rush"
    if 10 <= h <= 15:
        return "midday"
    return "off_peak"


def season_for_month(m: int) -> str:
    if m in (12, 1, 2):
        return "winter"
    if m in (3, 4, 5):
        return "spring"
    if m in (6, 7, 8):
        return "summer"
    return "autumn"


def holidays_for_year(y: int) -> set[date]:
    """Fixed public holidays plus a deterministic festival window (fictional calendar)."""
    fixed = [(1, 1), (1, 26), (5, 1), (8, 15), (10, 2), (12, 25), (12, 31)]
    out = {date(y, m, d) for m, d in fixed}
    # a five-day autumn festival window that moves a little each year
    start = date(y, 10, 20) + timedelta(days=(y * 7) % 12)
    out |= {start + timedelta(days=i) for i in range(5)}
    return out


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------
class SyntheticDataGenerator:
    def __init__(self, config: dict, out_dir: str | Path = "data", verbose: bool = True):
        self.cfg = config
        self.out = Path(out_dir)
        self.verbose = verbose
        self.rng = np.random.default_rng(config["seed"])
        self.start = datetime.strptime(config["start_date"], "%Y-%m-%d").date()
        self.end = datetime.strptime(config["end_date"], "%Y-%m-%d").date()
        if self.end < self.start:
            raise ValueError("end_date must be on or after start_date")
        # constant "load timestamp" keeps output deterministic
        self.created_at = (datetime.combine(self.end, datetime.min.time()) + timedelta(days=1, hours=2)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    # ---- helpers ---------------------------------------------------------
    def log(self, msg: str) -> None:
        if self.verbose:
            print(msg, flush=True)

    def uuids(self, n: int) -> np.ndarray:
        """Deterministic RFC-4122 v4-shaped UUID strings drawn from the seeded RNG."""
        if n == 0:
            return np.array([], dtype=object)
        raw = self.rng.integers(0, 256, size=(n, 16), dtype=np.uint8)
        raw[:, 6] = (raw[:, 6] & 0x0F) | 0x40
        raw[:, 8] = (raw[:, 8] & 0x3F) | 0x80
        hexes = [r.tobytes().hex() for r in raw]
        return np.array(
            [f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}" for h in hexes], dtype=object
        )

    # ---- dimensions ------------------------------------------------------
    def build_depots(self) -> pd.DataFrame:
        n = self.cfg["num_depots"]
        rng = self.rng
        center_lat, center_lng = 12.9716, 77.5946  # fictional metro centred on a generic coordinate
        angles = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(-0.2, 0.2, n)
        radius = rng.uniform(0.03, 0.16, n)
        capacity = rng.integers(18, 45, n)
        has_charging = rng.random(n) > 0.1
        has_charging[0] = True
        ports = np.where(has_charging, rng.integers(6, 20, n), 0)
        operational = np.ones(n, dtype=bool)
        self.depot_ids = self.uuids(n)
        self.depot_has_charging = has_charging
        return pd.DataFrame(
            {
                "depot_id": self.depot_ids,
                "depot_code": [f"DEP-{i + 1:03d}" for i in range(n)],
                "depot_name": [f"{DEPOT_AREAS[i % len(DEPOT_AREAS)]} Depot" + ("" if i < len(DEPOT_AREAS) else f" {i // len(DEPOT_AREAS) + 1}") for i in range(n)],
                "location_lat": np.round(center_lat + radius * np.sin(angles), 7),
                "location_lng": np.round(center_lng + radius * np.cos(angles), 7),
                "capacity": capacity,
                "current_bus_count": 0,  # filled after buses are assigned
                "has_charging": has_charging,
                "charging_ports": ports,
                "operational": operational,
                "created_at": self.created_at,
            }
        )

    def build_buses(self, depots: pd.DataFrame) -> pd.DataFrame:
        n = self.cfg["num_buses"]
        rng = self.rng
        weights = np.array([m[5] for m in BUS_MODELS])
        model_idx = rng.choice(len(BUS_MODELS), size=n, p=weights / weights.sum())
        # spread buses across depots proportionally to capacity (every depot gets >= 1)
        nd = len(depots)
        depot_idx = np.concatenate([np.arange(min(nd, n)), rng.choice(nd, size=max(0, n - nd), p=depots["capacity"] / depots["capacity"].sum())])
        rng.shuffle(depot_idx)
        # purchase dates: 0-8 years before the data window starts, a few mid-window deliveries
        age_days_at_start = rng.integers(30, 8 * 365, n)
        late = rng.random(n) < 0.06
        purchase = np.array([self.start - timedelta(days=int(a)) for a in age_days_at_start], dtype=object)
        window = (self.end - self.start).days
        for i in np.where(late)[0]:
            purchase[i] = self.start + timedelta(days=int(rng.integers(0, max(1, window // 2))))
        age_years_end = np.array([(self.end - p).days / 365.25 for p in purchase])
        battery_health = np.clip(100 - age_years_end * rng.uniform(1.6, 3.4, n) - rng.gamma(1.2, 1.5, n), 55, 100)
        # hidden wear factor drives energy use and breakdown hazard
        self.bus_wear = np.clip(1 + (100 - battery_health) / 120 + rng.normal(0, 0.03, n), 0.95, 1.5)
        self.bus_model_idx = model_idx
        self.bus_depot_idx = depot_idx
        self.bus_purchase = purchase
        self.bus_capacity = np.array([BUS_MODELS[i][3] for i in model_idx])
        self.bus_battery_kwh = np.array([BUS_MODELS[i][2] for i in model_idx])
        self.bus_base_kwh_km = np.array([BUS_MODELS[i][4] for i in model_idx])
        self.bus_age_start = np.array([(self.start - p).days / 365.25 for p in purchase])
        self.bus_ids = self.uuids(n)
        self.battery_health = np.round(battery_health, 2)
        status = rng.choice(["active", "maintenance", "retired"], size=n, p=[0.90, 0.07, 0.03])
        self.bus_status = status
        return pd.DataFrame(
            {
                "bus_id": self.bus_ids,
                "bus_code": [f"EV-{i + 1:03d}" for i in range(n)],
                "bus_type": [BUS_MODELS[i][0] for i in model_idx],
                "manufacturer": [BUS_MODELS[i][1] for i in model_idx],
                "purchase_date": [p.isoformat() for p in purchase],
                "battery_capacity_kwh": self.bus_battery_kwh,
                "current_mileage": 0.0,  # filled after trips are generated
                "battery_health": self.battery_health,
                "status": status,
                "depot_id": self.depot_ids[depot_idx],
                "created_at": self.created_at,
                "updated_at": self.created_at,
            }
        )

    def build_routes(self, depots: pd.DataFrame) -> pd.DataFrame:
        n = self.cfg["num_routes"]
        rng = self.rng
        nd = len(depots)
        # each depot operates >= 1 route; remaining routes assigned at random
        depot_idx = np.concatenate([np.arange(min(nd, n)), rng.integers(0, nd, max(0, n - nd))])
        rng.shuffle(depot_idx)
        # guarantee every depot that has buses has a route
        missing = sorted(set(range(nd)) - set(depot_idx.tolist()))
        for j, d in enumerate(missing):
            depot_idx[j % n] = d
        distance = np.round(rng.gamma(4.0, 4.5, n) + 5, 2).clip(5, 48)
        difficulty = rng.choice(["easy", "moderate", "hard"], size=n, p=[0.40, 0.40, 0.20])
        demand = rng.choice(DEMAND_LEVELS, size=n, p=[0.20, 0.35, 0.30, 0.15])
        origins, dests = [], []
        for i in range(n):
            a, b = rng.choice(len(PLACES), size=2, replace=False)
            origins.append(PLACES[a])
            dests.append(PLACES[b])
        self.route_ids = self.uuids(n)
        self.route_depot_idx = depot_idx
        self.route_distance = distance
        self.route_difficulty = difficulty
        self.route_demand = demand
        self.route_occ_base = np.array([DEMAND_BASE_OCC[d] for d in demand]) * rng.uniform(0.9, 1.1, n)
        self.route_fare = np.round(np.clip(0.9 + 0.11 * distance, 1.2, 5.5), 2)
        is_active = rng.random(n) > 0.05
        is_active[: min(n, nd)] = True
        names = [f"{o} – {d} {'Express' if dist > 25 else 'Line'}" for o, d, dist in zip(origins, dests, distance)]
        return pd.DataFrame(
            {
                "route_id": self.route_ids,
                "route_code": [f"R-{i + 1:03d}" for i in range(n)],
                "route_name": names,
                "origin": origins,
                "destination": dests,
                "distance_km": distance,
                "difficulty_level": difficulty,
                "typical_demand": demand,
                "is_active": is_active,
                "created_at": self.created_at,
            }
        )

    def build_dates(self) -> pd.DataFrame:
        days = pd.date_range(self.start, self.end, freq="D")
        hol = set()
        for y in range(self.start.year, self.end.year + 1):
            hol |= holidays_for_year(y)
        df = pd.DataFrame(
            {
                "date_id": days.strftime("%Y%m%d").astype(int),
                "full_date": days.strftime("%Y-%m-%d"),
                "day_of_week": days.day_name(),
                "day_of_week_num": days.dayofweek + 1,
                "week_of_year": days.isocalendar().week.astype(int).values,
                "month": days.month,
                "month_name": days.month_name(),
                "quarter": days.quarter,
                "year": days.year,
                "is_weekend": days.dayofweek >= 5,
                "is_peak_hour": days.month.isin([6, 7, 8, 12]),  # peak *season* flag (see DATA_DICTIONARY)
                "season": [season_for_month(m) for m in days.month],
                "holiday_flag": [d.date() in hol for d in days],
                "created_at": self.created_at,
            }
        )
        return df

    @staticmethod
    def build_times(created_at: str) -> pd.DataFrame:
        hours = np.arange(24)
        return pd.DataFrame(
            {
                "time_id": hours * 100,
                "hour": hours,
                "minute": 0,
                "period": [period_for_hour(h) for h in hours],
                "is_peak": [period_for_hour(h) in ("morning_rush", "evening_rush") for h in hours],
                "created_at": created_at,
            }
        )

    # ---- facts: trips + maintenance (joint day loop) --------------------
    def simulate_operations(self, dates: pd.DataFrame) -> None:
        cfg, rng = self.cfg, self.rng
        nb = len(self.bus_ids)
        season_f = cfg["seasonality_factors"]
        routes_by_depot = {d: np.where(self.route_depot_idx == d)[0] for d in np.unique(self.route_depot_idx)}
        all_routes = np.arange(len(self.route_ids))
        route_w = self.route_occ_base / self.route_occ_base.sum()
        hour_p = TRIP_HOUR_WEIGHTS / TRIP_HOUR_WEIGHTS.sum()
        diff_delay = {"easy": 0.0, "moderate": 0.04, "hard": 0.09}
        diff_energy = {"easy": 1.0, "moderate": 1.07, "hard": 1.17}
        route_delay_add = np.array([diff_delay[d] for d in self.route_difficulty])
        route_energy_mult = np.array([diff_energy[d] for d in self.route_difficulty])

        # per-bus state
        purchase_ord = np.array([p.toordinal() for p in self.bus_purchase])
        retire_day = np.full(nb, 10**9)
        n_days = len(dates)
        for i in np.where(self.bus_status == "retired")[0]:
            retire_day[i] = int(rng.integers(n_days // 2, n_days))  # retired some time in the 2nd half
        down_until = np.full(nb, -1)                # day index until which bus is in the workshop
        km_since_maint = rng.uniform(0, 6000, nb)
        fault_until = np.full(nb, -1)               # active energy-fault episode
        fault_strength = np.ones(nb)
        per_day_fault_p = cfg["fault_episodes_per_bus_annual"] / 365.0
        maint_rate_daily = cfg["maintenance_events_per_bus_annual"] / 365.0

        trips_parts: list[dict] = []
        maint_rows: list[dict] = []
        fault_log: list[tuple] = []
        self.daily_km = np.zeros((n_days, nb))

        date_ids = dates["date_id"].to_numpy()
        seasons = dates["season"].to_numpy()
        weekend = dates["is_weekend"].to_numpy()
        holiday = dates["holiday_flag"].to_numpy()
        ordinals = np.array([self.start.toordinal() + i for i in range(n_days)])

        for di in range(n_days):
            day_ord = ordinals[di]
            in_service = (purchase_ord <= day_ord) & (down_until < di) & (di < retire_day)
            # new energy-fault episodes
            new_fault = in_service & (fault_until < di) & (rng.random(nb) < per_day_fault_p)
            for b in np.where(new_fault)[0]:
                length = int(rng.integers(4, 16))
                fault_until[b] = di + length
                fault_strength[b] = rng.uniform(1.22, 1.45)
                fault_log.append((b, di, di + length))
            faulty = fault_until >= di

            dow_f = 0.78 if weekend[di] else 1.0
            hol_f = 0.70 if holiday[di] else 1.0
            sea_f = season_f[seasons[di]]
            lam = cfg["trips_per_bus_daily"] * dow_f * (0.85 if holiday[di] else 1.0)
            counts = np.where(in_service, rng.poisson(lam, nb), 0)
            total = int(counts.sum())
            if total:
                bus = np.repeat(np.arange(nb), counts)
                hour = rng.choice(SERVICE_HOURS, size=total, p=hour_p)
                # route: buses operate their depot's routes (occasionally borrowed)
                route = np.empty(total, dtype=int)
                bdep = self.bus_depot_idx[bus]
                borrow = rng.random(total) < 0.05
                for d in np.unique(bdep):
                    m = (bdep == d) & ~borrow
                    pool = routes_by_depot.get(d, all_routes)
                    w = self.route_occ_base[pool] / self.route_occ_base[pool].sum()
                    route[m] = rng.choice(pool, size=int(m.sum()), p=w)
                route[borrow] = rng.choice(all_routes, size=int(borrow.sum()), p=route_w)

                hidx = hour - 5
                occ = (
                    self.route_occ_base[route]
                    * OCC_HOUR_FACTOR[hidx]
                    * (0.80 if weekend[di] else 1.0)
                    * hol_f
                    * sea_f
                    * rng.lognormal(0, 0.12, total)
                )
                occ = np.clip(occ, 0.04, 1.0)
                cap = self.bus_capacity[bus]
                passengers = np.round(occ * cap).astype(int)

                # reliability
                age = self.bus_age_start[bus] + di / 365.25
                cancel_p = 0.012 + 0.002 * age + np.where(faulty[bus], 0.02, 0)
                cancelled = rng.random(total) < cancel_p
                rush = (hidx >= 2) & (hidx <= 4) | (hidx >= 11) & (hidx <= 14)
                delay_p = 0.12 + 0.10 * rush + route_delay_add[route] + (0.04 if seasons[di] == "summer" else 0) + 0.01 * age
                has_delay = (~cancelled) & (rng.random(total) < delay_p)
                delay = np.where(has_delay, np.ceil(rng.lognormal(1.6, 0.75, total)).clip(1, 75), 0).astype(int)
                status = np.where(cancelled, "cancelled", np.where(delay > 5, "delayed", "completed"))

                dist = np.where(cancelled, 0.0, np.round(self.route_distance[route] * rng.normal(1.0, 0.02, total), 2))
                speed = np.where(rush, 15.0, 22.0) * rng.normal(1.0, 0.06, total)
                duration = np.where(cancelled, 0, np.round(dist / speed * 60 + delay)).astype(int)
                passengers = np.where(cancelled, 0, passengers)
                occ_rate = np.round(passengers / cap * 100, 2)

                # energy
                season_energy = {"winter": 1.10, "summer": 1.12, "spring": 1.0, "autumn": 1.02}[seasons[di]]
                kwh_km = (
                    self.bus_base_kwh_km[bus]
                    * self.bus_wear[bus]
                    * route_energy_mult[route]
                    * season_energy
                    * (1 + 0.10 * occ)
                    * np.where(faulty[bus], fault_strength[bus], 1.0)
                    * rng.normal(1.0, 0.04, total)
                )
                spike = (~cancelled) & (rng.random(total) < cfg["anomaly_spike_rate"])
                kwh_km = np.where(spike, kwh_km * rng.uniform(1.30, 1.80, total), kwh_km)
                kwh = np.round(dist * kwh_km, 2)

                fare = self.route_fare[route]
                revenue = np.round(passengers * fare * rng.normal(1.0, 0.03, total).clip(0.9, 1.1), 2)
                op_cost = np.where(
                    cancelled,
                    round(cfg["fixed_cost_per_trip"] * 0.5, 2),
                    np.round(kwh * cfg["energy_rate_per_kwh"] + dist * cfg["cost_per_km"] + cfg["fixed_cost_per_trip"], 2),
                )
                trips_parts.append(
                    {
                        "day": np.full(total, di), "bus": bus, "route": route, "hour": hour,
                        "dist": dist, "duration": duration, "passengers": passengers, "occ": occ_rate,
                        "status": status, "delay": delay, "revenue": revenue, "cost": op_cost,
                        "kwh": kwh, "spike": spike, "fault": faulty[bus] & ~cancelled,
                    }
                )
                np.add.at(self.daily_km[di], bus, dist)

            # ---- maintenance hazard for today
            km_today = self.daily_km[di]
            km_since_maint += km_today
            age_now = self.bus_age_start + di / 365.25
            hazard = (
                maint_rate_daily
                * (0.55 + 0.12 * np.clip(age_now, 0, None))
                * (0.6 + km_since_maint / 7000)
                * (1 + (100 - self.battery_health) / 40)
                * np.where(faulty, 2.5, 1.0)
            )
            eligible = (purchase_ord <= day_ord) & (down_until < di) & (di < retire_day)
            events = eligible & (rng.random(nb) < np.clip(hazard, 0, 0.5))
            for b in np.where(events)[0]:
                w = np.array([1.0, 1.0, 0.6, 1.2, 0.9, 1.0])
                if self.battery_health[b] < 82:
                    w[1] += 1.5
                if faulty[b]:
                    w[1] += 1.5
                    w[4] += 1.5
                w /= w.sum()
                issue = ISSUE_TYPES[int(rng.choice(6, p=w))]
                sev = SEVERITIES[int(rng.choice(4, p=[0.42, 0.35, 0.17, 0.06]))]
                lo, hi = SEVERITY_DOWNTIME[sev]
                downtime = int(rng.integers(lo, hi + 1))
                cost = round(ISSUE_BASE_COST[issue] * SEVERITY_COST_MULT[sev] * rng.uniform(0.8, 1.25), 2)
                down_days = int(np.ceil(downtime / 24))
                down_until[b] = di + down_days
                if issue in ("battery", "electrical"):
                    fault_until[b] = min(fault_until[b], di)  # repair clears the fault episode
                km_since_maint[b] = 0.0
                resolved_day = self.start + timedelta(days=di + down_days)
                if resolved_day > self.end:
                    res_status, resolved = ("in_progress" if rng.random() < 0.7 else "pending"), None
                elif sev == "critical" and rng.random() < 0.15:
                    res_status, resolved = "escalated", resolved_day.isoformat()
                else:
                    res_status, resolved = "resolved", resolved_day.isoformat()
                maint_rows.append(
                    {
                        "bus": b, "date_id": int(date_ids[di]), "issue_type": issue, "severity": sev,
                        "description": f"{ISSUE_DESCRIPTIONS[issue]} ({sev})", "cost": cost,
                        "hours_downtime": downtime, "resolved_at": resolved, "resolution_status": res_status,
                    }
                )

        self.trips_raw = {k: np.concatenate([p[k] for p in trips_parts]) for k in trips_parts[0]}
        self.maint_rows = maint_rows
        self.fault_log = fault_log
        self.date_ids = date_ids

    # ---- trips -> DataFrame ---------------------------------------------
    def build_trips(self) -> pd.DataFrame:
        t = self.trips_raw
        # chronological order: day, hour, bus
        order = np.lexsort((t["bus"], t["hour"], t["day"]))
        for k in t:
            t[k] = t[k][order]
        n = len(order)
        self.trip_ids = self.uuids(n)
        self.n_trips = n
        return pd.DataFrame(
            {
                "trip_id": self.trip_ids,
                "route_id": self.route_ids[t["route"]],
                "bus_id": self.bus_ids[t["bus"]],
                "depot_id": self.depot_ids[self.bus_depot_idx[t["bus"]]],
                "date_id": self.date_ids[t["day"]],
                "time_id": t["hour"] * 100,
                "distance_km": t["dist"],
                "duration_minutes": t["duration"],
                "passengers_count": t["passengers"],
                "occupancy_rate": t["occ"],
                "status": t["status"],
                "delay_minutes": t["delay"],
                "revenue": t["revenue"],
                "operating_cost": t["cost"],
                "fuel_energy_kwh": t["kwh"],
                "created_at": self.created_at,
            }
        )

    # ---- energy ------------------------------------------------------------
    def build_energy(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        t, rng = self.trips_raw, self.rng
        ok = t["status"] != "cancelled"
        idx = np.where(ok)[0]
        bus, day, hour = t["bus"][idx], t["day"][idx], t["hour"][idx]
        kwh = t["kwh"][idx]
        cap_kwh = self.bus_battery_kwh[bus]
        drop = kwh / cap_kwh * 100
        # battery state of charge per bus-day; opportunity charge whenever 55% has been used
        key = bus.astype(np.int64) * 100000 + day
        order = np.lexsort((hour, key))  # trips already chronological; be explicit
        idx, bus, day, hour, kwh, cap_kwh, drop, key = (a[order] for a in (idx, bus, day, hour, kwh, cap_kwh, drop, key))
        cum = np.cumsum(drop)
        first = np.r_[True, key[1:] != key[:-1]]
        start_cum = np.maximum.accumulate(np.where(first, cum - drop, 0))
        cum_before = cum - drop - start_cum
        cum_after = cum - start_cum
        seg_b = np.floor(cum_before / 55)
        seg_a = np.floor(cum_after / 55)
        lvl_before = np.round(100 - (cum_before - seg_b * 55), 2)
        lvl_after = np.round(np.clip(lvl_before - drop, 0, 100), 2)
        dist = t["dist"][idx]
        epk = np.round(np.where(dist > 0, kwh / np.maximum(dist, 1e-9), 0), 2)

        discharge = pd.DataFrame(
            {
                "trip_idx": idx, "bus": bus, "day": day, "hour": hour, "kwh": kwh, "epk": epk,
                "status": "discharging", "before": lvl_before, "after": lvl_after,
                "duration": np.nan, "station": None,
            }
        )
        # opportunity charging after trips that crossed a 55% boundary (only at depots with chargers)
        charge_mask = (seg_a > seg_b)
        last_of_day = np.r_[key[1:] != key[:-1], True]
        overnight_mask = last_of_day & ~charge_mask
        charge_sel = np.where(charge_mask | overnight_mask)[0]
        c_before = lvl_after[charge_sel]
        c_after = np.round(np.clip(rng.uniform(94, 100, len(charge_sel)), c_before, 100), 2)
        c_kwh = np.round((c_after - c_before) / 100 * cap_kwh[charge_sel] / 0.92, 2)
        charger_kw = np.where(overnight_mask[charge_sel], 80.0, 150.0)
        c_dur = np.round(c_kwh / charger_kw * 60 + rng.uniform(5, 15, len(charge_sel))).astype(int)
        c_hour = np.where(overnight_mask[charge_sel], 23, np.minimum(hour[charge_sel] + 1, 23))
        dep = self.bus_depot_idx[bus[charge_sel]]
        # depots without chargers send buses to the main depot's station
        dep = np.where(self.depot_has_charging[dep], dep, 0)
        port = rng.integers(1, 7, len(charge_sel))
        stations = np.array([f"CS-{d + 1:03d}-{p:02d}" for d, p in zip(dep, port)], dtype=object)
        charge = pd.DataFrame(
            {
                "trip_idx": idx[charge_sel], "bus": bus[charge_sel], "day": day[charge_sel], "hour": c_hour,
                "kwh": c_kwh, "epk": 0.0, "status": "charging", "before": c_before, "after": c_after,
                "duration": c_dur, "station": stations,
            }
        )
        # a little idle telemetry (bus parked, auxiliary load) for completeness
        idle_sel = np.where(rng.random(len(idx)) < 0.03)[0]
        idle = pd.DataFrame(
            {
                "trip_idx": idx[idle_sel], "bus": bus[idle_sel], "day": day[idle_sel],
                "hour": np.minimum(hour[idle_sel] + 1, 23),
                "kwh": np.round(rng.uniform(0.5, 3.0, len(idle_sel)), 2), "epk": 0.0, "status": "idle",
                "before": lvl_after[idle_sel], "after": np.round(np.clip(lvl_after[idle_sel] - 0.5, 0, 100), 2),
                "duration": np.nan, "station": None,
            }
        )
        e = pd.concat([discharge, charge, idle], ignore_index=True)
        e = e.sort_values(["day", "hour", "bus", "status"], kind="stable").reset_index(drop=True)
        n = len(e)
        is_charge = (e["status"] == "charging").to_numpy()
        session = np.full(n, None, dtype=object)
        session[is_charge] = self.uuids(int(is_charge.sum()))
        energy_ids = self.uuids(n)
        out = pd.DataFrame(
            {
                "energy_id": energy_ids,
                "trip_id": self.trip_ids[e["trip_idx"].to_numpy()],
                "bus_id": self.bus_ids[e["bus"].to_numpy()],
                "date_id": self.date_ids[e["day"].to_numpy()],
                "time_id": e["hour"].to_numpy() * 100,
                "charging_session_id": session,
                "kwh_consumed": e["kwh"].to_numpy(),
                "energy_per_km": e["epk"].to_numpy(),
                "charging_status": e["status"].to_numpy(),
                "battery_level_before": e["before"].to_numpy(),
                "battery_level_after": e["after"].to_numpy(),
                "charging_duration_minutes": e["duration"].astype("Int64"),
                "station_id": e["station"].to_numpy(),
                "created_at": self.created_at,
            }
        )
        # ground truth for anomaly-detector evaluation (not loaded into the DB)
        truth = pd.DataFrame(
            {
                "trip_id": self.trip_ids,
                "bus_id": self.bus_ids[t["bus"]],
                "date_id": self.date_ids[t["day"]],
                "is_spike": t["spike"],
                "in_fault_episode": t["fault"],
            }
        )
        truth = truth[truth["is_spike"] | truth["in_fault_episode"]]
        return out, truth

    # ---- maintenance -------------------------------------------------------
    def build_maintenance(self) -> pd.DataFrame:
        m = pd.DataFrame(self.maint_rows)
        cols = ["maintenance_id", "bus_id", "date_id", "issue_type", "severity", "description", "cost",
                "hours_downtime", "resolved_at", "resolution_status", "created_at"]
        if m.empty:
            return pd.DataFrame(columns=cols)
        m = m.sort_values(["date_id", "bus"], kind="stable").reset_index(drop=True)
        m.insert(0, "maintenance_id", self.uuids(len(m)))
        m.insert(1, "bus_id", self.bus_ids[m.pop("bus").to_numpy()])
        m["created_at"] = self.created_at
        return m[cols]

    # ---- customers + bookings ------------------------------------------------
    def build_customers_base(self) -> None:
        n = self.cfg["num_customers"]
        rng = self.rng
        seg = rng.choice(["frequent", "occasional", "new", "corporate"], size=n, p=[0.18, 0.47, 0.25, 0.10])
        window = (self.end - self.start).days
        reg_offset = np.where(
            seg == "new",
            rng.integers(max(0, window - 120), window + 1, n),       # joined in the last ~4 months
            rng.integers(-730, max(1, window - 120), n),             # joined before / during window
        )
        order = np.argsort(reg_offset, kind="stable")                # sort customers by registration
        self.cust_seg = seg[order]
        self.cust_reg_offset = reg_offset[order]
        propensity = {"frequent": 12.0, "corporate": 8.0, "occasional": 2.0, "new": 3.0}
        w = np.array([propensity[s] for s in self.cust_seg]) * rng.lognormal(0, 0.5, n)
        self.cust_cumw = np.cumsum(w)
        self.cust_ids = self.uuids(n)

    def write_bookings(self, path: Path) -> dict:
        """Bookings are generated and written in day-chunks to keep memory flat at PRD scale."""
        cfg, rng, t = self.cfg, self.rng, self.trips_raw
        n_c = len(self.cust_ids)
        n_bookings_c = np.zeros(n_c, dtype=np.int64)
        spent_c = np.zeros(n_c)
        last_day_c = np.full(n_c, -10**6)
        first_day_c = np.full(n_c, 10**6)
        days = t["day"]
        n_days = len(self.date_ids)
        window_end_day = n_days - 1
        total_rows = 0
        status_counts = {"confirmed": 0, "cancelled": 0, "completed": 0}
        header = True
        chunk_days = 31
        cols = ["booking_id", "trip_id", "customer_id", "bus_id", "route_id", "depot_id", "date_id", "time_id",
                "booking_value", "booking_status", "booking_timestamp", "seats_booked", "payment_method", "created_at"]
        with open(path, "w", newline="", encoding="utf-8") as fh:
            for d0 in range(0, n_days, chunk_days):
                sel = np.where((days >= d0) & (days < d0 + chunk_days))[0]
                if len(sel) == 0:
                    continue
                occ = t["occ"][sel] / 100
                lam = cfg["bookings_per_trip"] * (0.4 + 1.2 * occ)
                cancelled_trip = t["status"][sel] == "cancelled"
                lam = np.where(cancelled_trip, cfg["bookings_per_trip"] * 0.6, lam)
                nb = rng.poisson(lam)
                # never more booked seats than passengers on a running trip
                nb = np.where(cancelled_trip, nb, np.minimum(nb, t["passengers"][sel]))
                trip_i = np.repeat(sel, nb)
                m = len(trip_i)
                if m == 0:
                    continue
                bday = days[trip_i]
                # eligible customers: registered on/before the trip date (customers sorted by reg date)
                k = np.searchsorted(self.cust_reg_offset, bday, side="right")
                k = np.maximum(k, 1)
                u = rng.random(m) * self.cust_cumw[k - 1]
                cust = np.minimum(np.searchsorted(self.cust_cumw, u, side="right"), k - 1)
                seats = rng.choice([1, 2, 3, 4], size=m, p=[0.74, 0.19, 0.05, 0.02])
                fare = self.route_fare[t["route"][trip_i]]
                value = np.round(seats * fare, 2)
                trip_cancel = t["status"][trip_i] == "cancelled"
                own_cancel = rng.random(m) < 0.055
                recent = bday > window_end_day - 14
                status = np.where(trip_cancel | own_cancel, "cancelled", np.where(recent, "confirmed", "completed"))
                seg = self.cust_seg[cust]
                lead_h = rng.exponential(np.where(seg == "frequent", 18, np.where(seg == "corporate", 30, 44)), m)
                hour = t["hour"][trip_i]
                trip_dt = np.array(
                    [np.datetime64(self.start) + np.timedelta64(int(dd), "D") for dd in bday], dtype="datetime64[s]"
                ) + (hour.astype("timedelta64[h]")).astype("timedelta64[s]")
                ts = trip_dt - (lead_h * 3600).astype("timedelta64[s]")
                pay = np.where(
                    seg == "corporate", "card",
                    rng.choice(["card", "digital_wallet", "cash"], size=m, p=[0.42, 0.43, 0.15]),
                )
                b = t["bus"][trip_i]
                chunk = pd.DataFrame(
                    {
                        "booking_id": self.uuids(m),
                        "trip_id": self.trip_ids[trip_i],
                        "customer_id": self.cust_ids[cust],
                        "bus_id": self.bus_ids[b],
                        "route_id": self.route_ids[t["route"][trip_i]],
                        "depot_id": self.depot_ids[self.bus_depot_idx[b]],
                        "date_id": self.date_ids[bday],
                        "time_id": hour * 100,
                        "booking_value": value,
                        "booking_status": status,
                        "booking_timestamp": pd.to_datetime(ts).strftime("%Y-%m-%d %H:%M:%S"),
                        "seats_booked": seats,
                        "payment_method": pay,
                        "created_at": self.created_at,
                    },
                    columns=cols,
                )
                chunk.to_csv(fh, header=header, index=False)
                header = False
                total_rows += m
                for s in status_counts:
                    status_counts[s] += int((status == s).sum())
                live = status != "cancelled"
                np.add.at(n_bookings_c, cust[live], 1)
                np.add.at(spent_c, cust[live], value[live])
                np.maximum.at(last_day_c, cust[live], bday[live])
                np.minimum.at(first_day_c, cust[live], bday[live])
        self.cust_n_bookings, self.cust_spent = n_bookings_c, spent_c
        self.cust_last_day, self.cust_first_day = last_day_c, first_day_c
        return {"rows": total_rows, "status_counts": status_counts}

    def build_customers(self) -> pd.DataFrame:
        rng = self.rng
        n = len(self.cust_ids)
        window_end = (self.end - self.start).days
        reg_dates = [(self.start + timedelta(days=int(o))).isoformat() for o in self.cust_reg_offset]
        total_b = self.cust_n_bookings
        spent = np.round(self.cust_spent, 2)
        tenure_days = np.maximum(window_end - self.cust_reg_offset, 30)
        monthly = spent / (tenure_days / 30.4)
        recency = np.where(total_b > 0, window_end - self.cust_last_day, 10**4)
        churn = np.where(recency > 90, "high", np.where(recency > 30, "medium", "low"))
        retention = {"low": 0.85, "medium": 0.6, "high": 0.25}
        # CLV = realised spend + expected next 24 months at current run-rate * retention probability
        clv = np.round(spent + monthly * 24 * np.array([retention[c] for c in churn]), 2)
        fn = rng.integers(0, len(FIRST_NAMES), n)
        ln = rng.integers(0, len(LAST_NAMES), n)
        first = np.array(FIRST_NAMES, dtype=object)[fn]
        last = np.array(LAST_NAMES, dtype=object)[ln]
        email = [f"{fi.lower()}.{la.lower()}{i + 1}@example.com" for i, (fi, la) in enumerate(zip(first, last))]
        return pd.DataFrame(
            {
                "customer_id": self.cust_ids,
                "first_name": first,
                "last_name": last,
                "email": email,
                "customer_segment": self.cust_seg,
                "registration_date": reg_dates,
                "total_bookings": total_b,
                "total_spent": spent,
                "lifetime_value": clv,
                "repeat_customer": total_b > 1,
                "churn_risk": churn,
                "created_at": self.created_at,
                "updated_at": self.created_at,
            }
        )

    # ---- orchestration -----------------------------------------------------
    def run(self) -> dict:
        t0 = time.time()
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "_truth").mkdir(exist_ok=True)
        cfg = self.cfg
        self.log("=" * 64)
        self.log("VOLTERRA SYNTHETIC DATA GENERATOR")
        self.log(f"  window {cfg['start_date']} -> {cfg['end_date']} | buses {cfg['num_buses']} | "
                 f"routes {cfg['num_routes']} | depots {cfg['num_depots']} | customers {cfg['num_customers']:,}")
        self.log("=" * 64)
        counts: dict[str, int] = {}

        def save(name: str, df: pd.DataFrame) -> None:
            df.to_csv(self.out / f"{name}.csv", index=False)
            counts[name] = len(df)
            self.log(f"  {name:<18} {len(df):>12,} rows")

        self.log("[1/4] dimensions")
        depots = self.build_depots()
        buses = self.build_buses(depots)
        routes = self.build_routes(depots)
        dates = self.build_dates()
        times = self.build_times(self.created_at)
        self.build_customers_base()

        self.log("[2/4] simulating daily operations (trips, wear, maintenance)")
        self.simulate_operations(dates)
        trips = self.build_trips()
        energy, truth = self.build_energy()
        maint = self.build_maintenance()

        # derived dimension attributes (consistent with the facts)
        buses["current_mileage"] = np.round(self.daily_km.sum(axis=0) + self.bus_age_start.clip(0) * 52000, 2)
        depots["current_bus_count"] = np.bincount(self.bus_depot_idx, minlength=len(depots))

        self.log("[3/4] bookings (chunked)")
        b = self.write_bookings(self.out / "fact_bookings.csv")
        counts["fact_bookings"] = b["rows"]
        customers = self.build_customers()

        self.log("[4/4] writing CSVs")
        for name, df in [("dim_depot", depots), ("dim_bus", buses), ("dim_route", routes),
                         ("dim_customer", customers), ("dim_date", dates), ("dim_time", times),
                         ("fact_trips", trips), ("fact_energy", energy), ("fact_maintenance", maint)]:
            save(name, df)
        self.log(f"  {'fact_bookings':<18} {b['rows']:>12,} rows")
        truth.to_csv(self.out / "_truth" / "energy_anomaly_truth.csv", index=False)
        pd.DataFrame(
            [{"bus_id": self.bus_ids[bb], "start_date_id": int(self.date_ids[s]),
              "end_date_id": int(self.date_ids[min(e, len(self.date_ids) - 1)])} for bb, s, e in self.fault_log]
        ).to_csv(self.out / "_truth" / "fault_episodes.csv", index=False)

        summary = {
            "generated_by": "scripts/generate_data.py",
            "config": cfg,
            "record_counts": {k: counts[k] for k in TABLE_ORDER},
            "total_records": int(sum(counts.values())),
            "booking_status_counts": b["status_counts"],
            "elapsed_seconds": round(time.time() - t0, 1),
        }
        with open(self.out / "generation_summary.json", "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2, default=str)
        self.log(f"Done: {summary['total_records']:,} records in {summary['elapsed_seconds']}s -> {self.out}")
        return summary


def load_config(profile: str, config_path: str | None) -> dict:
    if profile not in PROFILES:
        raise SystemExit(f"Unknown profile '{profile}'. Choose from: {', '.join(PROFILES)}")
    cfg = copy.deepcopy(BASE_CONFIG)
    cfg.update(copy.deepcopy(PROFILES[profile]))
    if config_path:
        import yaml

        with open(config_path, "r", encoding="utf-8") as fh:
            cfg.update(yaml.safe_load(fh) or {})
    cfg["profile"] = profile
    return cfg


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate VOLTERRA synthetic star-schema data")
    p.add_argument("--profile", default=os.getenv("VOLTERRA_DATA_PROFILE", "dev"), choices=list(PROFILES))
    p.add_argument("--config", help="optional YAML file overriding profile settings")
    p.add_argument("--out", default="data", help="output directory (default: ./data)")
    p.add_argument("--seed", type=int, help="override the random seed")
    p.add_argument("--quiet", action="store_true")
    a = p.parse_args(argv)
    cfg = load_config(a.profile, a.config)
    if a.seed is not None:
        cfg["seed"] = a.seed
    SyntheticDataGenerator(cfg, a.out, verbose=not a.quiet).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
