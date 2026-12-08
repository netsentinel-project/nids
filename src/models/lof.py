"""Local Outlier Factor anomaly detector."""

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import onnxruntime as ort

from src.core import config
from src.models.base import AnomalyModel

if TYPE_CHECKING:
    from sklearn.neighbors import LocalOutlierFactor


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
        raise ValueError(
            f"Expected {expected_feature_count} input features, got {arr.shape[1]}"
        )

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


class LOFModel(AnomalyModel):
    """LOF detector with a train-fitted correlation filter."""

    name: str = "lof"

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self.keep_idx_: np.ndarray | None = None
        self.model_: LocalOutlierFactor | None = None
        self.n_features_in_: int | None = None

    def fit(self, X: np.ndarray) -> "LOFModel":
        """Fit LOF on correlation-filtered, preprocessed benign training flows."""
        from sklearn.neighbors import LocalOutlierFactor

        arr = np.asarray(X)
        self.n_features_in_ = int(arr.shape[1])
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
        """Export the fitted LOF estimator as ONNX; filtering remains in NumPy."""
        if self.model_ is None or self.keep_idx_ is None or self.n_features_in_ is None:
            raise RuntimeError("LOFModel must be fitted before calling export()")

        import onnx
        from skl2onnx import to_onnx

        onnx_model = to_onnx(
            self.model_,
            np.zeros((1, len(self.keep_idx_)), dtype=np.float32),
            target_opset={"": 17, "ai.onnx.ml": 3},
            options={id(self.model_): {"score_samples": True}},
        )
        score_output = next(
            (output for output in onnx_model.graph.output if output.name == "score_samples"),
            None,
        )
        if score_output is None:
            raise RuntimeError("skl2onnx did not expose the LOF score_samples output")
        score_shape = score_output.type.tensor_type.shape
        score_shape.dim.add().dim_param = "batch_size"
        score_shape.dim.add().dim_value = 1
        onnx.checker.check_model(onnx_model)
        out_dir.mkdir(parents=True, exist_ok=True)
        model_path = out_dir / "lof.onnx"
        onnx.save_model(onnx_model, model_path)

        digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
        return {
            "format": "onnx",
            "file": model_path.name,
            "score_sign": -1,
            "onnx_output_name": "score_samples",
            "input_dtype": "float32",
            "input_feature_count": int(len(self.keep_idx_)),
            "feature_count_in": self.n_features_in_,
            "keep_idx": self.keep_idx_.tolist(),
            "sha256": digest,
        }

