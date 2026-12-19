from fastapi import APIRouter, Request

from app.api.deps import SessionDep
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.auth.schemas import UserOut, UserProfileUpdateRequest
from app.domains.auth.service import update_user_profile
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=ApiEnvelope[UserOut], operation_id="getCurrentUser")
async def get_current_user_profile(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[UserOut]:
    return ApiEnvelope(
        data=UserOut.model_validate(current_user),
        request_id=get_request_id(request),
    )


@router.patch(
    "/me",
    response_model=ApiEnvelope[UserOut],
    operation_id="updateUserProfile",
)
async def update_current_user_profile(
    request: Request,
    payload: UserProfileUpdateRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[UserOut]:
    user = await update_user_profile(
        session,
        current_user,
        nickname=payload.nickname,
        avatar_url=payload.avatar_data,
    )
    await session.commit()
    return ApiEnvelope(
        data=UserOut.model_validate(user),
        request_id=get_request_id(request),
    )
