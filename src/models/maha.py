"""Mahalanobis distance anomaly detector skeleton.

Owner checklist:
- Fit feature mean and covariance using pseudo-inverse (`np.linalg.pinv`) or shrinkage
  (e.g. `sklearn.covariance.LedoitWolf`) and state which one in this docstring.
- Return Mahalanobis distance `sqrt(max((x - mean) @ inv_cov @ (x - mean), 0))` in `score(X)`.
- Export `out_dir / "model.npz"` containing `mean` (shape `(d,)`) and `inv_cov` (shape `(d, d)`).
"""

from pathlib import Path
from typing import Any

import numpy as np

from src.models.base import AnomalyModel


class MahalanobisModel(AnomalyModel):
    """Skeleton for the Mahalanobis distance anomaly detector."""

    name: str = "maha"

    def fit(self, X: np.ndarray) -> "MahalanobisModel":
        raise NotImplementedError("owner: implement")

    def score(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError("owner: implement")

    def export(self, out_dir: Path) -> dict[str, Any]:
        raise NotImplementedError("owner: implement")
