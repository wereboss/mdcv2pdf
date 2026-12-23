#!/usr/bin/env python3
"""Build reproducible cross-platform distribution artifacts in `dist/`.

Produces:
- `dist/mdcv2pdf-<version>-py3-none-any.whl` (self-contained wheel with bundled templates/)
- `dist/mdcv2pdf-<version>.tar.gz` (source distribution with templates/, examples/, launchers)
- `dist/mdcv2pdf-<version>-portable.zip` (portable archive with OS launchers + install.sh)
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist"

PORTABLE_TOP_FILES = (
    "pyproject.toml",
    "setup.py",
    "MANIFEST.in",
    "requirements.txt",
    "README.md",
    "FAQ.md",
    "install.sh",
    "launch.sh",
    "launch.bat",
    "launch.ps1",
)

PORTABLE_DIRS = ("src/mdcv2pdf", "templates", "examples")
EXECUTABLE_NAMES = {"install.sh", "launch.sh"}


def _read_version() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    import mdcv2pdf  # noqa: E402

    return mdcv2pdf.__version__


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _build_portable_zip(version: str) -> Path:
    zip_path = DIST_DIR / f"mdcv2pdf-{version}-portable.zip"
    prefix = f"mdcv2pdf-{version}"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in PORTABLE_TOP_FILES:
            src = ROOT / rel
            if not src.is_file():
                continue
            info = zipfile.ZipInfo(f"{prefix}/{rel}")
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if src.name in EXECUTABLE_NAMES else 0o644
            info.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(info, src.read_bytes())

        for dir_rel in PORTABLE_DIRS:
            base = ROOT / dir_rel
            if not base.is_dir():
                continue
            for file_path in sorted(base.rglob("*")):
                if not file_path.is_file():
                    continue
                if "__pycache__" in file_path.parts or file_path.suffix in (".pyc", ".pyo"):
                    continue
                rel_posix = file_path.relative_to(ROOT).as_posix()
                info = zipfile.ZipInfo(f"{prefix}/{rel_posix}")
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (0o644 & 0xFFFF) << 16
                zf.writestr(info, file_path.read_bytes())
    return zip_path


def main() -> int:
    version = _read_version()
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    # Clean stale build/ dir so wheel never picks up old files
    build_dir = ROOT / "build"
    if build_dir.exists():
        shutil.rmtree(build_dir)

    subprocess.run(
        [sys.executable, "setup.py", "sdist", "bdist_wheel"],
        cwd=ROOT,
        check=True,
    )

    if build_dir.exists():
        shutil.rmtree(build_dir)

    zip_path = _build_portable_zip(version)
    whl_path = DIST_DIR / f"mdcv2pdf-{version}-py3-none-any.whl"
    sdist_path = DIST_DIR / f"mdcv2pdf-{version}.tar.gz"

    print(f"\nBuilt release artifacts for v{version}:")
    for art in (zip_path, whl_path, sdist_path):
        if not art.is_file():
            raise FileNotFoundError(f"Expected artifact missing: {art}")
        print(f"  {art.name} | {art.stat().st_size:,} bytes | sha256={_sha256(art)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
