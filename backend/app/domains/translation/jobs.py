"""Translation pipeline worker (procrastinate).

``process_translation_job`` walks ``PIPELINE_STAGES`` in order, persisting
``translation_jobs.status`` before each stage so clients can poll progress.
Every stage is idempotent per page (existing ``source_blocks`` /
``translated_blocks`` / ``verify_report`` are skipped), so a crashed or
re-enqueued job resumes where it stopped; ``recover_translation_jobs``
periodically re-enqueues jobs stuck in a non-terminal stage.

Page status semantics: ``pending`` -> stage name while being processed ->
the *next* stage name once done (``translating`` after transcription,
``verifying`` after translation) -> terminal ``succeeded`` / ``needs_review``
/ ``failed``.
"""

import asyncio
import logging
import re
import shutil
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID

from procrastinate.exceptions import AlreadyEnqueued
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.document import ja_verify, pdf_pages, verify
from app.capabilities.document.page_llm import (
    audit_page_blocks,
    extract_glossary_terms,
    proofread_page_blocks,
    transcribe_page_image,
    translate_page_blocks,
)
from app.capabilities.llm import LlmError, UserLlmCredential, platform_default_credential
from app.core.config import get_settings
from app.core.job_events import publish_job_event
from app.db.models.message import Message
from app.db.models.translation import TranslationJob, TranslationPage
from app.db.session import async_session_factory
from app.domains.files import store as file_store
from app.domains.translation import rendering, storage
from app.task_queue import task_app

logger = logging.getLogger(__name__)

StageName = Literal[
    "scanning",
    "transcribing",
    "glossaring",
    "translating",
    "verifying",
    "rendering",
]

PIPELINE_STAGES: tuple[StageName, ...] = (
    "scanning",
    "transcribing",
    "glossaring",
    "translating",
    "verifying",
    "rendering",
)

_TERMINAL_STATUSES = frozenset({"completed", "partial", "failed", "cancelled"})
_PAGE_TERMINAL = frozenset({"succeeded", "needs_review", "failed", "cancelled"})
_GLOSSARY_CHUNK_CHARS = 40_000
_GLOSSARY_MAX_TERMS = 500
_GLOSSARY_TOTAL_MAX = 2_000
_STALL_AFTER = timedelta(minutes=10)


@dataclass(slots=True)
class PipelineContext:
    credential: UserLlmCredential | None
    max_tokens: int
    timeout_seconds: float
    render_dpi: int
    page_concurrency: int = 4


class StageUnavailable(RuntimeError):
    pass


async def run_page_workers[ItemT](
    items: list[tuple[UUID, ItemT]],
    work: Callable[[UUID, ItemT], Awaitable[None]],
    concurrency: int,
) -> None:
    """Run per-page work concurrently; each ``work`` call owns its DB session."""
    semaphore = asyncio.Semaphore(max(concurrency, 1))

    async def _bounded(page_id: UUID, item: ItemT) -> None:
        async with semaphore:
            await work(page_id, item)

    await asyncio.gather(*(_bounded(page_id, item) for page_id, item in items))


async def enqueue_translation_job(job_id: UUID) -> None:
    try:
        await process_translation_job.configure(
            queueing_lock=f"translation:{job_id}",
            task_kwargs={"job_id": str(job_id)},
        ).defer_async()
    except AlreadyEnqueued:
        return


async def _load_job(session: AsyncSession, job_id: UUID) -> TranslationJob | None:
    result = await session.execute(
        select(TranslationJob).where(TranslationJob.id == job_id)
    )
    return result.scalar_one_or_none()


async def _load_pages(session: AsyncSession, job_id: UUID) -> list[TranslationPage]:
    # populate_existing: page rows are also mutated by per-page worker
    # sessions, so the identity map must be refreshed on every stage.
    result = await session.execute(
        select(TranslationPage)
        .where(TranslationPage.job_id == job_id)
        .order_by(TranslationPage.page_no)
        .execution_options(populate_existing=True)
    )
    return list(result.scalars().all())


async def _set_status(session: AsyncSession, job: TranslationJob, status: str) -> None:
    now = datetime.now(UTC)
    job.status = status
    job.updated_at = now
    await publish_job_event(
        session, job_id=job.id, event_type="job", data={"status": status}
    )
    await session.commit()


def page_event_data(page: TranslationPage) -> dict[str, object]:
    data: dict[str, object] = {
        "pageNo": page.page_no,
        "status": page.status,
        "errorCode": page.error_code,
    }
    blocks = page.translated_blocks
    if blocks:
        # Page-atomic content echo: every emitted snapshot is complete and
        # renderable; later events (verify/proofread) supersede earlier ones.
        data["translatedBlocks"] = blocks
        data["charCount"] = sum(
            len(str(block.get("text") or "")) for block in blocks
        )
    return data


async def _emit_page_event(
    session: AsyncSession, page: TranslationPage
) -> None:
    await publish_job_event(
        session,
        job_id=page.job_id,
        event_type="page",
        data=page_event_data(page),
    )


async def _fail_job(
    session: AsyncSession, job: TranslationJob, code: str, message: str
) -> None:
    now = datetime.now(UTC)
    job.status = "failed"
    job.error_code = code
    job.error_message = message[:512]
    job.updated_at = now
    await publish_job_event(
        session,
        job_id=job.id,
        event_type="job",
        data={"status": "failed", "errorCode": code},
    )
    await session.commit()
    await _sync_bound_message(session, job)
    logger.warning("translation job %s failed: %s %s", job.id, code, message)


async def _fail_page(
    session: AsyncSession, page: TranslationPage, error: Exception
) -> None:
    code = error.code if isinstance(error, LlmError) else "STAGE_ERROR"
    page.status = "failed"
    page.error_code = code[:128]
    page.error_message = str(error)[:512]
    page.updated_at = datetime.now(UTC)
    await _emit_page_event(session, page)
    await session.commit()
    logger.warning("translation page %s failed: %s", page.id, code)


def _inspect_stored_pdf(data: bytes) -> tuple[int, bool]:
    document = pdf_pages.open_pdf(data)
    try:
        return pdf_pages.page_count(document), pdf_pages.has_text_layer(document)
    finally:
        document.close()


async def run_scanning_stage(session: AsyncSession, job: TranslationJob) -> None:
    data = await storage.read_source_pdf(job.source_path)
    page_total, text_layer = await asyncio.to_thread(_inspect_stored_pdf, data)
    if page_total != job.page_count:
        raise StageUnavailable(
            f"stored PDF page count {page_total} != recorded {job.page_count}"
        )
    job.has_text_layer = text_layer
    await session.commit()


def _page_source_text(page: TranslationPage) -> str:
    blocks = page.source_blocks or []
    return "\n".join(str(block.get("text", "")) for block in blocks)


def _require_credential(ctx: PipelineContext) -> UserLlmCredential:
    if ctx.credential is None:
        raise StageUnavailable("LLM credential is not configured")
    return ctx.credential


@dataclass(frozen=True, slots=True)
class _TranscribeInput:
    kind: Literal["blocks", "image", "error"]
    blocks: list[dict[str, Any]] | None = None
    image_path: str | None = None
    error: str | None = None


def _prepare_transcribe_inputs(
    data: bytes,
    page_nos: list[int],
    has_text_layer: bool,
    dpi: int,
    out_dir: Path,
) -> dict[int, _TranscribeInput]:
    """Serial local prep per page: text-layer extraction or PNG rasterization.

    PyMuPDF documents are not thread-safe, so all document access happens
    here on one thread; the LLM-bound work consumes the prepared inputs
    concurrently afterwards.
    """
    document = pdf_pages.open_pdf(data)
    inputs: dict[int, _TranscribeInput] = {}
    try:
        for page_no in page_nos:
            index = page_no - 1
            try:
                if has_text_layer:
                    raw = pdf_pages.extract_text_blocks(document, index)
                    inputs[page_no] = _TranscribeInput(
                        kind="blocks",
                        blocks=[
                            {"type": "para", "text": item.text}
                            for item in raw
                            if item.kind == "text" and item.text
                        ],
                    )
                else:
                    png = pdf_pages.render_page_png(document, index, dpi=dpi)
                    image_path = out_dir / f"page-{page_no}.png"
                    image_path.write_bytes(png)
                    inputs[page_no] = _TranscribeInput(
                        kind="image", image_path=str(image_path)
                    )
            except Exception as error:
                inputs[page_no] = _TranscribeInput(kind="error", error=str(error))
    finally:
        document.close()
    return inputs


async def run_transcribing_stage(
    session: AsyncSession, job: TranslationJob, ctx: PipelineContext
) -> None:
    credential = _require_credential(ctx)
    pages = await _load_pages(session, job.id)
    pending = [page for page in pages if not page.source_blocks]
    if not pending:
        return
    data = await storage.read_source_pdf(job.source_path)
    out_dir = Path(tempfile.mkdtemp(prefix=f"translation-transcribe-{job.id}-"))
    try:
        inputs = await asyncio.to_thread(
            _prepare_transcribe_inputs,
            data,
            [page.page_no for page in pending],
            job.has_text_layer is True,
            ctx.render_dpi,
            out_dir,
        )

        async def _transcribe_page(page_id: UUID, item: _TranscribeInput) -> None:
            async with async_session_factory() as page_session:
                page = await page_session.get(TranslationPage, page_id)
                if page is None or page.source_blocks:
                    return
                page.status = "transcribing"
                page.attempts += 1
                page.updated_at = datetime.now(UTC)
                await _emit_page_event(page_session, page)
                await page_session.commit()
                try:
                    if item.kind == "error":
                        raise RuntimeError(item.error or "页面预处理失败")
                    if item.kind == "blocks":
                        blocks = item.blocks or []
                    else:
                        if item.image_path is None:
                            raise LlmError(
                                code="MODEL_RESPONSE_INVALID",
                                message="页面渲染产物缺失",
                                retryable=True,
                            )
                        png = await asyncio.to_thread(
                            Path(item.image_path).read_bytes
                        )
                        blocks = await transcribe_page_image(
                            png,
                            credential,
                            max_tokens=ctx.max_tokens,
                            timeout_seconds=ctx.timeout_seconds,
                        )
                    if not blocks:
                        raise LlmError(
                            code="MODEL_RESPONSE_INVALID",
                            message="页面未提取到文本内容",
                            retryable=True,
                        )
                    page.source_blocks = blocks
                    page.status = "translating"
                    page.error_code = None
                    page.error_message = None
                    page.updated_at = datetime.now(UTC)
                    await _emit_page_event(page_session, page)
                    await page_session.commit()
                except Exception as error:
                    await _fail_page(page_session, page, error)

        await run_page_workers(
            [(page.id, inputs[page.page_no]) for page in pending],
            _transcribe_page,
            ctx.page_concurrency,
        )
    finally:
        await asyncio.to_thread(shutil.rmtree, out_dir, True)


def _blocks_plain_text(blocks: list[dict[str, object]] | None) -> str:
    if not blocks:
        return ""
    return "\n".join(str(block.get("text", "")) for block in blocks)


def _chunks(text: str, size: int) -> list[str]:
    if len(text) <= size:
        return [text] if text else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        start = end
    return chunks


def _data_file_path(relative: str) -> Path:
    configured = Path(relative)
    backend_root = Path(__file__).resolve().parents[3]
    return configured if configured.is_absolute() else backend_root / configured


def _dictionary_glossary_terms(
    pages: list[TranslationPage],
) -> dict[str, dict[str, object]]:
    """Deterministic JMED-DICT hits across all pages (seed layer)."""
    from app.capabilities.document.glossary.matcher import TermIndex

    index = TermIndex.from_sqlite(
        _data_file_path(get_settings().translation_glossary_db)
    )
    if index is None:
        logger.warning(
            "JMED-DICT glossary db missing at %s; LLM extraction only",
            get_settings().translation_glossary_db,
        )
        return {}
    matched: dict[str, dict[str, object]] = {}
    for page in pages:
        if not page.source_blocks:
            continue
        for entry in index.match(_page_source_text(page)):
            matched.setdefault(
                entry.source,
                {
                    "source": entry.source,
                    "target": entry.target,
                    "kind": entry.kind,
                    "origin": "jmed_dict",
                },
            )
    return matched


async def run_glossaring_stage(
    session: AsyncSession, job: TranslationJob, ctx: PipelineContext
) -> None:
    credential = _require_credential(ctx)
    pages = await _load_pages(session, job.id)
    corpus = "\n\n".join(
        f"【第 {page.page_no} 页】\n{_blocks_plain_text(page.source_blocks)}"
        for page in pages
        if page.source_blocks
    )
    merged = _dictionary_glossary_terms(pages)
    llm_count = 0
    for chunk in _chunks(corpus, _GLOSSARY_CHUNK_CHARS):
        terms = await extract_glossary_terms(
            chunk,
            credential,
            max_terms=_GLOSSARY_MAX_TERMS,
            max_tokens=ctx.max_tokens,
            timeout_seconds=ctx.timeout_seconds,
        )
        for term in terms:
            source = str(term.get("source", "")).strip()
            if len(source) < 2 or source in merged:
                continue
            merged[source] = {**term, "source": source, "origin": "llm"}
            llm_count += 1
        if llm_count >= _GLOSSARY_MAX_TERMS:
            break
    job.glossary = {"terms": list(merged.values())[:_GLOSSARY_TOTAL_MAX]}
    await session.commit()


def _glossary_terms(job: TranslationJob) -> list[dict[str, object]]:
    raw = (job.glossary or {}).get("terms")
    if not isinstance(raw, list):
        return []
    return [
        cast("dict[str, object]", item)
        for item in cast("list[object]", raw)
        if isinstance(item, dict)
    ]


def _page_glossary(
    page_text: str, terms: list[dict[str, object]]
) -> list[dict[str, object]]:
    return [term for term in terms if str(term.get("source", "")) in page_text]


def context_tails(pages: list[TranslationPage]) -> dict[int, str]:
    """Context tail per page: tail of the nearest preceding page with source
    blocks. Equivalent to the previous serial ``previous_tail`` semantics but
    precomputed so pages can translate concurrently."""
    tails: dict[int, str] = {}
    last_tail = ""
    for page in pages:
        tails[page.page_no] = last_tail
        if page.source_blocks:
            last_tail = _tail_of(page.source_blocks)
    return tails


async def run_translating_stage(
    session: AsyncSession, job: TranslationJob, ctx: PipelineContext
) -> None:
    credential = _require_credential(ctx)
    pages = await _load_pages(session, job.id)
    glossary_terms = _glossary_terms(job)
    context_tails_map = context_tails(pages)
    pending = [
        page for page in pages if not page.translated_blocks and page.source_blocks
    ]

    async def _translate_page(page_id: UUID, page_no: int) -> None:
        async with async_session_factory() as page_session:
            page = await page_session.get(TranslationPage, page_id)
            if page is None or page.translated_blocks or not page.source_blocks:
                return
            page.status = "translating"
            page.attempts += 1
            page.updated_at = datetime.now(UTC)
            await _emit_page_event(page_session, page)
            await page_session.commit()
            try:
                page_text = _page_source_text(page)
                relevant = _page_glossary(page_text, glossary_terms)
                translated = await translate_page_blocks(
                    list(page.source_blocks),
                    credential,
                    glossary_terms=relevant,
                    context_tail=context_tails_map.get(page_no, ""),
                    max_tokens=ctx.max_tokens,
                    timeout_seconds=ctx.timeout_seconds,
                )
                page.translated_blocks = translated
                page.status = "verifying"
                page.error_code = None
                page.error_message = None
                page.updated_at = datetime.now(UTC)
                await _emit_page_event(page_session, page)
                await page_session.commit()
            except Exception as error:
                await _fail_page(page_session, page, error)

    await run_page_workers(
        [(page.id, page.page_no) for page in pending],
        _translate_page,
        ctx.page_concurrency,
    )


def _tail_of(blocks: list[dict[str, object]] | None, limit: int = 400) -> str:
    if not blocks:
        return ""
    texts = [
        str(block.get("text", ""))
        for block in blocks
        if block.get("type") != "image"
    ]
    return "\n".join(texts)[-limit:]


# 每页门禁重试上限: 发现 error 级问题后最多 proofread 3 次(自检相应 4 轮),
# 仍有残留 -> needs_review; 瞬时 LLM 错误不消耗轮次(见 audit_and_proofread_page)。
AUDIT_MAX_ROUNDS = 3


def deterministic_issues(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert a deterministic verify report into proofread-able issues."""
    issues: list[dict[str, Any]] = []
    for number in cast("list[str]", report.get("missing_numbers") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "omission",
                "detail": f"源文数字 {number} 在译文中缺失或被改动",
            }
        )
    for marker in cast("list[str]", report.get("missing_refs") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "omission",
                "detail": f"源文引用标记 {marker} 在译文中缺失",
            }
        )
    if report.get("translated_blocks") == 0:
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "omission",
                "detail": "译文为空",
            }
        )
    coverage = report.get("coverage_ratio")
    if isinstance(coverage, (int, float)) and not (
        verify.MIN_COVERAGE_RATIO <= coverage <= verify.MAX_COVERAGE_RATIO
    ):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "semantics",
                "detail": (
                    f"译文长度与源文比例异常（coverage={coverage}），"
                    "疑似遗漏或增译"
                ),
            }
        )
    for term in cast("list[str]", report.get("flagged_terms") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "terminology",
                "detail": f"术语「{term}」命中术语表但译文未使用规定译法",
            }
        )
    if report.get("truncated"):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "omission",
                "detail": "末块译文未以句末标点收尾，疑似截断",
            }
        )
    for leak in cast("list[str]", report.get("meta_leaks") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "format",
                "detail": f"译文残留元话语/套话：{leak}",
            }
        )
    if report.get("repetition_degenerate"):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "semantics",
                "detail": "译文疑似重复退化（n-gram 唯一率过低）",
            }
        )
    if report.get("negation_suspect"):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "semantics",
                "detail": "源文含多处否定但译文无任何否定标记，疑似否定丢失",
            }
        )
    for sample in cast("list[str]", report.get("zh_residue") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "format",
                "detail": f"译文残留简体中文字，疑似未翻译：{sample}",
            }
        )
    for sample in cast("list[str]", report.get("untranslated_blocks") or []):
        issues.append(
            {
                "index": None,
                "severity": "error",
                "kind": "omission",
                "detail": f"第 {sample.split()[-1]} 块译文无假名，疑似整块未翻译",
            }
        )
    return issues


async def _proofread_page(
    source_blocks: list[dict[str, Any]],
    translated: list[dict[str, Any]],
    error_issues: list[dict[str, Any]],
    credential: UserLlmCredential,
    ctx: PipelineContext,
    page_id: UUID,
) -> list[dict[str, Any]] | None:
    """One proofread attempt; retryable LLM errors get one inline retry.

    Returns ``None`` when the pass cannot produce a fix — the caller keeps
    the previous translation and lets the terminal gate decide. Transient
    failures do not consume an audit round.
    """
    for attempt in range(2):
        try:
            return await proofread_page_blocks(
                source_blocks,
                translated,
                error_issues,
                credential,
                max_tokens=ctx.max_tokens,
                timeout_seconds=ctx.timeout_seconds,
            )
        except LlmError as error:
            if not error.retryable or attempt == 1:
                logger.warning(
                    "translation page %s proofread failed: %s",
                    page_id,
                    error,
                )
                return None
        except Exception:
            logger.warning(
                "translation page %s proofread crashed",
                page_id,
                exc_info=True,
            )
            return None
    return None


async def audit_and_proofread_page(
    page: TranslationPage,
    credential: UserLlmCredential,
    ctx: PipelineContext,
    glossary_terms: list[dict[str, object]],
    target_lang: str = "",
) -> tuple[dict[str, Any], dict[str, Any] | None, int]:
    """Per-page closed loop: deterministic audit -> LLM audit -> proofread.

    Returns ``(final_report, last_audit, proofread_rounds)``. The loop repeats
    until no error-severity issues remain or ``AUDIT_MAX_ROUNDS`` is hit;
    ``page.translated_blocks`` is updated in place on each proofread pass.
    For ``target_lang == "ja"`` the translation is first normalized
    (invisible chars / half-width katakana) and every round additionally
    runs deterministic Japanese format/date checks.
    """
    source_blocks = page.source_blocks or []
    translated = page.translated_blocks or []
    if target_lang == "ja" and translated:
        translated, normalized_count = ja_verify.normalize_blocks(translated)
        if normalized_count:
            page.translated_blocks = translated
            page.updated_at = datetime.now(UTC)
            logger.info(
                "translation page %s normalized %d blocks (ja)",
                page.id,
                normalized_count,
            )
    last_audit: dict[str, Any] | None = None
    rounds = 0
    while True:
        report = verify.verify_page(
            source_blocks, translated, glossary_terms=glossary_terms
        )
        ja_issues = (
            ja_verify.check_blocks(translated) if target_lang == "ja" else []
        )
        if target_lang == "ja":
            report["ja_issues"] = ja_issues
        try:
            audit = await audit_page_blocks(
                source_blocks,
                translated,
                credential,
                glossary_terms=glossary_terms,
                max_tokens=ctx.max_tokens,
                timeout_seconds=ctx.timeout_seconds,
            )
        except Exception:
            # Audit is advisory: a malformed/failed audit response must not
            # fail a page whose translation already exists. Deterministic
            # and ja_verify checks still apply.
            logger.warning(
                "translation page %s audit failed, continuing without it",
                page.id,
                exc_info=True,
            )
            audit = None
            # Without the semantic audit we cannot confirm quality; keep the
            # page in the human-review queue instead of marking it clean.
            report["needs_review"] = True
        last_audit = audit
        audit_errors = (
            [issue for issue in audit["issues"] if issue.get("severity") == "error"]
            if audit is not None
            else []
        )
        error_issues = (
            deterministic_issues(report)
            + audit_errors
            + [issue for issue in ja_issues if issue.get("severity") == "error"]
        )
        if not error_issues or rounds >= AUDIT_MAX_ROUNDS:
            # Unresolved error-severity issues must surface for human review;
            # otherwise the page would be marked clean despite known defects.
            if error_issues:
                report["needs_review"] = True
            return report, last_audit, rounds
        fixed = await _proofread_page(
            source_blocks, translated, error_issues, credential, ctx, page.id
        )
        if fixed is None:
            report["needs_review"] = True
            return report, last_audit, rounds
        translated = fixed
        page.translated_blocks = translated
        page.updated_at = datetime.now(UTC)
        rounds += 1


async def run_verifying_stage(
    session: AsyncSession, job: TranslationJob, ctx: PipelineContext
) -> None:
    credential = _require_credential(ctx)
    pages = await _load_pages(session, job.id)
    glossary_terms = _glossary_terms(job)
    pending = [
        page
        for page in pages
        if page.verify_report is None and page.translated_blocks
    ]

    async def _verify_page(page_id: UUID, _page_no: int) -> None:
        async with async_session_factory() as page_session:
            page = await page_session.get(TranslationPage, page_id)
            if (
                page is None
                or page.verify_report is not None
                or not page.translated_blocks
            ):
                return
            page.status = "verifying"
            await page_session.commit()
            try:
                report, audit, rounds = await audit_and_proofread_page(
                    page, credential, ctx, glossary_terms, job.target_lang
                )
            except Exception as error:
                await _fail_page(page_session, page, error)
                return
            report["audit"] = audit
            report["proofread_rounds"] = rounds
            page.verify_report = report
            if report["hard_fail"]:
                page.status = "failed"
                page.error_code = "VERIFY_FAILED"
                page.error_message = "审计校验未通过（数字/编号缺失或译文为空）"
            elif report["needs_review"]:
                page.status = "needs_review"
            else:
                page.status = "succeeded"
            page.updated_at = datetime.now(UTC)
            await _emit_page_event(page_session, page)
            await page_session.commit()

    await run_page_workers(
        [(page.id, page.page_no) for page in pending],
        _verify_page,
        ctx.page_concurrency,
    )


async def run_rendering_stage(
    session: AsyncSession, job: TranslationJob, ctx: PipelineContext
) -> None:
    _ = ctx
    pages = await _load_pages(session, job.id)
    translated = [
        (page.page_no, page.translated_blocks)
        for page in pages
        if page.status == "succeeded" and page.translated_blocks
    ]
    docx = await asyncio.to_thread(rendering.render_translated_docx, translated)
    artifact_name = f"{job.id}/result.docx"
    await asyncio.to_thread(_write_artifact, artifact_name, docx)
    job.artifact_path = artifact_name
    counts = {"succeeded": 0, "needs_review": 0, "failed": 0, "pending": 0}
    for page in pages:
        counts[page.status] = counts.get(page.status, 0) + 1
    job.counters = {"pages": counts, "total": len(pages)}
    has_pending = any(
        page.status not in _PAGE_TERMINAL for page in pages
    )
    now = datetime.now(UTC)
    if has_pending:
        job.status = "partial"
        job.error_code = "PAGES_INCOMPLETE"
        job.error_message = "部分页面未完成翻译"
    else:
        job.status = "completed" if counts.get("failed", 0) == 0 else "partial"
        if counts.get("failed", 0):
            job.error_code = "PAGES_FAILED"
            job.error_message = f"{counts['failed']} 页翻译失败"
    job.completed_at = now
    job.updated_at = now
    await publish_job_event(
        session,
        job_id=job.id,
        event_type="job",
        data={"status": job.status},
    )
    await session.commit()
    await _register_artifact_file(session, job)
    await _sync_bound_message(session, job)


async def _register_artifact_file(
    session: AsyncSession, job: TranslationJob
) -> None:
    """Expose the rendered docx as a downloadable ``files`` artifact row."""
    if job.artifact_path is None or job.artifact_file_id is not None:
        return
    try:
        artifact = storage.resolve_artifact_path(job.artifact_path)
        data = await asyncio.to_thread(artifact.read_bytes)
    except (OSError, ValueError):
        logger.warning("translation job %s artifact unreadable", job.id)
        return
    stem = re.sub(r"\.pdf$", "", job.filename, flags=re.IGNORECASE).strip("._ ")
    filename = f"{stem or 'translation'}_译文.docx"
    record = await file_store.create_artifact_record(
        session, user_id=job.user_id, filename=filename, data=data
    )
    job.artifact_file_id = record.id
    await publish_job_event(
        session,
        job_id=job.id,
        event_type="job",
        data={"status": job.status, "artifactFileId": str(record.id)},
    )
    await session.commit()


async def _sync_bound_message(
    session: AsyncSession, job: TranslationJob
) -> None:
    """Write job status back into the bound assistant message card.

    The ``translation_jobs`` message content lists every job created by one
    send; each job updates its own entry, and the message flips to
    ``completed`` once every bound job is terminal.
    """
    if job.message_id is None:
        return
    message = await session.get(Message, job.message_id)
    if message is None:
        return
    content = message.content
    result = cast("dict[str, object] | None", content.get("result"))
    if not isinstance(result, dict):
        return
    entries = result.get("jobs")
    if not isinstance(entries, list):
        return
    changed = False
    for entry in cast("list[dict[str, object]]", entries):
        if entry.get("jobId") == str(job.id):
            entry["status"] = job.status
            if job.artifact_file_id is not None:
                entry["artifactFileId"] = str(job.artifact_file_id)
            changed = True
    if not changed:
        return

    bound = (
        await session.execute(
            select(TranslationJob.status).where(
                TranslationJob.message_id == job.message_id
            )
        )
    ).scalars().all()
    terminal = {"completed", "partial", "failed", "cancelled"}
    message.status = (
        "completed" if bound and all(s in terminal for s in bound) else "streaming"
    )
    message.completed_at = datetime.now(UTC)
    message.content = content
    await session.commit()


def _write_artifact(relative_path: str, data: bytes) -> None:
    from pathlib import Path

    from app.core.config import get_settings

    configured = Path(get_settings().translation_storage_dir)
    backend_root = Path(__file__).resolve().parents[3]
    root = configured if configured.is_absolute() else backend_root / configured
    target = root / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


async def run_stage(
    session: AsyncSession,
    job: TranslationJob,
    stage: str,
    ctx: PipelineContext,
) -> None:
    if stage == "scanning":
        await run_scanning_stage(session, job)
    elif stage == "transcribing":
        await run_transcribing_stage(session, job, ctx)
    elif stage == "glossaring":
        await run_glossaring_stage(session, job, ctx)
    elif stage == "translating":
        await run_translating_stage(session, job, ctx)
    elif stage == "verifying":
        await run_verifying_stage(session, job, ctx)
    elif stage == "rendering":
        await run_rendering_stage(session, job, ctx)
    else:
        raise StageUnavailable(f"unknown pipeline stage '{stage}'")


@task_app.task(name="process_translation_job", queue="translation")
async def process_translation_job(job_id: str) -> None:
    settings = get_settings()
    credential = platform_default_credential()
    ctx = PipelineContext(
        credential=credential,
        max_tokens=settings.translation_page_max_tokens,
        timeout_seconds=settings.translation_llm_timeout_seconds,
        render_dpi=settings.translation_render_dpi,
        page_concurrency=settings.translation_page_concurrency,
    )
    async with async_session_factory() as session:
        job = await _load_job(session, UUID(job_id))
        if job is None or job.status in _TERMINAL_STATUSES:
            return
        if job.status not in PIPELINE_STAGES and job.status != "queued":
            await _fail_job(session, job, "INVALID_STATE", f"unexpected status {job.status}")
            return
        # LLM-backed stages: transcribing (scanned only), glossaring, translating,
        # verifying (LLM audit + proofread). rendering is deterministic and may
        # resume without a model.
        llm_backed = {"transcribing", "glossaring", "translating", "verifying"}
        remaining = PIPELINE_STAGES[
            (PIPELINE_STAGES.index(job.status) + 1)
            if job.status in PIPELINE_STAGES
            else 0 :
        ]
        if credential is None and any(stage in llm_backed for stage in remaining):
            await _fail_job(
                session, job, "MODEL_NOT_CONFIGURED", "未配置平台模型，无法执行翻译流水线"
            )
            return

        for stage in PIPELINE_STAGES:
            if job.cancel_requested:
                job.status = "cancelled"
                job.updated_at = datetime.now(UTC)
                await publish_job_event(
                    session,
                    job_id=job.id,
                    event_type="job",
                    data={"status": "cancelled"},
                )
                await session.commit()
                await _sync_bound_message(session, job)
                return
            in_stages = job.status in PIPELINE_STAGES
            current_index = PIPELINE_STAGES.index(job.status) if in_stages else -1
            stage_index = PIPELINE_STAGES.index(stage)
            if stage_index <= current_index:
                continue
            await _set_status(session, job, stage)
            try:
                await run_stage(session, job, stage, ctx)
            except StageUnavailable as error:
                await _fail_job(session, job, "PIPELINE_STAGE_PENDING", str(error))
                return
            except Exception as error:
                await _fail_job(session, job, "STAGE_ERROR", str(error))
                return
        # rendering stage sets the terminal status itself


@task_app.periodic(
    cron="*/5 * * * *",
    periodic_id="recover_translation_jobs",
    queue="maintenance",
)
@task_app.task(name="recover_translation_jobs", queue="maintenance")
async def recover_translation_jobs(timestamp: int) -> None:
    _ = timestamp
    cutoff = datetime.now(UTC) - _STALL_AFTER
    async with async_session_factory() as session:
        result = await session.execute(
            select(TranslationJob.id).where(
                TranslationJob.status.in_(PIPELINE_STAGES),
                TranslationJob.updated_at < cutoff,
            )
        )
        stalled = [row[0] for row in result.all()]
    for job_id in stalled:
        await enqueue_translation_job(job_id)
