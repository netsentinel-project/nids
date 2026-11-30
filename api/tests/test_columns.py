import json
from pathlib import Path

import pytest
from app.columns import normalize_column_name

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
_COLUMN_CASES: list[tuple[str, str]] = [
    (raw, expected)
    for raw, expected in json.loads(
        (FIXTURES_DIR / "column_names.json").read_text(encoding="utf-8")
    )["cases"]
]


@pytest.mark.parametrize(("raw", "expected"), _COLUMN_CASES)
def test_normalize_column_name_fixtures(raw: str, expected: str) -> None:
    """Every fixture case in column_names.json matches normalize_column_name."""
    assert normalize_column_name(raw) == expected
