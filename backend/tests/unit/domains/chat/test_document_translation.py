"""Document-translation intent detection, dispatch payloads, and doc type."""

from app.domains.chat import document_translation as dt
from app.domains.chat.schemas.message import (
    MessageContent,
    message_content_to_text,
)


def test_keyword_detection_covers_common_phrases() -> None:
    for text in (
        "中译日",
        "帮我把这篇论文翻译成日文",
        "中日翻译一下这份文件",
        "和訳お願いします",
        "translate this to japanese",
        "chinese to japanese please",
    ):
        assert dt.is_document_translation_request(
            text=text, skill_id=None, params=None
        ), text


def test_non_translation_text_does_not_trigger() -> None:
    for text in (
        "这篇论文讲了什么",
        "帮我总结一下",
        "中译英这段话",
        "日译中翻译",
    ):
        assert not dt.is_document_translation_request(
            text=text, skill_id=None, params=None
        ), text


def test_translate_skill_bound_to_japanese_triggers() -> None:
    assert dt.is_document_translation_request(
        text="翻译",
        skill_id="translate",
        params={"target_lang": "日本語"},
    )
    assert dt.is_document_translation_request(
        text="处理一下",
        skill_id="translate",
        params=None,
    )


def test_translate_skill_with_non_japanese_target_does_not_trigger() -> None:
    assert not dt.is_document_translation_request(
        text="翻译",
        skill_id="translate",
        params={"target_lang": "English"},
    )


def test_other_skill_does_not_trigger_without_keyword() -> None:
    assert not dt.is_document_translation_request(
        text="翻译一下这个词",
        skill_id="chat",
        params=None,
    )


def test_resolve_doc_type_maps_skill_params() -> None:
    assert dt.resolve_doc_type({"doc_type": "医学文献"}) == "paper"
    assert dt.resolve_doc_type({"doc_type": "医学说明书"}) == "guideline"
    assert dt.resolve_doc_type({"doc_type": "病历"}) == "other"
    assert dt.resolve_doc_type({}) == "other"
    assert dt.resolve_doc_type(None) == "other"


def test_translation_jobs_content_shape() -> None:
    from uuid import uuid4

    from app.db.models.translation import TranslationJob

    job = TranslationJob()
    job.id = uuid4()
    job.file_id = uuid4()
    job.filename = "paper.pdf"
    job.status = "queued"
    content = dt.translation_jobs_content([job])
    assert content["type"] == "translation_jobs"
    jobs = content["result"]["jobs"]
    assert jobs[0]["jobId"] == str(job.id)
    assert jobs[0]["fileName"] == "paper.pdf"
    assert jobs[0]["status"] == "queued"


def test_translation_jobs_content_validates_as_message_content() -> None:
    from uuid import uuid4

    from pydantic import TypeAdapter

    validated = TypeAdapter(MessageContent).validate_python(
        {
            "type": "translation_jobs",
            "result": {
                "jobs": [
                    {
                        "jobId": str(uuid4()),
                        "fileId": str(uuid4()),
                        "fileName": "scan.pdf",
                        "status": "translating",
                        "artifactFileId": None,
                    }
                ]
            },
        }
    )
    assert validated.type == "translation_jobs"
    assert message_content_to_text(
        {
            "type": "translation_jobs",
            "result": {
                "jobs": [{"jobId": str(uuid4()), "fileName": "a.pdf", "status": "queued"}]
            },
        }
    ) == "[文档翻译任务] a.pdf"
