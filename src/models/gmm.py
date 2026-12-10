"""Gaussian Mixture Model anomaly detector.

Density estimator: `sklearn.mixture.GaussianMixture` (full covariances), fitted
on benign training data only. Anomaly score = negative log-likelihood
-log p(x) under the mixture (higher = more anomalous).

Input contract: `X` is the preprocessed feature matrix produced by the shared
preprocessing step (log1p on skewed features, standardisation fitted on train,
z-scores clipped to +-5). This class does not rescale the data itself.

export(out_dir) writes `out_dir / "model.npz"` with:
    weights          (K,)       mixture weights
    means            (K, d)     component means
    covariances      (K, d, d)  component covariances
    precisions_chol  (K, d, d)  Cholesky factors of the precisions (used for scoring)
Pure-NumPy scoring from the npz:
    y_k = (x - means[k]) @ precisions_chol[k]
    log N_k = -0.5*(d*log(2*pi) + sum(y_k**2)) + sum(log(diag(precisions_chol[k])))
    score = -logsumexp_k(log(weights[k]) + log N_k)
"""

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
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "model.npz"
        g = self.gmm_
        np.savez(
            path,
            weights=g.weights_,
            means=g.means_,
            covariances=g.covariances_,
            precisions_chol=g.precisions_cholesky_,
        )
        return {
            "name": self.name,
            "path": str(path),
            "n_features": int(g.means_.shape[1]),
            "n_components": int(g.n_components),
            "covariance_type": "full",
            "reg_covar": self.reg_covar,
            "converged": bool(g.converged_),
        }
