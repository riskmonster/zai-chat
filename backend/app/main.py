import asyncio
import logging
import sys
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from secrets import compare_digest
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.manifest import compile_route_manifest, validate_app_routes
from app.api.v1.router import router as v1_router
from app.capabilities.mcp_modules import build_mcp_apps, ensure_mcp_modules
from app.capabilities.tools import ToolHost
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.events import RunEventBroker, RunEventPublisher
from app.core.job_events import JobEventBroker
from app.core.logging import configure_logging
from app.core.request_context import create_request_id, get_request_id
from app.db.session import engine
from app.domains.auth.wechat import get_wechat_client
from app.domains.chat.generation import execute_run
from app.domains.chat.run_dispatch import InlineRunDispatcher, QueueRunDispatcher
from app.schemas.common import ApiErrorResponse
from app.task_queue import task_app

if sys.platform == "win32":
    # psycopg's async pool requires a selector loop; ProactorEventLoop is the
    # Windows default and cannot run it.
    asyncio.set_event_loop_policy(  # pyright: ignore[reportDeprecated]
        asyncio.WindowsSelectorEventLoopPolicy()
    )

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    tool_host = ToolHost(settings)
    # Load MCP module manifests so local_mcp tools resolve <module>.<tool> ids.
    await ensure_mcp_modules()
    broker = RunEventBroker()
    job_broker = JobEventBroker()
    publisher = RunEventPublisher()
    await broker.start()
    await job_broker.start()
    # Translation jobs always enqueue through procrastinate, so the app must
    # be open even when chat runs use the inline dispatcher.
    await task_app.open_async()
    if settings.run_execution_mode == "queue":
        dispatcher = QueueRunDispatcher()
    else:

        async def _execute(run_id: UUID) -> None:
            await execute_run(run_id, tool_host.registry(), publisher)

        dispatcher = InlineRunDispatcher(_execute)
    application.state.tool_host = tool_host
    application.state.run_event_broker = broker
    application.state.job_event_broker = job_broker
    application.state.run_dispatcher = dispatcher
    mcp_apps = getattr(application.state, "mcp_apps", {})
    async with AsyncExitStack() as mcp_stack:
        for sub_app in mcp_apps.values():
            await mcp_stack.enter_async_context(sub_app.router.lifespan_context(sub_app))
        try:
            yield
        finally:
            await broker.stop()
            await job_broker.stop()
            await tool_host.aclose()
            wechat_client = get_wechat_client()
            aclose = getattr(wechat_client, "aclose", None)
            if aclose is not None:
                await aclose()
            await task_app.close_async()
            await engine.dispose()


def create_app() -> FastAPI:
    configure_logging()
    application = FastAPI(
        title="Zai WP Chat API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        request.state.request_id = create_request_id(request.headers.get("X-Request-ID"))
        response = await call_next(request)
        response.headers["X-Request-ID"] = get_request_id(request)
        return response

    @application.middleware("http")
    async def mcp_auth_middleware(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        token = get_settings().mcp_internal_token.get_secret_value()
        if request.url.path.startswith("/mcp/"):
            auth = request.headers.get("authorization", "")
            expected = f"Bearer {token}"
            if not token or not compare_digest(auth, expected):
                return JSONResponse(
                    status_code=401,
                    content={"code": "MCP_UNAUTHORIZED", "message": "Unauthorized"},
                )
        return await call_next(request)

    @application.exception_handler(ApiError)
    async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
        payload = ApiErrorResponse(
            code=error.code,
            message=error.message,
            request_id=get_request_id(request),
        )
        return JSONResponse(
            status_code=error.status_code,
            content=payload.model_dump(mode="json", by_alias=True),
            headers=error.headers,
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        _error: RequestValidationError,
    ) -> JSONResponse:
        payload = ApiErrorResponse(
            code="VALIDATION_ERROR",
            message="请求参数无效",
            request_id=get_request_id(request),
        )
        return JSONResponse(
            status_code=400,
            content=payload.model_dump(mode="json", by_alias=True),
        )

    @application.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, _error: Exception) -> JSONResponse:
        request_id = get_request_id(request)
        logger.exception("Unhandled request error request_id=%s", request_id)
        payload = ApiErrorResponse(
            code="INTERNAL_ERROR",
            message="服务暂时不可用",
            request_id=request_id,
        )
        return JSONResponse(
            status_code=500,
            content=payload.model_dump(mode="json", by_alias=True),
        )

    mcp_apps = build_mcp_apps()
    for module_name, sub_app in mcp_apps.items():
        application.mount(f"/mcp/{module_name}", sub_app)
    application.state.mcp_apps = mcp_apps
    application.include_router(v1_router)
    validate_app_routes(application, compile_route_manifest())
    return application


app = create_app()
