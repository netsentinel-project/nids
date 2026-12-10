"""Experiment runner: train, evaluate, export with parity check, and run."""

import json
import logging
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort

from src.core import bundle as bundle_io
from src.core import config, cost, data, metrics, preprocessing
from src.models import get_model

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=config.ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return out.strip()
    except Exception:
        return ""


def _validate_algo_prep(algo: str, prep: str | None = None) -> None:
    if algo not in config.ALGO_NAMES:
        raise ValueError(f"Unknown algorithm {algo!r}; expected {config.ALGO_NAMES}")
    if prep is not None and prep not in config.PREP_VARIANTS:
        raise ValueError(f"Unknown preprocessing {prep!r}; expected {config.PREP_VARIANTS}")


def run_exported(
    artifact_path: Path,
    X: np.ndarray,
    export_info: dict[str, Any] | None = None,
) -> np.ndarray:
    """Score preprocessed float32 matrix `X` using the exported ONNX or NPZ artifact."""
    if export_info is None:
        meta_path = artifact_path / "meta.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"meta.json not found in {artifact_path}")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        export_info = meta["export"]

    fmt = export_info["format"]
    model_file = artifact_path / export_info["file"]
    score_sign = float(export_info.get("score_sign", 1))
    X_f32 = np.asarray(X, dtype=np.float32)

    if fmt == "onnx":
        sess = ort.InferenceSession(str(model_file), providers=["CPUExecutionProvider"])
        from src.models.lof import score_onnx

        return score_onnx(
            sess,
            X_f32,
            keep_idx=export_info.get("keep_idx"),
            output_name=export_info.get("onnx_output_name"),
            score_sign=score_sign,
            expected_feature_count=export_info.get(
                "feature_count_in", export_info.get("input_feature_count")
            ),
        )

    if fmt == "npz":
        with np.load(model_file) as npz:
            mean = np.asarray(npz["mean"], dtype=np.float64)
            inv_cov = np.asarray(npz["inv_cov"], dtype=np.float64)
        diff = X_f32.astype(np.float64) - mean
        d2 = np.einsum("ij,jk,ik->i", diff, inv_cov, diff)
        return np.sqrt(np.maximum(d2, 0.0)) * score_sign

    raise ValueError(f"Unsupported export format: {fmt!r}")


def train(
    algo: str,
    prep: str,
    data_dir: Path | None = None,
    sample: float | None = None,
) -> Path:
    """Fit preprocessing + model on benign train split and save `bundle.joblib`."""
    _validate_algo_prep(algo, prep)
    exp_id = f"{algo}-{prep}"
    train_df = data.load_split("train", data_dir=data_dir, sample=sample)
    features_df, _ = data.split_features_metadata(train_df)

    prep_params = preprocessing.fit_preprocessing(features_df, prep)
    X_train = preprocessing.apply_preprocessing(features_df, prep_params)

    model_params = dict(config.MODEL_PARAMS.get(algo, {}))
    model = get_model(algo, **model_params)

    with cost.PeakRSS() as rss, cost.Timer() as timer:
        model.fit(X_train)

    art_dir = bundle_io.artifact_dir(exp_id, sample=sample)
    bundle_path = art_dir / "bundle.joblib"
    payload: dict[str, Any] = {
        "model": model,
        "preprocessing": prep_params,
        "feature_order": prep_params["feature_order"],
        "thresholds": None,
        "meta": {
            "schema_version": 1,
            "id": exp_id,
            "algorithm": algo,
            "preprocessing": prep,
            "seed": config.SEED,
            "params": model_params,
            "train_seconds": round(timer.elapsed_seconds, 4),
            "peak_ram_mb": round(rss.peak_mb, 2),
            "sample": sample,
        },
    }
    bundle_io.save_bundle(payload, bundle_path)
    logger.info(
        "Saved bundle to %s (%.2fs, peak RSS %.1f MB)",
        bundle_path,
        timer.elapsed_seconds,
        rss.peak_mb,
    )
    return bundle_path


def evaluate(
    algo: str,
    prep: str,
    data_dir: Path | None = None,
    sample: float | None = None,
) -> dict[str, Any]:
    """Evaluate trained bundle on val/test/test_attempted and write `results/<id>.json`."""
    _validate_algo_prep(algo, prep)
    exp_id = f"{algo}-{prep}"
    art_dir = bundle_io.artifact_dir(exp_id, sample=sample)
    bundle_path = art_dir / "bundle.joblib"
    bundle = bundle_io.load_bundle(bundle_path)

    model = bundle["model"]
    prep_params = bundle["preprocessing"]
    train_meta = bundle["meta"]

    val_df = data.load_split("val", data_dir=data_dir, sample=sample)
    test_df = data.load_split("test", data_dir=data_dir, sample=sample)
    att_df = data.load_split("test_attempted", data_dir=data_dir, sample=sample)

    val_X = preprocessing.apply_preprocessing(data.split_features_metadata(val_df)[0], prep_params)
    test_X = preprocessing.apply_preprocessing(
        data.split_features_metadata(test_df)[0], prep_params
    )
    val_scores = np.asarray(model.score(val_X), dtype=np.float64).reshape(-1)
    test_scores = np.asarray(model.score(test_X), dtype=np.float64).reshape(-1)

    if len(att_df) > 0:
        att_X = preprocessing.apply_preprocessing(
            data.split_features_metadata(att_df)[0], prep_params
        )
        att_scores = np.asarray(model.score(att_X), dtype=np.float64).reshape(-1)
    else:
        att_scores = np.empty(0, dtype=np.float64)

    thresholds, metric_values = metrics.evaluate_scores(
        val_scores=val_scores,
        val_is_attack=val_df["is_attack"].to_numpy(),
        test_scores=test_scores,
        test_is_attack=test_df["is_attack"].to_numpy(),
        test_families=test_df["family"].to_numpy(),
        attempted_scores=att_scores,
    )

    inf_ms = cost.measure_inference_ms_per_1k(model, test_X)

    exported_onnx = art_dir / "model.onnx"
    exported_npz = art_dir / "model.npz"
    if exported_onnx.is_file():
        size_bytes = exported_onnx.stat().st_size
    elif exported_npz.is_file():
        size_bytes = exported_npz.stat().st_size
    else:
        size_bytes = bundle_path.stat().st_size

    result: dict[str, Any] = {
        "schema_version": 1,
        "id": exp_id,
        "algorithm": algo,
        "preprocessing": prep,
        "seed": config.SEED,
        "params": dict(train_meta.get("params", {})),
        "thresholds": thresholds,
        "metrics": metric_values,
        "cost": {
            "train_seconds": float(train_meta.get("train_seconds", 0.0)),
            "inference_ms_per_1k_rows": round(inf_ms, 4),
            "model_size_mb": round(size_bytes / (1024.0 * 1024.0), 6),
            "peak_ram_mb": float(train_meta.get("peak_ram_mb", 0.0)),
        },
        "hardware": cost.hardware_info(),
        "git_commit": _get_git_commit(),
        "created_at": _utc_now_iso(),
    }

    if "export" in train_meta:
        result["export"] = train_meta["export"]

    bundle["thresholds"] = thresholds
    bundle["meta"] = result
    bundle_io.save_bundle(bundle, bundle_path)

    if sample is None:
        config.RESULTS.mkdir(parents=True, exist_ok=True)
        res_path = config.RESULTS / f"{exp_id}.json"
        res_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        logger.info("Wrote evaluation results to %s", res_path)
    else:
        logger.info("Sample mode (--sample %s): skipping results/%s.json", sample, exp_id)

    return result


def export(
    algo: str,
    prep: str,
    data_dir: Path | None = None,
    sample: float | None = None,
) -> Path:
    """Export model + preprocessing.json + meta.json and run parity check."""
    _validate_algo_prep(algo, prep)
    exp_id = f"{algo}-{prep}"
    art_dir = bundle_io.artifact_dir(exp_id, sample=sample)
    bundle_path = art_dir / "bundle.joblib"
    bundle = bundle_io.load_bundle(bundle_path)

    model = bundle["model"]
    prep_params = bundle["preprocessing"]

    export_info = model.export(art_dir)
    preprocessing.save_preprocessing(prep_params, art_dir / "preprocessing.json")

    test_df = data.load_split("test", data_dir=data_dir, sample=sample)
    test_X = preprocessing.apply_preprocessing(
        data.split_features_metadata(test_df)[0], prep_params
    )
    rng = np.random.default_rng(config.SEED)
    if len(test_X) > config.PARITY_ROWS:
        idx = rng.choice(len(test_X), size=config.PARITY_ROWS, replace=False)
        parity_X = test_X[idx]
    else:
        parity_X = test_X

    scores_mem = np.asarray(model.score(parity_X), dtype=np.float64).reshape(-1)
    scores_exp = np.asarray(run_exported(art_dir, parity_X, export_info), dtype=np.float64).reshape(
        -1
    )

    max_abs_diff = float(np.max(np.abs(scores_mem - scores_exp))) if len(scores_mem) > 0 else 0.0
    if not np.allclose(scores_mem, scores_exp, rtol=1e-3, atol=1e-4):
        msg = (
            f"Export parity check failed for {exp_id}: "
            f"max_abs_diff={max_abs_diff:.6g} (rtol=1e-3, atol=1e-4)"
        )
        logger.error(msg)
        raise RuntimeError(msg)

    export_block: dict[str, Any] = {
        "format": export_info["format"],
        "file": export_info["file"],
        "score_sign": export_info["score_sign"],
        "onnx_output_name": export_info.get("onnx_output_name"),
        "parity_rows": int(len(parity_X)),
        "parity_max_abs_diff": max_abs_diff,
    }
    for key in (
        "input_dtype",
        "input_feature_count",
        "feature_count_in",
        "keep_idx",
        "sha256",
        "estimator",
        "shrinkage",
        "n_components",
        "covariance_type",
        "reg_covar",
        "converged",
    ):
        if key in export_info:
            export_block[key] = export_info[key]

    result_path = config.RESULTS / f"{exp_id}.json"
    if sample is None and result_path.is_file():
        meta: dict[str, Any] = json.loads(result_path.read_text(encoding="utf-8"))
    else:
        meta = dict(bundle.get("meta", {}))

    meta["export"] = export_block
    exported_file = art_dir / export_info["file"]
    if "cost" in meta and exported_file.is_file():
        meta["cost"]["model_size_mb"] = round(exported_file.stat().st_size / (1024.0 * 1024.0), 6)

    (art_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    bundle["meta"] = meta
    bundle_io.save_bundle(bundle, bundle_path)

    if sample is None and result_path.is_file():
        result_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    logger.info(
        "Exported %s (%s, parity_rows=%d, max_abs_diff=%.2e)",
        exp_id,
        export_info["file"],
        len(parity_X),
        max_abs_diff,
    )
    return art_dir


def run_all(
    algo: str,
    data_dir: Path | None = None,
    sample: float | None = None,
) -> int:
    """Run train -> evaluate -> export for p0 then p1; continue on error and return exit code."""
    _validate_algo_prep(algo)
    exit_code = 0
    for prep in config.PREP_VARIANTS:
        try:
            train(algo, prep, data_dir=data_dir, sample=sample)
            evaluate(algo, prep, data_dir=data_dir, sample=sample)
            export(algo, prep, data_dir=data_dir, sample=sample)
        except Exception:
            logger.exception("Experiment %s-%s failed", algo, prep)
            exit_code = 1
    return exit_code
