"""File attachment domain: validation, persistence, kind classification."""

import hashlib
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.file import File
from app.domains.files import storage
from app.domains.files.parsing import (
    content_type_for,
    is_image_filename,
    validate_file_upload,
)

_DOC_EXTENSIONS = frozenset({".txt", ".md", ".markdown", ".docx"})


def classify_kind(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if is_image_filename(filename):
        return "image"
    if suffix in _DOC_EXTENSIONS:
        return "document"
    return "document"


async def create_file_record(
    session: AsyncSession,
    *,
    user_id: UUID,
    filename: str,
    data: bytes,
    kind: str | None = None,
) -> File:
    """Validate, store bytes on disk, and insert the files row."""
    safe_name = validate_file_upload(filename=filename, data=data)
    file = File(
        user_id=user_id,
        filename=safe_name[:255],
        storage_path="",
        mime_type=content_type_for(safe_name),
        size_bytes=len(data),
        kind=kind or classify_kind(safe_name),
        sha256=hashlib.sha256(data).hexdigest(),
        status="active",
    )
    session.add(file)
    await session.flush()
    file.storage_path = storage.store_upload(file.id, safe_name, data)
    await session.commit()
    return file


async def create_artifact_record(
    session: AsyncSession,
    *,
    user_id: UUID,
    filename: str,
    data: bytes,
) -> File:
    """Register a server-generated artifact (e.g. translated docx) as a file."""
    file = File(
        user_id=user_id,
        filename=filename[:255],
        storage_path="",
        mime_type=content_type_for(filename),
        size_bytes=len(data),
        kind="artifact",
        sha256=hashlib.sha256(data).hexdigest(),
        status="active",
    )
    session.add(file)
    await session.flush()
    file.storage_path = storage.store_upload(file.id, filename, data)
    await session.commit()
    return file
