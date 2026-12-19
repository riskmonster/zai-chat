"""Local-disk artifact storage for translation jobs.

Layout: ``<backend>/<translation_storage_dir>/<job_id>/source.pdf`` plus
future artifacts (``result.pdf``/``result.docx``). ``source_path`` is
persisted relative to the backend root (or absolute when
``translation_storage_dir`` is absolute) so the directory can be relocated
via settings.
"""

import asyncio
import shutil
from pathlib import Path
from uuid import UUID

from app.core.config import get_settings

_BACKEND_ROOT = Path(__file__).resolve().parents[3]
SOURCE_FILENAME = "source.pdf"


def _storage_root() -> Path:
    configured = Path(get_settings().translation_storage_dir)
    return configured if configured.is_absolute() else _BACKEND_ROOT / configured


def job_dir(job_id: UUID | str) -> Path:
    return _storage_root() / str(job_id)


def resolve_artifact_path(artifact_path: str) -> Path:
    root = _storage_root().resolve()
    target = (root / artifact_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("artifact path escapes storage root")
    return target


def relative_source_path(job_id: UUID | str) -> str:
    configured = Path(get_settings().translation_storage_dir)
    return (configured / str(job_id) / SOURCE_FILENAME).as_posix()


async def save_source_pdf(job_id: UUID | str, data: bytes) -> str:
    target = job_dir(job_id) / SOURCE_FILENAME
    await asyncio.to_thread(_write_bytes, target, data)
    return relative_source_path(job_id)


async def store_source_pdf(job_id: UUID | str, source_path: Path) -> str:
    """Copy an uploaded temp file into the job directory."""
    target = job_dir(job_id) / SOURCE_FILENAME
    await asyncio.to_thread(_copy_file, target, source_path)
    return relative_source_path(job_id)


async def read_source_pdf(source_path: str) -> bytes:
    target = Path(source_path)
    if not target.is_absolute():
        target = _BACKEND_ROOT / target
    return await asyncio.to_thread(target.read_bytes)


def _write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _copy_file(target: Path, source: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
