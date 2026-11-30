import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PreprocessingParams:
    """Fitted preprocessing parameters loaded from preprocessing.json."""

    schema_version: int
    variant: str
    feature_order: list[str]
    log1p_features: list[str]
    mean: np.ndarray
    scale: np.ndarray
    log1p_indices: tuple[int, ...]


def load_preprocessing(path: str | Path) -> PreprocessingParams:
    """Load preprocessing parameters from a preprocessing.json file."""
    with Path(path).open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)

    feature_order = list(data["feature_order"])
    log1p_features = list(data.get("log1p_features", []))
    feature_index = {name: idx for idx, name in enumerate(feature_order)}
    log1p_indices = tuple(feature_index[name] for name in log1p_features if name in feature_index)

    mean = np.asarray(data["mean"], dtype=np.float64)
    scale = np.asarray(data["scale"], dtype=np.float64)
    if mean.shape != (len(feature_order),) or scale.shape != (len(feature_order),):
        raise ValueError("mean and scale lengths must match feature_order")

    return PreprocessingParams(
        schema_version=int(data.get("schema_version", 1)),
        variant=str(data.get("variant", "p0")),
        feature_order=feature_order,
        log1p_features=log1p_features,
        mean=mean,
        scale=scale,
        log1p_indices=log1p_indices,
    )


def apply_preprocessing(
    df_or_array: pd.DataFrame | np.ndarray,
    params: PreprocessingParams,
) -> np.ndarray:
    """Apply log1p + standardization in float64 and return a float32 array."""
    if isinstance(df_or_array, pd.DataFrame):
        if len(df_or_array) == 0:
            return np.empty((0, len(params.feature_order)), dtype=np.float32)
        x = df_or_array[params.feature_order].to_numpy(dtype=np.float64, copy=True)
    else:
        arr = np.asarray(df_or_array, dtype=np.float64)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[0] == 0:
            return np.empty((0, len(params.feature_order)), dtype=np.float32)
        if arr.shape[1] != len(params.feature_order):
            raise ValueError(f"Expected {len(params.feature_order)} features, got {arr.shape[1]}")
        x = arr.copy()

    if params.log1p_indices:
        idx = list(params.log1p_indices)
        x[:, idx] = np.log1p(np.maximum(x[:, idx], 0.0))

    z = (x - params.mean) / params.scale
    return z.astype(np.float32)
