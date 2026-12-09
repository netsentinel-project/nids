"""Evaluation thresholds, PR-AUC, FPR-calibrated recall, and family breakdown."""

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score

from src.core import config

FprPoints = Mapping[str, float] | Sequence[float]


def _fpr_label(fpr: float) -> str:
    """Format an FPR float (e.g. 0.01 -> 'fpr_1pct', 0.001 -> 'fpr_0_1pct')."""
    pct = f"{fpr * 100:.6g}".replace(".", "_")
    return f"fpr_{pct}pct"


def normalize_fpr_points(fpr_points: FprPoints | None = None) -> dict[str, float]:
    """Normalize an FPR mapping or sequence of rates into `{name: fpr}`."""
    raw = config.FPR_POINTS if fpr_points is None else fpr_points
    if isinstance(raw, Mapping):
        items = list(raw.items())
    elif isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        items = [(_fpr_label(float(fpr)), float(fpr)) for fpr in raw]
    else:
        raise TypeError("fpr_points must be a mapping {name: fpr} or sequence of floats")

    if not items:
        raise ValueError("fpr_points must contain at least one target FPR")

    normalized: dict[str, float] = {}
    for name, fpr in items:
        val = float(fpr)
        if not (0.0 < val < 1.0):
            raise ValueError(f"Target FPR for {name!r} must be in (0, 1), got {val}")
        normalized[str(name)] = val
    return normalized


def compute_thresholds(
    val_benign_scores: np.ndarray,
    fpr_points: FprPoints | None = None,
) -> dict[str, float]:
    """Compute anomaly-score thresholds from benign validation scores only."""
    scores = np.asarray(val_benign_scores, dtype=np.float64).reshape(-1)
    if scores.size == 0:
        raise ValueError("Cannot compute thresholds from empty benign validation scores")

    points = normalize_fpr_points(fpr_points)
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
    fpr_points: FprPoints | None = None,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Compute thresholds on benign validation scores and full test/stress metrics."""
    val_s = np.asarray(val_scores, dtype=np.float64).reshape(-1)
    val_y = np.asarray(val_is_attack, dtype=np.int64).reshape(-1)
    test_s = np.asarray(test_scores, dtype=np.float64).reshape(-1)
    test_y = np.asarray(test_is_attack, dtype=np.int64).reshape(-1)
    test_fam = np.asarray(test_families, dtype=object).reshape(-1)

    benign_val_scores = val_s[val_y == 0]
    thresholds = compute_thresholds(benign_val_scores, fpr_points=fpr_points)

    per_family: dict[str, dict[str, Any]] = {}
    attack_mask = test_y == 1
    if attack_mask.any():
        attack_families = sorted({str(f) for f in test_fam[attack_mask]})
        for fam in attack_families:
            fam_mask = attack_mask & (test_fam == fam)
            fam_scores = test_s[fam_mask]
            fam_entry: dict[str, Any] = {"n": int(fam_mask.sum())}
            for name, thr in thresholds.items():
                fam_entry[f"recall_at_{name}"] = float(np.mean(fam_scores > thr))
            per_family[fam] = fam_entry

    if attempted_scores is not None and len(attempted_scores) > 0:
        att_s = np.asarray(attempted_scores, dtype=np.float64).reshape(-1)
        attempted_metrics: dict[str, Any] = {"n": int(att_s.size)}
        for name, thr in thresholds.items():
            attempted_metrics[f"recall_at_{name}"] = float(np.mean(att_s > thr))
    else:
        attempted_metrics = {"n": 0}
        for name in thresholds:
            attempted_metrics[f"recall_at_{name}"] = 0.0

    metrics: dict[str, Any] = {"pr_auc": pr_auc(test_y, test_s)}
    for name, thr in thresholds.items():
        metrics[f"recall_at_{name}"] = recall_at_threshold(test_y, test_s, thr)
    metrics["realized_fpr"] = {
        name: realized_fpr(test_y, test_s, thr) for name, thr in thresholds.items()
    }
    metrics["per_family"] = per_family
    metrics["attempted"] = attempted_metrics

    if int(np.sum(val_y == 1)) > 0:
        metrics["val_pr_auc"] = pr_auc(val_y, val_s)

    return thresholds, metrics
