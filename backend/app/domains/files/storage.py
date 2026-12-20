"""Persistent file storage for chat attachments and generated artifacts.

Files live under ``settings.file_storage_dir`` in a per-file directory keyed
by the file id. ``storage_path`` is stored relative to the backend root when
possible (portable across checkouts) and falls back to an absolute path when
the configured root lives outside it; ``resolve_path`` rejects traversal.
"""

import re
from pathlib import Path
from uuid import UUID

from app.core.config import get_settings

_SAFE_NAME = re.compile(r"[^\w\-.一-鿿]+")


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _storage_root() -> Path:
    configured = Path(get_settings().file_storage_dir)
    return configured if configured.is_absolute() else _backend_root() / configured


def safe_filename(name: str, fallback: str = "file") -> str:
    cleaned = _SAFE_NAME.sub("_", Path(name).name).strip("._ ")
    return cleaned or fallback


def _to_storage_path(target: Path) -> str:
    try:
        return target.relative_to(_backend_root()).as_posix()
    except ValueError:
        return target.as_posix()


def store_upload(file_id: UUID, filename: str, data: bytes) -> str:
    """Persist upload bytes; returns the storage_path stored on the row."""
    root = _storage_root() / str(file_id)
    root.mkdir(parents=True, exist_ok=True)
    target = root / safe_filename(filename)
    target.write_bytes(data)
    return _to_storage_path(target)


def resolve_path(storage_path: str) -> Path:
    """Resolve a stored path; raises ValueError on traversal outside root."""
    root = _storage_root().resolve()
    raw = Path(storage_path)
    target = raw.resolve() if raw.is_absolute() else (_backend_root() / raw).resolve()
    if target != root and root not in target.parents:
        raise ValueError("file path escapes storage root")
    return target
