"""Tests for `src.core.columns.normalize_column_name` against shared API fixture."""

import json
from pathlib import Path

from src.core.columns import normalize_column_name


def test_column_name_normalization_fixture() -> None:
    fixture_path = (
        Path(__file__).resolve().parents[2] / "api" / "tests" / "fixtures" / "column_names.json"
    )
    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    for raw, expected in data["cases"]:
        assert normalize_column_name(raw) == expected
