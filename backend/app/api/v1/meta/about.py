from fastapi import APIRouter, Request

from app.capabilities.prompts import get_skill_manifest
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.schemas.about import AboutOut
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/about", tags=["About"])

ABOUT_SKILL_ID = "about"


@router.get("", response_model=ApiEnvelope[AboutOut], operation_id="getAbout")
def get_about(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[AboutOut]:
    _ = current_user
    manifest = get_skill_manifest(ABOUT_SKILL_ID)
    if manifest is None:
        raise ApiError(500, "ABOUT_UNAVAILABLE", "关于信息暂不可用")
    return ApiEnvelope(
        data=AboutOut(
            name=manifest.name,
            version=manifest.version,
            description=manifest.description,
            content=manifest.prompt_body,
        ),
        request_id=get_request_id(request),
    )
