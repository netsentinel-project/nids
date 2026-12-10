"""Mahalanobis distance anomaly detector.

Covariance estimator: **Ledoit-Wolf shrinkage** (`sklearn.covariance.LedoitWolf`),
fitted on benign training data only. Shrinkage keeps the covariance well
conditioned (the raw covariance of the flow features is nearly singular),
so its inverse (`precision_`) is stable.

Input contract: `X` is the preprocessed feature matrix produced by the shared
preprocessing step (log1p on skewed features, standardisation fitted on train,
z-scores clipped to +-5). This class does not rescale the data itself.

score(X) returns the Mahalanobis distance
    sqrt(max((x - mean) @ inv_cov @ (x - mean), 0))
(higher = more anomalous).

export(out_dir) writes `out_dir / "model.npz"` with `mean` (d,) and `inv_cov` (d, d).
"""

import hashlib
from pathlib import Path
from typing import Any

import numpy as np

from src.models.base import AnomalyModel


class MahalanobisModel(AnomalyModel):
    """Mahalanobis distance anomaly detector with Ledoit-Wolf shrinkage."""

    name: str = "maha"

    def __init__(self) -> None:
        self.mean_: np.ndarray | None = None
        self.inv_cov_: np.ndarray | None = None
        self.shrinkage_: float | None = None

    def fit(self, X: np.ndarray) -> "MahalanobisModel":
        from sklearn.covariance import LedoitWolf

        X = np.asarray(X, dtype=np.float64)
        lw = LedoitWolf().fit(X)
        self.mean_ = lw.location_
        self.inv_cov_ = lw.precision_
        self.shrinkage_ = float(lw.shrinkage_)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        if self.mean_ is None or self.inv_cov_ is None:
            raise RuntimeError("MahalanobisModel must be fitted before score().")
        D = np.asarray(X, dtype=np.float64) - self.mean_
        d2 = np.einsum("ij,jk,ik->i", D, self.inv_cov_, D)
        return np.sqrt(np.maximum(d2, 0.0))

    def export(self, out_dir: Path) -> dict[str, Any]:
        if self.mean_ is None or self.inv_cov_ is None:
            raise RuntimeError("MahalanobisModel must be fitted before export().")
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "model.npz"
        np.savez(path, mean=self.mean_, inv_cov=self.inv_cov_)
        return {
            "format": "npz",
            "file": path.name,
            "score_sign": 1,
            "onnx_output_name": None,
            "input_feature_count": int(self.mean_.shape[0]),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "estimator": "LedoitWolf",
            "shrinkage": self.shrinkage_,
        }
