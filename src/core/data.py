"""Dataset loading helpers for processed Parquet splits."""

from pathlib import Path

import pandas as pd

from src.core import config


def resolve_split_path(name: str, data_dir: Path | str | None = None) -> Path:
    """Locate `<name>.parquet` directly inside `data_dir` or one directory deeper."""
    base = Path(data_dir) if data_dir is not None else config.DATA_PROCESSED
    direct = base / f"{name}.parquet"
    if direct.is_file():
        return direct

    if base.is_dir():
        for child in sorted(base.iterdir()):
            if child.is_dir():
                nested = child / f"{name}.parquet"
                if nested.is_file():
                    return nested

    raise FileNotFoundError(f"Could not find {name}.parquet in {base} (or one level deeper)")


def get_feature_columns(df: pd.DataFrame) -> list[str]:
    """Return ordered feature column names, excluding metadata columns."""
    meta = set(config.METADATA_COLUMNS)
    return [col for col in df.columns if col not in meta]


def split_features_metadata(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a processed DataFrame into `(features_df, metadata_df)`."""
    meta_cols = [col for col in config.METADATA_COLUMNS if col in df.columns]
    feat_cols = get_feature_columns(df)
    return df[feat_cols], df[meta_cols]


def load_split(
    name: str,
    data_dir: Path | str | None = None,
    sample: float | None = None,
) -> pd.DataFrame:
    """Load a processed split (`train`, `val`, `test`, `test_attempted`) optionally sampled."""
    path = resolve_split_path(name, data_dir)
    df = pd.read_parquet(path)
    if sample is not None:
        if not (0.0 < sample <= 1.0):
            raise ValueError(f"sample must be in (0, 1], got {sample}")
        if sample < 1.0 and len(df) > 0:
            df = df.sample(frac=sample, random_state=config.SEED).reset_index(drop=True)
    return df
