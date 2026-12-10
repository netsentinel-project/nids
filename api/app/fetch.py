"""Download and SHA-256 verify published models listed in `api/models/manifest.json`."""

import hashlib
import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

from app import config

logger = logging.getLogger(__name__)


def _sha256_and_size(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def _target_filename(role: str, asset: str) -> str:
    if role == "model":
        ext = Path(asset).suffix.lstrip(".")
        if not ext:
            raise ValueError(f"Model asset {asset!r} has no file extension")
        return f"model.{ext}"
    if role == "preprocessing":
        return "preprocessing.json"
    if role == "meta":
        return "meta.json"
    raise ValueError(f"Unknown manifest file role: {role!r}")


def _verify_existing(path: Path, expected_sha: str, expected_size: int) -> bool:
    if not path.is_file():
        return False
    digest, size = _sha256_and_size(path)
    return size == expected_size and digest.lower() == expected_sha.lower()


def fetch_models(
    manifest_path: Path | None = None,
    models_dir: Path | None = None,
) -> int:
    """Download and verify every asset in `manifest.json`; returns exit status (0 or 1)."""
    dest_root = Path(models_dir) if models_dir is not None else config.get_models_dir()
    m_path = Path(manifest_path) if manifest_path is not None else dest_root / "manifest.json"

    if not m_path.is_file():
        raise FileNotFoundError(f"Manifest not found at {m_path}")

    manifest: dict[str, Any] = json.loads(m_path.read_text(encoding="utf-8"))
    models = manifest.get("models") or []
    if not models:
        print("Manifest lists no models; nothing to fetch.")
        return 0

    base_url = manifest.get("base_url")
    if not base_url:
        raise ValueError("Manifest has models but base_url is missing")
    base_url = str(base_url).rstrip("/") + "/"

    for entry in models:
        model_id = entry["id"]
        model_dir = dest_root / model_id
        model_dir.mkdir(parents=True, exist_ok=True)

        for file_spec in entry["files"]:
            role = file_spec["role"]
            asset = file_spec["asset"]
            expected_sha = str(file_spec["sha256"]).lower()
            expected_size = int(file_spec["size_bytes"])

            target_path = model_dir / _target_filename(role, asset)
            if _verify_existing(target_path, expected_sha, expected_size):
                logger.info("Skipping %s/%s (already verified)", model_id, target_path.name)
                continue

            url = base_url + asset
            part_path = model_dir / f".{target_path.name}.part"
            if part_path.exists():
                part_path.unlink()

            req = urllib.request.Request(
                url,
                headers={"User-Agent": "nids-fetch-models/1.0"},
            )
            try:
                with (
                    urllib.request.urlopen(req, timeout=60) as resp,
                    part_path.open("wb") as out_fh,
                ):
                    while True:
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        out_fh.write(chunk)

                actual_sha, actual_size = _sha256_and_size(part_path)
                if actual_size != expected_size or actual_sha.lower() != expected_sha:
                    part_path.unlink(missing_ok=True)
                    raise ValueError(
                        f"Verification failed for {asset}: "
                        f"expected size={expected_size}, sha256={expected_sha}; "
                        f"got size={actual_size}, sha256={actual_sha}"
                    )
                part_path.replace(target_path)
                logger.info("Fetched %s -> %s", url, target_path)
            except Exception:
                part_path.unlink(missing_ok=True)
                raise

    return 0


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(fetch_models())
