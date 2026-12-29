from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.capabilities.prompts import (
    SkillManifest,
    SkillSubSkill,
    list_skill_manifests,
)
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.chat.generation.sop import resolve_entry_form
from app.domains.chat.schemas.message import FormResult
from app.schemas.common import ApiEnvelope
from app.schemas.skill import (
    SkillListOut,
    SkillOut,
    SkillSubSkillOut,
    tour_steps_to_out,
)

router = APIRouter(prefix="/skills", tags=["Skills"])


def _to_sub_skill_out(item: SkillSubSkill) -> SkillSubSkillOut:
    ui = item.ui
    return SkillSubSkillOut(
        id=item.sub_skill_id,
        name=item.name,
        description=item.description,
        placeholder=ui.placeholder if ui is not None else "",
        suggestions=list(ui.suggestions) if ui is not None else [],
        follow_up_suggestions=(
            list(ui.follow_up_suggestions) if ui is not None else []
        ),
        tour_steps=tour_steps_to_out(ui.tour_steps) if ui is not None else [],
    )


def _to_skill_out(manifest: SkillManifest) -> SkillOut:
    ui = manifest.ui
    return SkillOut(
        id=manifest.skill_id,
        name=manifest.name,
        # UI copy wins when declared; otherwise fall back to the manifest
        # description so the field is never empty for visible skills.
        description=ui.description or manifest.description,
        short_label=ui.short_label,
        placeholder=ui.placeholder,
        suggestions=list(ui.suggestions),
        follow_up_suggestions=list(ui.follow_up_suggestions),
        params_schema=dict(manifest.params_schema),
        sub_skills=[_to_sub_skill_out(item) for item in manifest.sub_skills.values()],
        tour_steps=tour_steps_to_out(ui.tour_steps),
    )


def _manifest_by_id(skill_id: str) -> SkillManifest | None:
    return next(
        (m for m in list_skill_manifests() if m.skill_id == skill_id),
        None,
    )


def _visible_manifests() -> list[SkillManifest]:
    visible = [m for m in list_skill_manifests() if m.ui.visible]
    return sorted(visible, key=lambda m: (m.ui.order, m.skill_id))


@router.get("", response_model=ApiEnvelope[SkillListOut], operation_id="listSkills")
def list_skills(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[SkillListOut]:
    _ = current_user
    return ApiEnvelope(
        data=SkillListOut(items=[_to_skill_out(item) for item in _visible_manifests()]),
        request_id=get_request_id(request),
    )


@router.get(
    "/{skill_id}/entry-form",
    response_model=ApiEnvelope[FormResult | None],
    operation_id="getSkillEntryForm",
)
def get_skill_entry_form(
    skill_id: str,
    request: Request,
    current_user: CurrentUserDep,
    sub_skill_id: Annotated[str | None, Query(alias="subSkillId")] = None,
) -> ApiEnvelope[FormResult | None]:
    _ = current_user
    manifest = _manifest_by_id(skill_id)
    form = resolve_entry_form(manifest, sub_skill_id)
    return ApiEnvelope(data=form, request_id=get_request_id(request))
