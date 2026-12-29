"""Unit tests for skill SOP collect-step evaluation."""

from pathlib import Path
from uuid import uuid4

import pytest

from app.capabilities.prompts.manifest import SkillManifest, SopStep
from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.runtime.rules import RouteConfigError
from app.domains.chat.generation.sop import (
    collect_form_for_run,
    form_message_content,
    resolve_entry_form,
)
from app.domains.chat.schemas.message import FormMessageContent, FormResult
from app.domains.rag_document.catalog import CatalogDiscipline, DocumentSpec


def _form() -> FormResult:
    return FormResult.model_validate(
        {
            "title": "出行信息",
            "submit_label": "开始",
            "fields": [
                {"key": "destination", "label": "目的地", "type": "text", "required": True},
                {"key": "budget", "label": "预算", "type": "select", "options": ["低", "高"]},
            ],
        }
    )


def _collect_step(
    step_id: str = "collect-x",
    title: str = "出行信息",
    when: dict[str, object] | None = None,
) -> SopStep:
    form = _form().model_copy(update={"title": title})
    return SopStep.model_validate(
        {
            "id": step_id,
            "kind": "collect",
            "when": when if when is not None else {"param_exists": "never"},
            "form": form.model_dump(mode="json", by_alias=True),
        }
    )


def _manifest(
    steps: tuple[SopStep, ...],
    sub_steps: tuple[SopStep, ...] | None = None,
    entry_steps: dict[str, str] | None = None,
) -> SkillManifest:
    prompt_sops: dict[str, tuple[SopStep, ...]] = {"main": steps}
    if sub_steps is not None:
        prompt_sops["sub-a"] = sub_steps
    return SkillManifest(
        skill_id="demo",
        version="1.0.0",
        name="demo",
        description="",
        manifest_digest="d" * 64,
        allowed_tools=(),
        permissions=(),
        output_types=(),
        params_schema={},
        sub_skills={},
        prompt_tools={},
        prompt_sops=prompt_sops,
        prompt_entry_steps=entry_steps or {},
        prompt_body="body",
    )


def _ctx(question: str, params: dict[str, object], sub: str | None = None) -> ToolContext:
    return ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question=question,
        skill_id="demo",
        sub_skill_id=sub,
        params=params,
        request_id="req",
    )


def test_collect_fires_when_condition_matches() -> None:
    step = _collect_step(
        when={"all": [{"keyword_any": ["规划"]}, {"not": {"param_exists": "destination"}}]}
    )
    manifest = _manifest((step, SopStep(id="answer", kind="answer")))
    form = collect_form_for_run(manifest, None, _ctx("帮我规划行程", {}))
    assert form is not None
    assert form.title == "出行信息"
    assert [f.key for f in form.fields] == ["destination", "budget"]


def test_collect_skipped_when_param_present() -> None:
    step = _collect_step(when={"not": {"param_exists": "destination"}})
    manifest = _manifest((step,))
    assert collect_form_for_run(manifest, None, _ctx("规划", {"destination": "成都"})) is None


def test_collect_gated_by_keyword() -> None:
    step = _collect_step(
        when={"all": [{"keyword_any": ["规划"]}, {"not": {"param_exists": "destination"}}]}
    )
    manifest = _manifest((step,))
    assert collect_form_for_run(manifest, None, _ctx("签证怎么办", {})) is None


def test_first_matching_collect_wins() -> None:
    first = _collect_step(
        "collect-a", "表单A", when={"keyword_any": ["规划"]}
    )
    second = _collect_step(
        "collect-b", "表单B", when={"keyword_any": ["攻略"]}
    )
    manifest = _manifest((first, second))
    form = collect_form_for_run(manifest, None, _ctx("规划攻略", {}))
    assert form is not None
    assert form.title == "表单A"


def test_sub_sop_overrides_main() -> None:
    main_step = _collect_step("collect-main", when={"keyword_any": ["规划"]})
    sub_step = _collect_step("collect-sub", when={"keyword_any": ["自驾"]})
    manifest = _manifest((main_step,), sub_steps=(sub_step,))
    assert collect_form_for_run(manifest, "sub-a", _ctx("规划", {})) is None
    assert collect_form_for_run(manifest, "sub-a", _ctx("自驾游", {})) is not None
    # unknown sub falls back to main sop
    assert collect_form_for_run(manifest, "other", _ctx("规划", {})) is not None


def test_no_manifest_or_no_sop_returns_none() -> None:
    assert collect_form_for_run(None, None, _ctx("规划", {})) is None
    assert collect_form_for_run(_manifest(()), None, _ctx("规划", {})) is None


def test_form_message_content_envelope_shape() -> None:
    content = form_message_content(_form())
    parsed = FormMessageContent.model_validate(content)
    assert parsed.type == "form"
    assert parsed.result.submit_label == "开始"
    assert parsed.result.fields[0].key == "destination"


def _options_form() -> FormResult:
    return FormResult.model_validate(
        {
            "fields": [
                {
                    "key": "discipline",
                    "label": "学科",
                    "type": "select",
                    "required": True,
                    "options_from": "corpus.disciplines",
                },
                {
                    "key": "document",
                    "label": "文献",
                    "type": "select",
                    "required": True,
                    "options": ["综合检索"],
                    "options_from": "corpus.documents",
                },
            ],
        }
    )


def _options_step(when: dict[str, object], step_id: str = "collect-opts") -> SopStep:
    return SopStep.model_validate(
        {
            "id": step_id,
            "kind": "collect",
            "when": when,
            "form": _options_form().model_dump(mode="json", by_alias=True),
        }
    )


def _catalog_spec() -> tuple[CatalogDiscipline, ...]:
    spec = DocumentSpec(
        corpus_path="zh/内科学/textbook/a.pdf",
        abs_path=Path("/nonexistent/a.pdf"),
        discipline="内科学",
        lang="zh",
        kind="textbook",
        book_title="内科学教材",
    )
    return (CatalogDiscipline(name="内科学", items=(spec,)),)


def test_options_from_materializes_dynamic_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.domains.rag_document.form_options as form_options

    monkeypatch.setattr(form_options.catalog, "corpus_catalog", _catalog_spec)
    manifest = _manifest((_options_step({"param_exists": "lang"}),))
    form = collect_form_for_run(
        manifest, None, _ctx("q", {"lang": "中文", "discipline": "内科学"})
    )
    assert form is not None
    assert form.fields[0].options == ["内科学"]
    # static escape option stays first, dynamic document options follow
    assert form.fields[1].options == ["综合检索", "内科学教材（教材）"]


def test_options_from_unknown_source_raises() -> None:
    step = SopStep.model_validate(
        {
            "id": "collect-bogus",
            "kind": "collect",
            "when": {"param_exists": "lang"},
            "form": {
                "fields": [
                    {
                        "key": "x",
                        "label": "x",
                        "type": "select",
                        "options_from": "bogus.source",
                    }
                ]
            },
        }
    )
    manifest = _manifest((step,))
    with pytest.raises(RouteConfigError, match="unknown form options_from"):
        collect_form_for_run(manifest, None, _ctx("q", {"lang": "中文"}))


def test_required_select_with_no_options_skips_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # corpus.disciplines resolves empty when no catalog groups exist -> the
    # required select cannot be submitted, so the scan must continue.
    import app.domains.rag_document.form_options as form_options

    monkeypatch.setattr(form_options.catalog, "corpus_catalog", lambda: ())
    manifest = _manifest((_options_step({"param_exists": "lang"}),))
    assert collect_form_for_run(manifest, None, _ctx("q", {"lang": "中文"})) is None


def test_resolve_entry_form_ignores_when_and_materializes_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The entry surface returns the declared collect form without evaluating
    ``when`` (no question exists yet); flat ``options_from`` is materialized
    against empty params."""
    import app.domains.rag_document.form_options as form_options

    monkeypatch.setattr(form_options.catalog, "corpus_catalog", _catalog_spec)
    step = _options_step({"keyword_any": ["永不命中"]}, step_id="collect-entry")
    manifest = _manifest((step,), entry_steps={"main": "collect-entry"})
    form = resolve_entry_form(manifest, None)
    assert form is not None
    assert form.fields[0].options == ["内科学"]
    # undeclared entry surfaces resolve to None
    assert resolve_entry_form(_manifest((step,)), None) is None
    assert resolve_entry_form(None, None) is None
    # unknown sub falls back to main's entry step
    assert resolve_entry_form(manifest, "unknown-sub") is not None


def test_resolve_entry_form_falls_back_to_main_for_sub() -> None:
    step = _collect_step("collect-entry")
    sub_step = _collect_step("collect-sub", title="子表单")
    # catalog merges main steps before a sub node's own steps, so the sub's
    # resolved SOP contains both — the main entry step stays reachable.
    manifest = _manifest(
        (step,),
        sub_steps=(step, sub_step),
        entry_steps={"main": "collect-entry"},
    )
    form = resolve_entry_form(manifest, "sub-a")
    assert form is not None
    assert form.title == "出行信息"


def _cascade_step() -> SopStep:
    return SopStep.model_validate(
        {
            "id": "collect-scope",
            "kind": "collect",
            "when": {"param_exists": "lang"},
            "form": {
                "fields": [
                    {
                        "key": "scope",
                        "label": "范围",
                        "type": "cascade",
                        "required": True,
                        "levels": [
                            {
                                "key": "lang",
                                "label": "语言",
                                "options": ["中文", "日本語"],
                            },
                            {
                                "key": "discipline",
                                "label": "学科",
                                "options_from": "corpus.disciplines",
                            },
                            {
                                "key": "document",
                                "label": "文献",
                                "options": ["综合检索（不限定单一文献）"],
                                "options_from": "corpus.documents",
                            },
                        ],
                    },
                    {
                        "key": "depth",
                        "label": "深度",
                        "type": "select",
                        "options": ["简明速览"],
                    },
                ]
            },
        }
    )


def test_cascade_field_emitted_unresolved() -> None:
    """Cascade levels keep their ``options_from`` sources: the client
    resolves each level lazily through ``POST /api/v1/form-options``."""
    manifest = _manifest((_cascade_step(),))
    form = collect_form_for_run(manifest, None, _ctx("q", {"lang": "中文"}))
    assert form is not None
    cascade = form.fields[0]
    assert cascade.type == "cascade"
    levels = cascade.levels or []
    assert levels[1].options_from == "corpus.disciplines"
    assert levels[1].options is None
    assert levels[2].options == ["综合检索（不限定单一文献）"]


def test_cascade_unknown_level_source_raises() -> None:
    step = SopStep.model_validate(
        {
            "id": "collect-bad",
            "kind": "collect",
            "when": {"param_exists": "lang"},
            "form": {
                "fields": [
                    {
                        "key": "scope",
                        "label": "范围",
                        "type": "cascade",
                        "levels": [
                            {"key": "a", "label": "a", "options": ["x"]},
                            {
                                "key": "b",
                                "label": "b",
                                "options_from": "bogus.source",
                            },
                        ],
                    }
                ]
            },
        }
    )
    manifest = _manifest((step,))
    with pytest.raises(RouteConfigError, match="unknown form options_from"):
        collect_form_for_run(manifest, None, _ctx("q", {"lang": "中文"}))
