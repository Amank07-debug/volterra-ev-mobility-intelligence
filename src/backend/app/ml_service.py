"""Loads trained model artifacts (written by src/ml/volterra_ml/train.py) for inference."""
from __future__ import annotations

import json
import threading
from pathlib import Path

import joblib
import pandas as pd

from .config import get_settings

_lock = threading.Lock()
_cache: dict[str, object] = {}


def model_dir() -> Path:
    return Path(get_settings().ml_model_dir)


def _load(name: str):
    path = model_dir() / name
    if not path.exists():
        return None
    mtime = path.stat().st_mtime
    key = f"{name}:{mtime}"
    with _lock:
        if key not in _cache:
            for k in [k for k in _cache if k.startswith(f"{name}:")]:
                del _cache[k]
            if name.endswith(".joblib"):
                _cache[key] = joblib.load(path)
            elif name.endswith(".json"):
                _cache[key] = json.loads(path.read_text(encoding="utf-8"))
            elif name.endswith(".csv"):
                _cache[key] = pd.read_csv(path)
        return _cache[key]


def demand_bundle():
    return _load("demand_model.joblib")


def metrics(model: str) -> dict | None:
    return _load(f"{model}_metrics.json")


def backtest() -> pd.DataFrame | None:
    return _load("demand_backtest.csv")


def models_loaded() -> bool:
    return demand_bundle() is not None
