from fastapi import APIRouter, Request

from app.api.deps import CurrentUserDep
from app.capabilities.prompts import SkillManifest, SkillSubSkill, list_skill_manifests
from app.core.request_context import get_request_id
from app.schemas.common import ApiEnvelope
from app.schemas.skill import SkillListOut, SkillOut, SkillSubSkillOut

router = APIRouter(prefix="/skills", tags=["Skills"])


def _to_sub_skill_out(item: SkillSubSkill) -> SkillSubSkillOut:
    return SkillSubSkillOut(id=item.sub_skill_id, name=item.name, description=item.description)


def _to_skill_out(manifest: SkillManifest) -> SkillOut:
    return SkillOut(
        id=manifest.skill_id,
        name=manifest.name,
        description=manifest.description,
        params_schema=dict(manifest.params_schema),
        sub_skills=[_to_sub_skill_out(item) for item in manifest.sub_skills.values()],
    )


@router.get("", response_model=ApiEnvelope[SkillListOut])
def list_skills(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[SkillListOut]:
    _ = current_user
    return ApiEnvelope(
        data=SkillListOut(items=[_to_skill_out(item) for item in list_skill_manifests()]),
        request_id=get_request_id(request),
    )
