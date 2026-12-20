"""Translation pipeline stage dispatch."""

import asyncio
from typing import Any, cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.llm import LlmError, UserLlmCredential
from app.db.models.translation import TranslationJob, TranslationPage
from app.domains.translation import jobs


def _job(status: str = "queued") -> TranslationJob:
    job = TranslationJob(
        id=uuid4(),
        user_id=uuid4(),
        filename="a.pdf",
        file_sha256="0" * 64,
        source_path="data/translations/x/source.pdf",
        page_count=1,
        request_id="req-test",
    )
    job.status = status
    return job


def _ctx() -> jobs.PipelineContext:
    return jobs.PipelineContext(
        credential=None,
        max_tokens=4096,
        timeout_seconds=60.0,
        render_dpi=150,
    )


async def test_unimplemented_stages_raise_unavailable() -> None:
    session = cast(AsyncSession, object())
    job = _job()
    ctx = _ctx()
    with pytest.raises(jobs.StageUnavailable):
        await jobs.run_stage(session, job, "nonexistent", ctx)


def test_stage_order_covers_full_pipeline() -> None:
    assert jobs.PIPELINE_STAGES == (
        "scanning",
        "transcribing",
        "glossaring",
        "translating",
        "verifying",
        "rendering",
    )


def _blocks(*texts: str) -> list[dict[str, object]]:
    return [{"type": "para", "text": text} for text in texts]


def _page() -> TranslationPage:
    page = TranslationPage(job_id=uuid4(), page_no=1)
    page.source_blocks = _blocks("患者每日服用 500 mg 二甲双胍 [1]", "血糖控制良好")
    page.translated_blocks = _blocks(
        "患者は毎日 500 mg のメトホルミンを服用する [1]", "血糖コントロールは良好。"
    )
    return page


def test_deterministic_issues_maps_report_fields() -> None:
    report: dict[str, Any] = {
        "missing_numbers": ["500"],
        "missing_refs": ["[1]"],
        "translated_blocks": 0,
        "coverage_ratio": 4.0,
        "flagged_terms": ["二甲双胍"],
    }
    kinds = {issue["kind"] for issue in jobs.deterministic_issues(report)}
    assert kinds == {"omission", "semantics", "terminology"}
    assert all(issue["severity"] == "error" for issue in jobs.deterministic_issues(report))


def test_deterministic_issues_empty_on_clean_report() -> None:
    report: dict[str, Any] = {
        "missing_numbers": [],
        "missing_refs": [],
        "translated_blocks": 2,
        "coverage_ratio": 1.0,
        "flagged_terms": [],
    }
    assert jobs.deterministic_issues(report) == []


async def test_audit_proofread_clean_page_no_rounds(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {"issues": []}

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise AssertionError("proofread must not run on a clean page")

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    report, audit, rounds = await jobs.audit_and_proofread_page(
        _page(), credential, _ctx(), []
    )
    assert rounds == 0
    assert report["ok"] is True or not report["hard_fail"]
    assert audit == {"issues": []}


async def test_audit_proofread_fixes_deterministic_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    page.translated_blocks = _blocks(
        "患者は毎日 メトホルミンを服用する",  # missing 500 mg and [1]
        "血糖コントロールは良好。",
    )
    audit_calls = 0
    proofread_calls = 0

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        nonlocal audit_calls
        audit_calls += 1
        return {"issues": []}

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        nonlocal proofread_calls
        proofread_calls += 1
        return [
            {"type": "para", "text": "患者は毎日 500 mg のメトホルミンを服用する [1]。"},
            {"type": "para", "text": "血糖コントロールは良好。"},
        ]

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), []
    )
    assert proofread_calls == 1
    assert rounds == 1
    assert report["hard_fail"] is False


async def test_audit_proofread_stops_after_max_rounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    page.translated_blocks = _blocks("译文丢失所有数字", "译文丢失所有数字")

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {
            "issues": [
                {
                    "index": 0,
                    "severity": "error",
                    "kind": "semantics",
                    "detail": "语义缺失",
                }
            ]
        }

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return [{"type": "para", "text": "仍然错误的译文"}] * 2

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    _report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), []
    )
    assert rounds == jobs.AUDIT_MAX_ROUNDS


async def test_audit_proofread_keeps_translation_on_proofread_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    original = page.translated_blocks

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {
            "issues": [
                {
                    "index": 0,
                    "severity": "error",
                    "kind": "grammar",
                    "detail": "语法错误",
                }
            ]
        }

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise RuntimeError("llm down")

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    _report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), []
    )
    assert rounds == 0
    assert page.translated_blocks == original


async def test_audit_proofread_retries_retryable_llm_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    page.translated_blocks = _blocks("译文丢失所有数字", "译文丢失所有数字")
    proofread_calls = 0

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {"issues": []}

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        nonlocal proofread_calls
        proofread_calls += 1
        if proofread_calls == 1:
            raise LlmError(code="TIMEOUT", message="transient", retryable=True)
        return [
            {"type": "para", "text": "患者は毎日 500 mg のメトホルミンを服用する [1]。"},
            {"type": "para", "text": "血糖コントロールは良好。"},
        ]

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), []
    )
    # retryable 错误内联重试一次成功 → 消耗 1 个门禁轮次而非放弃
    assert proofread_calls == 2
    assert rounds == 1
    assert report["hard_fail"] is False


async def test_audit_proofread_non_retryable_llm_error_keeps_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    original = page.translated_blocks

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {
            "issues": [
                {
                    "index": 0,
                    "severity": "error",
                    "kind": "grammar",
                    "detail": "语法错误",
                }
            ]
        }

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise LlmError(code="AUTH", message="bad key", retryable=False)

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    _report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), []
    )
    assert rounds == 0
    assert page.translated_blocks == original


async def test_audit_proofread_ja_normalizes_and_checks_dates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    page.translated_blocks = [
        {"type": "para", "text": "令和元年1月に 500 mg のメトホルミンを服用した [1]​。"},
        {"type": "para", "text": "血糖コントロールは良好。"},
    ]
    proofread_calls = 0
    seen_issues: list[Any] = []
    seen_translated: list[Any] = []

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {"issues": []}

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        nonlocal proofread_calls
        proofread_calls += 1
        seen_translated.append(args[1])
        seen_issues.append(args[2])
        return [
            {"type": "para", "text": "令和元年5月に 500 mg のメトホルミンを服用した [1]。"},
            {"type": "para", "text": "血糖コントロールは良好。"},
        ]

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), [], "ja"
    )
    # 规范化先行: 零宽字符在进入校验前已被剥离
    assert "​" not in seen_translated[0][0]["text"]
    # 令和元年1月不存在 → error 级 ja issue 驱动了一轮校对
    assert proofread_calls == 1
    assert rounds == 1
    assert any(issue["kind"] == "date" for issue in seen_issues[0])
    assert report["ja_issues"] == []


async def test_audit_proofread_non_ja_skips_japanese_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = _page()
    page.source_blocks = [{"type": "para", "text": "血糖は良好である"}]
    page.translated_blocks = [
        {"type": "para", "text": "平成32年は血糖が良好である。"},
    ]

    async def fake_audit(*args: Any, **kwargs: Any) -> dict[str, Any]:
        return {"issues": []}

    async def fake_proofread(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        raise AssertionError("proofread must not run for non-ja target")

    monkeypatch.setattr(jobs, "audit_page_blocks", fake_audit)
    monkeypatch.setattr(jobs, "proofread_page_blocks", fake_proofread)
    credential = cast(UserLlmCredential, object())
    report, _audit, rounds = await jobs.audit_and_proofread_page(
        page, credential, _ctx(), [], "zh"
    )
    assert rounds == 0
    assert "ja_issues" not in report


async def test_rendering_stage_includes_only_succeeded_pages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    succeeded = _page()
    succeeded.page_no = 1
    succeeded.status = "succeeded"
    reviewed = _page()
    reviewed.page_no = 2
    reviewed.status = "needs_review"
    failed = _page()
    failed.page_no = 3
    failed.status = "failed"
    pages = [succeeded, reviewed, failed]
    job = _job("verifying")
    written: dict[str, bytes] = {}

    class _Session:
        async def commit(self) -> None:
            return None

    async def fake_load_pages(session: Any, job_id: Any) -> list[TranslationPage]:
        return pages

    def fake_render(items: list[tuple[int, list[dict[str, object]]]]) -> bytes:
        assert [page_no for page_no, _blocks in items] == [1]
        return b"docx-bytes"

    def fake_write_artifact(relative_path: str, data: bytes) -> None:
        written[relative_path] = data

    async def fake_publish(
        session: Any, *, job_id: Any, event_type: str, data: Any = None
    ) -> None:
        return None

    async def fake_finalize(session: Any, job: Any) -> None:
        return None

    monkeypatch.setattr(jobs, "_load_pages", fake_load_pages)
    monkeypatch.setattr(jobs.rendering, "render_translated_docx", fake_render)
    monkeypatch.setattr(jobs, "_write_artifact", fake_write_artifact)
    monkeypatch.setattr(jobs, "publish_job_event", fake_publish)
    monkeypatch.setattr(jobs, "_register_artifact_file", fake_finalize)
    monkeypatch.setattr(jobs, "_sync_bound_message", fake_finalize)

    await jobs.run_rendering_stage(cast(AsyncSession, _Session()), job, _ctx())

    assert written == {f"{job.id}/result.docx": b"docx-bytes"}
    assert job.artifact_path == f"{job.id}/result.docx"
    assert job.status == "partial"
    assert job.counters is not None
    assert job.counters["pages"] == {
        "succeeded": 1,
        "needs_review": 1,
        "failed": 1,
        "pending": 0,
    }


def test_page_event_data_inlines_translated_blocks() -> None:
    page = _page()
    page.status = "verifying"
    data = jobs.page_event_data(page)
    assert data["pageNo"] == 1
    assert data["status"] == "verifying"
    assert data["translatedBlocks"] == page.translated_blocks
    assert data["charCount"] == sum(
        len(str(block.get("text") or "")) for block in page.translated_blocks or []
    )

    page.translated_blocks = None
    data = jobs.page_event_data(page)
    assert "translatedBlocks" not in data
    assert "charCount" not in data


def test_context_tails_skips_pages_without_source() -> None:
    p1 = _page()
    p1.page_no = 1
    p2 = _page()
    p2.page_no = 2
    p2.source_blocks = None
    p3 = _page()
    p3.page_no = 3
    p3.source_blocks = _blocks("第三页源文")
    tails = jobs.context_tails([p1, p2, p3])
    assert tails[1] == ""
    # 第 2 页无源文不更新 tail: 第 3 页仍承接第 1 页末尾
    assert tails[3].endswith("血糖控制良好")


async def test_run_page_workers_bounds_concurrency() -> None:
    in_flight = 0
    max_in_flight = 0

    async def work(page_id: Any, item: int) -> None:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1

    items = [(uuid4(), index) for index in range(12)]
    await jobs.run_page_workers(items, work, 3)
    assert max_in_flight <= 3
    assert max_in_flight > 1
