"""Time-blocked benign 60/20/20 split and attack routing into Parquet files."""

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.core import config
from src.core.data import get_feature_columns

logger = logging.getLogger(__name__)


def _split_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Build summary statistics for one split DataFrame."""
    if df.empty:
        ts_range = {"min": None, "max": None}
        per_family: dict[str, int] = {}
        benign_rows = 0
        attack_rows = 0
        attempted_rows = 0
    else:
        ts_min = pd.Timestamp(df["timestamp"].min()).isoformat()
        ts_max = pd.Timestamp(df["timestamp"].max()).isoformat()
        ts_range = {"min": ts_min, "max": ts_max}
        per_family = {str(k): int(v) for k, v in sorted(df["family"].value_counts().items())}
        benign_rows = int((df["is_attack"] == 0).sum())
        attack_rows = int((df["is_attack"] == 1).sum())
        attempted_rows = int((df["is_attempted"] == 1).sum())

    return {
        "rows": int(len(df)),
        "benign_rows": benign_rows,
        "attack_rows": attack_rows,
        "attempted_rows": attempted_rows,
        "per_family": per_family,
        "timestamp_range": ts_range,
    }


def make_splits(
    interim_dir: Path | None = None,
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """Create train/val/test/test_attempted Parquet splits and `split_report.json`."""
    src_dir = Path(interim_dir) if interim_dir is not None else config.DATA_INTERIM
    out_dir = Path(processed_dir) if processed_dir is not None else config.DATA_PROCESSED
    out_dir.mkdir(parents=True, exist_ok=True)

    clean_path = src_dir / "clean.parquet"
    if not clean_path.is_file():
        raise FileNotFoundError(f"Cleaned data not found at {clean_path}; run build-data first")

    df = pd.read_parquet(clean_path)
    feature_cols = get_feature_columns(df)
    ordered_cols = list(config.METADATA_COLUMNS) + feature_cols
    df = df[ordered_cols]

    # 1. Benign flows: stable sort by timestamp, 60 / 20 / 20 cut by row count
    benign = (
        df[df["is_attack"] == 0].sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    )
    n_benign = len(benign)
    f_train, f_val, _ = config.SPLIT_FRACTIONS
    n_train = int(n_benign * f_train)
    n_val_end = int(n_benign * (f_train + f_val))

    benign_train = benign.iloc[:n_train]
    benign_val = benign.iloc[n_train:n_val_end]
    benign_test = benign.iloc[n_val_end:]

    # 2. Non-attempted attacks: tuning families -> val, rest -> test
    non_attempted_attacks = df[(df["is_attack"] == 1) & (df["is_attempted"] == 0)]
    val_families = set(config.VAL_ATTACK_FAMILIES)
    if val_families:
        val_attack_mask = non_attempted_attacks["family"].isin(val_families)
        val_attacks = non_attempted_attacks[val_attack_mask]
        test_attacks = non_attempted_attacks[~val_attack_mask]
    else:
        val_attacks = non_attempted_attacks.iloc[0:0]
        test_attacks = non_attempted_attacks

    # 3. Attempted flows -> test_attempted only
    test_attempted = (
        df[df["is_attempted"] == 1]
        .sort_values("timestamp", kind="mergesort")
        .reset_index(drop=True)
    )

    train_df = benign_train.reset_index(drop=True)
    val_df = (
        pd.concat([benign_val, val_attacks], axis=0)
        .sort_values("timestamp", kind="mergesort")
        .reset_index(drop=True)
    )
    test_df = (
        pd.concat([benign_test, test_attacks], axis=0)
        .sort_values("timestamp", kind="mergesort")
        .reset_index(drop=True)
    )

    # Enforce invariant: train contains only benign flows
    if int((train_df["is_attack"] != 0).sum()) > 0:
        raise AssertionError("Training split must contain only benign flows")

    splits = {
        "train": train_df,
        "val": val_df,
        "test": test_df,
        "test_attempted": test_attempted,
    }
    for name, split_df in splits.items():
        split_df[ordered_cols].to_parquet(out_dir / f"{name}.parquet", index=False)

    report: dict[str, Any] = {
        "schema_version": 1,
        "split_fractions": list(config.SPLIT_FRACTIONS),
        "val_attack_families": list(config.VAL_ATTACK_FAMILIES),
        "splits": {name: _split_summary(split_df) for name, split_df in splits.items()},
    }
    (out_dir / "split_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    logger.info(
        "Wrote splits to %s (train=%d, val=%d, test=%d, test_attempted=%d)",
        out_dir,
        len(train_df),
        len(val_df),
        len(test_df),
        len(test_attempted),
    )
    return report
