"""Tests for metrics, thresholds, realized FPR, and per-family evaluation."""

import numpy as np
import pytest

from src.core import metrics


def test_metrics_perfect_separation_and_handmade_threshold() -> None:
    val_benign = np.linspace(0.0, 1.0, 1001)
    thresholds = metrics.compute_thresholds(val_benign)
    assert thresholds["fpr_1pct"] == pytest.approx(0.99, abs=1e-6)
    assert thresholds["fpr_0_1pct"] == pytest.approx(0.999, abs=1e-6)

    y_test = np.array([0, 0, 1, 1, 1])
    scores = np.array([0.1, 0.2, 0.995, 0.9995, 0.5])
    assert metrics.recall_at_threshold(y_test, scores, thresholds["fpr_1pct"]) == pytest.approx(
        2 / 3
    )
    assert metrics.recall_at_threshold(y_test, scores, thresholds["fpr_0_1pct"]) == pytest.approx(
        1 / 3
    )

    perfect_y = np.array([0, 0, 0, 1, 1])
    perfect_s = np.array([0.1, 0.2, 0.3, 0.8, 0.9])
    assert metrics.pr_auc(perfect_y, perfect_s) == pytest.approx(1.0)


def test_realized_fpr_near_target_on_large_synthetic_sample() -> None:
    rng = np.random.default_rng(42)
    val_scores = rng.normal(size=20_000)
    test_benign = rng.normal(size=20_000)
    test_attack = rng.normal(loc=5.0, size=1000)

    test_scores = np.concatenate([test_benign, test_attack])
    test_y = np.concatenate([np.zeros(20_000, dtype=int), np.ones(1000, dtype=int)])
    test_fam = np.array(["benign"] * 20_000 + ["DoS"] * 1000, dtype=object)

    thresholds, res = metrics.evaluate_scores(
        val_scores=val_scores,
        val_is_attack=np.zeros(20_000, dtype=int),
        test_scores=test_scores,
        test_is_attack=test_y,
        test_families=test_fam,
        attempted_scores=np.array([4.0, 0.0]),
    )
    assert thresholds["fpr_1pct"] > thresholds["fpr_0_1pct"] * 0.5
    assert abs(res["realized_fpr"]["fpr_1pct"] - 0.01) < 0.004
    assert abs(res["realized_fpr"]["fpr_0_1pct"] - 0.001) < 0.0015
    assert res["per_family"]["DoS"]["n"] == 1000
    assert res["attempted"]["n"] == 2
