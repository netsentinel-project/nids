"""Shared pytest fixtures generating small synthetic CIC-IDS-2017 CSVs in tmp_path."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.core import config


def _build_synthetic_df(seed: int = 42, n_rows: int = 3000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n_benign = 2200
    n_dos = 300
    n_port = 300
    n_att = 200
    assert n_benign + n_dos + n_port + n_att == n_rows

    # Unsorted timestamps across 5 days
    base_ts = pd.Timestamp("2017-07-03 10:00:00")
    offsets_sec = rng.uniform(0, 5 * 86400, size=n_rows)
    timestamps = [
        (base_ts + pd.Timedelta(seconds=float(s))).strftime("%Y-%m-%d %H:%M:%S.%f")
        for s in offsets_sec
    ]

    labels = (
        ["BENIGN"] * n_benign
        + ["DoS Hulk"] * n_dos
        + ["PortScan"] * n_port
        + ["DoS Hulk - Attempted"] * n_att
    )

    flow_dur = rng.exponential(scale=1000.0, size=n_rows)
    # Shift attacks in feature space so dummy model can separate them clearly
    attack_mask = np.array([lbl != "BENIGN" for lbl in labels])
    flow_dur[attack_mask] += 5000.0

    fwd_pkts = rng.poisson(lam=5, size=n_rows).astype(np.float64)
    fwd_pkts[attack_mask] += 20.0

    flow_bytes = rng.exponential(scale=500.0, size=n_rows)
    flow_bytes[attack_mask] += 3000.0

    signed_feat = rng.normal(loc=0.0, scale=2.0, size=n_rows)
    signed_feat[attack_mask] += 8.0

    f5 = rng.normal(loc=10.0, scale=1.5, size=n_rows)
    f6 = rng.uniform(0.0, 100.0, size=n_rows)
    f7 = rng.normal(loc=50.0, scale=5.0, size=n_rows)
    zero_var = np.ones(n_rows, dtype=np.float64) * 7.0

    # Inject a few inf and NaN rows
    flow_bytes[5] = np.inf
    flow_bytes[15] = -np.inf
    fwd_pkts[25] = np.nan
    f5[35] = np.nan

    df = pd.DataFrame(
        {
            "id": np.arange(1, n_rows + 1),
            "Flow ID": [f"10.0.0.1-10.0.0.2-{i}-80-6" for i in range(n_rows)],
            " Src IP": ["192.168.10.5"] * n_rows,
            " Src Port": rng.integers(1024, 65535, size=n_rows),
            " Dst IP": ["192.168.10.50"] * n_rows,
            " Dst Port": [80] * n_rows,
            "Timestamp": timestamps,
            " Flow Duration": flow_dur,
            "Flow Duration.1": flow_dur.copy(),
            "Total Fwd Packets": fwd_pkts,
            "Flow Bytes/s": flow_bytes,
            "Signed Feature": signed_feat,
            "Feature Five": f5,
            "Feature Six": f6,
            "Feature Seven": f7,
            "Zero Var": zero_var,
            "Extra Text": ["tcp"] * n_rows,
            "Label": labels,
            "Attempted Category": [1 if "Attempted" in lbl else -1 for lbl in labels],
        }
    )
    # Shuffle row order so files mix benign/attack and timestamps
    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect all `src.core.config` paths to `tmp_path` and populate synthetic raw CSVs."""
    raw_dir = tmp_path / "data" / "raw"
    interim_dir = tmp_path / "data" / "interim"
    processed_dir = tmp_path / "data" / "processed"
    artifacts_dir = tmp_path / "src" / "artifacts"
    results_dir = tmp_path / "results"
    api_models_dir = tmp_path / "api" / "models"
    samples_dir = tmp_path / "frontend" / "public" / "samples"
    staging_dir = tmp_path / "dist" / "release"

    for d in (
        raw_dir,
        interim_dir,
        processed_dir,
        artifacts_dir,
        results_dir,
        api_models_dir,
        samples_dir,
        staging_dir,
    ):
        d.mkdir(parents=True, exist_ok=True)

    df = _build_synthetic_df()
    df.iloc[:1500].to_csv(raw_dir / "part1.csv", index=False)
    df.iloc[1500:].to_csv(raw_dir / "part2.csv", index=False)

    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "DATA_RAW", raw_dir)
    monkeypatch.setattr(config, "DATA_INTERIM", interim_dir)
    monkeypatch.setattr(config, "DATA_PROCESSED", processed_dir)
    monkeypatch.setattr(config, "ARTIFACTS", artifacts_dir)
    monkeypatch.setattr(config, "RESULTS", results_dir)
    monkeypatch.setattr(config, "API_MODELS", api_models_dir)
    monkeypatch.setattr(config, "SAMPLES_DIR", samples_dir)
    monkeypatch.setattr(config, "RELEASE_STAGING", staging_dir)
    monkeypatch.setattr(config, "VAL_ATTACK_FAMILIES", [])

    return tmp_path
