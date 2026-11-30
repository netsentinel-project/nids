"""Tests for `publish` and `fetch-models`."""

import hashlib
import json
from pathlib import Path

import pytest

from src.core import cli, config, fetch, publish


def _create_fake_exported_artifact(art_root: Path, exp_id: str) -> None:
    d = art_root / exp_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.npz").write_bytes(b"fake-npz-bytes-12345")
    (d / "preprocessing.json").write_text('{"schema_version": 1}\n', encoding="utf-8")
    (d / "meta.json").write_text(json.dumps({"id": exp_id}) + "\n", encoding="utf-8")


def test_publish_and_fetch_models_roundtrip_and_corruption(
    isolated_env: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _create_fake_exported_artifact(config.ARTIFACTS, "dummy-p0")

    exit_code = cli.main(
        ["publish", "--tag", "models-v1", "--ids", "dummy-p0", "--repo", "acme/nids"]
    )
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "gh release create models-v1" in captured.out

    manifest_path = config.API_MODELS / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["release_tag"] == "models-v1"
    assert manifest["base_url"] == "https://github.com/acme/nids/releases/download/models-v1/"
    model_entry = manifest["models"][0]
    assert model_entry["id"] == "dummy-p0"

    # Verify SHA-256 matches staged files
    staged_dir = config.RELEASE_STAGING / "models-v1"
    for fspec in model_entry["files"]:
        staged_file = staged_dir / fspec["asset"]
        assert staged_file.is_file()
        expected_sha = hashlib.sha256(staged_file.read_bytes()).hexdigest()
        assert fspec["sha256"] == expected_sha
        assert fspec["size_bytes"] == staged_file.stat().st_size

    # Point base_url to file:// staging dir and test fetch-models
    manifest["base_url"] = staged_dir.resolve().as_uri() + "/"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    assert cli.main(["fetch-models"]) == 0
    fetched_dir = config.API_MODELS / "dummy-p0"
    assert (fetched_dir / "model.npz").read_bytes() == b"fake-npz-bytes-12345"
    assert (fetched_dir / "preprocessing.json").is_file()
    assert (fetched_dir / "meta.json").is_file()

    # Corrupt staged asset + delete local cached copy -> fetch must fail and leave no .part
    (fetched_dir / "model.npz").unlink()
    (staged_dir / "dummy-p0.model.npz").write_bytes(b"corrupted-bytes-99999")
    with pytest.raises(ValueError, match="Verification failed"):
        fetch.fetch_models()
    assert not (fetched_dir / "model.npz").exists()
    assert not (fetched_dir / ".model.npz.part").exists()


def test_fetch_models_empty_manifest_exits_zero(
    isolated_env: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    manifest_path = config.API_MODELS / "manifest.json"
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "release_tag": None, "base_url": None, "models": []}),
        encoding="utf-8",
    )
    assert cli.main(["fetch-models"]) == 0
    assert "no models" in capsys.readouterr().out.lower()


def test_publish_fails_for_missing_artifact(isolated_env: Path) -> None:
    with pytest.raises(FileNotFoundError):
        publish.publish(tag="models-v1", ids=["missing-p0"], repo="acme/nids")
