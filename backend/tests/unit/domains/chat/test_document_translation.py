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
        text="翻译",
        skill_id="translate",
        params={"target_lang": "ja"},
    )


def test_translate_skill_without_explicit_target_does_not_guess() -> None:
    # target_lang 缺失时不臆造日文目标, 交给技能 SOP 收集参数。
    assert not dt.is_document_translation_request(
        text="处理一下",
        skill_id="translate",
        params=None,
    )
    # 但显式日文关键词仍然命中流水线。
    assert dt.is_document_translation_request(
        text="中译日",
        skill_id="translate",
        params=None,
    )


def test_translate_skill_with_non_japanese_target_does_not_trigger() -> None:
    assert not dt.is_document_translation_request(
        text="翻译",
        skill_id="translate",
        params={"target_lang": "English"},
    )


def test_explicit_params_override_japanese_keywords() -> None:
    # 本消息显式参数优先于关键词: 表单/调用方本轮声明 English 目标时,
    # 「中译日」字样不把任务错派到 zh→ja 流水线。
    assert not dt.is_document_translation_request(
        text="中译日",
        skill_id="translate",
        params={"target_lang": "English"},
        explicit_params={"target_lang": "English"},
    )
    # 非中文源同样不进入日文流水线。
    assert not dt.is_document_translation_request(
        text="中译日",
        skill_id=None,
        params={"source_lang": "English"},
        explicit_params={"source_lang": "English"},
    )
    # 中文/自动识别源放行。
    assert dt.is_document_translation_request(
        text="中译日",
        skill_id=None,
        params={"source_lang": "自动识别"},
    )


def test_fresh_japanese_keyword_beats_sticky_conversation_target() -> None:
    # 会话粘性 target_lang=English 是历史配置; 用户本轮新输入「中译日」
    # 是更新的显式信号, 应命中日文流水线而不是被旧配置否决。
    assert dt.is_document_translation_request(
        text="中译日",
        skill_id="translate",
        params={"target_lang": "English"},
        explicit_params={},
    )
    # 但本轮显式 params 里的非日文目标仍然否决。
    assert not dt.is_document_translation_request(
        text="中译日",
        skill_id="translate",
        params={"target_lang": "English"},
        explicit_params={"target_lang": "English"},
    )


def test_unsupported_direction_detection() -> None:
    # 文本显式非日文语向。
    for text, expected in (
        ("中译英", "中译英"),
        ("把这篇论文翻译成英文", "翻译成英文"),
        ("英译中一下", "英译中"),
        ("translate this paper to english", "to english"),
    ):
        target = dt.unsupported_document_translation_target(
            text=text, skill_id=None, params=None
        )
        assert target is not None and expected in target, (text, target)

    # 本轮显式 target_lang(翻译技能表单提交)。
    assert (
        dt.unsupported_document_translation_target(
            text="目标语言：English；文档类型：医学文献",
            skill_id="translate",
            params={"target_lang": "English"},
            explicit_params={"target_lang": "English"},
        )
        == "English"
    )

    # 粘性会话 target_lang + 泛化翻译措辞。
    assert (
        dt.unsupported_document_translation_target(
            text="翻译这篇论文",
            skill_id="translate",
            params={"target_lang": "English"},
        )
        == "English"
    )

    # 不支持方向的判定不得误伤: 日文方向、无翻译意图、非翻译技能。
    assert (
        dt.unsupported_document_translation_target(
            text="中译日",
            skill_id=None,
            params=None,
        )
        is None
    )
    assert (
        dt.unsupported_document_translation_target(
            text="这篇论文讲了什么",
            skill_id="translate",
            params={"target_lang": "English"},
        )
        is None
    )
    assert (
        dt.unsupported_document_translation_target(
            text="翻译这篇论文",
            skill_id="chat",
            params={"target_lang": "English"},
        )
        is None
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


def test_resolve_doc_type_canonical_and_sub_skill_fallback() -> None:
    # 规范枚举直通, 不再静默归 other
    assert dt.resolve_doc_type({"doc_type": "paper"}) == "paper"
    assert dt.resolve_doc_type({"doc_type": "textbook"}) == "textbook"
    assert dt.resolve_doc_type({"doc_type": "unknown-label"}) == "other"
    # 无 doc_type 参数时由绑定的翻译子技能给出确定性提示
    assert dt.resolve_doc_type({}, sub_skill_id="translate-medical") == "paper"
    assert dt.resolve_doc_type({}, sub_skill_id="translate-general") == "paper"
    assert dt.resolve_doc_type({}, sub_skill_id="chat") == "other"
    assert dt.resolve_doc_type({}, sub_skill_id=None) == "other"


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
