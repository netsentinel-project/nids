from dataclasses import dataclass
from typing import Literal

import numpy as np

STUB_THRESHOLDS: dict[str, float] = {
    "fpr_1pct": 0.8,
    "fpr_0_1pct": 0.95,
}


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable sigmoid mapping reals into (0, 1)."""
    clipped = np.clip(x, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-clipped))


@dataclass(frozen=True)
class StubScorer:
    """Deterministic demo scorer producing anomaly scores in [0, 1]."""

    variant: Literal["a", "b", "c"]

    def score(self, X: np.ndarray) -> np.ndarray:
        """Compute a deterministic score in [0, 1] from numeric row values."""
        arr = np.asarray(X, dtype=np.float64)
        if arr.shape[0] == 0:
            return np.empty((0,), dtype=np.float64)

        mag = np.log1p(np.abs(arr))
        n_cols = arr.shape[1]
        col_idx = np.arange(n_cols, dtype=np.float64)

        if self.variant == "a":
            weights = 1.0 + ((col_idx * 3.0 + 1.0) % 5.0) * 0.25
            weights /= np.sum(weights)
            stat = mag @ weights
            return _sigmoid(0.62 * (stat - 5.2))

        if self.variant == "b":
            weights = 1.0 + ((col_idx + 2.0) % 4.0) * 0.4
            weights /= np.sum(weights)
            rms = np.sqrt((mag**2) @ weights)
            return _sigmoid(0.58 * (rms - 5.7))

        weights = 1.0 + ((col_idx * 2.0 + 1.0) % 5.0) * 0.3
        weights /= np.sum(weights)
        blend = 0.65 * (mag @ weights) + 0.35 * np.max(mag, axis=1)
        return _sigmoid(0.55 * (blend - 6.6))


STUB_SPECS: list[tuple[str, Literal["a", "b", "c"]]] = [
    ("stub-a", "a"),
    ("stub-b", "b"),
    ("stub-c", "c"),
]
