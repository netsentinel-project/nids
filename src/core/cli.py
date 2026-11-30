"""Argparse CLI entry point for `python -m src.core <command>`."""

import argparse
import logging
from pathlib import Path

from src.core import (
    cleaning,
    compare,
    config,
    fetch,
    package,
    publish,
    runner,
    samples,
    splits,
)


def _add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data",
        type=Path,
        default=None,
        help="Folder containing processed parquet splits (default: data/processed)",
    )
    parser.add_argument(
        "--sample",
        type=float,
        default=None,
        help="Random fraction in (0, 1] for fast dev runs (skips writing results/)",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI parser with all 12 subcommands."""
    parser = argparse.ArgumentParser(
        prog="python -m src.core",
        description="Shared NIDS anomaly-detection pipeline CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    sub.add_parser("build-data", help="Clean raw CSVs into data/interim/clean.parquet")
    sub.add_parser("make-splits", help="Create time-blocked train/val/test/test_attempted splits")

    p_samples = sub.add_parser(
        "make-samples",
        help="Write sample CSVs and index.json into frontend/public/samples/",
    )
    p_samples.add_argument("--data", type=Path, default=None, help="Processed splits folder")

    p_train = sub.add_parser("train", help="Fit preprocessing and model, save local bundle")
    p_train.add_argument("algo", choices=config.ALGO_NAMES, help="Algorithm slug")
    p_train.add_argument("prep", choices=config.PREP_VARIANTS, help="Preprocessing variant")
    _add_run_options(p_train)

    p_eval = sub.add_parser("evaluate", help="Score val/test splits and write results/<id>.json")
    p_eval.add_argument("algo", choices=config.ALGO_NAMES, help="Algorithm slug")
    p_eval.add_argument("prep", choices=config.PREP_VARIANTS, help="Preprocessing variant")
    _add_run_options(p_eval)

    p_export = sub.add_parser("export", help="Export model + JSON metadata and verify parity")
    p_export.add_argument("algo", choices=config.ALGO_NAMES, help="Algorithm slug")
    p_export.add_argument("prep", choices=config.PREP_VARIANTS, help="Preprocessing variant")
    _add_run_options(p_export)

    p_run = sub.add_parser("run", help="Run train, evaluate, export for p0 then p1")
    p_run.add_argument("algo", choices=config.ALGO_NAMES, help="Algorithm slug")
    _add_run_options(p_run)

    sub.add_parser("compare", help="Summarize results/*.json into summary.md and summary.csv")

    p_pkg = sub.add_parser("package", help="Zip exported artifacts and results for an algorithm")
    p_pkg.add_argument("algo", choices=config.ALGO_NAMES, help="Algorithm slug")
    p_pkg.add_argument("--out", type=Path, default=None, help="Output zip file path")

    p_unpack = sub.add_parser("unpack", help="Safely extract an experiment zip into the repo root")
    p_unpack.add_argument("zip_file", type=Path, help="Path to the archive to extract")

    p_pub = sub.add_parser(
        "publish",
        help="Stage release assets and write api/models/manifest.json",
    )
    p_pub.add_argument("--tag", required=True, help="Release tag (e.g. models-v1)")
    p_pub.add_argument("--ids", required=True, help="Comma-separated experiment ids")
    p_pub.add_argument("--repo", default=None, help="GitHub owner/name (default: git origin)")

    sub.add_parser("fetch-models", help="Download and verify models from api/models/manifest.json")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute a CLI subcommand and return an exit code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    parser = build_parser()
    args = parser.parse_args(argv)

    cmd = args.command
    if cmd == "build-data":
        report = cleaning.build_data()
        print(
            f"Cleaned {report['rows_out']} / {report['rows_in']} rows ({report['feature_count']} features)."
        )
        return 0
    if cmd == "make-splits":
        report = splits.make_splits()
        counts = {k: v["rows"] for k, v in report["splits"].items()}
        print(f"Created splits: {counts}")
        return 0
    if cmd == "make-samples":
        index = samples.make_samples(data_dir=args.data)
        print(f"Generated {len(index)} sample files in {config.SAMPLES_DIR}.")
        return 0
    if cmd == "train":
        path = runner.train(args.algo, args.prep, data_dir=args.data, sample=args.sample)
        print(f"Trained {args.algo}-{args.prep} -> {path}")
        return 0
    if cmd == "evaluate":
        res = runner.evaluate(args.algo, args.prep, data_dir=args.data, sample=args.sample)
        print(
            f"Evaluated {res['id']}: PR-AUC={res['metrics']['pr_auc']:.4f}, "
            f"recall@1%={res['metrics']['recall_at_fpr_1pct']:.4f}"
        )
        return 0
    if cmd == "export":
        art_dir = runner.export(args.algo, args.prep, data_dir=args.data, sample=args.sample)
        print(f"Exported {args.algo}-{args.prep} -> {art_dir}")
        return 0
    if cmd == "run":
        return runner.run_all(args.algo, data_dir=args.data, sample=args.sample)
    if cmd == "compare":
        md_path, csv_path = compare.compare()
        print(f"Wrote {md_path} and {csv_path}")
        return 0
    if cmd == "package":
        zip_path = package.package_algo(args.algo, out_zip=args.out)
        print(f"Packaged {args.algo} -> {zip_path}")
        return 0
    if cmd == "unpack":
        files = package.unpack_archive(args.zip_file)
        print(f"Unpacked {len(files)} file(s).")
        return 0
    if cmd == "publish":
        ids = [part.strip() for part in args.ids.split(",") if part.strip()]
        _, gh_cmd = publish.publish(tag=args.tag, ids=ids, repo=args.repo)
        print("Manifest written. Run the following command to upload the release:")
        print(gh_cmd)
        return 0
    if cmd == "fetch-models":
        try:
            return fetch.fetch_models()
        except Exception as exc:
            logging.getLogger(__name__).error("fetch-models failed: %s", exc)
            return 1

    parser.error(f"Unknown command: {cmd}")
    return 2
