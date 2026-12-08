"""Local Outlier Factor anomaly detector."""

from pathlib import Path
from typing import Any

import numpy as np
from sklearn.neighbors import LocalOutlierFactor

from src.core import config
from src.models.base import AnomalyModel


class LOFModel(AnomalyModel):
    """LOF detector with a train-fitted correlation filter."""

    name: str = "lof"

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self.keep_idx_: np.ndarray | None = None
        self.model_: LocalOutlierFactor | None = None

    def fit(self, X: np.ndarray) -> "LOFModel":
        """Fit LOF on correlation-filtered, preprocessed benign training flows."""
        arr = np.asarray(X)
        corr = np.nan_to_num(np.abs(np.corrcoef(arr, rowvar=False)))
        drop = np.where((np.triu(corr, k=1) > 0.95).any(axis=0))[0]
        self.keep_idx_ = np.setdiff1d(np.arange(arr.shape[1]), drop)
        X_filtered = arr[:, self.keep_idx_]

        max_train_rows = int(self.params.get("max_train_rows", len(X_filtered)))
        n_train_rows = min(len(X_filtered), max_train_rows)
        rng = np.random.default_rng(config.SEED)
        train_idx = rng.choice(len(X_filtered), size=n_train_rows, replace=False)

        self.model_ = LocalOutlierFactor(
            n_neighbors=int(self.params.get("n_neighbors", 10)),
            metric=str(self.params.get("metric", "euclidean")),
            novelty=True,
        ).fit(X_filtered[train_idx])
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        """Return anomaly scores; higher values indicate more anomalous flows."""
        if self.keep_idx_ is None or self.model_ is None:
            raise RuntimeError("LOFModel must be fitted before calling score()")
        arr = np.asarray(X)
        return -self.model_.score_samples(arr[:, self.keep_idx_])

    def export(self, out_dir: Path) -> dict[str, Any]:
        """Raise until a portable LOF export is implemented."""
        if self.model_ is None or self.keep_idx_ is None:
            raise RuntimeError("LOFModel must be fitted before calling export()")
        raise NotImplementedError(
            f"LOF ONNX export is not implemented; model export directory was {out_dir}"
        )

    # TODO(onnx): convert only self.model_ after applying self.keep_idx_ in NumPy;
    # skl2onnx support for LocalOutlierFactor(novelty=True) is unverified.
