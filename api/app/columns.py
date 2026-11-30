import re

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def normalize_column_name(name: str) -> str:
    """Normalize a column header to lowercase snake_case per protocol §1."""
    cleaned = name.strip().lower()
    return _NON_ALNUM_RE.sub("_", cleaned).strip("_")
