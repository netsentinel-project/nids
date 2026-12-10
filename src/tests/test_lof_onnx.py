"""ONNX parity check for the final P1 + correlation-filtered LOF configuration."""

import hashlib
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import psutil
import pytest
from pyarrow import parquet
from scipy.stats import spearmanr

from src.core import data, metrics, preprocessing
from src.models import get_model
from src.models.lof import score_onnx


def test_lof_onnx_parity(tmp_path: Path) -> None:
    """Compare ONNX LOF inference with sklearn on the notebook's 4% sample."""
    try:
        splits = {
            name: data.load_split(name, sample=0.04)
            for name in ("train", "val", "test", "test_attempted")
        }
    except FileNotFoundError:
        pytest.skip("Processed Parquet splits are not available")

    train_features, _ = data.split_features_metadata(splits["train"])
    prep_params = preprocessing.fit_preprocessing(train_features, "p1")
    X_train = preprocessing.apply_preprocessing(train_features, prep_params)

    def p1_features(name: str) -> np.ndarray:
        features, _ = data.split_features_metadata(splits[name])
        return preprocessing.apply_preprocessing(features, prep_params)

    X_val = p1_features("val")
    X_test = p1_features("test")
    X_attempted = p1_features("test_attempted")
    model = get_model("lof").fit(X_train)

    export_info = model.export(tmp_path)
    model_path = tmp_path / export_info["file"]
    assert model_path.name == "lof.onnx"
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() == export_info["sha256"]
    process = psutil.Process()
    rss_before_session = process.memory_info().rss
    session = ort.InferenceSession(
        str(model_path),
        providers=["CPUExecutionProvider"],
    )
    session_rss_delta = process.memory_info().rss - rss_before_session

    expected_test = model.score(X_test)
    actual_test = score_onnx(
        session,
        X_test,
        keep_idx=export_info["keep_idx"],
        output_name=export_info["onnx_output_name"],
        score_sign=export_info["score_sign"],
        expected_feature_count=export_info["feature_count_in"],
    )
    expected_attempted = model.score(X_attempted)
    actual_attempted = score_onnx(
        session,
        X_attempted,
        keep_idx=export_info["keep_idx"],
        output_name=export_info["onnx_output_name"],
        score_sign=export_info["score_sign"],
        expected_feature_count=export_info["feature_count_in"],
    )

    n_compare = min(2000, len(X_test))
    assert n_compare == 2000
    test_max_diff = float(np.max(np.abs(expected_test[:n_compare] - actual_test[:n_compare])))
    test_mean_diff = float(np.mean(np.abs(expected_test[:n_compare] - actual_test[:n_compare])))
    test_spearman = float(spearmanr(expected_test[:n_compare], actual_test[:n_compare]).statistic)
    attempted_spearman = float(spearmanr(expected_attempted, actual_attempted).statistic)

    thresholds = metrics.compute_thresholds(
        model.score(X_val)[splits["val"]["is_attack"].to_numpy() == 0]
    )
    sklearn_recall = metrics.recall_at_threshold(
        splits["test"]["is_attack"].to_numpy(),
        expected_test,
        thresholds["fpr_1pct"],
    )
    onnx_recall = metrics.recall_at_threshold(
        splits["test"]["is_attack"].to_numpy(),
        actual_test,
        thresholds["fpr_1pct"],
    )

    print(
        f"test max_abs_diff={test_max_diff:.8g}, mean_abs_diff={test_mean_diff:.8g}, "
        f"spearman={test_spearman:.8f}; attempted spearman={attempted_spearman:.8f}; "
        f"recall@1% sklearn={sklearn_recall:.6f}, ONNX={onnx_recall:.6f}"
    )
    print(
        f"ONNX size={model_path.stat().st_size / (1024**2):.4f} MiB; "
        f"sample fit rows={len(X_train)}, features after filter={export_info['input_feature_count']}"
    )
    full_train_path = data.resolve_split_path("train")
    full_train_rows = parquet.ParquetFile(full_train_path).metadata.num_rows
    full_model_data_mb = (
        full_train_rows
        * export_info["input_feature_count"]
        * np.dtype(np.float32).itemsize
        / (1024**2)
    )
    print(
        f"Full train input={full_train_rows} rows; estimated support-vector data="
        f"{full_model_data_mb:.2f} MiB; ORT session RSS delta={session_rss_delta / (1024**2):.2f} MiB"
    )

    assert test_spearman >= 0.9999
    assert attempted_spearman >= 0.9999
    assert abs(onnx_recall - sklearn_recall) <= 0.001

    with pytest.raises(ValueError, match="Expected 79 input features"):
        score_onnx(
            session,
            X_test[:1, :-1],
            keep_idx=export_info["keep_idx"],
            output_name=export_info["onnx_output_name"],
            score_sign=export_info["score_sign"],
            expected_feature_count=export_info["feature_count_in"],
        )

    one_score = score_onnx(
        session,
        X_test[:1],
        keep_idx=export_info["keep_idx"],
        output_name=export_info["onnx_output_name"],
        score_sign=export_info["score_sign"],
        expected_feature_count=export_info["feature_count_in"],
    )
    assert one_score.shape == (1,)
    assert np.allclose(one_score, actual_test[:1])

    for batch in (X_test[:1], X_test[:1000]):
        durations = []
        for _ in range(20):
            start = time.perf_counter()
            score_onnx(
                session,
                batch,
                keep_idx=export_info["keep_idx"],
                output_name=export_info["onnx_output_name"],
                score_sign=export_info["score_sign"],
                expected_feature_count=export_info["feature_count_in"],
            )
            durations.append((time.perf_counter() - start) * 1000)
        print(f"median latency ({len(batch)} rows)={np.median(durations):.3f} ms")
