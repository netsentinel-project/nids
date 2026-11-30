"""Stream-clean raw CIC-IDS-2017 CSV files into a single float32 Parquet file."""

import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.core import config
from src.core.columns import normalize_column_name

logger = logging.getLogger(__name__)

_ATTEMPTED_SUFFIX_RE = re.compile(r"\s*-\s*attempted\s*$", re.IGNORECASE)
_CHUNK_SIZE = 100_000


def _detect_encoding(path: Path) -> str:
    """Return 'utf-8' if the file decodes cleanly as UTF-8, otherwise 'latin-1'."""
    with path.open("rb") as fh:
        while True:
            buf = fh.read(4 * 1024 * 1024)
            if not buf:
                return "utf-8"
            try:
                buf.decode("utf-8")
            except UnicodeDecodeError:
                return "latin-1"


def _find_special_column(norm_cols: list[str], kind: str) -> str:
    """Locate `label` or `timestamp` column name after normalization."""
    if kind in norm_cols:
        return kind
    if kind == "label":
        candidates = [c for c in norm_cols if "label" in c]
    else:
        candidates = [
            c
            for c in norm_cols
            if "timestamp" in c or c in ("time_stamp", "datetime", "date", "time")
        ]
    if not candidates:
        raise ValueError(f"Could not locate a '{kind}' column in CSV headers: {norm_cols}")
    return candidates[0]


def _derive_labels(labels: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Derive `is_attack` (int8), `is_attempted` (int8), and `family` (str) from `label`."""
    lower = labels.str.lower()
    is_benign = lower == "benign"
    has_attempted = (~is_benign) & lower.str.contains("attempted", regex=False)

    is_attack = (~is_benign).astype(np.int8)
    is_attempted = has_attempted.astype(np.int8)

    family = labels.copy()
    family = family.where(~is_benign, "benign")
    attempted_mask = has_attempted.to_numpy()
    if attempted_mask.any():
        stripped = (
            labels[attempted_mask].str.replace(_ATTEMPTED_SUFFIX_RE, "", regex=True).str.strip()
        )
        family.loc[attempted_mask] = stripped

    return is_attack, is_attempted, family


def _parse_timestamps(series: pd.Series) -> pd.Series:
    """Parse timestamps into tz-naive microsecond precision datetime64."""
    ts = pd.to_datetime(series, errors="coerce")
    if getattr(ts.dt, "tz", None) is not None:
        ts = ts.dt.tz_localize(None)
    return ts.astype("datetime64[us]")


def _inspect_schema(
    first_chunk: pd.DataFrame,
    raw_to_norm: list[str],
    label_col: str,
    ts_col: str,
) -> tuple[list[str], list[str], dict[str, str]]:
    """Determine kept feature columns and dropped columns with reasons from the first chunk."""
    columns_dropped: dict[str, str] = {}
    keep_raw_indices: list[int] = []
    seen_norm: dict[str, int] = {}

    # First pass: handle exact duplicate normalized names
    for idx, norm in enumerate(raw_to_norm):
        if norm in seen_norm:
            prev_idx = seen_norm[norm]
            if first_chunk.iloc[:, idx].equals(first_chunk.iloc[:, prev_idx]):
                columns_dropped[f"{norm} (dup)"] = "duplicate_column"
                continue
        seen_norm[norm] = idx
        keep_raw_indices.append(idx)

    dedup_df = first_chunk.iloc[:, keep_raw_indices].copy()
    dedup_df.columns = [raw_to_norm[i] for i in keep_raw_indices]

    # Second pass: drop `<x>_1` columns whose values equal `<x>`
    final_cols: list[str] = []
    for col in dedup_df.columns:
        if col.endswith("_1"):
            base = col[:-2]
            if base in dedup_df.columns and dedup_df[col].equals(dedup_df[base]):
                columns_dropped[col] = f"duplicate_of_{base}"
                continue
        final_cols.append(col)

    feature_cols: list[str] = []
    for col in final_cols:
        if col in (label_col, ts_col):
            continue
        if col in config.DROP_COLUMNS:
            columns_dropped[col] = "identifier_or_config_drop"
            continue
        if not pd.api.types.is_numeric_dtype(dedup_df[col]):
            columns_dropped[col] = "non_numeric"
            continue
        feature_cols.append(col)

    return feature_cols, final_cols, columns_dropped


def build_data(
    raw_dir: Path | None = None,
    interim_dir: Path | None = None,
    chunk_size: int = _CHUNK_SIZE,
) -> dict[str, Any]:
    """Stream-clean all `raw_dir/*.csv` into `clean.parquet` and `clean_report.json`."""
    src_dir = Path(raw_dir) if raw_dir is not None else config.DATA_RAW
    out_dir = Path(interim_dir) if interim_dir is not None else config.DATA_INTERIM
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(src_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {src_dir}")

    out_parquet = out_dir / "clean.parquet"
    tmp_parquet = out_dir / "clean.parquet.tmp"
    report_path = out_dir / "clean_report.json"

    if tmp_parquet.exists():
        tmp_parquet.unlink()

    writer: pq.ParquetWriter | None = None
    feature_cols: list[str] | None = None
    columns_dropped: dict[str, str] = {}
    label_col_name: str | None = None
    ts_col_name: str | None = None

    rows_in = 0
    rows_out = 0
    dropped_counts = {
        "invalid_timestamp": 0,
        "missing_label": 0,
        "inf_or_nan": 0,
    }
    label_counts: Counter[str] = Counter()
    family_counts: Counter[str] = Counter()
    ts_min: pd.Timestamp | None = None
    ts_max: pd.Timestamp | None = None

    try:
        for csv_path in csv_files:
            encoding = _detect_encoding(csv_path)
            logger.info("Cleaning %s (encoding=%s)", csv_path.name, encoding)

            reader = pd.read_csv(
                csv_path,
                chunksize=chunk_size,
                encoding=encoding,
                low_memory=False,
            )
            for chunk in reader:
                if chunk.empty:
                    continue
                rows_in += len(chunk)
                raw_norm = [normalize_column_name(str(c)) for c in chunk.columns]

                if feature_cols is None:
                    label_col_name = _find_special_column(raw_norm, "label")
                    ts_col_name = _find_special_column(raw_norm, "timestamp")
                    feature_cols, _, columns_dropped = _inspect_schema(
                        chunk, raw_norm, label_col_name, ts_col_name
                    )
                    if not feature_cols:
                        raise ValueError("No numeric feature columns remain after filtering")

                assert label_col_name is not None and ts_col_name is not None

                # Map normalized column names (keep first occurrence if duplicated)
                col_map: dict[str, int] = {}
                for idx, norm in enumerate(raw_norm):
                    if norm not in col_map:
                        col_map[norm] = idx

                required = [ts_col_name, label_col_name] + feature_cols
                missing = [c for c in required if c not in col_map]
                if missing:
                    raise ValueError(f"{csv_path.name} missing expected columns: {missing}")

                sub = chunk.iloc[:, [col_map[c] for c in required]].copy()
                sub.columns = required

                # Parse timestamps
                ts = _parse_timestamps(sub[ts_col_name])
                valid_ts_mask = ts.notna().to_numpy()
                n_bad_ts = int((~valid_ts_mask).sum())
                if n_bad_ts:
                    dropped_counts["invalid_timestamp"] += n_bad_ts
                    sub = sub.loc[valid_ts_mask].copy()
                    ts = ts.loc[valid_ts_mask]

                if sub.empty:
                    continue

                # Clean labels
                raw_labels = sub[label_col_name]
                valid_lbl_mask = raw_labels.notna()
                labels_str = raw_labels.astype(str).str.strip()
                valid_lbl_mask = (
                    valid_lbl_mask & (labels_str != "") & (labels_str.str.lower() != "nan")
                )
                n_bad_lbl = int((~valid_lbl_mask).sum())
                if n_bad_lbl:
                    dropped_counts["missing_label"] += n_bad_lbl
                    sub = sub.loc[valid_lbl_mask].copy()
                    ts = ts.loc[valid_lbl_mask]
                    labels_str = labels_str.loc[valid_lbl_mask]

                if sub.empty:
                    continue

                # Convert features to float32, dropping any ±inf, NaN, or float32-overflow rows
                feat_arr = (
                    sub[feature_cols]
                    .apply(pd.to_numeric, errors="coerce")
                    .to_numpy(dtype=np.float64, copy=True)
                )
                with np.errstate(over="ignore", invalid="ignore"):
                    feat_f32 = feat_arr.astype(np.float32)

                finite_mask = np.isfinite(feat_arr).all(axis=1) & np.isfinite(feat_f32).all(axis=1)
                n_bad_feat = int((~finite_mask).sum())
                if n_bad_feat:
                    dropped_counts["inf_or_nan"] += n_bad_feat
                    feat_f32 = feat_f32[finite_mask]
                    ts = ts.iloc[finite_mask]
                    labels_str = labels_str.iloc[finite_mask]

                if len(feat_f32) == 0:
                    continue

                is_attack, is_attempted, family = _derive_labels(labels_str.reset_index(drop=True))
                ts_reset = ts.reset_index(drop=True)
                labels_reset = labels_str.reset_index(drop=True)

                out_df = pd.DataFrame(
                    {
                        "timestamp": ts_reset,
                        "label": labels_reset.astype("string"),
                        "family": family.astype("string"),
                        "is_attack": is_attack,
                        "is_attempted": is_attempted,
                    }
                )
                feat_df = pd.DataFrame(feat_f32, columns=feature_cols)
                out_df = pd.concat([out_df, feat_df], axis=1)

                table = pa.Table.from_pandas(out_df, preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(tmp_parquet, table.schema, compression="snappy")
                writer.write_table(table)

                rows_out += len(out_df)
                label_counts.update(labels_reset.value_counts().to_dict())
                family_counts.update(family.value_counts().to_dict())

                cmin = ts_reset.min()
                cmax = ts_reset.max()
                if ts_min is None or cmin < ts_min:
                    ts_min = cmin
                if ts_max is None or cmax > ts_max:
                    ts_max = cmax

        if rows_out == 0 or ts_min is None or ts_max is None or writer is None:
            raise ValueError(
                "No valid rows remained after cleaning (check timestamps, labels, and numeric features)"
            )
    except Exception:
        if writer is not None:
            writer.close()
        if tmp_parquet.exists():
            tmp_parquet.unlink()
        raise

    writer.close()
    tmp_parquet.replace(out_parquet)

    total_dropped = sum(dropped_counts.values())
    report: dict[str, Any] = {
        "schema_version": 1,
        "files": [p.name for p in csv_files],
        "rows_in": rows_in,
        "rows_out": rows_out,
        "rows_dropped": {**dropped_counts, "total": total_dropped},
        "columns_dropped": columns_dropped,
        "feature_count": len(feature_cols or []),
        "features": feature_cols or [],
        "label_counts": dict(sorted(label_counts.items())),
        "family_counts": dict(sorted(family_counts.items())),
        "timestamp_range": {
            "min": ts_min.isoformat(),
            "max": ts_max.isoformat(),
        },
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    logger.info("Wrote %s (%d rows, %d features)", out_parquet, rows_out, len(feature_cols or []))
    return report
