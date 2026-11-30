"""Tests for time-blocked splitting and nested dataset loading."""

from pathlib import Path

import pandas as pd
import pytest

from src.core import cleaning, config, data, splits


def test_splits_time_ordering_and_invariants(isolated_env: Path) -> None:
    cleaning.build_data()
    report = splits.make_splits()

    train_df = pd.read_parquet(config.DATA_PROCESSED / "train.parquet")
    val_df = pd.read_parquet(config.DATA_PROCESSED / "val.parquet")
    test_df = pd.read_parquet(config.DATA_PROCESSED / "test.parquet")
    att_df = pd.read_parquet(config.DATA_PROCESSED / "test_attempted.parquet")

    assert list(train_df.columns[:5]) == list(config.METADATA_COLUMNS)
    assert (train_df["is_attack"] == 0).all()
    assert (train_df["is_attempted"] == 0).all()
    assert (val_df["is_attempted"] == 0).all()
    assert (test_df["is_attempted"] == 0).all()
    assert (att_df["is_attempted"] == 1).all()

    val_benign = val_df[val_df["is_attack"] == 0]
    test_benign = test_df[test_df["is_attack"] == 0]
    assert train_df["timestamp"].max() <= val_benign["timestamp"].min()
    assert val_benign["timestamp"].max() <= test_benign["timestamp"].min()

    n_benign = len(train_df) + len(val_benign) + len(test_benign)
    assert abs(len(train_df) / n_benign - 0.6) < 0.01
    assert abs(len(val_benign) / n_benign - 0.2) < 0.01
    assert abs(len(test_benign) / n_benign - 0.2) < 0.01
    assert report["splits"]["train"]["rows"] == len(train_df)


def test_val_attack_families_routing(isolated_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cleaning.build_data()
    monkeypatch.setattr(config, "VAL_ATTACK_FAMILIES", ["PortScan"])
    splits.make_splits()

    train_df = pd.read_parquet(config.DATA_PROCESSED / "train.parquet")
    val_df = pd.read_parquet(config.DATA_PROCESSED / "val.parquet")
    test_df = pd.read_parquet(config.DATA_PROCESSED / "test.parquet")

    assert "PortScan" not in set(train_df["family"])
    assert "PortScan" in set(val_df["family"])
    assert "PortScan" not in set(test_df["family"])
    assert "DoS Hulk" in set(test_df["family"])


def test_load_split_nested_kaggle_directory(tmp_path: Path) -> None:
    nested = tmp_path / "kaggle-input" / "nids-processed"
    nested.mkdir(parents=True)
    pd.DataFrame({"a": [1.0, 2.0]}).to_parquet(nested / "train.parquet", index=False)

    loaded = data.load_split("train", data_dir=tmp_path / "kaggle-input")
    assert len(loaded) == 2
