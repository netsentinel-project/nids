"""Gaussian Mixture Model anomaly detector.

Density estimator: `sklearn.mixture.GaussianMixture` (full covariances), fitted
on benign training data only. Anomaly score = negative log-likelihood
-log p(x) under the mixture (higher = more anomalous).

Input contract: `X` is the preprocessed feature matrix produced by the shared
preprocessing step (log1p on skewed features, standardisation fitted on train,
z-scores clipped to +-5). This class does not rescale the data itself.

export(out_dir) writes `out_dir / "model.onnx"` with the fitted mixture.
"""

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.mixture import GaussianMixture

from src.models.base import AnomalyModel


class GMMModel(AnomalyModel):
    """Gaussian mixture anomaly detector (score = negative log-likelihood)."""

    name: str = "gmm"

    def __init__(
        self,
        n_components: int = 8,
        reg_covar: float = 1e-4,
        max_iter: int = 200,
        random_state: int = 42,
    ) -> None:
        self.n_components = n_components
        self.reg_covar = reg_covar
        self.max_iter = max_iter
        self.random_state = random_state
        self.gmm_: GaussianMixture | None = None

    def fit(self, X: np.ndarray) -> "GMMModel":
        X = np.asarray(X, dtype=np.float64)
        self.gmm_ = GaussianMixture(
            n_components=self.n_components,
            covariance_type="full",
            reg_covar=self.reg_covar,
            max_iter=self.max_iter,
            random_state=self.random_state,
        ).fit(X)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        if self.gmm_ is None:
            raise RuntimeError("GMMModel must be fitted before score().")
        return -self.gmm_.score_samples(np.asarray(X, dtype=np.float64))

    def export(self, out_dir: Path) -> dict[str, Any]:
        if self.gmm_ is None:
            raise RuntimeError("GMMModel must be fitted before export().")

        import onnx
        from skl2onnx import to_onnx

        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        g = self.gmm_
        onnx_model = to_onnx(
            g,
            np.zeros((1, g.means_.shape[1]), dtype=np.float32),
            target_opset={"": 17, "ai.onnx.ml": 3},
            options={id(g): {"score_samples": True}},
        )
        score_output_name = next(
            (output.name for output in onnx_model.graph.output if output.name == "score_samples"),
            None,
        )
        if score_output_name is None:
            raise RuntimeError("skl2onnx did not expose the GaussianMixture score_samples output")
        onnx.checker.check_model(onnx_model)

        path = out_dir / "model.onnx"
        onnx.save_model(onnx_model, path)
        return {
            "format": "onnx",
            "file": path.name,
            "score_sign": -1,
            "onnx_output_name": score_output_name,
            "input_feature_count": int(g.means_.shape[1]),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "n_components": int(g.n_components),
            "covariance_type": "full",
            "reg_covar": self.reg_covar,
            "converged": bool(g.converged_),
        }
