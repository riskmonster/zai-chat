"""Skill SOP evaluation: deterministic collect steps before the LLM stage.

Each skill prompt node may declare an ordered ``sop`` list in ``skill.yaml``.
``collect`` steps carry a ``when`` condition compiled with the same AST
operators as ``config/tools/rules.yaml`` and evaluated against the run's
question plus merged skill params. The first matching collect step yields a
``FormResult`` that the executor persists directly as a form envelope — no
LLM call, no prompt-level instruction required.
"""

from app.capabilities.prompts.manifest import SkillManifest, SopStep
from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.runtime.rules import (
    Condition,
    RouteConfigError,
    compile_condition,
)
from app.domains.chat.schemas.message import FormMessageContent, FormResult

_condition_cache: dict[tuple[str, str], Condition] = {}


def _compiled_condition(manifest: SkillManifest, step: SopStep) -> Condition:
    """Compile a step's ``when`` AST, cached per manifest digest + step id."""
    key = (manifest.manifest_digest, step.id)
    cached = _condition_cache.get(key)
    if cached is not None:
        return cached
    if step.when is None:
        raise RouteConfigError(
            f"skill:{manifest.skill_id}:sop:{step.id}: collect step missing 'when'"
        )
    condition = compile_condition(
        step.when,
        source=f"skill:{manifest.skill_id}:sop:{step.id}.when",
    )
    if len(_condition_cache) > 512:
        _condition_cache.clear()
    _condition_cache[key] = condition
    return condition


def collect_form_for_run(
    manifest: SkillManifest | None,
    sub_skill_id: str | None,
    ctx: ToolContext,
) -> FormResult | None:
    """Return the first matching collect form, or ``None`` to proceed to tools/LLM.

    Steps are evaluated in declaration order; ``answer`` steps are terminal
    markers and simply end the scan (later collect steps would be unreachable
    anyway, but the explicit kind keeps the AST self-describing).
    """
    if manifest is None:
        return None
    for step in manifest.sop_for_prompt(sub_skill_id):
        if step.kind != "collect":
            break
        if step.when is None or step.form is None:
            continue
        if _compiled_condition(manifest, step).matches(ctx):
            return step.form
    return None


def form_message_content(form: FormResult) -> dict[str, object]:
    """Serialize a collect form into the persisted message envelope."""
    content = FormMessageContent(result=form)
    return content.model_dump(mode="json", by_alias=True)


__all__ = [
    "RouteConfigError",
    "collect_form_for_run",
    "form_message_content",
]
