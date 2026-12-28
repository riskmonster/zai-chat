from fastapi import APIRouter, Request

from app.capabilities.prompts import (
    SkillManifest,
    SkillSubSkill,
    list_skill_manifests,
)
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.schemas.common import ApiEnvelope
from app.schemas.skill import (
    SkillListOut,
    SkillOut,
    SkillSubSkillOut,
    greeting_to_out,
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
        greeting=greeting_to_out(ui.greeting) if ui is not None else None,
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
        greeting=greeting_to_out(ui.greeting),
        tour_steps=tour_steps_to_out(ui.tour_steps),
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
