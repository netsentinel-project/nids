# Contributing

12 days, 3 people. The rules are few and they matter.

## Who owns what
| Area | Owner |
|---|---|
| Isolation Forest (`src/models/iforest.py`, `notebooks/iforest/`) | Mountassir Billah LAHILA |
| LOF + Kaggle runs (`src/models/lof.py`, `notebooks/lof/`, `notebooks/kaggle/`) | Younes BOUHOUCHE |
| Mahalanobis (`src/models/maha.py`, `notebooks/maha/`) | Anis |
| API (`api/`) and website (`frontend/`) | Younes BOUHOUCHE |
| Shared core (`src/core/`), CI, docs | Younes BOUHOUCHE (changes announced in the group) |

Anyone can open a PR anywhere. Owners review their own area.

## Branches
- `main` is always working. Nobody pushes to it directly.
- Short branches, ideally merged within a day:
  `feat/<area>-<short>`, `exp/<exp-id>` (e.g. `exp/lof-p1`), `fix/<short>`, `docs/<short>`.
- Before opening a PR: `git pull --rebase origin main`.

## Commits
`type(scope): message` — types: `feat`, `fix`, `exp`, `docs`, `chore`; scopes: `core`, `models`, `api`, `web`, `docs`, `ci`.
Example: `feat(api): add /predict endpoint`.

## Pull requests
- One topic per PR. Small is better.
- CI must be green (ruff, pytest, frontend lint/typecheck/build).
- 1 approval from a teammate, **same day if possible**. Squash and merge. Delete the branch.
- Changing a contract (`docs/*.md`, file formats, function signatures in `src/core`)? Update the doc in the same PR and tell the group.

## What never goes into git
- Anything in `data/`, `src/artifacts/`, `dist/`.
- Model files (`.onnx`, `.npz`, `.joblib`): they go through a GitHub Release (see `docs/api-contract.md`).
- Notebook outputs, except in `notebooks/diagnostics/` (keep each file under ~2 MB).
- Secrets. The repo is public.

## Notebooks
- Your own folder only: `notebooks/<algo>/NN_topic.ipynb` (e.g. `01_explore.ipynb`).
- Import from `src.core` for loading, preprocessing, splits and metrics. Never re-implement them.
- When the approach is stable, move `fit` / `score` into `src/models/<algo>.py`; the notebook then imports it.
- Set up the output-stripping filter once (see README, Setup).

## Code style
- Python: `ruff check` and `ruff format`, type hints on public functions, short docstrings.
- TypeScript: `npm run lint` and `npm run typecheck` must pass.
- Keep it simple. No extra abstraction, no extra features.

## Daily routine
1. `git pull --rebase origin main`
2. Work on your branch, commit small.
3. Push, open a PR, post the link in the group.
4. Review one PR from a teammate.
