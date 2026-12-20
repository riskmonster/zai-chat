"""On-demand text extraction for stored attachments.

Used by run preparation to inject attachment content into the LLM prompt.
Results are cached on ``files.extracted_text`` so retries and follow-up
turns referencing the same file do not re-run OCR/vision transcription.
"""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.document.page_llm import transcribe_document_image
from app.capabilities.llm import LlmError, platform_default_credential
from app.core.config import get_settings
from app.core.errors import ApiError
from app.db.models.file import File
from app.domains.files import storage
from app.domains.files.parsing import (
    image_media_type,
    is_image_filename,
    parse_document,
    upload_size_limit,
)


async def _transcribe_image_text(filename: str, data: bytes) -> str:
    credential = platform_default_credential()
    if credential is None:
        raise ApiError(
            400, "MODEL_NOT_CONFIGURED", "平台模型暂不可用，无法识别图片文字"
        )
    settings = get_settings()
    try:
        return await transcribe_document_image(
            data,
            image_media_type(filename),
            credential,
            max_tokens=settings.translation_page_max_tokens,
            timeout_seconds=settings.file_parse_llm_timeout_seconds,
        )
    except LlmError as error:
        raise ApiError(
            502, "FILE_IMAGE_TRANSCRIBE_FAILED", "图片文字识别失败，请重试"
        ) from error


async def ensure_extracted_text(
    session: AsyncSession, file: File
) -> str:
    """Return cached or freshly extracted plain text for a stored file.

    Extraction failures degrade to an empty string: a missing credential or
    an unreadable scan must not fail the whole generation run. The outcome
    (including empty) is cached so retries stay cheap.
    """
    if file.extracted_text is not None:
        return file.extracted_text
    settings = get_settings()
    text = ""
    try:
        target = storage.resolve_path(file.storage_path)
        if target.is_file():
            limit = upload_size_limit(file.filename) + 1

            def _read_head() -> bytes:
                with target.open("rb") as handle:
                    return handle.read(limit)

            data = await asyncio.to_thread(_read_head)
            if is_image_filename(file.filename):
                text = await _transcribe_image_text(file.filename, data)
            else:
                parsed = await asyncio.to_thread(
                    parse_document, filename=file.filename, data=data
                )
                text = parsed.text
    except (ApiError, OSError, ValueError):
        text = ""
    extracted = text[: settings.file_parse_max_chars]
    file.extracted_text = extracted
    await session.flush()
    return extracted


def attachment_context_block(file_name: str, text: str) -> str:
    return f"【附件：{file_name}】\n{text}"
