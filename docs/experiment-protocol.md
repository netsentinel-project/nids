# Experiment protocol

This is the contract that makes the three models comparable. Every person and every agent follows it.
Code lives in `src/core/` (shared) and `src/models/` (one file per algorithm).

## 1. Naming
- Algorithm slugs: `iforest`, `lof`, `maha` (plus `dummy`, used only in tests).
- Preprocessing variants: `p0`, `p1`.
- **Experiment id** = `<algo>-<prep>`, e.g. `lof-p1`. Used for artifact folders, result files, manifest entries and `exp/` branches.
- Seed: **42** everywhere (`config.SEED`).
- Column names: lowercase snake_case, produced by one rule (below).

**Column-name rule:** strip; lowercase; replace every run of non-alphanumeric characters with `_`; strip leading/trailing `_`.
Examples are in `api/tests/fixtures/column_names.json`. The same rule is implemented in `src/core` and in `api/app`; both are tested against that file.

## 2. Cleaning (`python -m src.core build-data`)
Input: `data/raw/*.csv` (corrected CIC-IDS-2017). Output: `data/interim/clean.parquet` and `data/interim/clean_report.json`.

1. Read every CSV (sorted by name), streaming file by file (RAM-friendly). Try utf-8, fall back to latin-1.
2. Normalize column names with the rule above.
3. Drop duplicate columns (a column named `<x>_1` whose values equal column `<x>`).
4. Keep `label` (string, stripped) and `timestamp` (parsed datetime). If no timestamp can be parsed: **stop and report** (splits need it). Never invent an order.
5. Drop identifier columns listed in `config.DROP_COLUMNS` (flow id, IPs, ports). Drop any other non-numeric column and list it in the report.
6. Features = all remaining numeric columns, cast to **float32**. Replace ±inf with NaN, then **drop rows with any NaN** (count them in the report).
7. Add columns: `is_attack` (int8), `is_attempted` (int8), `family` (string).
   - benign: `label.lower() == "benign"` → `family = "benign"`
   - attempted: `"attempted"` appears in `label.lower()` → `is_attack = 1`, `is_attempted = 1`
   - `family` = label with a trailing "- Attempted" part removed and whitespace stripped (e.g. `DoS Hulk - Attempted` → `DoS Hulk`).
8. `clean_report.json`: rows in/out, rows dropped per reason, columns dropped (with reason), label counts, timestamp range.

## 3. Splits (`python -m src.core make-splits`)
Input: `data/interim/clean.parquet`. Output: `data/processed/{train,val,test,test_attempted}.parquet` and `split_report.json`.

- Benign flows sorted by `timestamp` (stable), then cut by row count: first **60% → train**, next **20% → val**, last **20% → test**.
- Non-attempted attacks: families in `config.VAL_ATTACK_FAMILIES` → **val** (and nowhere else); all other families → **test**.
- Attempted flows (all families) → **test_attempted** only.
- Column order in every file: `timestamp, label, family, is_attack, is_attempted, <features...>`.
- `train` contains benign only. Attacks and attempted flows are never in train.
- `split_report.json`: row counts per split and per family, time range per split.

## 4. Preprocessing (`src/core/preprocessing.py`)
Fit **only on `train`**. Output of the fit is a plain JSON file, `preprocessing.json`:

```json
{
  "schema_version": 1,
  "variant": "p1",
  "feature_order": ["flow_duration", "..."],
  "log1p_features": ["flow_duration", "..."],
  "mean": [0.0],
  "scale": [1.0]
}
```

Fit:
1. `feature_order` = feature columns of `train` with standard deviation > 0 (zero-variance columns are dropped).
2. `p0`: `log1p_features = []`. `p1`: features whose train minimum is >= 0 **and** `|skew| > config.SKEW_THRESHOLD` (default 1.0, computed on train).
3. Apply the transform below to `train`, then `mean` / `scale` = per-feature mean and std (ddof = 0) of the transformed train values. `scale = max(std, 1e-8)`.

Transform (identical in `src/core` and `api/app`):
```
x = raw feature values in feature_order            (float64 for the math)
x[log1p_features] = log1p(max(x[log1p_features], 0))
z = (x - mean) / scale                              (returned as float32)
```
Reference test: `api/tests/fixtures/preprocessing_p1.json` + `preprocessing_p1_cases.json`. Both implementations must pass it.

## 5. Model interface (`src/models/base.py`)
```python
class AnomalyModel:
    name: str                                   # "iforest" | "lof" | "maha"
    def fit(self, X: np.ndarray) -> "AnomalyModel": ...      # X: preprocessed benign train, float32
    def score(self, X: np.ndarray) -> np.ndarray: ...        # shape (n,), HIGHER = MORE ANOMALOUS
    def export(self, out_dir: Path) -> dict: ...             # writes model.onnx or model.npz, returns export info
```
- **Score direction is always "higher = more anomalous".** scikit-learn's `score_samples` / `decision_function` are the opposite (higher = more normal): negate them.
- `export()` returns `{"format": "onnx"|"npz", "file": "model.onnx", "score_sign": 1|-1, "onnx_output_name": "<name or null>"}`.
  `score_sign` is what you multiply the raw exported output by to get the anomaly score. Thresholds are always stored in anomaly-score space (after the sign).
- Hyper-parameters live in `config.MODEL_PARAMS[<algo>]`, not hard-coded in notebooks.
- Mahalanobis note: the covariance may be singular. Use a pseudo-inverse or a shrinkage estimator and write which one in the model's docstring.

## 6. Running an experiment
All commands run from the repo root. `<prep>` is `p0` or `p1`.

| Command | What it does |
|---|---|
| `train <algo> <prep>` | Fit preprocessing on train, fit the model, save `src/artifacts/<id>/bundle.joblib` |
| `evaluate <algo> <prep>` | Score val/test/test_attempted, compute thresholds + metrics + cost, write `results/<id>.json` |
| `export <algo> <prep>` | Write `model.onnx`/`model.npz`, `preprocessing.json`, `meta.json` into `src/artifacts/<id>/`; run the parity check |
| `run <algo>` | `train` + `evaluate` + `export` for p0 then p1 (what the Kaggle notebook calls) |
| `compare` | Read all `results/*.json`, write `results/summary.md` and `results/summary.csv` |

Other commands:

| Command | What it does |
|---|---|
| `build-data` | Section 2 |
| `make-splits` | Section 3 |
| `make-samples` | Writes `frontend/public/samples/` (3 small CSVs + `index.json`) from the test split |
| `package <algo>` / `unpack <zip>` | Section 9 |
| `publish --tag <tag> --ids <a,b,c> [--repo owner/name]` | Stage release files, write `api/models/manifest.json`, print the `gh release create` command |
| `fetch-models` | Download and verify the models listed in the manifest into `api/models/` |

Options: `--data <dir>` (where the parquet files are; default `data/processed`), `--sample <fraction>` (dev mode).
`--sample` runs on a random fraction of each split (seed 42), writes to `src/artifacts/<id>-sample/`, and **does not write `results/`**. Only full runs produce results.

## 7. Metrics and thresholds
- Positives = attacks. Scores: higher = more anomalous.
- **Thresholds** come from *benign validation scores only*: `thr = quantile(val_benign_scores, 1 - fpr)` for `fpr` in `{0.01, 0.001}` → names `fpr_1pct`, `fpr_0_1pct`. A flow is flagged when `score > thr`.
- On `test` (benign test + non-tuning attacks):
  - `pr_auc` = average precision
  - `recall_at_fpr_1pct`, `recall_at_fpr_0_1pct` = share of attack flows flagged
  - `realized_fpr` = share of *benign test* flows flagged at each threshold (a drift / sanity check)
  - `per_family[<family>]` = `{n, recall_at_fpr_1pct, recall_at_fpr_0_1pct}`
- On `test_attempted`: `attempted = {n, recall_at_fpr_1pct, recall_at_fpr_0_1pct}` (stress test).
- If `val` contains tuning families: also report `val_pr_auc`.
- Cost: `train_seconds`; `inference_ms_per_1k_rows` (median of 5 runs scoring 1,000 test rows, in-memory model); `model_size_mb` (exported file if exported, else bundle); `peak_ram_mb` (peak RSS during training).
- Cost depends on the machine, so every result records `hardware`.

## 8. `results/<id>.json` (committed, small)
```json
{
  "schema_version": 1,
  "id": "lof-p1", "algorithm": "lof", "preprocessing": "p1", "seed": 42,
  "params": {},
  "thresholds": {"fpr_1pct": 0.0, "fpr_0_1pct": 0.0},
  "metrics": {
    "pr_auc": 0.0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0,
    "realized_fpr": {"fpr_1pct": 0.0, "fpr_0_1pct": 0.0},
    "per_family": {"DoS Hulk": {"n": 0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0}},
    "attempted": {"n": 0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0}
  },
  "cost": {"train_seconds": 0.0, "inference_ms_per_1k_rows": 0.0, "model_size_mb": 0.0, "peak_ram_mb": 0.0},
  "hardware": {"where": "local", "cpu": "", "cores": 0, "ram_gb": 0.0},
  "export": {"format": "onnx", "file": "model.onnx", "score_sign": -1, "onnx_output_name": "scores",
             "parity_rows": 2000, "parity_max_abs_diff": 0.0},
  "git_commit": "", "created_at": "2026-01-01T00:00:00Z"
}
```
`export` is added by the `export` command. `meta.json` in the artifact folder is a copy of this file.

## 9. Artifacts and export
```
src/artifacts/<id>/                       (git-ignored)
  bundle.joblib       local only: {model, preprocessing, feature_order, thresholds, meta}. NEVER shared or uploaded.
  model.onnx | model.npz
  preprocessing.json
  meta.json
```
- Isolation Forest, LOF: ONNX (`skl2onnx`, float32 input `[n, d]`).
- Mahalanobis: `model.npz` with arrays `mean` (d,) and `inv_cov` (d, d). Score = `sqrt(max((x-mean) @ inv_cov @ (x-mean), 0))`, computed on the **preprocessed** vector.
- **Parity check** (part of `export`): score 2,000 random test rows with the in-memory model and with the exported file; they must satisfy `np.allclose(a, b, rtol=1e-3, atol=1e-4)`. If not, `export` fails and prints the max difference. Do not loosen the tolerance without telling the team.
- To move results between machines (Kaggle → local): `python -m src.core package <algo>` makes a zip with only the exported files + `results/`, and `python -m src.core unpack <zip>` puts them in the right folders.

## 10. Publishing to the API
See `docs/api-contract.md` (manifest format) and README. In short: `publish` stages renamed copies in `dist/release/<tag>/` and writes `api/models/manifest.json`; you upload the files with `gh release create`; `fetch-models` downloads and verifies them.
