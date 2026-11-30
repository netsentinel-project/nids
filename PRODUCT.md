# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Course evaluators and ML/security peers reviewing the project, testing network traffic flows live against the trained models, and comparing how different benign-only anomaly detectors behave on the corrected CIC-IDS-2017 dataset.

## Product Purpose

NetSentinel lets visitors interactively score network flow samples or uploaded CSV batches across three benign-only anomaly detection models—Isolation Forest (`iforest`), Local Outlier Factor (`lof`), and Mahalanobis distance (`maha`)—and inspect side-by-side benchmark results. Success means an evaluator or peer can run a sample or CSV flow scan immediately, see clear anomaly scores and threshold flags (`fpr_1pct`, `fpr_0_1pct`), and understand honestly where each algorithm and preprocessing variant (`p0`, `p1`) succeeds or fails.

## Positioning

A live anomaly-scoring workbench paired with an honest empirical comparison: rather than claiming a single universal detector, NetSentinel puts live sample/CSV inference first and backs it with transparent evaluation across three distinct algorithmic paradigms trained strictly on benign traffic (including cases where a model's assumptions—such as Mahalanobis Gaussianity—break down on real network flows).

## Operating Context

- **Primary workflow:** Visitors start with live flow scoring—either selecting a prepared sample from `frontend/public/samples/` or uploading a network flow CSV—then inspect per-row anomaly scores, threshold flags, skipped rows, and model-by-model comparisons, with benchmark metrics (`PR-AUC`, `Recall at FPR 1%`, `Recall at FPR 0.1%`, `realized_fpr`, per-attack-family recall, `Attempted` stress test, and compute cost) available in a supporting comparison view.
- **Demo / stub operation:** When the FastAPI backend has no exported production models loaded (`stub: true` from `GET /health` and `GET /models`), it serves deterministic stub models (`stub-a`, `stub-b`, `stub-c`), and the frontend must display a demo-mode banner.
- **API & deployment boundary:** Static React + Vite frontend on Netlify (`frontend/`, `VITE_API_URL`) talking to a FastAPI inference service on Google Cloud Run (`api/`).
- **Terminology:** *benign* (normal traffic only used in training), *flow* (one network conversation row), *anomaly score* (higher = more anomalous), *threshold / FPR* (`fpr_1pct` and `fpr_0_1pct` calibrated on benign validation traffic), *PR-AUC*, *Attempted* (attack flows excluded from training and main test, reported separately as a stress test), *P0 / P1* (standardize vs. standardize + `log1p` on skewed features).

## Capabilities and Constraints

- **Inputs supported:** Sample picker (static CSVs generated via `python -m src.core make-samples`) and batch CSV upload (`POST /predict`). No PCAP ingestion.
- **API & upload limits:** Maximum CSV file size `5 MB` (`MAX_UPLOAD_MB`), maximum `5,000` rows per request (`MAX_ROWS`). Non-finite rows are skipped and returned in `skipped` rather than failing the request; missing required model columns return HTTP `422`.
- **Score & threshold semantics:** Higher score always means more anomalous; a flow is flagged when `score > thresholds[name]` at `fpr_1pct` or `fpr_0_1pct`.
- **Locked ML scope:** Trained strictly on benign traffic from the corrected CIC-IDS-2017 dataset (Engelen et al., 2021), 60/20/20 time-blocked benign split, seed `42`, identifier/IP/port columns dropped. Exported models use ONNX (`iforest`, `lof`) or NumPy (`maha`), loaded via `api/models/manifest.json` from a GitHub Release.
- **Current open state:** As of initialization, `frontend/src/App.tsx` is a minimal setup placeholder (`"NIDS — setup OK"`), `frontend/public/samples/` is empty, and `results/` contains only `.gitkeep` (no committed experiment results or exported production models yet; API runs in stub mode until models are published).

## Brand Commitments

- **Product name:** NetSentinel (also referred to as NIDS / Network Intrusion Detection in repo metadata).
- **Language:** English UI.
- **Tone commitment:** Honest, transparent, educational reporting—failures or weak results (e.g., model assumption mismatches) are presented plainly without inflating claims.

## Evidence on Hand

- Locked project documentation: `README.md`, `docs/decisions.md`, `docs/experiment-protocol.md`, `docs/api-contract.md`, `docs/plan.md`.
- Dataset citations: CIC-IDS-2017 (Sharafaldin, Lashkari, Ghorbani, ICISSP 2018) and corrected CIC-IDS-2017 (Engelen, Rimmer, Joosen, 2021).
- Absences not to fabricate: No real trained model metrics, per-family scores, cost benchmarks, or sample CSVs exist in `results/` or `frontend/public/samples/` yet; future UI work must consume live `GET /models` / `POST /predict` responses (or clearly labeled demo/stub mode) rather than inventing benchmark numbers.

## Product Principles

1. **Live scoring leads, benchmarks support:** Make sample picking and CSV anomaly scanning effortless on first visit, with model comparison and methodology cleanly accessible in a secondary view.
2. **Honesty over hype:** Present anomaly scores, realized false-positive rates, per-family gaps, and stub/demo states transparently—never hide limitations or fabricate real-model numbers.
3. **Contract-exact semantics:** Preserve API field semantics (`higher = more anomalous`, `fpr_1pct` / `fpr_0_1pct` flags, `skipped` row diagnostics, `400`/`413`/`422` errors) without reinterpreting them.
4. **Educational clarity:** Explain domain concepts (*benign-only training*, *FPR thresholds*, *Attempted* flows, *P0 vs. P1*) inline without burying experienced evaluators.
