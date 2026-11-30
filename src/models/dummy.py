"""Dummy baseline model used only by tests and pipeline smoke runs."""

from pathlib import Path
from typing import Any

import numpy as np

from src.models.base import AnomalyModel


class DummyModel(AnomalyModel):
    """Stores the training feature mean and scores by Euclidean distance."""

    name: str = "dummy"

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self.mean_: np.ndarray | None = None

    def fit(self, X: np.ndarray) -> "DummyModel":
        """Store per-feature mean of preprocessed benign training flows."""
        arr = np.asarray(X, dtype=np.float64)
        self.mean_ = np.mean(arr, axis=0)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        """Compute Euclidean distance from the training mean (higher = more anomalous)."""
        if self.mean_ is None:
            raise RuntimeError("DummyModel must be fitted before calling score()")
        diff = np.asarray(X, dtype=np.float64) - self.mean_
        return np.sqrt(np.sum(diff * diff, axis=1))

    def export(self, out_dir: Path) -> dict[str, Any]:
        """Export `model.npz` with `mean` and identity `inv_cov`."""
        if self.mean_ is None:
            raise RuntimeError("DummyModel must be fitted before calling export()")
        out_dir.mkdir(parents=True, exist_ok=True)
        inv_cov = np.eye(self.mean_.shape[0], dtype=np.float64)
        np.savez(out_dir / "model.npz", mean=self.mean_, inv_cov=inv_cov)
        return {
            "format": "npz",
            "file": "model.npz",
            "score_sign": 1,
            "onnx_output_name": None,
        }
