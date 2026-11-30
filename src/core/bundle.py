"""Local joblib bundle persistence for trained models."""

# Security warning: never load bundles made by someone else.
# joblib/pickle deserialization can execute arbitrary code.

from pathlib import Path
from typing import Any

import joblib

from src.core import config


def artifact_dir(exp_id: str, sample: float | None = None) -> Path:
    """Return artifact folder for `exp_id` (`<id>-sample` when `--sample` is active)."""
    folder = f"{exp_id}-sample" if sample is not None else exp_id
    return config.ARTIFACTS / folder


def save_bundle(bundle: dict[str, Any], path: Path) -> Path:
    """Save a local training bundle with joblib."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path)
    return path


def load_bundle(path: Path) -> dict[str, Any]:
    """Load a local training bundle created on this machine."""
    if not path.is_file():
        raise FileNotFoundError(f"Bundle not found at {path}")
    return joblib.load(path)
