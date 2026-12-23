"""Synthetic data quality (docs/TESTING.md §2)."""
from __future__ import annotations

import hashlib
import json

import pandas as pd

import generate_data
import validate_data


def test_validator_passes_on_generated_data(test_data_dir):
    v = validate_data.DataValidator(test_data_dir)
    ok = v.validate_all()
    assert ok, [f"{c.category}: {c.name} ({c.detail})" for c in v.report.failures]
    # every documented category actually ran
    cats = {c.category for c in v.report.checks}
    assert {"grain", "nullability", "domain", "range", "referential", "consistency", "kpi", "pattern"} <= cats


def test_generation_is_deterministic(tmp_path):
    cfg = generate_data.load_config("test", None)
    cfg.update(num_customers=200, num_buses=5, num_routes=3, num_depots=2, end_date="2025-01-31")
    digests = []
    for i in range(2):
        out = tmp_path / f"run{i}"
        generate_data.SyntheticDataGenerator(cfg, out, verbose=False).run()
        h = hashlib.sha256()
        for t in generate_data.TABLE_ORDER:
            h.update((out / f"{t}.csv").read_bytes())
        digests.append(h.hexdigest())
    assert digests[0] == digests[1]


def test_summary_counts_match_files(test_data_dir):
    summary = json.loads((test_data_dir / "generation_summary.json").read_text())
    for table, n in summary["record_counts"].items():
        assert len(pd.read_csv(test_data_dir / f"{table}.csv")) == n, table


def test_validator_detects_broken_data(test_data_dir, tmp_path):
    """The validator must fail on orphaned foreign keys and out-of-range values."""
    import shutil

    for f in test_data_dir.glob("*.csv"):
        shutil.copy(f, tmp_path / f.name)
    trips = pd.read_csv(tmp_path / "fact_trips.csv")
    trips.loc[0, "route_id"] = "00000000-0000-4000-8000-000000000000"
    trips.loc[1, "occupancy_rate"] = 140
    trips.to_csv(tmp_path / "fact_trips.csv", index=False)
    v = validate_data.DataValidator(tmp_path)
    assert not v.validate_all()
    failed = {c.name for c in v.report.failures}
    assert "fact_trips.route_id -> dim_route.route_id" in failed
    assert any(n.startswith("fact_trips.occupancy_rate") for n in failed)


def test_dimension_conventions(test_data_dir):
    times = pd.read_csv(test_data_dir / "dim_time.csv")
    assert list(times.time_id) == [h * 100 for h in range(24)]
    dates = pd.read_csv(test_data_dir / "dim_date.csv")
    assert (pd.to_datetime(dates.full_date).dt.strftime("%Y%m%d").astype(int) == dates.date_id).all()
    assert set(dates.day_of_week_num) <= set(range(1, 8))
