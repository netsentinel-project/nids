from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Response payload for GET /health."""

    status: str
    stub: bool
    models: list[str]


class Thresholds(BaseModel):
    """FPR-calibrated anomaly thresholds."""

    fpr_1pct: float
    fpr_0_1pct: float


class RealizedFpr(BaseModel):
    """Realized false-positive rates on the test split."""

    fpr_1pct: float
    fpr_0_1pct: float


class PerFamilyMetric(BaseModel):
    """Recall metrics for one attack family or attempted traffic."""

    n: int
    recall_at_fpr_1pct: float
    recall_at_fpr_0_1pct: float


class ModelMetrics(BaseModel):
    """Evaluation metrics recorded in meta.json."""

    model_config = ConfigDict(extra="allow")

    pr_auc: float
    recall_at_fpr_1pct: float
    recall_at_fpr_0_1pct: float
    realized_fpr: RealizedFpr
    per_family: dict[str, PerFamilyMetric]
    attempted: PerFamilyMetric


class ModelCost(BaseModel):
    """Training and inference cost metrics."""

    train_seconds: float
    inference_ms_per_1k_rows: float
    model_size_mb: float
    peak_ram_mb: float


class ModelHardware(BaseModel):
    """Hardware metadata recorded during training."""

    where: str
    cpu: str
    cores: int
    ram_gb: float


class ModelInfo(BaseModel):
    """Model entry returned by GET /models."""

    id: str
    algorithm: str
    preprocessing: str
    stub: bool
    thresholds: Thresholds
    metrics: ModelMetrics | None = None
    cost: ModelCost | None = None
    hardware: ModelHardware | None = None


class ModelsResponse(BaseModel):
    """Response payload for GET /models."""

    stub: bool
    models: list[ModelInfo]


class SkippedRow(BaseModel):
    """Details of a CSV row skipped due to invalid feature values."""

    row: int
    reason: str


class ModelFlags(BaseModel):
    """Binary threshold flags aligned with row_index."""

    fpr_1pct: list[int]
    fpr_0_1pct: list[int]


class ModelSummary(BaseModel):
    """Flagged row counts per threshold."""

    flagged_fpr_1pct: int
    flagged_fpr_0_1pct: int


class ModelPrediction(BaseModel):
    """Scores, threshold flags, and summary counts for one model."""

    scores: list[float]
    flags: ModelFlags
    summary: ModelSummary


class PredictResponse(BaseModel):
    """Response payload for POST /predict."""

    rows: int
    valid_rows: int
    skipped: list[SkippedRow]
    row_index: list[int]
    models: dict[str, ModelPrediction]
