from pathlib import Path
from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.csv_io import InvalidCsvError, PayloadTooLargeError, read_upload
from app.preprocessing import apply_preprocessing
from app.registry import LoadedModel, ModelRegistry, UnknownModelError
from app.schemas import (
    HealthResponse,
    ModelFlags,
    ModelPrediction,
    ModelsResponse,
    ModelSummary,
    PredictResponse,
    SkippedRow,
)

_STUB_IGNORED_COLUMNS = frozenset({"label", "family", "timestamp"})


def _ordered_required_columns(models: list[LoadedModel]) -> list[str]:
    """Return deduplicated union of feature_order across selected real models."""
    ordered: list[str] = []
    seen: set[str] = set()
    for model in models:
        if model.preprocessing is None:
            continue
        for col in model.preprocessing.feature_order:
            if col not in seen:
                ordered.append(col)
                seen.add(col)
    return ordered


def _select_stub_columns(df: pd.DataFrame) -> list[str]:
    """Identify numeric feature columns in stub mode while ignoring metadata."""
    selected: list[str] = []
    for col in df.columns:
        if col in _STUB_IGNORED_COLUMNS:
            continue
        coerced = pd.to_numeric(df[col], errors="coerce")
        if coerced.notna().any():
            selected.append(col)
    return selected


def _validate_numeric_rows(
    df: pd.DataFrame,
    feature_cols: list[str],
) -> tuple[pd.DataFrame, list[int], list[SkippedRow]]:
    """Coerce feature columns to float64 and filter out non-numeric/non-finite rows."""
    numeric_cols: dict[str, np.ndarray] = {}
    bad_masks: dict[str, np.ndarray] = {}

    for col in feature_cols:
        coerced = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=np.float64)
        numeric_cols[col] = coerced
        bad_masks[col] = ~np.isfinite(coerced)

    total_rows = len(df)
    valid_indices: list[int] = []
    skipped: list[SkippedRow] = []

    for row_idx in range(total_rows):
        bad_col: str | None = None
        for col in feature_cols:
            if bad_masks[col][row_idx]:
                bad_col = col
                break
        if bad_col is not None:
            skipped.append(SkippedRow(row=row_idx, reason=f"non-finite value in '{bad_col}'"))
        else:
            valid_indices.append(row_idx)

    valid_df = pd.DataFrame({col: numeric_cols[col][valid_indices] for col in feature_cols})
    return valid_df, valid_indices, skipped


def create_app(models_dir: Path | str | None = None) -> FastAPI:
    """Create and configure the FastAPI application with a loaded model registry."""
    application = FastAPI(title="NIDS API")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.ALLOWED_ORIGINS,
        allow_origin_regex=config.ALLOWED_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    registry = ModelRegistry(models_dir=models_dir)
    application.state.registry = registry

    @application.get("/health")
    def health() -> HealthResponse:
        """Return service health status and loaded model IDs."""
        return HealthResponse(
            status="ok",
            stub=registry.is_stub,
            models=registry.model_ids(),
        )

    @application.get("/models")
    def list_models() -> ModelsResponse:
        """Return metadata for all loaded models."""
        return ModelsResponse.model_validate(registry.list_models())

    @application.post("/predict")
    async def predict(
        file: Annotated[UploadFile, File()],
        model: Annotated[list[str] | None, Query()] = None,
    ) -> PredictResponse:
        """Score an uploaded CSV file with the selected (or all) models."""
        try:
            selected_models = registry.get(model)
        except UnknownModelError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown model id: {exc.args[0]}",
            ) from exc

        max_bytes = int(config.MAX_UPLOAD_MB * 1024 * 1024)
        file_bytes = await file.read(max_bytes + 1)
        if len(file_bytes) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file exceeds maximum size of {config.MAX_UPLOAD_MB:g} MB",
            )

        try:
            df = read_upload(file_bytes)
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except InvalidCsvError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if registry.is_stub:
            feature_cols = _select_stub_columns(df)
            if not feature_cols:
                raise HTTPException(
                    status_code=400,
                    detail="CSV contains no numeric columns",
                )
        else:
            feature_cols = _ordered_required_columns(selected_models)
            missing = [col for col in feature_cols if col not in df.columns]
            if missing:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "message": "Missing required columns",
                        "missing": missing,
                    },
                )

        valid_df, row_index, skipped = _validate_numeric_rows(df, feature_cols)

        predictions: dict[str, ModelPrediction] = {}
        for loaded_model in selected_models:
            if loaded_model.preprocessing is not None:
                features = apply_preprocessing(valid_df, loaded_model.preprocessing)
            else:
                features = valid_df[feature_cols].to_numpy(dtype=np.float64)

            raw_scores = loaded_model.scorer.score(features)
            scores_list = [float(val) for val in raw_scores]

            thr_1 = loaded_model.thresholds["fpr_1pct"]
            thr_01 = loaded_model.thresholds["fpr_0_1pct"]
            flags_1 = [int(val > thr_1) for val in scores_list]
            flags_01 = [int(val > thr_01) for val in scores_list]

            predictions[loaded_model.id] = ModelPrediction(
                scores=scores_list,
                flags=ModelFlags(fpr_1pct=flags_1, fpr_0_1pct=flags_01),
                summary=ModelSummary(
                    flagged_fpr_1pct=sum(flags_1),
                    flagged_fpr_0_1pct=sum(flags_01),
                ),
            )

        return PredictResponse(
            rows=len(df),
            valid_rows=len(row_index),
            skipped=skipped,
            row_index=row_index,
            models=predictions,
        )

    return application


app = create_app()
