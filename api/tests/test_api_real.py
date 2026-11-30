import json
from pathlib import Path

import numpy as np
import pytest
from app.main import create_app
from fastapi.testclient import TestClient


def _write_real_maha_registry(base_dir: Path) -> tuple[np.ndarray, np.ndarray]:
    """Create a tiny real registry with one Mahalanobis model in base_dir."""
    model_id = "maha-p1"
    model_dir = base_dir / model_id
    model_dir.mkdir(parents=True, exist_ok=True)

    mean = np.array([0.0, 0.0], dtype=np.float64)
    inv_cov = np.array([[2.0, 0.0], [0.0, 0.5]], dtype=np.float64)
    np.savez(model_dir / "model.npz", mean=mean, inv_cov=inv_cov)

    preprocessing = {
        "schema_version": 1,
        "variant": "p1",
        "feature_order": ["flow_duration", "total_fwd_packets"],
        "log1p_features": ["flow_duration"],
        "mean": [0.0, 1.0],
        "scale": [1.0, 2.0],
    }
    (model_dir / "preprocessing.json").write_text(json.dumps(preprocessing), encoding="utf-8")

    meta = {
        "schema_version": 1,
        "id": model_id,
        "algorithm": "maha",
        "preprocessing": "p1",
        "thresholds": {"fpr_1pct": 1.0, "fpr_0_1pct": 2.0},
        "metrics": {
            "pr_auc": 0.91,
            "recall_at_fpr_1pct": 0.85,
            "recall_at_fpr_0_1pct": 0.72,
            "realized_fpr": {"fpr_1pct": 0.01, "fpr_0_1pct": 0.001},
            "per_family": {
                "DoS Hulk": {
                    "n": 10,
                    "recall_at_fpr_1pct": 0.9,
                    "recall_at_fpr_0_1pct": 0.8,
                }
            },
            "attempted": {
                "n": 5,
                "recall_at_fpr_1pct": 0.6,
                "recall_at_fpr_0_1pct": 0.4,
            },
        },
        "cost": {
            "train_seconds": 1.2,
            "inference_ms_per_1k_rows": 0.8,
            "model_size_mb": 0.01,
            "peak_ram_mb": 120.0,
        },
        "hardware": {"where": "local", "cpu": "test-cpu", "cores": 4, "ram_gb": 16.0},
        "export": {"format": "npz", "file": "model.npz", "score_sign": 1},
    }
    (model_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")

    manifest = {
        "schema_version": 1,
        "release_tag": "test-v1",
        "base_url": "https://example.com/",
        "models": [{"id": model_id, "files": []}],
    }
    (base_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return mean, inv_cov


def test_real_registry_predict_normalization_and_missing_cols(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify real Mahalanobis registry scoring, extra column ignoring, and 422."""
    mean, inv_cov = _write_real_maha_registry(tmp_path)
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))

    real_app = create_app()
    client = TestClient(real_app)

    health = client.get("/health").json()
    assert health == {"status": "ok", "stub": False, "models": ["maha-p1"]}

    models_resp = client.get("/models").json()
    assert models_resp["stub"] is False
    assert models_resp["models"][0]["id"] == "maha-p1"

    # Header has leading space + mixed case (" Flow Duration") and extra "Label" column
    csv_text = f" Flow Duration,Total Fwd Packets,Label\n0,1,BENIGN\n{np.expm1(1.0)},5,DoS Hulk\n"
    resp = client.post(
        "/predict",
        files={"file": ("flows.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["rows"] == 2
    assert payload["valid_rows"] == 2
    assert payload["row_index"] == [0, 1]

    # Manual calculation:
    # row 0: flow_duration=0 -> log1p(0)=0 -> (0-0)/1=0; total_fwd_packets=1 -> (1-1)/2=0 => score 0.0
    # row 1: flow_duration=e-1 -> log1p=1 -> (1-0)/1=1; total_fwd_packets=5 -> (5-1)/2=2 => [1, 2]
    # d2 = 2.0 * 1^2 + 0.5 * 2^2 = 2 + 2 = 4 => sqrt(4) = 2.0
    z = np.array([[0.0, 0.0], [1.0, 2.0]], dtype=np.float32)
    diff = z.astype(np.float64) - mean
    expected_scores = np.sqrt(np.sum((diff @ inv_cov) * diff, axis=1))

    pred = payload["models"]["maha-p1"]
    assert np.allclose(pred["scores"], expected_scores, rtol=1e-5, atol=1e-5)
    # Thresholds: fpr_1pct=1.0, fpr_0_1pct=2.0. Strictly `score > threshold`:
    # 2.0 > 1.0 -> 1; 2.0 > 2.0 -> 0
    assert pred["flags"]["fpr_1pct"] == [0, 1]
    assert pred["flags"]["fpr_0_1pct"] == [0, 0]

    # Missing required column -> 422 with missing list
    missing_csv = " Flow Duration,Label\n10,BENIGN\n"
    resp_missing = client.post(
        "/predict",
        files={"file": ("missing.csv", missing_csv.encode("utf-8"), "text/csv")},
    )
    assert resp_missing.status_code == 422
    detail = resp_missing.json()["detail"]
    assert detail["missing"] == ["total_fwd_packets"]


def test_missing_model_files_fallback_to_stub(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """If manifest lists a model with missing files, log warning and fall back to stub."""
    manifest = {
        "schema_version": 1,
        "release_tag": "test-v1",
        "base_url": "https://example.com/",
        "models": [{"id": "missing-model", "files": []}],
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))

    with caplog.at_level("WARNING"):
        fallback_app = create_app()

    assert "missing-model" in caplog.text
    client = TestClient(fallback_app)
    health = client.get("/health").json()
    assert health["stub"] is True
    assert health["models"] == ["stub-a", "stub-b", "stub-c"]
