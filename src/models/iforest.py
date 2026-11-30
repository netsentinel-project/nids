"""Isolation Forest anomaly detector skeleton.

Owner checklist:
- Fit `sklearn.ensemble.IsolationForest(random_state=config.SEED, **params)` on `X`.
- Return `-model.score_samples(X)` in `score(X)` so higher = more anomalous.
- Export to `out_dir / "model.onnx"` with `skl2onnx` (float32 input `[None, d]`).
- Record exact `onnx_output_name` and `score_sign` (typically `-1`) in `export()` return dict.
"""

from pathlib import Path
from typing import Any

import numpy as np

from src.models.base import AnomalyModel


class IsolationForestModel(AnomalyModel):
    """Skeleton for the Isolation Forest anomaly detector."""

    name: str = "iforest"

    def fit(self, X: np.ndarray) -> "IsolationForestModel":
        raise NotImplementedError("owner: implement")

    def score(self, X: np.ndarray) -> np.ndarray:
        raise NotImplementedError("owner: implement")

    def export(self, out_dir: Path) -> dict[str, Any]:
        raise NotImplementedError("owner: implement")
