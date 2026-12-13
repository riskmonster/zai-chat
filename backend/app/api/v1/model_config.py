from typing import Literal, cast

from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUserDep, SessionDep
from app.core.request_context import get_request_id
from app.db.models.user_model_config import UserModelConfig
from app.repositories.model_configs import get_model_config
from app.schemas.common import ApiEnvelope
from app.schemas.model_config import (
    LlmProviderListOut,
    LlmProviderOut,
    ModelConfigOut,
    UpsertModelConfigRequest,
    VerifyModelConfigOut,
)
from app.services.llm import list_provider_specs, platform_credential_available
from app.services.llm.providers import LlmProviderSpec
from app.services.model_config import (
    check_verify_rate_limit,
    remove_model_config,
    save_model_config,
    verify_saved_model_config,
)

router = APIRouter(tags=["ModelConfig"])


def _to_provider_out(spec: LlmProviderSpec) -> LlmProviderOut:
    return LlmProviderOut(
        provider=spec.provider_id,
        name=spec.name,
        default_base_url=spec.default_base_url,
        default_model=spec.default_model,
        requires_base_url=spec.requires_base_url,
        managed_key_available=spec.managed_key and platform_credential_available(),
        docs_url=spec.docs_url,
    )


def _to_config_out(config: UserModelConfig) -> ModelConfigOut:
    return ModelConfigOut(
        provider=config.provider,
        model=config.model,
        api_base=config.api_base,
        key_hint=config.key_hint,
        key_source=cast("Literal['user', 'platform']", config.key_source),
        has_api_key=config.key_source == "user",
        is_enabled=config.is_enabled,
    )


@router.get("/llm/providers", response_model=ApiEnvelope[LlmProviderListOut])
async def list_llm_providers(
    request: Request,
    current_user: CurrentUserDep,
) -> ApiEnvelope[LlmProviderListOut]:
    _ = current_user
    return ApiEnvelope(
        data=LlmProviderListOut(
            items=[_to_provider_out(spec) for spec in list_provider_specs()],
        ),
        request_id=get_request_id(request),
    )


@router.get("/me/model-config", response_model=ApiEnvelope[ModelConfigOut | None])
async def get_my_model_config(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[ModelConfigOut | None]:
    config = await get_model_config(session, user_id=current_user.id)
    return ApiEnvelope(
        data=_to_config_out(config) if config is not None else None,
        request_id=get_request_id(request),
    )


@router.put("/me/model-config", response_model=ApiEnvelope[ModelConfigOut])
async def put_my_model_config(
    request: Request,
    payload: UpsertModelConfigRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[ModelConfigOut]:
    config = await save_model_config(
        session,
        user_id=current_user.id,
        provider=payload.provider,
        model=payload.model,
        api_base=payload.api_base,
        api_key=payload.api_key,
        use_managed_key=payload.use_managed_key,
    )
    await session.commit()
    return ApiEnvelope(
        data=_to_config_out(config),
        request_id=get_request_id(request),
    )


@router.delete("/me/model-config", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_model_config(
    current_user: CurrentUserDep,
    session: SessionDep,
) -> Response:
    await remove_model_config(session, user_id=current_user.id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/model-config/verify", response_model=ApiEnvelope[VerifyModelConfigOut])
async def verify_my_model_config(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[VerifyModelConfigOut]:
    check_verify_rate_limit(current_user.id)
    result = await verify_saved_model_config(session, user_id=current_user.id)
    return ApiEnvelope(
        data=VerifyModelConfigOut(ok=result.ok, code=result.code),
        request_id=get_request_id(request),
    )
