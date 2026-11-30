"""Evaluation thresholds, PR-AUC, FPR-calibrated recall, and family breakdown."""

from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score

from src.core import config


def compute_thresholds(
    val_benign_scores: np.ndarray,
    fpr_points: dict[str, float] | None = None,
) -> dict[str, float]:
    """Compute anomaly-score thresholds from benign validation scores only."""
    scores = np.asarray(val_benign_scores, dtype=np.float64).reshape(-1)
    if scores.size == 0:
        raise ValueError("Cannot compute thresholds from empty benign validation scores")

    points = fpr_points if fpr_points is not None else config.FPR_POINTS
    return {name: float(np.quantile(scores, 1.0 - fpr)) for name, fpr in points.items()}


def pr_auc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Compute average precision (PR-AUC) with positives = 1 (attacks)."""
    y = np.asarray(y_true, dtype=np.int64).reshape(-1)
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    if y.size == 0 or int(np.sum(y == 1)) == 0:
        return 0.0
    return float(average_precision_score(y, s))


def recall_at_threshold(
    y_true_attack: np.ndarray,
    scores: np.ndarray,
    threshold: float,
) -> float:
    """Fraction of attack flows flagged (`score > threshold`)."""
    y = np.asarray(y_true_attack, dtype=np.int64).reshape(-1)
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    mask = y == 1
    if not mask.any():
        return 0.0
    return float(np.mean(s[mask] > threshold))


def realized_fpr(
    y_true_attack: np.ndarray,
    scores: np.ndarray,
    threshold: float,
) -> float:
    """Fraction of benign flows (`is_attack == 0`) flagged (`score > threshold`)."""
    y = np.asarray(y_true_attack, dtype=np.int64).reshape(-1)
    s = np.asarray(scores, dtype=np.float64).reshape(-1)
    mask = y == 0
    if not mask.any():
        return 0.0
    return float(np.mean(s[mask] > threshold))


def evaluate_scores(
    val_scores: np.ndarray,
    val_is_attack: np.ndarray,
    test_scores: np.ndarray,
    test_is_attack: np.ndarray,
    test_families: np.ndarray,
    attempted_scores: np.ndarray | None = None,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Compute thresholds on benign validation scores and full test/stress metrics."""
    val_s = np.asarray(val_scores, dtype=np.float64).reshape(-1)
    val_y = np.asarray(val_is_attack, dtype=np.int64).reshape(-1)
    test_s = np.asarray(test_scores, dtype=np.float64).reshape(-1)
    test_y = np.asarray(test_is_attack, dtype=np.int64).reshape(-1)
    test_fam = np.asarray(test_families, dtype=object).reshape(-1)

    benign_val_scores = val_s[val_y == 0]
    thresholds = compute_thresholds(benign_val_scores)
    thr_1 = thresholds["fpr_1pct"]
    thr_01 = thresholds["fpr_0_1pct"]

    per_family: dict[str, dict[str, Any]] = {}
    attack_mask = test_y == 1
    if attack_mask.any():
        attack_families = sorted({str(f) for f in test_fam[attack_mask]})
        for fam in attack_families:
            fam_mask = attack_mask & (test_fam == fam)
            fam_scores = test_s[fam_mask]
            per_family[fam] = {
                "n": int(fam_mask.sum()),
                "recall_at_fpr_1pct": float(np.mean(fam_scores > thr_1)),
                "recall_at_fpr_0_1pct": float(np.mean(fam_scores > thr_01)),
            }

    if attempted_scores is not None and len(attempted_scores) > 0:
        att_s = np.asarray(attempted_scores, dtype=np.float64).reshape(-1)
        attempted_metrics = {
            "n": int(att_s.size),
            "recall_at_fpr_1pct": float(np.mean(att_s > thr_1)),
            "recall_at_fpr_0_1pct": float(np.mean(att_s > thr_01)),
        }
    else:
        attempted_metrics = {
            "n": 0,
            "recall_at_fpr_1pct": 0.0,
            "recall_at_fpr_0_1pct": 0.0,
        }

    metrics: dict[str, Any] = {
        "pr_auc": pr_auc(test_y, test_s),
        "recall_at_fpr_1pct": recall_at_threshold(test_y, test_s, thr_1),
        "recall_at_fpr_0_1pct": recall_at_threshold(test_y, test_s, thr_01),
        "realized_fpr": {
            "fpr_1pct": realized_fpr(test_y, test_s, thr_1),
            "fpr_0_1pct": realized_fpr(test_y, test_s, thr_01),
        },
        "per_family": per_family,
        "attempted": attempted_metrics,
    }
    if int(np.sum(val_y == 1)) > 0:
        metrics["val_pr_auc"] = pr_auc(val_y, val_s)

    return thresholds, metrics
