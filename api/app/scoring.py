from pathlib import Path
from typing import Protocol

import numpy as np
import onnxruntime as ort


def score_onnx(
    session: ort.InferenceSession,
    X_raw: np.ndarray,
    keep_idx: np.ndarray | list[int] | None = None,
    output_name: str | None = None,
    score_sign: float = 1.0,
    expected_feature_count: int | None = None,
) -> np.ndarray:
    """Score preprocessed rows with optional NumPy feature filtering."""
    arr = np.asarray(X_raw)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.ndim != 2:
        raise ValueError(f"Expected a 2D feature array, got shape {arr.shape}")
    if expected_feature_count is not None and arr.shape[1] != expected_feature_count:
        raise ValueError(f"Expected {expected_feature_count} input features, got {arr.shape[1]}")

    if keep_idx is not None:
        indices = np.asarray(keep_idx, dtype=np.intp)
        if (
            indices.ndim != 1
            or indices.size == 0
            or np.any(indices < 0)
            or np.any(indices >= arr.shape[1])
        ):
            raise ValueError("LOF keep_idx contains invalid feature indices")
        arr = arr[:, indices]
    arr = np.asarray(arr, dtype=np.float32)
    if arr.shape[0] == 0:
        return np.empty((0,), dtype=np.float64)

    inputs = session.get_inputs()
    if not inputs:
        raise ValueError("ONNX model has no inputs")
    outputs = session.get_outputs()
    selected_output = output_name or (outputs[0].name if outputs else None)
    if selected_output is None:
        raise ValueError("ONNX model has no outputs")
    raw = session.run([selected_output], {inputs[0].name: arr})[0]
    return np.asarray(raw, dtype=np.float64).reshape(-1) * float(score_sign)


class Scorer(Protocol):
    """Common interface for anomaly scorers (higher = more anomalous)."""

    def score(self, X: np.ndarray) -> np.ndarray: ...


class OnnxScorer:
    """Score float32 preprocessed features using an ONNX Runtime CPU session."""

    def __init__(
        self,
        model_path: str | Path,
        output_name: str,
        score_sign: float = 1.0,
        keep_idx: list[int] | np.ndarray | None = None,
        input_feature_count: int | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.output_name = output_name
        self.score_sign = float(score_sign)
        self.keep_idx = keep_idx
        self.input_feature_count = input_feature_count
        self.session = ort.InferenceSession(
            str(self.model_path),
            providers=["CPUExecutionProvider"],
        )
        inputs = self.session.get_inputs()
        if not inputs:
            raise ValueError(f"ONNX model {self.model_path} has no inputs")
        self.input_name = inputs[0].name
        output_names = {out.name for out in self.session.get_outputs()}
        if self.output_name not in output_names:
            raise ValueError(
                f"ONNX output '{self.output_name}' not found in {sorted(output_names)}"
            )

    def score(self, X: np.ndarray) -> np.ndarray:
        """Run ONNX inference and return flattened, signed anomaly scores."""
        return score_onnx(
            self.session,
            X,
            keep_idx=self.keep_idx,
            output_name=self.output_name,
            score_sign=self.score_sign,
            expected_feature_count=self.input_feature_count,
        )


class NpzMahalanobisScorer:
    """Compute Mahalanobis distance from saved mean and inverse covariance."""

    def __init__(self, npz_path: str | Path) -> None:
        self.npz_path = Path(npz_path)
        with np.load(self.npz_path) as data:
            self.mean = np.asarray(data["mean"], dtype=np.float64)
            self.inv_cov = np.asarray(data["inv_cov"], dtype=np.float64)

    def score(self, X: np.ndarray) -> np.ndarray:
        """Compute sqrt(max((x - mean)^T inv_cov (x - mean), 0)) per row."""
        arr = np.asarray(X, dtype=np.float64)
        if arr.shape[0] == 0:
            return np.empty((0,), dtype=np.float64)
        diff = arr - self.mean
        d2 = np.einsum("ij,jk,ik->i", diff, self.inv_cov, diff)
        return np.sqrt(np.maximum(d2, 0.0))
