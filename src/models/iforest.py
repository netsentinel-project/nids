"""Isolation Forest anomaly detector."""

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from src.core import config
from src.models.base import AnomalyModel

if TYPE_CHECKING:
    from sklearn.ensemble import IsolationForest


class IsolationForestModel(AnomalyModel):
    """Isolation Forest detector; higher scores indicate more anomalous flows."""

    name: str = "iforest"

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self.model_: IsolationForest | None = None
        self.n_features_in_: int | None = None

    def fit(self, X: np.ndarray) -> "IsolationForestModel":
        """Fit on preprocessed benign training flows."""
        from sklearn.ensemble import IsolationForest

        arr = np.asarray(X, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
            raise ValueError(f"Expected a non-empty 2D feature matrix, got shape {arr.shape}")

        params = {"n_jobs": -1, **self.params}
        params["random_state"] = config.SEED
        self.model_ = IsolationForest(**params).fit(arr)
        self.n_features_in_ = int(arr.shape[1])
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        """Return anomaly scores with higher values indicating more anomalous flows."""
        if self.model_ is None or self.n_features_in_ is None:
            raise RuntimeError("IsolationForestModel must be fitted before calling score()")

        arr = np.asarray(X, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != self.n_features_in_:
            raise ValueError(
                f"Expected a 2D array with {self.n_features_in_} features, got shape {arr.shape}"
            )
        return -self.model_.decision_function(arr)

    def export(self, out_dir: Path) -> dict[str, Any]:
        """Export the fitted estimator as ONNX."""
        if self.model_ is None or self.n_features_in_ is None:
            raise RuntimeError("IsolationForestModel must be fitted before calling export()")

        import onnx
        from skl2onnx import convert_sklearn
        from skl2onnx.common.data_types import FloatTensorType

        converted_model = convert_sklearn(
            self.model_,
            initial_types=[("float_input", FloatTensorType([None, self.n_features_in_]))],
            target_opset={"": 15, "ai.onnx.ml": 3},
        )
        if not isinstance(converted_model, onnx.ModelProto):
            raise RuntimeError("skl2onnx did not return an ONNX model")
        onnx_model = converted_model
        score_output_name = next(
            (output.name for output in onnx_model.graph.output if output.name == "scores"),
            None,
        )
        if score_output_name is None:
            raise RuntimeError("skl2onnx did not expose the Isolation Forest scores output")
        onnx.checker.check_model(onnx_model)

        out_dir.mkdir(parents=True, exist_ok=True)
        model_path = out_dir / "model.onnx"
        onnx.save_model(onnx_model, model_path)

        return {
            "format": "onnx",
            "file": model_path.name,
            "score_sign": -1,
            "onnx_output_name": score_output_name,
            "input_dtype": "float32",
            "input_feature_count": self.n_features_in_,
            "sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        }
