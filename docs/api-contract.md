# API contract

The frontend and the API are built against this file. If you change behaviour, change this file in the same PR.

- Local: `http://localhost:8000` · Production: the Cloud Run URL.
- JSON everywhere, except the upload (multipart).
- Interactive docs are free from FastAPI at `/docs`.

## Environment variables (API)
| Name | Default | Meaning |
|---|---|---|
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Comma-separated list of allowed browser origins (CORS) |
| `ALLOWED_ORIGIN_REGEX` | empty | Optional regex for extra origins (Netlify PR previews) |
| `MODELS_DIR` | `models` | Folder with `manifest.json` and `<id>/` model folders |
| `MAX_UPLOAD_MB` | `5` | Max CSV size |
| `MAX_ROWS` | `5000` | Max rows per request |

## GET /health
```json
{"status": "ok", "stub": false, "models": ["iforest-p1", "lof-p0", "maha-p1"]}
```
`stub: true` means no real model is loaded and the API serves demo models (`stub-a`, `stub-b`, `stub-c`).

## GET /models
```json
{
  "stub": false,
  "models": [
    {
      "id": "iforest-p1", "algorithm": "iforest", "preprocessing": "p1", "stub": false,
      "thresholds": {"fpr_1pct": 0.61, "fpr_0_1pct": 0.74},
      "metrics": { "pr_auc": 0.0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0,
                   "realized_fpr": {"fpr_1pct": 0.0, "fpr_0_1pct": 0.0},
                   "per_family": {"DoS Hulk": {"n": 0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0}},
                   "attempted": {"n": 0, "recall_at_fpr_1pct": 0.0, "recall_at_fpr_0_1pct": 0.0} },
      "cost": {"train_seconds": 0.0, "inference_ms_per_1k_rows": 0.0, "model_size_mb": 0.0, "peak_ram_mb": 0.0},
      "hardware": {"where": "kaggle", "cpu": "", "cores": 4, "ram_gb": 30.0}
    }
  ]
}
```
Taken from each model's `meta.json`. For stub models, `metrics`, `cost` and `hardware` are `null`.

## POST /predict
`multipart/form-data`, field `file` = CSV. Query: `model=<id>`, repeatable; default = all models.

Response `200`:
```json
{
  "rows": 300,
  "valid_rows": 298,
  "skipped": [{"row": 17, "reason": "non-finite value in 'flow_bytes_s'"}],
  "row_index": [0, 1, 2, 3],
  "models": {
    "iforest-p1": {
      "scores": [0.52, 0.49, 0.81, 0.55],
      "flags": {"fpr_1pct": [0, 0, 1, 0], "fpr_0_1pct": [0, 0, 1, 0]},
      "summary": {"flagged_fpr_1pct": 1, "flagged_fpr_0_1pct": 1}
    }
  }
}
```
- `row_index` = 0-based row numbers (in the uploaded CSV) of the valid rows. Every array in `models` lines up with it.
- Scores: **higher = more anomalous**. A flag is `1` when `score > thresholds[name]`.
- Input rules:
  - Header names are normalised with the column-name rule (`docs/experiment-protocol.md` §1). Extra columns (`label`, `family`, ...) are ignored.
  - Each model needs the columns in its own `feature_order`. Any missing → `422`.
  - Values must be numeric and finite. Bad rows are skipped and listed in `skipped` (they do not fail the request).
  - Over `MAX_UPLOAD_MB` or `MAX_ROWS` → `413`.

Errors:
| Status | Body |
|---|---|
| 400 | `{"detail": "message"}` — not a CSV, empty file, unknown model id |
| 413 | `{"detail": "message"}` — file too big / too many rows |
| 422 | `{"detail": {"message": "Missing required columns", "missing": ["a", "b"]}}` |

## Stub (demo) mode
Used when the manifest lists no models or their files are missing. Three deterministic models (`stub-a`, `stub-b`, `stub-c`): the score is a fixed function of the row's numeric values (no randomness), in `[0, 1]`, with thresholds `0.8` (`fpr_1pct`) and `0.95` (`fpr_0_1pct`). Any numeric columns are accepted. `/health` and `/models` report `stub: true`. The frontend shows a "demo mode" banner.

## Model files the API loads
```
api/models/manifest.json              committed
api/models/<id>/model.onnx | model.npz
api/models/<id>/preprocessing.json    format: docs/experiment-protocol.md §4
api/models/<id>/meta.json             format: docs/experiment-protocol.md §8
```
Only ids listed in `manifest.json` are loaded.

Scoring rules:
- **ONNX**: first input, float32 `[n, d]` (columns in `feature_order`, after preprocessing). Take the output named `meta.export.onnx_output_name`, flatten it, multiply by `meta.export.score_sign`.
- **NPZ (Mahalanobis)**: `d2 = einsum((x-mean), inv_cov, (x-mean))`, `score = sqrt(max(d2, 0))`.

## manifest.json
```json
{
  "schema_version": 1,
  "release_tag": "models-v1",
  "base_url": "https://github.com/<owner>/<repo>/releases/download/models-v1/",
  "models": [
    {
      "id": "iforest-p1",
      "files": [
        {"role": "model",         "asset": "iforest-p1.model.onnx",         "sha256": "…", "size_bytes": 123},
        {"role": "preprocessing", "asset": "iforest-p1.preprocessing.json", "sha256": "…", "size_bytes": 123},
        {"role": "meta",          "asset": "iforest-p1.meta.json",          "sha256": "…", "size_bytes": 123}
      ]
    }
  ]
}
```
`fetch-models` downloads `base_url + asset`, checks size and SHA-256, and saves to `api/models/<id>/` as `model.<ext>`, `preprocessing.json`, `meta.json`. Release assets are never overwritten: a new model set means a new tag (`models-v2`).

## Release cycle (short version)
1. Pick final models → `python -m src.core publish --tag models-v1 --ids <id1>,<id2>,<id3>` (stages files in `dist/release/models-v1/`, writes the manifest, prints the `gh release create` command).
2. Run the printed command to create the GitHub Release.
3. Commit `api/models/manifest.json` in a PR.
4. `./scripts/deploy_api.sh` (runs `fetch-models`, then deploys).
