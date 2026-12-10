"""Stage exported model artifacts for GitHub Releases and write `api/models/manifest.json`."""

import hashlib
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.core import config

logger = logging.getLogger(__name__)

_HTTPS_REMOTE_RE = re.compile(r"https?://[^/]+/([^/]+/[^/]+?)(?:\.git)?/?$")
_SSH_REMOTE_RE = re.compile(r"(?:ssh://)?git@[^:/]+[:/]([^/]+/[^/]+?)(?:\.git)?/?$")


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


def resolve_github_repo(repo_arg: str | None = None) -> str:
    """Resolve `owner/name` from `--repo` or `git remote get-url origin`."""
    if repo_arg:
        cleaned = repo_arg.strip().strip("/")
        if cleaned.count("/") != 1:
            raise ValueError(f"--repo must be in 'owner/name' format, got {repo_arg!r}")
        return cleaned

    try:
        url = subprocess.check_output(
            ["git", "remote", "get-url", "origin"],
            cwd=config.ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception as exc:
        raise RuntimeError(
            "Could not determine git remote 'origin'; pass --repo owner/name explicitly"
        ) from exc

    for pattern in (_HTTPS_REMOTE_RE, _SSH_REMOTE_RE):
        match = pattern.match(url)
        if match:
            return match.group(1)

    raise RuntimeError(f"Unrecognized git origin URL {url!r}; pass --repo owner/name explicitly")


def _find_model_file(art_dir: Path, exp_id: str) -> Path:
    for filename in ("model.onnx", "lof.onnx", "model.npz"):
        candidate = art_dir / filename
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"No exported model.onnx or model.npz found for {exp_id!r} in {art_dir}"
    )


def publish(
    tag: str,
    ids: list[str],
    repo: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Stage release files under `dist/release/<tag>/` and write `api/models/manifest.json`."""
    if not tag or not tag.strip():
        raise ValueError("--tag must not be empty")
    clean_ids = [item.strip() for item in ids if item.strip()]
    if not clean_ids:
        raise ValueError("--ids must list at least one experiment id")

    repo_slug = resolve_github_repo(repo)
    staging_dir = config.RELEASE_STAGING / tag
    staging_dir.mkdir(parents=True, exist_ok=True)

    manifest_models: list[dict[str, Any]] = []
    for exp_id in clean_ids:
        art_dir = config.ARTIFACTS / exp_id
        if not art_dir.is_dir():
            raise FileNotFoundError(f"Artifact directory not found for {exp_id!r}: {art_dir}")

        model_src = _find_model_file(art_dir, exp_id)
        prep_src = art_dir / "preprocessing.json"
        meta_src = art_dir / "meta.json"
        for required_path in (prep_src, meta_src):
            if not required_path.is_file():
                raise FileNotFoundError(
                    f"Missing exported file {required_path.name} for {exp_id!r} in {art_dir}"
                )

        ext = model_src.suffix.lstrip(".")
        role_sources = [
            ("model", model_src, f"{exp_id}.model.{ext}"),
            ("preprocessing", prep_src, f"{exp_id}.preprocessing.json"),
            ("meta", meta_src, f"{exp_id}.meta.json"),
        ]

        staged_files: list[dict[str, Any]] = []
        for role, src_path, asset_name in role_sources:
            dst_path = staging_dir / asset_name
            shutil.copy2(src_path, dst_path)
            digest, size_bytes = _sha256_and_size(dst_path)
            staged_files.append(
                {
                    "role": role,
                    "asset": asset_name,
                    "sha256": digest,
                    "size_bytes": size_bytes,
                }
            )

        manifest_models.append({"id": exp_id, "files": staged_files})

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "release_tag": tag,
        "base_url": f"https://github.com/{repo_slug}/releases/download/{tag}/",
        "models": manifest_models,
    }
    config.API_MODELS.mkdir(parents=True, exist_ok=True)
    manifest_path = config.API_MODELS / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    gh_cmd = (
        f'gh release create {tag} dist/release/{tag}/* --title "{tag}" --notes "Exported models"'
    )
    logger.info("Staged %d model(s) in %s and wrote %s", len(clean_ids), staging_dir, manifest_path)
    return manifest, gh_cmd
