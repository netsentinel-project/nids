"""Preprocessing fit, transform, and JSON serialization (P0 and P1)."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.core import config


def fit_preprocessing(train_features_df: pd.DataFrame, variant: str) -> dict[str, Any]:
    """Fit P0 or P1 preprocessing parameters on benign training features only."""
    if variant not in config.PREP_VARIANTS:
        raise ValueError(
            f"Unknown preprocessing variant {variant!r}; expected {config.PREP_VARIANTS}"
        )
    if train_features_df.empty:
        raise ValueError("Cannot fit preprocessing on an empty training DataFrame")

    vals = train_features_df.to_numpy(dtype=np.float64)
    raw_stds = np.std(vals, axis=0, ddof=0)

    feature_order: list[str] = []
    kept_indices: list[int] = []
    for idx, col in enumerate(train_features_df.columns):
        if raw_stds[idx] > 0.0:
            feature_order.append(str(col))
            kept_indices.append(idx)

    if not feature_order:
        raise ValueError("All features have zero variance in training data")

    kept = vals[:, kept_indices].copy()

    log1p_features: list[str] = []
    if variant == "p1":
        for j, col in enumerate(feature_order):
            col_vals = kept[:, j]
            col_min = float(np.min(col_vals))
            col_skew = float(stats.skew(col_vals, bias=True))
            if col_min >= 0.0 and abs(col_skew) > config.SKEW_THRESHOLD:
                log1p_features.append(col)
                kept[:, j] = np.log1p(np.maximum(col_vals, 0.0))

    mean = np.mean(kept, axis=0)
    std = np.std(kept, axis=0, ddof=0)
    scale = np.maximum(std, 1e-8)

    return {
        "schema_version": 1,
        "variant": variant,
        "feature_order": feature_order,
        "log1p_features": log1p_features,
        "mean": mean.tolist(),
        "scale": scale.tolist(),
    }


def apply_preprocessing(X: pd.DataFrame | np.ndarray, params: dict[str, Any]) -> np.ndarray:
    """Apply fitted preprocessing parameters and return a float32 array."""
    feature_order: list[str] = params["feature_order"]
    if isinstance(X, pd.DataFrame):
        missing = [col for col in feature_order if col not in X.columns]
        if missing:
            raise ValueError(f"Missing required feature columns: {missing}")
        arr = X[feature_order].to_numpy(dtype=np.float64, copy=True)
    else:
        arr = np.asarray(X, dtype=np.float64).copy()
        if arr.ndim != 2 or arr.shape[1] != len(feature_order):
            raise ValueError(
                f"Expected 2D array with {len(feature_order)} columns, got shape {arr.shape}"
            )

    log1p_set = set(params.get("log1p_features", []))
    for idx, col in enumerate(feature_order):
        if col in log1p_set:
            arr[:, idx] = np.log1p(np.maximum(arr[:, idx], 0.0))

    mean = np.asarray(params["mean"], dtype=np.float64)
    scale = np.asarray(params["scale"], dtype=np.float64)
    z = (arr - mean) / scale
    return z.astype(np.float32)


def save_preprocessing(params: dict[str, Any], path: Path) -> None:
    """Write preprocessing parameters to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(params, indent=2) + "\n", encoding="utf-8")


def load_preprocessing(path: Path) -> dict[str, Any]:
    """Load preprocessing parameters from JSON."""
    return json.loads(path.read_text(encoding="utf-8"))
