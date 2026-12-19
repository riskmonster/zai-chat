from fastapi import APIRouter, Request
from sqlalchemy import text

from app.api.deps import SessionDep, ToolHostDep
from app.capabilities.tools import get_tool_configs
from app.core.request_context import get_request_id

router = APIRouter(tags=["Health"])


@router.get("/health", operation_id="getHealth")
async def health(session: SessionDep) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/health/tools", operation_id="getToolsHealth")
async def tools_health(
    request: Request,
    tool_host: ToolHostDep,
) -> dict[str, object]:
    tools: dict[str, object] = {}
    for config in get_tool_configs():
        if not config.enabled:
            tools[config.tool_id] = {"status": "disabled"}
            continue
        probe = await tool_host.probe(config.tool_id)
        entry: dict[str, object] = {
            "status": probe.status,
            "configured": True,
        }
        if probe.code is not None:
            entry["code"] = probe.code
        if probe.retryable is not None:
            entry["retryable"] = probe.retryable
        if probe.duration_ms is not None:
            entry["durationMs"] = probe.duration_ms
        tools[config.tool_id] = entry
    return {"requestId": get_request_id(request), "tools": tools}
