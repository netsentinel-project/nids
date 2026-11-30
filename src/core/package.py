"""Package exported artifacts + results for cross-machine transfer, and safely unpack them."""

import logging
import zipfile
from pathlib import Path, PurePosixPath

from src.core import config

logger = logging.getLogger(__name__)

_ALLOWED_ARTIFACT_FILES = frozenset({"model.onnx", "model.npz", "preprocessing.json", "meta.json"})


def default_package_path(algo: str) -> Path:
    """Return default output zip path (under `/kaggle/working` on Kaggle, else CWD)."""
    kaggle_dir = Path("/kaggle/working")
    filename = f"{algo}-outputs.zip"
    if kaggle_dir.is_dir():
        return kaggle_dir / filename
    return Path.cwd() / filename


def package_algo(algo: str, out_zip: Path | None = None) -> Path:
    """Zip exported artifacts and `results/<algo>-*.json` with repo-relative paths."""
    dest = Path(out_zip) if out_zip is not None else default_package_path(algo)
    dest.parent.mkdir(parents=True, exist_ok=True)

    files_to_pack: list[tuple[Path, str]] = []

    if config.ARTIFACTS.is_dir():
        for art_dir in sorted(config.ARTIFACTS.iterdir()):
            if not art_dir.is_dir():
                continue
            if not art_dir.name.startswith(f"{algo}-") or art_dir.name.endswith("-sample"):
                continue
            for file_path in sorted(art_dir.iterdir()):
                if file_path.is_file() and file_path.name in _ALLOWED_ARTIFACT_FILES:
                    arcname = f"src/artifacts/{art_dir.name}/{file_path.name}"
                    files_to_pack.append((file_path, arcname))

    if config.RESULTS.is_dir():
        for res_file in sorted(config.RESULTS.glob(f"{algo}-*.json")):
            if res_file.is_file():
                arcname = f"results/{res_file.name}"
                files_to_pack.append((res_file, arcname))

    if not files_to_pack:
        raise FileNotFoundError(f"No exported artifacts or results found for algorithm {algo!r}")

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for abs_path, arcname in files_to_pack:
            zf.write(abs_path, arcname=arcname)

    logger.info("Packaged %d files for %s into %s", len(files_to_pack), algo, dest)
    return dest


def _validate_archive_member(name: str) -> PurePosixPath:
    """Validate that a zip entry is a safe relative path under `src/artifacts/` or `results/`."""
    normalized = name.replace("\\", "/")
    if not normalized or normalized.startswith("/"):
        raise ValueError(f"Unsafe absolute path in archive: {name!r}")
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        raise ValueError(f"Unsafe drive path in archive: {name!r}")

    posix = PurePosixPath(normalized)
    if ".." in posix.parts:
        raise ValueError(f"Path traversal ('..') forbidden in archive: {name!r}")

    if not (normalized.startswith("src/artifacts/") or normalized.startswith("results/")):
        raise ValueError(
            f"Archive member outside allowed prefixes (src/artifacts/, results/): {name!r}"
        )
    if posix.name == "bundle.joblib":
        raise ValueError("Refusing to unpack untrusted bundle.joblib file")
    return posix


def unpack_archive(zip_path: Path, root: Path | None = None) -> list[Path]:
    """Validate and extract an experiment archive into the repo root."""
    src_zip = Path(zip_path)
    if not src_zip.is_file():
        raise FileNotFoundError(f"Archive not found: {src_zip}")

    target_root = (Path(root) if root is not None else config.ROOT).resolve()
    extracted: list[Path] = []

    with zipfile.ZipFile(src_zip, "r") as zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        validated: list[tuple[zipfile.ZipInfo, Path]] = []
        for info in infos:
            posix = _validate_archive_member(info.filename)
            dest = (target_root / Path(*posix.parts)).resolve()
            try:
                dest.relative_to(target_root)
            except ValueError as exc:
                raise ValueError(f"Archive member escapes target root: {info.filename!r}") from exc
            validated.append((info, dest))

        for info, dest in validated:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src_fh, dest.open("wb") as dst_fh:
                dst_fh.write(src_fh.read())
            extracted.append(dest)

    logger.info("Unpacked %d files from %s", len(extracted), src_zip)
    return extracted
