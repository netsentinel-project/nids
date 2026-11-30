import pytest
from app import config
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_and_models_stub_mode() -> None:
    """Verify /health and /models report stub=true with the three stub models."""
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    health = health_resp.json()
    assert health == {
        "status": "ok",
        "stub": True,
        "models": ["stub-a", "stub-b", "stub-c"],
    }

    models_resp = client.get("/models")
    assert models_resp.status_code == 200
    models_payload = models_resp.json()
    assert models_payload["stub"] is True
    assert [m["id"] for m in models_payload["models"]] == [
        "stub-a",
        "stub-b",
        "stub-c",
    ]
    for model in models_payload["models"]:
        assert model["stub"] is True
        assert model["thresholds"] == {"fpr_1pct": 0.8, "fpr_0_1pct": 0.95}
        assert model["metrics"] is None
        assert model["cost"] is None
        assert model["hardware"] is None


def test_predict_stub_alignment_flags_and_skipped() -> None:
    """Verify /predict returns aligned scores/flags and skips inf/text rows."""
    csv_text = (
        "Flow Duration,Total Fwd Packets,Label\n"
        "10,2,BENIGN\n"
        "inf,5,DoS Hulk\n"
        "5000000,1200,DoS Hulk\n"
        "bad_text,3,BENIGN\n"
        "25,4,BENIGN\n"
    )
    resp = client.post(
        "/predict",
        files={"file": ("sample.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["rows"] == 5
    assert data["valid_rows"] == 3
    assert data["row_index"] == [0, 2, 4]
    assert [entry["row"] for entry in data["skipped"]] == [1, 3]

    assert set(data["models"].keys()) == {"stub-a", "stub-b", "stub-c"}
    for pred in data["models"].values():
        scores = pred["scores"]
        assert len(scores) == 3
        assert all(0.0 <= s <= 1.0 for s in scores)

        flags_1 = pred["flags"]["fpr_1pct"]
        flags_01 = pred["flags"]["fpr_0_1pct"]
        assert flags_1 == [int(s > 0.8) for s in scores]
        assert flags_01 == [int(s > 0.95) for s in scores]
        assert pred["summary"]["flagged_fpr_1pct"] == sum(flags_1)
        assert pred["summary"]["flagged_fpr_0_1pct"] == sum(flags_01)


def test_predict_unknown_model_and_bad_csv() -> None:
    """Unknown model ID and empty file both return 400."""
    csv_bytes = b"a,b\n1,2\n"
    resp_unknown = client.post(
        "/predict?model=unknown",
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
    )
    assert resp_unknown.status_code == 400
    assert "unknown" in resp_unknown.json()["detail"].lower()

    resp_empty = client.post(
        "/predict",
        files={"file": ("empty.csv", b"   \n", "text/csv")},
    )
    assert resp_empty.status_code == 400


def test_predict_too_many_rows_returns_413(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exceeding MAX_ROWS returns HTTP 413."""
    monkeypatch.setattr(config, "MAX_ROWS", 3)
    csv_text = "a,b\n1,2\n3,4\n5,6\n7,8\n"
    resp = client.post(
        "/predict",
        files={"file": ("many.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 413
