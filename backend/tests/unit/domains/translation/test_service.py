"""Translation ingest validation: PDF inspection and pre-persistence errors."""

from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pymupdf
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.domains.translation import service


def _pdf_bytes(*, pages: int = 1, text: bool = True) -> bytes:
    document = cast(Any, pymupdf.open())
    for index in range(pages):
        page = document.new_page()
        if text:
            page.insert_text(
                (72, 72 + index * 20),
                f"糖尿病の診断基準と治療方針に関する検討 {index + 1}",
                fontsize=12,
                fontname="japan",
            )
    data = document.tobytes()
    document.close()
    return cast(bytes, data)


def testinspect_pdf_text_layer() -> None:
    count, text_layer = service.inspect_pdf(_pdf_bytes(pages=2))
    assert count == 2
    assert text_layer is True


def testinspect_pdf_scanned() -> None:
    count, text_layer = service.inspect_pdf(_pdf_bytes(pages=1, text=False))
    assert count == 1
    assert text_layer is False


def testinspect_pdf_rejects_invalid_bytes() -> None:
    with pytest.raises(ApiError) as error:
        service.inspect_pdf(b"not a pdf")
    assert error.value.status_code == 400
    assert error.value.code == "INVALID_PDF"


def _stage_upload(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "upload.pdf"
    path.write_bytes(data)
    return path


async def test_create_rejects_oversized_upload(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "translation_upload_max_bytes", 1024)
    session = cast(AsyncSession, object())
    with pytest.raises(ApiError) as error:
        await service.create_translation_job(
            session,
            user_id=uuid4(),
            filename="big.pdf",
            source_path=_stage_upload(tmp_path, b"%PDF-" + b"0" * 2048),
            doc_type="other",
            request_id="req-test",
        )
    assert error.value.status_code == 413
    assert error.value.code == "TRANSLATION_TOO_LARGE"


async def test_create_rejects_invalid_doc_type(tmp_path: Path) -> None:
    session = cast(AsyncSession, object())
    with pytest.raises(ApiError) as error:
        await service.create_translation_job(
            session,
            user_id=uuid4(),
            filename="a.pdf",
            source_path=_stage_upload(tmp_path, _pdf_bytes()),
            doc_type="slides",
            request_id="req-test",
        )
    assert error.value.code == "INVALID_DOC_TYPE"


async def test_create_rejects_non_pdf(tmp_path: Path) -> None:
    session = cast(AsyncSession, object())
    with pytest.raises(ApiError) as error:
        await service.create_translation_job(
            session,
            user_id=uuid4(),
            filename="a.pdf",
            source_path=_stage_upload(tmp_path, b"plain text"),
            doc_type="other",
            request_id="req-test",
        )
    assert error.value.code == "INVALID_PDF"


async def test_create_rejects_too_many_pages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "translation_max_pages", 1)
    session = cast(AsyncSession, object())
    with pytest.raises(ApiError) as error:
        await service.create_translation_job(
            session,
            user_id=uuid4(),
            filename="many.pdf",
            source_path=_stage_upload(tmp_path, _pdf_bytes(pages=2)),
            doc_type="paper",
            request_id="req-test",
        )
    assert error.value.status_code == 413
    assert error.value.code == "TRANSLATION_TOO_MANY_PAGES"
