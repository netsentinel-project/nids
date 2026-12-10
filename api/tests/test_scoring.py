from pathlib import Path

import numpy as np
import onnx
import pytest
from app.scoring import NpzMahalanobisScorer, OnnxScorer
from onnx import TensorProto, helper, numpy_helper


def test_npz_mahalanobis_scorer(tmp_path: Path) -> None:
    """Compare NpzMahalanobisScorer against manual numpy Mahalanobis formula."""
    mean = np.array([1.0, -2.0, 0.5], dtype=np.float64)
    inv_cov = np.array(
        [
            [2.0, 0.2, 0.0],
            [0.2, 1.5, -0.1],
            [0.0, -0.1, 3.0],
        ],
        dtype=np.float64,
    )
    npz_path = tmp_path / "model.npz"
    np.savez(npz_path, mean=mean, inv_cov=inv_cov)

    X = np.array(
        [
            [1.0, -2.0, 0.5],
            [2.5, 0.0, -1.5],
            [-1.0, -3.0, 2.0],
        ],
        dtype=np.float32,
    )

    diff = X.astype(np.float64) - mean
    expected = np.sqrt(np.maximum(np.sum((diff @ inv_cov) * diff, axis=1), 0.0))

    scorer = NpzMahalanobisScorer(npz_path)
    actual = scorer.score(X)
    assert np.allclose(actual, expected, rtol=1e-6, atol=1e-6)


def test_onnx_scorer_matmul_and_sign(tmp_path: Path) -> None:
    """Build a minimal ONNX MatMul graph and verify OnnxScorer with score_sign."""
    weights = np.array([[0.5], [-1.25], [2.0]], dtype=np.float32)

    x_input = helper.make_tensor_value_info("X", TensorProto.FLOAT, [None, 3])
    y_output = helper.make_tensor_value_info("scores", TensorProto.FLOAT, [None, 1])
    w_init = numpy_helper.from_array(weights, name="W")

    matmul_node = helper.make_node("MatMul", inputs=["X", "W"], outputs=["scores"])
    graph = helper.make_graph(
        [matmul_node],
        "linear_scorer",
        [x_input],
        [y_output],
        initializer=[w_init],
    )
    model = helper.make_model(
        graph,
        opset_imports=[helper.make_opsetid("", 13)],
        ir_version=8,
    )
    onnx_path = tmp_path / "model.onnx"
    onnx.save(model, onnx_path)

    X = np.array(
        [
            [2.0, 4.0, -1.0],
            [-1.0, 0.0, 3.5],
        ],
        dtype=np.float32,
    )
    raw_expected = (X @ weights).reshape(-1).astype(np.float64)

    scorer_pos = OnnxScorer(onnx_path, output_name="scores", score_sign=1)
    assert np.allclose(scorer_pos.score(X), raw_expected, rtol=1e-6, atol=1e-6)

    scorer_neg = OnnxScorer(onnx_path, output_name="scores", score_sign=-1)
    assert np.allclose(scorer_neg.score(X), -raw_expected, rtol=1e-6, atol=1e-6)


def test_onnx_scorer_applies_numpy_feature_filter(tmp_path: Path) -> None:
    """Filter LOF inputs before ONNX and reject mismatched P1 feature counts."""
    weights = np.array([[0.5], [2.0]], dtype=np.float32)
    graph = helper.make_graph(
        [helper.make_node("MatMul", inputs=["X", "W"], outputs=["score_samples"])],
        "filtered_scorer",
        [helper.make_tensor_value_info("X", TensorProto.FLOAT, [None, 2])],
        [helper.make_tensor_value_info("score_samples", TensorProto.FLOAT, [None, 1])],
        initializer=[numpy_helper.from_array(weights, name="W")],
    )
    model = helper.make_model(
        graph,
        opset_imports=[helper.make_opsetid("", 13)],
        ir_version=8,
    )
    onnx_path = tmp_path / "lof.onnx"
    onnx.save(model, onnx_path)

    scorer = OnnxScorer(
        onnx_path,
        output_name="score_samples",
        score_sign=-1,
        keep_idx=[0, 2],
        input_feature_count=3,
    )
    X = np.array([[1.0, 100.0, 3.0]], dtype=np.float32)
    assert np.allclose(scorer.score(X), [-6.5])
    with pytest.raises(ValueError, match="Expected 3 input features, got 2"):
        scorer.score(X[:, :2])
