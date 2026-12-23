"""Shared fixtures (docs/TESTING.md).

Database-backed tests need a disposable PostgreSQL database named in
TEST_DATABASE_URL (it is wiped and reloaded); without it they are skipped.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "src" / "backend", ROOT / "src" / "ml"):
    sys.path.insert(0, str(p))

import generate_data  # noqa: E402
import load_to_db  # noqa: E402


@pytest.fixture(scope="session")
def test_data_dir(tmp_path_factory) -> Path:
    """Small deterministic dataset generated once per test session."""
    out = tmp_path_factory.mktemp("volterra_data")
    cfg = generate_data.load_config("test", None)
    generate_data.SyntheticDataGenerator(cfg, out, verbose=False).run()
    return out


@pytest.fixture(scope="session")
def db_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set - skipping database tests")
    return url


@pytest.fixture(scope="session")
def loaded_db(db_url, test_data_dir) -> str:
    """Schema recreated and test data loaded into the test database."""
    load_to_db.load(db_url, test_data_dir, reset=True, schema_file=ROOT / "scripts" / "schema.sql", verbose=False)
    return db_url


@pytest.fixture(scope="session")
def trained_models(loaded_db, test_data_dir, tmp_path_factory):
    """Train all models on the test database into a temp model dir."""
    from volterra_ml import train

    models_dir = tmp_path_factory.mktemp("models")
    train.main(["--database-url", loaded_db, "--models-dir", str(models_dir),
                "--truth-dir", str(test_data_dir / "_truth"), "--results-doc", ""])
    return models_dir


@pytest.fixture(scope="session")
def api_client(loaded_db, trained_models):
    """FastAPI TestClient bound to the test database (cache disabled, auth off)."""
    os.environ.update(DATABASE_URL=loaded_db, ML_MODEL_DIR=str(trained_models), CACHE_TTL_SECONDS="0",
                      API_TOKEN_SECRET="", ANTHROPIC_API_KEY="")
    from app import db
    from app.config import get_settings

    get_settings.cache_clear()
    db.reset_engine()
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        yield client
    db.reset_engine()
