"""Unit tests for skill SOP collect-step evaluation."""

from uuid import uuid4

from app.capabilities.prompts.manifest import SkillManifest, SopStep
from app.capabilities.tools.base import ToolContext
from app.domains.chat.generation.sop import (
    collect_form_for_run,
    form_message_content,
)
from app.domains.chat.schemas.message import FormMessageContent, FormResult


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
