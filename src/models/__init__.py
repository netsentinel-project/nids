"""Model registry and factory for NIDS anomaly detectors."""

from typing import Any

from src.core import config
from src.models.base import AnomalyModel
from src.models.dummy import DummyModel
from src.models.iforest import IsolationForestModel
from src.models.lof import LOFModel
from src.models.maha import MahalanobisModel

REGISTRY: dict[str, type[AnomalyModel]] = {
    "iforest": IsolationForestModel,
    "lof": LOFModel,
    "maha": MahalanobisModel,
    "dummy": DummyModel,
}


def get_model(name: str, **kwargs: Any) -> AnomalyModel:
    """Instantiate a registered anomaly detector with default + overridden params."""
    if name not in REGISTRY:
        raise ValueError(f"Unknown model {name!r}; expected one of {sorted(REGISTRY)}")
    params = dict(config.MODEL_PARAMS.get(name, {}))
    params.update(kwargs)
    return REGISTRY[name](**params)
