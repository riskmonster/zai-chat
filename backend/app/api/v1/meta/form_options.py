from fastapi import APIRouter, Request

from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.rag_document.form_options import resolve_form_options
from app.schemas.common import ApiEnvelope
from app.schemas.form_options import FormOptionsOut, FormOptionsRequest

router = APIRouter(prefix="/form-options", tags=["Meta"])


@router.post(
    "",
    response_model=ApiEnvelope[FormOptionsOut],
    operation_id="resolveFormOptions",
)
def resolve_options(
    request: Request,
    payload: FormOptionsRequest,
    current_user: CurrentUserDep,
) -> ApiEnvelope[FormOptionsOut]:
    _ = current_user
    try:
        options = resolve_form_options(payload.source, payload.selections)
    except KeyError as error:
        raise ApiError(
            400,
            "UNKNOWN_OPTIONS_SOURCE",
            "未知的选项来源",
        ) from error
    return ApiEnvelope(
        data=FormOptionsOut(options=options),
        request_id=get_request_id(request),
    )
