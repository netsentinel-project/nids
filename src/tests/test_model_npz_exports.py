"""Tests for exported model score parity."""

import numpy as np

from src.core.runner import run_exported
from src.models.gmm import GMMModel
from src.models.maha import MahalanobisModel


def test_mahalanobis_export_matches_model_score(tmp_path) -> None:
    """Exported Mahalanobis arrays produce the same anomaly scores."""
    rng = np.random.default_rng(42)
    X_train = rng.normal(size=(100, 4))
    X_test = rng.normal(size=(12, 4))
    model = MahalanobisModel().fit(X_train)

    export_info = model.export(tmp_path)
    actual = run_exported(tmp_path, X_test, export_info)

    assert export_info["format"] == "npz"
    assert export_info["file"] == "model.npz"
    assert np.allclose(actual, model.score(X_test), rtol=1e-6, atol=1e-6)


def test_gmm_onnx_export_matches_model_score(tmp_path) -> None:
    """Exported Gaussian-mixture ONNX produces the same anomaly scores."""
    rng = np.random.default_rng(42)
    X_train = np.concatenate(
        [rng.normal(loc=-2.0, size=(100, 3)), rng.normal(loc=2.0, size=(100, 3))]
    )
    X_test = rng.normal(size=(12, 3))
    model = GMMModel(n_components=2, random_state=42).fit(X_train)

    export_info = model.export(tmp_path)
    actual = run_exported(tmp_path, X_test, export_info)

    assert export_info["format"] == "onnx"
    assert export_info["file"] == "model.onnx"
    assert np.allclose(actual, model.score(X_test), rtol=1e-6, atol=1e-6)
