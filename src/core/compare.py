"""Compare committed experiment results into `results/summary.md` and `results/summary.csv`."""

import csv
import json
import logging
from pathlib import Path
from typing import Any

from src.core import config

logger = logging.getLogger(__name__)


def _load_results(results_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not results_dir.is_dir():
        return records
    for path in sorted(results_dir.glob("*.json")):
        if path.name.startswith("summary"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if "id" in data and "metrics" in data:
            records.append(data)
    records.sort(key=lambda r: str(r["id"]))
    return records


def compare(results_dir: Path | None = None) -> tuple[Path, Path]:
    """Generate `summary.md` and `summary.csv` from all `results/*.json` files."""
    out_dir = Path(results_dir) if results_dir is not None else config.RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)

    records = _load_results(out_dir)
    if not records:
        raise FileNotFoundError(f"No experiment result JSON files found in {out_dir}")

    csv_path = out_dir / "summary.csv"
    md_path = out_dir / "summary.md"

    csv_fields = [
        "id",
        "algorithm",
        "preprocessing",
        "pr_auc",
        "recall_at_fpr_1pct",
        "recall_at_fpr_0_1pct",
        "train_seconds",
        "inference_ms_per_1k_rows",
        "model_size_mb",
        "peak_ram_mb",
        "where",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=csv_fields)
        writer.writeheader()
        for rec in records:
            m = rec["metrics"]
            c = rec["cost"]
            hw = rec.get("hardware", {})
            writer.writerow(
                {
                    "id": rec["id"],
                    "algorithm": rec["algorithm"],
                    "preprocessing": rec["preprocessing"],
                    "pr_auc": m["pr_auc"],
                    "recall_at_fpr_1pct": m["recall_at_fpr_1pct"],
                    "recall_at_fpr_0_1pct": m["recall_at_fpr_0_1pct"],
                    "train_seconds": c["train_seconds"],
                    "inference_ms_per_1k_rows": c["inference_ms_per_1k_rows"],
                    "model_size_mb": c["model_size_mb"],
                    "peak_ram_mb": c["peak_ram_mb"],
                    "where": hw.get("where", "unknown"),
                }
            )

    lines = [
        "# Experiment Comparison",
        "",
        "## Overall Results",
        "",
        "| id | PR-AUC | recall@1% | recall@0.1% | train s | inference ms/1k | size MB | peak RAM MB | hardware |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for rec in records:
        m = rec["metrics"]
        c = rec["cost"]
        where = rec.get("hardware", {}).get("where", "unknown")
        lines.append(
            f"| {rec['id']} | {m['pr_auc']:.4f} | {m['recall_at_fpr_1pct']:.4f} | "
            f"{m['recall_at_fpr_0_1pct']:.4f} | {c['train_seconds']:.2f} | "
            f"{c['inference_ms_per_1k_rows']:.3f} | {c['model_size_mb']:.4f} | "
            f"{c['peak_ram_mb']:.1f} | {where} |"
        )

    all_families = sorted({fam for rec in records for fam in rec["metrics"].get("per_family", {})})
    model_ids = [str(rec["id"]) for rec in records]
    lines.extend(["", "## Per-Family Recall @ 1% FPR", ""])
    header = "| family | " + " | ".join(model_ids) + " |"
    sep = "|---|" + "|".join("---:" for _ in model_ids) + "|"
    lines.extend([header, sep])

    for fam in all_families:
        vals = []
        for rec in records:
            fam_entry = rec["metrics"].get("per_family", {}).get(fam)
            vals.append(f"{fam_entry['recall_at_fpr_1pct']:.4f}" if fam_entry else "-")
        lines.append(f"| {fam} | " + " | ".join(vals) + " |")

    att_vals = []
    for rec in records:
        att = rec["metrics"].get("attempted", {})
        att_vals.append(f"{att['recall_at_fpr_1pct']:.4f}" if att.get("n", 0) > 0 else "-")
    lines.append("| Attempted (stress test) | " + " | ".join(att_vals) + " |")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("Wrote %s and %s", md_path, csv_path)
    return md_path, csv_path
