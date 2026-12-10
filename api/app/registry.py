import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app import config
from app.preprocessing import PreprocessingParams, load_preprocessing
from app.scoring import NpzMahalanobisScorer, OnnxScorer, Scorer
from app.stub import STUB_SPECS, STUB_THRESHOLDS, StubScorer

logger = logging.getLogger(__name__)


class UnknownModelError(KeyError):
    """Raised when one or more requested model IDs are not registered."""


@dataclass(frozen=True)
class LoadedModel:
    """A registered model (real or stub) ready for inference."""

    id: str
    algorithm: str
    preprocessing_name: str
    stub: bool
    thresholds: dict[str, float]
    metrics: dict[str, Any] | None
    cost: dict[str, Any] | None
    hardware: dict[str, Any] | None
    preprocessing: PreprocessingParams | None
    scorer: Scorer

    def to_metadata(self) -> dict[str, Any]:
        """Serialize model metadata for the GET /models response."""
        return {
            "id": self.id,
            "algorithm": self.algorithm,
            "preprocessing": self.preprocessing_name,
            "stub": self.stub,
            "thresholds": dict(self.thresholds),
            "metrics": self.metrics,
            "cost": self.cost,
            "hardware": self.hardware,
        }


def _load_real_model(models_dir: Path, model_id: str) -> LoadedModel | None:
    """Attempt to load one model folder; log a warning and return None on failure."""
    model_dir = models_dir / model_id
    prep_path = model_dir / "preprocessing.json"
    meta_path = model_dir / "meta.json"

    if not prep_path.is_file() or not meta_path.is_file():
        logger.warning(
            "Skipping model '%s': missing preprocessing.json or meta.json in %s",
            model_id,
            model_dir,
        )
        return None

    try:
        with meta_path.open("r", encoding="utf-8") as fh:
            meta: dict[str, Any] = json.load(fh)
        prep = load_preprocessing(prep_path)

        export_info = meta.get("export") or {}
        fmt = export_info.get("format")
        onnx_path = model_dir / "model.onnx"
        npz_path = model_dir / "model.npz"

        scorer: Scorer
        if fmt == "onnx" or (fmt is None and onnx_path.is_file()):
            if not onnx_path.is_file():
                logger.warning("Skipping model '%s': missing model.onnx", model_id)
                return None
            output_name = export_info.get("onnx_output_name")
            if not output_name:
                logger.warning("Skipping model '%s': missing export.onnx_output_name", model_id)
                return None
            score_sign = float(export_info.get("score_sign", 1.0))
            scorer = OnnxScorer(
                onnx_path,
                output_name=output_name,
                score_sign=score_sign,
                keep_idx=export_info.get("keep_idx"),
                input_feature_count=(
                    len(prep.feature_order) if export_info.get("keep_idx") is not None else None
                ),
            )
        elif fmt == "npz" or (fmt is None and npz_path.is_file()):
            if not npz_path.is_file():
                logger.warning("Skipping model '%s': missing model.npz", model_id)
                return None
            scorer = NpzMahalanobisScorer(npz_path)
        else:
            logger.warning(
                "Skipping model '%s': neither model.onnx nor model.npz found",
                model_id,
            )
            return None

        raw_thresholds = meta["thresholds"]
        thresholds = {
            "fpr_1pct": float(raw_thresholds["fpr_1pct"]),
            "fpr_0_1pct": float(raw_thresholds["fpr_0_1pct"]),
        }

        return LoadedModel(
            id=str(meta.get("id", model_id)),
            algorithm=str(meta["algorithm"]),
            preprocessing_name=str(meta["preprocessing"]),
            stub=False,
            thresholds=thresholds,
            metrics=meta.get("metrics"),
            cost=meta.get("cost"),
            hardware=meta.get("hardware"),
            preprocessing=prep,
            scorer=scorer,
        )
    except Exception as exc:  # noqa: BLE001 - skip broken model cleanly at startup
        logger.warning("Skipping model '%s' due to load error: %s", model_id, exc)
        return None


class ModelRegistry:
    """In-memory registry of loaded models, falling back to stub mode."""

    def __init__(self, models_dir: str | Path | None = None) -> None:
        resolved_dir = (
            config.resolve_models_dir(models_dir)
            if models_dir is not None
            else config.get_models_dir()
        )
        self.models_dir = resolved_dir
        self._models: dict[str, LoadedModel] = {}
        self.is_stub: bool = True
        self._load()

    def _load(self) -> None:
        manifest_path = self.models_dir / "manifest.json"
        loaded: dict[str, LoadedModel] = {}

        if manifest_path.is_file():
            try:
                with manifest_path.open("r", encoding="utf-8") as fh:
                    manifest: dict[str, Any] = json.load(fh)
                entries = manifest.get("models") or []
                for entry in entries:
                    model_id = str(entry["id"])
                    model = _load_real_model(self.models_dir, model_id)
                    if model is not None:
                        loaded[model.id] = model
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to read manifest at %s: %s", manifest_path, exc)
        else:
            logger.info("No manifest found at %s; using stub mode", manifest_path)

        if loaded:
            self._models = loaded
            self.is_stub = False
            logger.info("Loaded %d real model(s): %s", len(loaded), list(loaded.keys()))
        else:
            self._models = {
                model_id: LoadedModel(
                    id=model_id,
                    algorithm="stub",
                    preprocessing_name="none",
                    stub=True,
                    thresholds=dict(STUB_THRESHOLDS),
                    metrics=None,
                    cost=None,
                    hardware=None,
                    preprocessing=None,
                    scorer=StubScorer(variant=variant),
                )
                for model_id, variant in STUB_SPECS
            }
            self.is_stub = True
            logger.info("Serving in stub mode with models: %s", list(self._models.keys()))

    def model_ids(self) -> list[str]:
        """Return ordered list of registered model IDs."""
        return list(self._models.keys())

    def list_models(self) -> dict[str, Any]:
        """Return the GET /models payload."""
        return {
            "stub": self.is_stub,
            "models": [model.to_metadata() for model in self._models.values()],
        }

    def get(self, ids: list[str] | None = None) -> list[LoadedModel]:
        """Return requested models (all models if ids is None/empty)."""
        if not ids:
            return list(self._models.values())

        selected: list[LoadedModel] = []
        seen: set[str] = set()
        for model_id in ids:
            if model_id not in self._models:
                raise UnknownModelError(model_id)
            if model_id not in seen:
                selected.append(self._models[model_id])
                seen.add(model_id)
        return selected
