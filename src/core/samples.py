"""Generate small un-scaled CSV samples and `index.json` for the frontend demo."""

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.core import config, data

logger = logging.getLogger(__name__)


def _sample_balanced_attacks(attacks_df: pd.DataFrame, total: int, seed: int) -> pd.DataFrame:
    """Sample up to `total` attack rows distributed evenly across families."""
    if attacks_df.empty or total <= 0:
        return attacks_df.iloc[0:0]
    if len(attacks_df) <= total:
        return attacks_df

    groups = {
        fam: grp.sample(frac=1.0, random_state=seed)
        for fam, grp in sorted(attacks_df.groupby("family"), key=lambda kv: str(kv[0]))
    }
    remaining = {fam: len(grp) for fam, grp in groups.items()}
    picked = {fam: 0 for fam in groups}

    budget = total
    while budget > 0:
        active = [fam for fam, rem in remaining.items() if rem > 0]
        if not active:
            break
        share = max(1, budget // len(active))
        progressed = False
        for fam in active:
            take = min(share, remaining[fam], budget)
            if take > 0:
                picked[fam] += take
                remaining[fam] -= take
                budget -= take
                progressed = True
            if budget == 0:
                break
        if not progressed:
            break

    parts = [groups[fam].iloc[:count] for fam, count in picked.items() if count > 0]
    return pd.concat(parts, axis=0) if parts else attacks_df.iloc[0:0]


def make_samples(
    data_dir: Path | None = None,
    samples_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Create `sample_benign.csv`, `sample_mixed.csv`, `sample_attempted.csv`, and `index.json`."""
    out_dir = Path(samples_dir) if samples_dir is not None else config.SAMPLES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clear existing sample CSVs and index.json
    for old_csv in out_dir.glob("*.csv"):
        old_csv.unlink()
    old_index = out_dir / "index.json"
    if old_index.is_file():
        old_index.unlink()

    test_df = data.load_split("test", data_dir=data_dir)
    att_df = data.load_split("test_attempted", data_dir=data_dir)
    feature_cols = data.get_feature_columns(test_df)
    export_cols = feature_cols + ["label", "family"]

    benign_pool = test_df[test_df["is_attack"] == 0]
    attack_pool = test_df[test_df["is_attack"] == 1]

    # 1. Benign sample (200 benign)
    n_benign_200 = min(200, len(benign_pool))
    benign_200 = (
        benign_pool.sample(n=n_benign_200, random_state=config.SEED)
        if n_benign_200 > 0
        else benign_pool.iloc[0:0]
    )

    # 2. Mixed sample (200 benign + up to 100 attacks spread evenly across families, shuffled)
    attacks_100 = _sample_balanced_attacks(attack_pool, total=100, seed=config.SEED)
    mixed_df = pd.concat([benign_200, attacks_100], axis=0)
    if len(mixed_df) > 0:
        mixed_df = mixed_df.sample(frac=1.0, random_state=config.SEED)

    # 3. Attempted sample (up to 100 attempted + 100 benign, shuffled)
    n_att_100 = min(100, len(att_df))
    att_100 = (
        att_df.sample(n=n_att_100, random_state=config.SEED) if n_att_100 > 0 else att_df.iloc[0:0]
    )
    n_benign_100 = min(100, len(benign_pool))
    benign_100 = (
        benign_pool.sample(n=n_benign_100, random_state=config.SEED)
        if n_benign_100 > 0
        else benign_pool.iloc[0:0]
    )
    attempted_mix_df = pd.concat([benign_100, att_100], axis=0)
    if len(attempted_mix_df) > 0:
        attempted_mix_df = attempted_mix_df.sample(frac=1.0, random_state=config.SEED)

    specs = [
        (
            "benign",
            "Normal network traffic",
            "200 benign flows from the held-out test window.",
            "sample_benign.csv",
            benign_200,
        ),
        (
            "mixed",
            "Mixed traffic (benign + attacks)",
            "200 benign flows mixed with up to 100 attack flows across families.",
            "sample_mixed.csv",
            mixed_df,
        ),
        (
            "attempted",
            "Attempted attacks (stress test)",
            "Up to 100 attempted attack flows mixed with 100 benign flows.",
            "sample_attempted.csv",
            attempted_mix_df,
        ),
    ]

    index: list[dict[str, Any]] = []
    for sample_id, title, description, filename, df in specs:
        df[export_cols].to_csv(out_dir / filename, index=False)
        index.append(
            {
                "id": sample_id,
                "title": title,
                "description": description,
                "file": filename,
                "rows": int(len(df)),
            }
        )

    old_index.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    logger.info("Wrote %d sample CSVs and index.json to %s", len(index), out_dir)
    return index
