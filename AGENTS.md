# AGENTS.md

Instructions for AI coding agents working in this repo. Humans: see `README.md`.

## What this project is
A 12-day student team project. It trains three anomaly detectors (Isolation Forest, LOF, Mahalanobis) on **benign-only** traffic from the corrected CIC-IDS-2017 dataset, compares them, and serves the chosen ones through a FastAPI service (Google Cloud Run) and a React website (Netlify).
The goal is educational: clean, simple, consistent code beats clever code.

## Read before you start
1. `docs/decisions.md` — locked decisions. Do not re-open them.
2. `docs/experiment-protocol.md` — data, splits, preprocessing, model interface, metrics, file formats.
3. `docs/api-contract.md` — API behaviour and the model manifest.
Then read your task prompt.

## Layout
```
src/core/        shared Python package (cleaning, splits, preprocessing, metrics, export, CLI)
src/models/      one file per algorithm + base.py
src/tests/       pytest tests for src/
notebooks/       exploration (humans); never edit
results/         committed experiment results (JSON)
api/             FastAPI service, own requirements, own tests
frontend/        Vite + React + TypeScript + Tailwind + Recharts
scripts/         deploy_api.sh
data/            git-ignored dataset
```
Python is run from the repo root as `python -m src.core <command>`; imports look like `from src.core import config`.

## Commands
```bash
pip install -r requirements-dev.txt                 # python env (src/)
ruff check src api && ruff format --check src api   # lint
pytest src/tests -q                                 # src tests
cd api && pip install -r requirements.txt -r requirements-dev.txt && pytest -q     # api tests
cd frontend && npm ci && npm run lint && npm run typecheck && npm run build        # frontend checks
```

## Rules
1. **Stay in scope.** Only touch the files and folders your task names. Never edit `docs/`, `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, CI, or another person's notebooks unless the task says so. If a doc looks wrong, say so in your report instead of editing it.
2. **Git:** work on the branch the task names, make small commits using `type(scope): message`, **never push**, never rewrite history, never touch the remote.
3. **Never commit** data, `src/artifacts/`, `dist/`, `.joblib/.onnx/.npz` files, secrets, or notebook outputs. (Tiny test fixtures under `tests/` are fine.)
4. **No new dependencies** beyond what the task lists. If you think one is needed, stop and say why in your report.
5. **Contracts are fixed.** File formats, CLI commands, JSON schemas and function names in the docs are exact. Match them literally.
6. **Determinism:** seed 42 (`config.SEED`); no hidden randomness.
7. **Score direction:** higher always means more anomalous.
8. **Simple first.** No frameworks, plugins, base classes or options the task did not ask for. No extra docs, no extra features.
9. **Python style:** ruff-clean, type hints on public functions, short docstrings, `logging` in library code (CLI output may use `print`).
10. **Ambiguity:** choose the simplest option that satisfies the docs and list it under "Assumptions" in your final report. Do not stop to ask unless a step is impossible.
11. **Do not fake success.** If a check fails and you cannot fix it, report it plainly.

## Done means
- Every acceptance check in the task prompt was run and passes (or is reported as failing, with the output).
- `ruff check` and `ruff format --check` pass for the Python you touched.
- Final report: what you built (short), commands you ran with pass/fail, assumptions, anything the humans must verify.
