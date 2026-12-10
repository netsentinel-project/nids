"""Isolation Forest anomaly detector, plus its training / deployment entry point.

Run training from the repo root:
    uv run python -m src.models.iforest
    uv run python -m src.models.iforest --sample-frac 0.05 --out-dir artifacts/iforest
"""

import argparse
import hashlib
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from src.core import config
from src.models.base import AnomalyModel

if TYPE_CHECKING:
    from sklearn.ensemble import IsolationForest


class IsolationForestModel(AnomalyModel):
    """Isolation Forest detector; higher scores indicate more anomalous flows."""

    name: str = "iforest"

    def __init__(self, **params: Any) -> None:
        super().__init__(**params)
        self.model_: IsolationForest | None = None
        self.n_features_in_: int | None = None

    def fit(self, X: np.ndarray) -> "IsolationForestModel":
        """Fit on preprocessed benign training flows."""
        from sklearn.ensemble import IsolationForest

        arr = np.asarray(X, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
            raise ValueError(f"Expected a non-empty 2D feature matrix, got shape {arr.shape}")

        params = {"n_jobs": -1, **self.params}
        params["random_state"] = config.SEED
        self.model_ = IsolationForest(**params).fit(arr)
        self.n_features_in_ = int(arr.shape[1])
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        """Return anomaly scores with higher values indicating more anomalous flows."""
        if self.model_ is None or self.n_features_in_ is None:
            raise RuntimeError("IsolationForestModel must be fitted before calling score()")

        arr = np.asarray(X, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != self.n_features_in_:
            raise ValueError(
                f"Expected a 2D array with {self.n_features_in_} features, got shape {arr.shape}"
            )
        return -self.model_.decision_function(arr)

    def export(self, out_dir: Path) -> dict[str, Any]:
        """Export the fitted estimator as ONNX."""
        if self.model_ is None or self.n_features_in_ is None:
            raise RuntimeError("IsolationForestModel must be fitted before calling export()")

        import onnx
        from skl2onnx import convert_sklearn
        from skl2onnx.common.data_types import FloatTensorType

        converted_model = convert_sklearn(
            self.model_,
            initial_types=[("float_input", FloatTensorType([None, self.n_features_in_]))],
            target_opset={"": 15, "ai.onnx.ml": 3},
        )
        if not isinstance(converted_model, onnx.ModelProto):
            raise RuntimeError("skl2onnx did not return an ONNX model")
        onnx_model = converted_model
        score_output_name = next(
            (output.name for output in onnx_model.graph.output if output.name == "scores"),
            None,
        )
        if score_output_name is None:
            raise RuntimeError("skl2onnx did not expose the Isolation Forest scores output")
        onnx.checker.check_model(onnx_model)

        out_dir.mkdir(parents=True, exist_ok=True)
        model_path = out_dir / "model.onnx"
        onnx.save_model(onnx_model, model_path)

        return {
            "format": "onnx",
            "file": model_path.name,
            "score_sign": -1,
            "onnx_output_name": score_output_name,
            "input_dtype": "float32",
            "input_feature_count": self.n_features_in_,
            "sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        }


# --- Training & deployment packaging ---------------------------------------

DEFAULT_VARIANT: str = "p1"
DEFAULT_FPR_POINTS: list[float] = [0.05, 0.01, 0.001]
DEFAULT_OUT_DIR: Path = Path("artifacts") / "iforest"

# Best sweep config was ms4096 on P1. skl2onnx only converts IsolationForest when
# every tree sees all features, so max_features is pinned to 1.0 for deployment.
DEPLOY_PARAMS: dict[str, Any] = {
    "n_estimators": 200,
    "max_samples": 4096,
    "max_features": 1.0,
}

PARITY_RTOL: float = 1e-3
PARITY_ATOL: float = 1e-4


def _to_jsonable(obj: Any) -> Any:
    """Recursively convert numpy / pathlib values into JSON-serializable types."""
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_to_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, Path):
        return str(obj)
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    raise TypeError(f"Cannot serialize {type(obj).__name__} to JSON: {obj!r}")


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(_to_jsonable(payload), indent=2, sort_keys=False) + "\n")


def _git_commit() -> str | None:
    """Return the current git commit hash, or None outside a repo."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def _library_versions() -> dict[str, str]:
    import onnx
    import onnxruntime
    import skl2onnx
    import sklearn

    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scikit-learn": sklearn.__version__,
        "onnx": onnx.__version__,
        "skl2onnx": skl2onnx.__version__,
        "onnxruntime": onnxruntime.__version__,
    }


def resolve_params(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge config defaults with deploy params and enforce ONNX compatibility."""
    params = {**config.MODEL_PARAMS["iforest"], **DEPLOY_PARAMS, **(overrides or {})}
    if params.get("max_features", 1.0) not in (1.0, 1):
        raise ValueError(
            "skl2onnx requires max_features=1.0 for IsolationForest; "
            f"got max_features={params['max_features']}"
        )
    params["max_features"] = 1.0
    params.pop("random_state", None)  # IsolationForestModel pins config.SEED
    return params


def load_splits(sample_frac: float | None) -> dict[str, tuple[Any, Any]]:
    """Load every split as (features_df, metadata_df)."""
    from src.core import data

    splits: dict[str, tuple[Any, Any]] = {}
    for name in ("train", "val", "test", "test_attempted"):
        df = data.load_split(name, sample=sample_frac)
        splits[name] = data.split_features_metadata(df)

    train_meta = splits["train"][1]
    if int((train_meta["is_attack"] != 0).sum()) != 0:
        raise ValueError("Train split must be benign-only")
    return splits


def verify_onnx_parity(
    model: IsolationForestModel,
    model_path: Path,
    output_name: str,
    score_sign: int,
    X: np.ndarray,
) -> dict[str, Any]:
    """Score a sample with onnxruntime and check it matches the in-memory model."""
    import onnxruntime as ort

    rng = np.random.default_rng(config.SEED)
    n_rows = min(config.PARITY_ROWS, len(X))
    idx = rng.choice(len(X), size=n_rows, replace=False)
    X_parity = np.asarray(X[idx], dtype=np.float32)

    sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    input_name = sess.get_inputs()[0].name
    (raw_scores,) = sess.run([output_name], {input_name: X_parity})

    scores_onnx = score_sign * np.asarray(raw_scores, dtype=np.float64).reshape(-1)
    scores_mem = np.asarray(model.score(X_parity), dtype=np.float64).reshape(-1)

    diff = scores_mem - scores_onnx
    max_abs_diff = float(np.max(np.abs(diff)))
    if not np.allclose(scores_mem, scores_onnx, rtol=PARITY_RTOL, atol=PARITY_ATOL):
        raise RuntimeError(
            f"ONNX/in-memory score mismatch: max_abs_diff={max_abs_diff:.4e} "
            f"(rtol={PARITY_RTOL}, atol={PARITY_ATOL})"
        )
    return {
        "rows": n_rows,
        "max_abs_diff": max_abs_diff,
        "rtol": PARITY_RTOL,
        "atol": PARITY_ATOL,
        "passed": True,
    }


def train_and_package(
    variant: str = DEFAULT_VARIANT,
    out_dir: Path = DEFAULT_OUT_DIR,
    sample_frac: float | None = None,
    fpr_points: list[float] | None = None,
    param_overrides: dict[str, Any] | None = None,
) -> Path:
    """Train, evaluate, export and verify the model; return the bundle directory."""
    if variant not in config.PREP_VARIANTS:
        raise ValueError(f"Unknown preprocessing variant {variant!r}; expected {config.PREP_VARIANTS}")
    fpr_points = fpr_points or DEFAULT_FPR_POINTS
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    bundle_dir = out_dir / run_id

    from src.core import cost, metrics, preprocessing

    # 1. Data
    splits = load_splits(sample_frac)
    train_X_df, _ = splits["train"]
    val_X_df, val_meta = splits["val"]
    test_X_df, test_meta = splits["test"]
    att_X_df, _ = splits["test_attempted"]
    print(
        f"Rows -> train={len(train_X_df):,}, val={len(val_X_df):,}, "
        f"test={len(test_X_df):,}, test_attempted={len(att_X_df):,}"
    )

    # 2. Preprocessing (fit on benign train only)
    prep_params = preprocessing.fit_preprocessing(train_X_df, variant)
    X_train = preprocessing.apply_preprocessing(train_X_df, prep_params)
    X_val = preprocessing.apply_preprocessing(val_X_df, prep_params)
    X_test = preprocessing.apply_preprocessing(test_X_df, prep_params)
    X_att = preprocessing.apply_preprocessing(att_X_df, prep_params)
    print(f"[{variant}] kept_features={len(prep_params['feature_order'])}")

    # 3. Train
    params = resolve_params(param_overrides)
    model = IsolationForestModel(**params)
    with cost.PeakRSS() as rss, cost.Timer() as timer:
        model.fit(X_train)
    print(f"Trained {model.name} with {params} in {timer.elapsed_seconds:.2f}s")

    # 4. Calibrate on val, evaluate on test / attempted
    val_scores = model.score(X_val)
    test_scores = model.score(X_test)
    att_scores = model.score(X_att)
    thresholds, metric_values = metrics.evaluate_scores(
        val_scores=val_scores,
        val_is_attack=val_meta["is_attack"].to_numpy(),
        test_scores=test_scores,
        test_is_attack=test_meta["is_attack"].to_numpy(),
        test_families=test_meta["family"].to_numpy(),
        attempted_scores=att_scores,
        fpr_points=fpr_points,
    )
    inf_ms = cost.measure_inference_ms_per_1k(model, X_test)
    recall_str = " | ".join(
        f"Recall@{k}={metric_values[f'recall_at_{k}']:.4f}" for k in thresholds
    )
    print(f"PR-AUC={metric_values['pr_auc']:.4f} | {recall_str} | Inf={inf_ms:.2f} ms/1k")

    # 5. Export + parity check
    export_info = model.export(bundle_dir)
    parity = verify_onnx_parity(
        model,
        bundle_dir / export_info["file"],
        output_name=export_info["onnx_output_name"],
        score_sign=export_info["score_sign"],
        X=X_test,
    )
    print(f"ONNX parity OK on {parity['rows']} rows (max_abs_diff={parity['max_abs_diff']:.4e})")

    # 6. Deployment bundle
    default_threshold = next(iter(thresholds))
    _write_json(bundle_dir / "preprocessing.json", {"variant": variant, **prep_params})
    _write_json(
        bundle_dir / "thresholds.json",
        {
            "calibrated_on": "val",
            "score_direction": "higher_is_more_anomalous",
            "default": default_threshold,
            "thresholds": thresholds,
        },
    )
    _write_json(
        bundle_dir / "metrics.json",
        {
            "metrics": metric_values,
            "cost": {
                "train_seconds": round(timer.elapsed_seconds, 3),
                "inference_ms_per_1k_rows": round(inf_ms, 3),
                "peak_ram_mb": round(rss.peak_mb, 1),
            },
        },
    )
    _write_json(
        bundle_dir / "manifest.json",
        {
            "model": model.name,
            "run_id": run_id,
            "created_at": datetime.now(UTC).isoformat(),
            "git_commit": _git_commit(),
            "seed": config.SEED,
            "params": params,
            "preprocessing": {"variant": variant, "file": "preprocessing.json"},
            "feature_order": prep_params["feature_order"],
            "thresholds_file": "thresholds.json",
            "metrics_file": "metrics.json",
            "onnx": export_info,
            "parity": parity,
            "training_rows": int(X_train.shape[0]),
            "sample_frac": sample_frac,
            "versions": _library_versions(),
        },
    )
    print(f"Deployment bundle written to {bundle_dir}")
    return bundle_dir


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", default=DEFAULT_VARIANT, help="Preprocessing variant (default: p1)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Bundle root directory")
    parser.add_argument("--sample-frac", type=float, default=None, help="Subsample splits, e.g. 0.05")
    parser.add_argument(
        "--fpr-points", type=float, nargs="+", default=DEFAULT_FPR_POINTS,
        help="Target FPRs for val-calibrated thresholds",
    )
    parser.add_argument("--n-estimators", type=int, default=None)
    parser.add_argument("--max-samples", type=int, default=None)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    overrides = {
        k: v
        for k, v in {"n_estimators": args.n_estimators, "max_samples": args.max_samples}.items()
        if v is not None
    }
    train_and_package(
        variant=args.variant,
        out_dir=args.out_dir,
        sample_frac=args.sample_frac,
        fpr_points=args.fpr_points,
        param_overrides=overrides,
    )


if __name__ == "__main__":
    main()