"""One-command data + ML pipeline: generate -> validate -> load -> train.

    python scripts/run_pipeline.py --profile dev --database-url postgresql://postgres:postgres@localhost:5432/volterra

--if-empty skips everything when the database already holds data and trained models
(used by the docker-compose `seed` job so restarts are cheap).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src" / "ml")]

import generate_data  # noqa: E402
import load_to_db  # noqa: E402
import validate_data  # noqa: E402


def already_seeded(url: str, models_dir: Path) -> bool:
    import psycopg2

    try:
        with psycopg2.connect(url) as conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.fact_trips') IS NOT NULL")
            if not cur.fetchone()[0]:
                return False
            cur.execute("SELECT EXISTS (SELECT 1 FROM fact_trips) AND EXISTS (SELECT 1 FROM ml_model_registry)")
            seeded = cur.fetchone()[0]
    except psycopg2.Error:
        return False
    return seeded and (models_dir / "demand_model.joblib").exists()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--profile", default=os.getenv("VOLTERRA_DATA_PROFILE", "dev"), choices=list(generate_data.PROFILES))
    p.add_argument("--database-url", default=os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/volterra"))
    p.add_argument("--data-dir", default=str(ROOT / "data"))
    p.add_argument("--models-dir", default=os.getenv("ML_MODEL_DIR", str(ROOT / "models")))
    p.add_argument("--skip-ml", action="store_true")
    p.add_argument("--if-empty", action="store_true", help="do nothing if data and models are already present")
    a = p.parse_args(argv)
    data_dir, models_dir = Path(a.data_dir), Path(a.models_dir)

    if a.if_empty and already_seeded(a.database_url, models_dir):
        print("Database and models already present - nothing to do.")
        return 0

    t0 = time.time()
    print(f"[1/4] generating '{a.profile}' dataset -> {data_dir}")
    if generate_data.main(["--profile", a.profile, "--out", str(data_dir), "--quiet"]) != 0:
        return 1
    print("[2/4] validating")
    if validate_data.main(["--data-dir", str(data_dir)]) != 0:
        print("validation failed - not loading", file=sys.stderr)
        return 1
    print("[3/4] loading into PostgreSQL (schema reset)")
    if load_to_db.main(["--database-url", a.database_url, "--data-dir", str(data_dir), "--reset"]) != 0:
        return 1
    if not a.skip_ml:
        print("[4/4] training ML models")
        from volterra_ml import train

        if train.main(["--database-url", a.database_url, "--models-dir", str(models_dir),
                       "--truth-dir", str(data_dir / "_truth")]) != 0:
            return 1
    print(f"Pipeline finished in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
