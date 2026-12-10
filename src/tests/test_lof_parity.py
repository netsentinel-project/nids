"""Parity check for the final P1 + correlation-filtered LOF configuration."""

import numpy as np
import pytest

from src.core import bundle, config, data, metrics, preprocessing
from src.models import get_model


def test_lof_parity_and_bundle_round_trip(tmp_path) -> None:
    """Match notebook metrics on the same deterministic 4% sample."""
    try:
        train_df = data.load_split("train", sample=0.04)
        val_df = data.load_split("val", sample=0.04)
        test_df = data.load_split("test", sample=0.04)
        attempted_df = data.load_split("test_attempted", sample=0.04)
    except FileNotFoundError:
        pytest.skip("Processed Parquet splits are not available")

    train_features, _ = data.split_features_metadata(train_df)
    prep_params = preprocessing.fit_preprocessing(train_features, "p1")
    X_train = preprocessing.apply_preprocessing(train_features, prep_params)

    def p1_features(frame):
        features, _ = data.split_features_metadata(frame)
        return preprocessing.apply_preprocessing(features, prep_params)

    X_val = p1_features(val_df)
    X_test = p1_features(test_df)
    X_attempted = p1_features(attempted_df)

    model = get_model("lof").fit(X_train)
    val_scores = model.score(X_val)
    test_scores = model.score(X_test)
    attempted_scores = model.score(X_attempted)

    thresholds, results = metrics.evaluate_scores(
        val_scores=val_scores,
        val_is_attack=val_df["is_attack"].to_numpy(),
        test_scores=test_scores,
        test_is_attack=test_df["is_attack"].to_numpy(),
        test_families=test_df["family"].to_numpy(),
        attempted_scores=attempted_scores,
    )

    assert X_train.shape[1] == 79
    assert model.keep_idx_ is not None
    assert len(model.keep_idx_) == 43
    assert results["pr_auc"] == pytest.approx(0.9748, abs=0.001)
    assert results["recall_at_fpr_1pct"] == pytest.approx(0.4565, abs=0.001)
    assert thresholds["fpr_1pct"] == pytest.approx(5.602, abs=0.002)

    bundle_path = tmp_path / "bundle.joblib"
    bundle.save_bundle(
        {
            "model": model,
            "preprocessing": prep_params,
            "feature_order": prep_params["feature_order"],
            "thresholds": thresholds,
            "meta": {
                "schema_version": 1,
                "id": "lof-p1",
                "algorithm": "lof",
                "preprocessing": "p1",
                "seed": config.SEED,
                "params": model.params,
            },
        },
        bundle_path,
    )
    reloaded = bundle.load_bundle(bundle_path)["model"]
    assert np.allclose(model.score(X_test[:1000]), reloaded.score(X_test[:1000]))
