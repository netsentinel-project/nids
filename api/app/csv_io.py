import io

import pandas as pd

from app import config
from app.columns import normalize_column_name


class InvalidCsvError(ValueError):
    """Raised when an uploaded file is empty or cannot be parsed as CSV."""


class PayloadTooLargeError(ValueError):
    """Raised when an uploaded file exceeds MAX_UPLOAD_MB or MAX_ROWS."""


def _decode_csv_bytes(file_bytes: bytes) -> str:
    """Decode CSV bytes trying UTF-8 (with optional BOM) then latin-1."""
    try:
        return file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1")


def read_upload(file_bytes: bytes) -> pd.DataFrame:
    """Validate upload limits, parse CSV, and normalize header names."""
    max_bytes = int(config.MAX_UPLOAD_MB * 1024 * 1024)
    if len(file_bytes) > max_bytes:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds maximum size of {config.MAX_UPLOAD_MB:g} MB"
        )

    if not file_bytes or not file_bytes.strip():
        raise InvalidCsvError("Uploaded file is empty")

    if b"\x00" in file_bytes:
        raise InvalidCsvError("Uploaded file is not a valid text CSV")

    text = _decode_csv_bytes(file_bytes)
    try:
        df = pd.read_csv(io.StringIO(text), nrows=config.MAX_ROWS + 1)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeError, ValueError) as exc:
        raise InvalidCsvError(f"Invalid CSV file: {exc}") from exc

    if len(df.columns) == 0 or len(df) == 0:
        raise InvalidCsvError("CSV file contains no data rows")

    if len(df) > config.MAX_ROWS:
        raise PayloadTooLargeError(f"CSV contains more than {config.MAX_ROWS} rows")

    df = df.copy()
    df.columns = [normalize_column_name(str(col)) for col in df.columns]
    if df.columns.duplicated().any():
        df = df.loc[:, ~df.columns.duplicated()]
    return df
