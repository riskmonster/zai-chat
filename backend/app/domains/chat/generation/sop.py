"""Skill SOP evaluation: deterministic collect steps before the LLM stage.

Each skill prompt node may declare an ordered ``sop`` list in ``skill.yaml``.
``collect`` steps carry a ``when`` condition compiled with the same AST
operators as ``config/tools/rules.yaml`` and evaluated against the run's
question plus merged skill params. The first matching collect step yields a
``FormResult`` that the executor persists directly as a form envelope — no
LLM call, no prompt-level instruction required.
"""

from collections.abc import Mapping

from app.capabilities.prompts.manifest import SkillManifest, SopStep
from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.runtime.rules import (
    Condition,
    RouteConfigError,
    compile_condition,
)
from app.domains.chat.schemas.message import (
    FormField,
    FormMessageContent,
    FormResult,
    dump_message_content,
)
from app.domains.rag_document.form_options import FORM_OPTIONS_RESOLVERS

_condition_cache: dict[tuple[str, str], Condition] = {}


def _resolve_form_options(
    form: FormResult, params: Mapping[str, object]
) -> FormResult | None:
    """Materialize ``options_from`` fields; ``None`` skips the step.

    Static ``options`` are kept as leading entries (escape hatches such as
    "综合检索" stay selectable). A required ``select`` that resolves to zero
    options makes the step unreachable for this run — e.g. a discipline with
    no corpus in the chosen language — so the scan continues instead of
    emitting a form the user cannot submit.

    ``cascade`` fields are emitted unresolved: their levels' ``options_from``
    depend on ancestor picks made inside the picker, so the client resolves
    them lazily through ``POST /api/v1/form-options``.
    """
    fields: list[FormField] = []
    for field in form.fields:
        if field.type == "cascade":
            for level in field.levels or []:
                if (
                    level.options_from is not None
                    and level.options_from not in FORM_OPTIONS_RESOLVERS
                ):
                    raise RouteConfigError(
                        f"unknown form options_from source {level.options_from!r}"
                    )
            fields.append(field)
            continue
        source = field.options_from
        if source is None:
            fields.append(field)
            continue
        resolver = FORM_OPTIONS_RESOLVERS.get(source)
        if resolver is None:
            raise RouteConfigError(f"unknown form options_from source {source!r}")
        options = list(
            dict.fromkeys([*(field.options or []), *resolver(params)])
        )
        if field.type == "select" and field.required and not options:
            return None
        fields.append(field.model_copy(update={"options": options or None}))
    return form.model_copy(update={"fields": fields})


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
        if not _compiled_condition(manifest, step).matches(ctx):
            continue
        form = _resolve_form_options(step.form, ctx.params)
        if form is not None:
            return form
    return None


def form_message_content(form: FormResult) -> dict[str, object]:
    """Serialize a collect form into the persisted message envelope."""
    return dump_message_content(FormMessageContent(result=form))


def resolve_entry_form(
    manifest: SkillManifest | None,
    sub_skill_id: str | None,
) -> FormResult | None:
    """Return the skill entry collect form declared via ``entry_step``.

    The step's ``when`` clause is intentionally not evaluated: the entry
    surface has no question text, and the declaration itself is the contract
    that this form collects params before the first message. Option sources
    are materialized against empty params — the same treatment flat ``select``
    fields get at emit time; cascade levels stay lazy for the client.
    """
    if manifest is None:
        return None
    step_id = manifest.entry_step_for_prompt(sub_skill_id)
    if step_id is None:
        return None
    for step in manifest.sop_for_prompt(sub_skill_id):
        if step.id == step_id and step.form is not None:
            return _resolve_form_options(step.form, {})
    return None


__all__ = [
    "RouteConfigError",
    "collect_form_for_run",
    "form_message_content",
    "resolve_entry_form",
]
