# Network Intrusion Detection — CIC-IDS-2017

**Can a computer spot an attack on a network if it has only ever seen normal traffic?**
This project tests three different ideas on real network data, compares them honestly, and shows the best ones in a small website.

- **Live demo:** _add the Netlify link on the last day_
- **API:** _add the Cloud Run link on the last day_

---

## The idea in 30 seconds

Think of a security guard who has watched a building for months. They have never seen a burglar, but they know exactly what a normal day looks like. When something looks *different*, they raise a flag.

That is what our models do with network traffic:

1. Each **flow** (one network conversation, described by ~70 numbers such as duration and bytes sent) is a row in a table.
2. A model studies **only normal (benign) flows** and learns what normal looks like.
3. For any new flow it gives a **score**: the higher the score, the stranger the flow.
4. If the score is above a **threshold**, we raise a flag ("possible attack").

```
 raw CSV files ─► clean ─► split ─► 3 models learn "normal" ─► compare ─► best ones ─► API ─► website
 (data/raw)      src/core  src/core   src/models               results/    GitHub      Cloud   Netlify
                                                                           Release     Run
```

### The three models (one line each)
| Model | Folder name | How it spots "strange" |
|---|---|---|
| **Isolation Forest** | `iforest` | Cuts the data with random questions. Strange flows get isolated after very few cuts. |
| **Local Outlier Factor (LOF)** | `lof` | Checks if a flow lives in a lonely area compared with its neighbours. |
| **Mahalanobis distance** | `maha` | Measures the distance from the centre of normal traffic, taking into account how features move together. It assumes bell-shaped data, which network data is not, and that is part of the lesson. |

**The real goal is to learn something:** the best algorithm depends on the problem and the data. A model that fails here is still a useful result.

---

## Where do I start?

First do the [setup](#setup-once) below, then pick your role.

### I own a model (Isolation Forest or Mahalanobis)
1. Get the data: ask the data owner for `data/processed/` (or build it, see "Everyday commands").
2. Explore in `notebooks/<your-model>/`. Import from `src.core`, never copy its code.
3. When the idea works, put it in `src/models/<your-model>.py` (`fit`, `score`, `export`).
4. Try it small: `python -m src.core train iforest p0 --sample 0.02`
5. Full run: `python -m src.core run iforest`
6. Open a PR with your code and the new files in `results/`.

### I run LOF on Kaggle
1. Develop and test on your laptop with `--sample 0.02` (it takes seconds).
2. Open `notebooks/kaggle/lof_runner.ipynb` on Kaggle, add the `nids-processed` dataset, turn Internet on.
3. Set `BRANCH` in the first cell, then **Save Version → Save & Run All**. It keeps running even if you close the browser.
4. Download the zip from the notebook's Output tab and run `python -m src.core unpack lof-outputs.zip`.
5. Commit the new `results/lof-*.json` in a PR.

### I work on the API or the website
1. API: `cd api`, install `requirements.txt` + `requirements-dev.txt`, run `uvicorn app.main:app --reload --port 8000`.
2. Website: `cd frontend && npm install && npm run dev`, then open http://localhost:5173.
3. Until real models exist, the API runs in **demo mode** (stub models). The website shows a banner.
4. The rules both sides follow are in [`docs/api-contract.md`](docs/api-contract.md).

---

## Setup (once)

You need Python 3.11, Node 20 and git.

```bash
git clone https://github.com/netsentinel-project/nids.git
cd <repo>

python -m venv .venv
# Windows:      .venv\Scripts\activate
# Mac / Linux:  source .venv/bin/activate
pip install -r requirements-dev.txt

# keeps notebook outputs out of git (needed once per clone)
git config filter.nbstripout.clean "nbstripout"
git config filter.nbstripout.smudge "cat"

# website
cd frontend && npm install && cd ..
```

## Everyday commands

Run from the repo root, with the virtual environment active.

| I want to... | Command |
|---|---|
| Clean the raw CSVs | `python -m src.core build-data` |
| Make train / val / test files | `python -m src.core make-splits` |
| Try a model on 2% of the data | `python -m src.core train iforest p0 --sample 0.02` |
| Run everything for one model (p0 and p1) | `python -m src.core run iforest` |
| Compare all results | `python -m src.core compare` |
| Make the sample files for the website | `python -m src.core make-samples` |
| Zip / unzip a model's outputs (Kaggle → laptop) | `python -m src.core package lof` / `python -m src.core unpack lof-outputs.zip` |
| Check my code | `ruff check src api` and `pytest src/tests` |
| Download the models used by the API | `python -m src.core fetch-models` |

`<prep>` is `p0` (clean + standardize) or `p1` (same, plus `log1p` on skewed features). More details: [`docs/experiment-protocol.md`](docs/experiment-protocol.md).

---

## What is where

```
src/core/       shared code: cleaning, splits, preprocessing, metrics, export, command line
src/models/     one file per algorithm (iforest.py, lof.py, maha.py)
src/tests/      tests for the shared code
notebooks/      exploration, one folder per person; diagnostics/ keeps its outputs
results/        one small JSON per experiment, plus the comparison table
api/            FastAPI service (deployed to Cloud Run)
frontend/       React website (deployed to Netlify)
docs/           decisions, experiment protocol, API contract, 12-day plan
data/           the dataset (never committed)
scripts/        deploy_api.sh
```

## Words you will see

- **Benign**: normal traffic. The only thing models train on.
- **Flow**: one network conversation, one row of data.
- **Anomaly score**: how strange a flow looks. Higher = stranger.
- **Threshold / FPR**: we pick the threshold so that only 1% (or 0.1%) of *normal* flows get flagged by mistake. That mistake rate is the False Positive Rate.
- **Recall at FPR 1%**: of all real attacks, the share we catch when the threshold allows 1% false alarms.
- **PR-AUC**: one number summarising how well scores separate attacks from normal traffic (higher is better; the main metric here).
- **Attempted**: attack flows that did not really succeed, labelled in the corrected dataset. We keep them out of training and report them separately.
- **P0 / P1**: the two preprocessing recipes we compare.
- **ONNX**: a portable file format for models, so the API does not need scikit-learn.

## The rules in six lines

1. Never push to `main`. Work on a short branch, open a PR, get 1 approval, wait for green CI.
2. Never commit data, model files, or notebook outputs (except in `notebooks/diagnostics/`).
3. Notebooks import from `src.core`; they do not copy it.
4. Changing `src/core` changes everyone's numbers: tell the group first.
5. Higher score always means "more anomalous".
6. Seed is 42, always.

Full version: [`CONTRIBUTING.md`](CONTRIBUTING.md). Using an AI agent? Read [`AGENTS.md`](AGENTS.md).

## Credits

- Dataset: CIC-IDS-2017, Sharafaldin, Lashkari, Ghorbani (ICISSP 2018), Canadian Institute for Cybersecurity.
- Corrected version: Engelen, Rimmer, Joosen, "Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study" (2021).
