# Decisions (locked)

These were decided phase by phase. Do not re-open them unless something is truly broken.
If you must change one, change it here in the same PR.

## Phase 1 — Dataset and framing
- Dataset: **CIC-IDS-2017, corrected version by Engelen et al.** (not the original UNB CSVs).
- Framing: **benign-only anomaly detection.** Models are trained on normal traffic only; attacks appear only in validation (optional) and test.
- The goal is **educational**, not the best possible model. A model that turns out badly suited to the data is an acceptable (and instructive) result.
- Excluded: association-rule algorithms (Apriori, FP-Growth, Eclat), SGD One-Class SVM, K-Means and every clustering algorithm.

## Phase 2 — Algorithms, preprocessing, metrics
- Trio (three different paradigms): **Isolation Forest** (`iforest`), **Local Outlier Factor** (`lof`), **Mahalanobis distance** (`maha`).
- Preprocessing, every model runs on both:
  - **P0** = clean + standardize (fit on benign train only)
  - **P1** = P0 + `log1p` on skewed features
- Metrics: **PR-AUC** (main) + **Recall at FPR 1%** and **Recall at FPR 0.1%** + cost (training time, inference latency, model size, peak RAM).
- Corrected-dataset **"Attempted" flows** are excluded from training and from the main test. They are reported separately as a **stress test**.
- Diagnostics (notebooks): feature distribution / Gaussianity checks, Mahalanobis raw-vs-transformed ladder, synthetic Gaussian control, per-attack-family reporting.

## Phase 3 — Pipeline and compute
- Storage: **Parquet, float32**, pandas + pyarrow.
- Split: **time-blocked benign 60 / 20 / 20** (train / val / test). All attacks go to test (see `docs/experiment-protocol.md` for the tuning-families detail).
- Compute: Isolation Forest and Mahalanobis on local machines, **LOF on Kaggle CPU notebooks** (one teammate has no GPU and little RAM).
- Experiments are saved as joblib bundles locally. Anything shared between people or machines uses the **exported files** (ONNX / NPZ + JSON), never a joblib file from someone else (joblib/pickle can run arbitrary code when loaded).

## Phase 4 — Frontend and hosting
- Inputs: **sample picker + batch CSV upload**. No PCAP.
- Frontend: static site on **Netlify** (Vite + React + TypeScript + Tailwind + Recharts).
- Inference API: **FastAPI on Google Cloud Run** (one teammate has a card).
- Production formats: **ONNX** for Isolation Forest and LOF, **NumPy scoring** for Mahalanobis.

## Phase 5 — Repo and workflow
- **Public monorepo** on GitHub. Folders: `src/` (Python: `src/core` shared, `src/models` per algorithm), `api/`, `frontend/`, `notebooks/`, `results/`, `docs/`, `scripts/`.
- Netlify builds only `frontend/`. Cloud Run deploys only `api/`.
- Final models are uploaded to a **GitHub Release** (e.g. `models-v1`) and referenced by `api/models/manifest.json` (file names + SHA-256). They are baked into the Docker image at deploy time. Model binaries are never committed.
- Notebooks live in `notebooks/<algo>/`, are committed with outputs stripped; `notebooks/diagnostics/` keeps outputs.
- Light process: short-lived branches, PR + 1 approval + green CI, squash merge. 12 days total.

## Defaults chosen to keep moving (change only if time allows)
- Dropped from features: flow id, source/destination IP, source/destination **port**, timestamp (kept only for splitting). Ports are dropped to avoid dataset artifacts; revisit only if the team wants to.
- `VAL_ATTACK_FAMILIES = []` in `src/core/config.py`: validation is benign-only until the team picks tuning families. If listed, those families go to validation **and are removed from test**.
- LOF training subsample cap: 100,000 rows (`src/core/config.py`), seed 42. The LOF owner may adjust it.
- API limits: 5 MB upload, 5,000 rows.
- Known risk: LOF → ONNX conversion can be heavy or fail. The LOF owner checks this on day 3, not day 8. Fallback (decide then): a NumPy k-NN scorer over a stored subsample.
