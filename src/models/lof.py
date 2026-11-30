"""Local Outlier Factor (LOF) anomaly detector skeleton.

Owner checklist:
- Subsample training rows to `config.MODEL_PARAMS["lof"]["max_train_rows"]` with `config.SEED` (42).
- Fit `sklearn.neighbors.LocalOutlierFactor(novelty=True, ...)`.
- Return `-model.score_samples(X)` in `score(X)` so higher = more anomalous.
- Export to `out_dir / "model.onnx"` with `skl2onnx`; check ONNX export on day 3.
"""

from pathlib import Path
from typing import Any

import numpy as np

from src.models.base import AnomalyModel


class LOFModel(AnomalyModel):
    """Skeleton for the Local Outlier Factor anomaly detector."""

    name: str = "lof"

    def fit(self, X: np.ndarray) -> "LOFModel":
        raise NotImplementedError("owner: implement")

    def score(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError("owner: implement")

    def export(self, out_dir: Path) -> dict[str, Any]:
        raise NotImplementedError("owner: implement")
