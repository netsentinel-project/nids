"""Tests for `--sample` mode behavior."""

from pathlib import Path

from src.core import cli, config


def test_sample_flag_uses_sample_dir_and_skips_results(isolated_env: Path) -> None:
    assert cli.main(["build-data"]) == 0
    assert cli.main(["make-splits"]) == 0
    assert cli.main(["run", "dummy", "--sample", "0.2"]) == 0

    for prep in ("p0", "p1"):
        exp_id = f"dummy-{prep}"
        assert (config.ARTIFACTS / f"{exp_id}-sample" / "bundle.joblib").is_file()
        assert (config.ARTIFACTS / f"{exp_id}-sample" / "model.npz").is_file()
        assert (config.ARTIFACTS / f"{exp_id}-sample" / "meta.json").is_file()
        assert not (config.ARTIFACTS / exp_id).exists()
        assert not (config.RESULTS / f"{exp_id}.json").exists()
