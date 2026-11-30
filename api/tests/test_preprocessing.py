import json
from pathlib import Path

import numpy as np
import pandas as pd
from app.preprocessing import apply_preprocessing, load_preprocessing

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_preprocessing_p1_fixture_array_and_dataframe() -> None:
    """Verify load_preprocessing and apply_preprocessing against p1 fixtures."""
    params = load_preprocessing(FIXTURES_DIR / "preprocessing_p1.json")
    cases = json.loads((FIXTURES_DIR / "preprocessing_p1_cases.json").read_text(encoding="utf-8"))

    tol = float(cases["tolerance"])
    expected = np.asarray(cases["expected"], dtype=np.float32)

    raw_array = np.asarray(cases["rows_raw"], dtype=np.float64)
    out_array = apply_preprocessing(raw_array, params)
    assert out_array.dtype == np.float32
    assert np.allclose(out_array, expected, rtol=0.0, atol=tol)

    df = pd.DataFrame(cases["rows_raw"], columns=cases["columns"])
    # Reverse column order + add an extra column to verify feature_order selection.
    df_shuffled = df[list(reversed(cases["columns"]))].copy()
    df_shuffled["extra"] = [999.0, 888.0, 777.0]
    out_df = apply_preprocessing(df_shuffled, params)
    assert out_df.dtype == np.float32
    assert np.allclose(out_df, expected, rtol=0.0, atol=tol)
