"""File storage: layout, filename sanitizing, and traversal guard."""

from pathlib import Path
from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.domains.files import storage


@pytest.fixture()
def storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "files"
    monkeypatch.setattr(get_settings(), "file_storage_dir", str(target))
    return target


def test_safe_filename_strips_hostile_characters() -> None:
    assert storage.safe_filename("../../etc/passwd") == "passwd"
    assert storage.safe_filename("我的 文件?.pdf") != ""
    assert storage.safe_filename("") == "file"
    assert storage.safe_filename("   ") == "file"


def test_store_upload_roundtrip(storage_dir: Path) -> None:
    file_id = uuid4()
    rel = storage.store_upload(file_id, "report final.pdf", b"pdf-bytes")
    target = storage.resolve_path(rel)
    assert target.read_bytes() == b"pdf-bytes"
    assert target.parent == (storage_dir / str(file_id)).resolve()


def test_resolve_path_rejects_traversal(storage_dir: Path) -> None:
    storage.store_upload(uuid4(), "a.txt", b"x")
    with pytest.raises(ValueError):
        storage.resolve_path("../outside.txt")
    with pytest.raises(ValueError):
        storage.resolve_path("..\\..\\windows\\system32\\drivers\\etc\\hosts")


def test_resolve_path_rejects_absolute_outside_root(
    storage_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "elsewhere" / "secret.bin"
    outside.parent.mkdir(parents=True)
    outside.write_bytes(b"secret")
    with pytest.raises(ValueError):
        storage.resolve_path(str(outside))
