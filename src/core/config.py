"""Central configuration constants and paths for the NIDS pipeline."""

from pathlib import Path
from typing import Any

ROOT: Path = Path(__file__).resolve().parents[2]

SEED: int = 42

DATA_RAW: Path = ROOT / "data" / "raw"
DATA_INTERIM: Path = ROOT / "data" / "interim"
DATA_PROCESSED: Path = ROOT / "data" / "processed"
ARTIFACTS: Path = ROOT / "src" / "artifacts"
RESULTS: Path = ROOT / "results"
API_MODELS: Path = ROOT / "api" / "models"
SAMPLES_DIR: Path = ROOT / "frontend" / "public" / "samples"
RELEASE_STAGING: Path = ROOT / "dist" / "release"

METADATA_COLUMNS: tuple[str, ...] = (
    "timestamp",
    "label",
    "family",
    "is_attack",
    "is_attempted",
)

# Identifier, port, and leakage columns dropped during cleaning (normalized names).
DROP_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "flow_id",
        "src_ip",
        "dst_ip",
        "source_ip",
        "destination_ip",
        "src_port",
        "dst_port",
        "source_port",
        "destination_port",
        "attempted_category",
    }
)

SKEW_THRESHOLD: float = 1.0
SPLIT_FRACTIONS: tuple[float, float, float] = (0.6, 0.2, 0.2)
VAL_ATTACK_FAMILIES: list[str] = []

FPR_POINTS: dict[str, float] = {
    "fpr_1pct": 0.01,
    "fpr_0_1pct": 0.001,
}

PREP_VARIANTS: tuple[str, ...] = ("p0", "p1")
ALGO_NAMES: tuple[str, ...] = ("iforest", "lof", "maha", "dummy")

MODEL_PARAMS: dict[str, dict[str, Any]] = {
    "iforest": {"n_estimators": 200},
    "lof": {"n_neighbors": 10, "metric": "euclidean", "max_train_rows": 100_000},
    "maha": {},
    "dummy": {},
}

PARITY_ROWS: int = 2000
