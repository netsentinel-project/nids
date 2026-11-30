"""Tests for CSV streaming cleaning (`src.core.cleaning`)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.core import cleaning


def test_cleaning_drops_ids_non_numeric_dups_and_inf_nan(isolated_env: Path) -> None:
    report = cleaning.build_data()
    clean_path = isolated_env / "data" / "interim" / "clean.parquet"
    report_path = isolated_env / "data" / "interim" / "clean_report.json"

    assert clean_path.is_file()
    assert report_path.is_file()
    assert report["rows_in"] == 3000
    assert report["rows_dropped"]["inf_or_nan"] == 4
    assert report["rows_out"] == 2996

    dropped = report["columns_dropped"]
    for col in ("id", "flow_id", "src_ip", "src_port", "dst_ip", "dst_port", "attempted_category"):
        assert col in dropped
    assert "extra_text" in dropped
    assert dropped["extra_text"] == "non_numeric"
    assert "flow_duration_1" in dropped

    df = pd.read_parquet(clean_path)
    feature_cols = report["features"]
    for col in feature_cols:
        assert df[col].dtype == np.float32

    benign = df[df["label"] == "BENIGN"]
    assert (benign["family"] == "benign").all()
    assert (benign["is_attack"] == 0).all()
    assert (benign["is_attempted"] == 0).all()

    att = df[df["label"] == "DoS Hulk - Attempted"]
    assert (att["family"] == "DoS Hulk").all()
    assert (att["is_attack"] == 1).all()
    assert (att["is_attempted"] == 1).all()

    portscan = df[df["label"] == "PortScan"]
    assert (portscan["family"] == "PortScan").all()
    assert (portscan["is_attack"] == 1).all()
    assert (portscan["is_attempted"] == 0).all()


def test_cleaning_fails_without_valid_timestamps(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    interim_dir = tmp_path / "interim"
    raw_dir.mkdir(parents=True)
    pd.DataFrame(
        {
            "Timestamp": ["not-a-date", "bad-ts"],
            "Flow Duration": [10.0, 20.0],
            "Label": ["BENIGN", "BENIGN"],
        }
    ).to_csv(raw_dir / "bad.csv", index=False)

    with pytest.raises(ValueError, match="No valid rows"):
        cleaning.build_data(raw_dir=raw_dir, interim_dir=interim_dir)
    assert not (interim_dir / "clean.parquet").exists()
