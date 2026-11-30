"""Base interface for anomaly detection models."""

from pathlib import Path
from typing import Any

import numpy as np


class AnomalyModel:
    """Common interface for all anomaly detectors (`fit`, `score`, `export`)."""

    name: str = "base"

    def __init__(self, **params: Any) -> None:
        self.params = dict(params)

    def fit(self, X: np.ndarray) -> "AnomalyModel":
        """Fit the model on preprocessed benign training flows (`float32`)."""
        raise NotImplementedError

    def score(self, X: np.ndarray) -> np.ndarray:
        """Return 1D anomaly scores (`float64`/`float32`); higher = more anomalous."""
        raise NotImplementedError

    def export(self, out_dir: Path) -> dict[str, Any]:
        """Export portable model artifact (`model.onnx` or `model.npz`) into `out_dir`."""
        raise NotImplementedError
