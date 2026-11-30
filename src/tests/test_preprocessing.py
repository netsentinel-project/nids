"""Tests for preprocessing parity, zero-variance removal, P0 vs P1, and leakage prevention."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.core import preprocessing


def test_preprocessing_api_fixture_parity() -> None:
    fixtures_dir = Path(__file__).resolve().parents[2] / "api" / "tests" / "fixtures"
    params = json.loads((fixtures_dir / "preprocessing_p1.json").read_text(encoding="utf-8"))
    cases = json.loads((fixtures_dir / "preprocessing_p1_cases.json").read_text(encoding="utf-8"))

    df = pd.DataFrame(cases["rows_raw"], columns=cases["columns"])
    actual = preprocessing.apply_preprocessing(df, params)
    expected = np.asarray(cases["expected"], dtype=np.float32)

    assert actual.dtype == np.float32
    assert np.allclose(actual, expected, atol=cases["tolerance"])


def test_preprocessing_p0_vs_p1_zero_var_and_no_leakage(tmp_path: Path) -> None:
    rng = np.random.default_rng(42)
    train_df = pd.DataFrame(
        {
            "skewed_pos": rng.exponential(scale=10.0, size=500),
            "signed_feat": rng.normal(loc=0.0, scale=2.0, size=500),
            "const_zero_var": np.full(500, 3.14),
        }
    )

    p0 = preprocessing.fit_preprocessing(train_df, "p0")
    p1 = preprocessing.fit_preprocessing(train_df, "p1")

    assert p0["log1p_features"] == []
    assert "const_zero_var" not in p0["feature_order"]
    assert "const_zero_var" not in p1["feature_order"]
    assert "skewed_pos" in p1["log1p_features"]
    assert "signed_feat" not in p1["log1p_features"]

    # Leakage check: fitting depends ONLY on train_df (changing val/test has zero effect)
    val_df = train_df * 1000.0 + 9999.0
    _ = preprocessing.apply_preprocessing(val_df, p1)
    p1_again = preprocessing.fit_preprocessing(train_df, "p1")
    assert p1 == p1_again

    out_path = tmp_path / "prep.json"
    preprocessing.save_preprocessing(p1, out_path)
    assert preprocessing.load_preprocessing(out_path) == p1
