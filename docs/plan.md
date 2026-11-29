# 12-day plan

Day 1 = the day you start. Mark tasks as you go (edit this file in a tiny PR, or just track it in the group chat).
Setup steps you do by hand are in the manual setup checklist you were given separately.

| Day | Goal | Everyone |
|---|---|---|
| 1 | Repo + tooling ready, data in place | [ ] repo created, accounts ready · [ ] agent prompt 1 merged · [ ] CSVs in `data/raw/` · [ ] Kaggle phone verification started |
| 2 | Shared pipeline + app skeletons merged | [ ] prompts 2 and 3 merged · [ ] `build-data` and `make-splits` done · [ ] `nids-processed` uploaded to Kaggle · [ ] `make-samples` committed |
| 3 | First end-to-end, **deployed with stubs** | [ ] each owner: first `--sample` run · [ ] LOF owner: check ONNX export works · [ ] Netlify + Cloud Run live in demo mode |
| 4–6 | Real runs (p0 + p1) | [ ] `run <algo>` full for each model · [ ] results PRs merged · [ ] tune on val only |
| 7 | Diagnostics notebooks | [ ] Gaussianity checks · [ ] Mahalanobis raw-vs-transformed ladder · [ ] synthetic Gaussian control · [ ] per-family reading |
| 8 | Choose and export | [ ] `compare` · [ ] pick deployment models · [ ] `export` with parity check passing · [ ] `publish` |
| 9 | Release + real models live | [ ] GitHub Release `models-v1` · [ ] manifest PR · [ ] `deploy_api.sh` · [ ] website against real models |
| 10 | Integration fixes | [ ] bugs from real models · [ ] README polished · [ ] screenshots |
| 11 | Write-up and polish | [ ] final results table · [ ] demo links in README |
| 12 | Buffer | Only bug fixes. Nothing new. |

Rule of thumb: if a task slips by more than a day, drop the nice-to-haves, never the comparison.
