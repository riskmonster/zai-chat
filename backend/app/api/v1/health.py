from fastapi import APIRouter, Request
from sqlalchemy import text

from app.api.deps import Context7ClientDep, SessionDep
from app.core.config import get_settings
from app.core.request_context import get_request_id
from app.services.context7 import Context7UnavailableError

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health(session: SessionDep) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/health/context7")
async def context7_health(
    request: Request,
    context7_client: Context7ClientDep,
) -> dict[str, object]:
    settings = get_settings()
    common = {
        "configured": bool(settings.context7_api_key.get_secret_value()),
        "requestId": get_request_id(request),
    }
    try:
        await context7_client.answer(
            "React useEffect",
            get_request_id(request),
            bypass_cache=True,
        )
    except Context7UnavailableError as error:
        return {
            **common,
            "status": "degraded",
            "code": error.code,
            "retryable": error.retryable,
            "durationMs": error.duration_ms,
            "attempts": error.attempts,
        }
    return {**common, "status": "ok"}
