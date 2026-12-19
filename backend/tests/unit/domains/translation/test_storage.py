"""Translation artifact storage: path layout and roundtrip."""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.domains.translation import storage


@pytest.fixture()
def storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "translations"
    monkeypatch.setattr(get_settings(), "translation_storage_dir", str(target))
    return target


async def test_save_and_read_source_pdf(storage_dir: Path) -> None:
    job_id = "00000000-0000-0000-0000-000000000001"
    payload = b"%PDF-fake-bytes"
    stored = await storage.save_source_pdf(job_id, payload)
    assert stored.endswith(f"{job_id}/source.pdf")
    assert (storage_dir / job_id / "source.pdf").read_bytes() == payload
    assert await storage.read_source_pdf(stored) == payload


async def test_relative_source_path_uses_posix_separators() -> None:
    path = storage.relative_source_path("abc")
    assert "\\" not in path
    assert path.endswith("abc/source.pdf")


def test_resolve_artifact_path_stays_inside_storage_root(storage_dir: Path) -> None:
    job_id = "00000000-0000-0000-0000-000000000002"
    target = storage_dir / job_id / "result.docx"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"docx")
    assert storage.resolve_artifact_path(f"{job_id}/result.docx") == target.resolve()
    with pytest.raises(ValueError):
        storage.resolve_artifact_path("../outside.docx")
