"""End-to-end CLI tests on synthetic data: pipeline, compare, samples, package/unpack."""

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from src.core import cli, config

REQUIRED_RESULT_KEYS = {
    "schema_version",
    "id",
    "algorithm",
    "preprocessing",
    "seed",
    "params",
    "thresholds",
    "metrics",
    "cost",
    "hardware",
    "export",
    "git_commit",
    "created_at",
}


def test_cli_help_lists_all_subcommands() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "src.core", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    expected_cmds = [
        "build-data",
        "make-splits",
        "make-samples",
        "train",
        "evaluate",
        "export",
        "run",
        "compare",
        "package",
        "unpack",
        "publish",
        "fetch-models",
    ]
    for cmd in expected_cmds:
        assert cmd in proc.stdout


def test_e2e_pipeline_compare_samples_and_package_unpack(isolated_env: Path) -> None:
    assert cli.main(["build-data"]) == 0
    assert cli.main(["make-splits"]) == 0
    assert cli.main(["run", "dummy"]) == 0

    for prep in ("p0", "p1"):
        exp_id = f"dummy-{prep}"
        res_file = config.RESULTS / f"{exp_id}.json"
        assert res_file.is_file()
        data = json.loads(res_file.read_text(encoding="utf-8"))
        assert REQUIRED_RESULT_KEYS.issubset(data.keys())
        assert data["export"]["format"] == "npz"
        assert "parity_max_abs_diff" in data["export"]
        assert data["export"]["parity_max_abs_diff"] < 1e-4
        assert (config.ARTIFACTS / exp_id / "meta.json").is_file()
        assert (config.ARTIFACTS / exp_id / "preprocessing.json").is_file()
        assert (config.ARTIFACTS / exp_id / "model.npz").is_file()

    assert cli.main(["compare"]) == 0
    assert (config.RESULTS / "summary.md").is_file()
    assert (config.RESULTS / "summary.csv").is_file()
    summary_md = (config.RESULTS / "summary.md").read_text(encoding="utf-8")
    assert "dummy-p0" in summary_md
    assert "dummy-p1" in summary_md
    assert "DoS Hulk" in summary_md

    # Samples generation (also clears pre-existing placeholder files)
    (config.SAMPLES_DIR / "old_demo.csv").write_text("a\n1\n", encoding="utf-8")
    assert cli.main(["make-samples"]) == 0
    assert not (config.SAMPLES_DIR / "old_demo.csv").exists()
    index = json.loads((config.SAMPLES_DIR / "index.json").read_text(encoding="utf-8"))
    assert [entry["id"] for entry in index] == ["benign", "mixed", "attempted"]
    for entry in index:
        assert (config.SAMPLES_DIR / entry["file"]).is_file()

    # Package & unpack round-trip (without bundle.joblib)
    out_zip = isolated_env / "dummy-outputs.zip"
    assert cli.main(["package", "dummy", "--out", str(out_zip)]) == 0
    with zipfile.ZipFile(out_zip, "r") as zf:
        names = zf.namelist()
    assert all("bundle.joblib" not in n for n in names)
    assert "results/dummy-p0.json" in names
    assert "src/artifacts/dummy-p0/model.npz" in names

    # Remove files, then unpack and verify restoration
    (config.RESULTS / "dummy-p0.json").unlink()
    (config.ARTIFACTS / "dummy-p0" / "model.npz").unlink()
    assert cli.main(["unpack", str(out_zip)]) == 0
    assert (config.RESULTS / "dummy-p0.json").is_file()
    assert (config.ARTIFACTS / "dummy-p0" / "model.npz").is_file()


def test_unpack_rejects_path_traversal(isolated_env: Path) -> None:
    evil_zip = isolated_env / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../evil.txt", "pwned")

    with pytest.raises(ValueError, match="Path traversal"):
        cli.main(["unpack", str(evil_zip)])


def test_run_returns_nonzero_when_skeleton_fails(isolated_env: Path) -> None:
    cli.main(["build-data"])
    cli.main(["make-splits"])
    exit_code = cli.main(["run", "iforest"])
    assert exit_code != 0
