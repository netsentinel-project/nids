"""Column-name normalization matching the shared experiment and API contract."""

import re

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def normalize_column_name(name: str) -> str:
    """Normalize a raw CSV column header to lowercase snake_case."""
    cleaned = name.strip().lower()
    cleaned = _NON_ALNUM_RE.sub("_", cleaned)
    return cleaned.strip("_")
