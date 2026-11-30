import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_MODELS_DIR = os.getenv("MODELS_DIR", "models")

ALLOWED_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
ALLOWED_ORIGIN_REGEX: str | None = os.getenv("ALLOWED_ORIGIN_REGEX", "").strip() or None
MODELS_DIR: str | Path = _DEFAULT_MODELS_DIR
MAX_UPLOAD_MB: float = float(os.getenv("MAX_UPLOAD_MB", "5"))
MAX_ROWS: int = int(os.getenv("MAX_ROWS", "5000"))


def resolve_models_dir(raw: str | Path) -> Path:
    """Resolve a models directory path relative to the api/ folder."""
    path = Path(raw)
    return path if path.is_absolute() else API_DIR / path


def get_models_dir() -> Path:
    """Return the active models directory, honoring runtime overrides."""
    if MODELS_DIR != _DEFAULT_MODELS_DIR:
        return resolve_models_dir(MODELS_DIR)
    return resolve_models_dir(os.getenv("MODELS_DIR", str(MODELS_DIR)))
