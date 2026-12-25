"""User profile MCP module.

Exposes read-only user profile lookups to the tool orchestration layer.
Mounted at ``/mcp/profile`` by ``app.main`` for remote consumers; the
orchestration chain calls it in-process via the ``local_mcp`` tool
``profile.get_user_profile`` (args_map override in
``config/tools/profile/user-profile.yaml``).
"""

from uuid import UUID

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.db.session import async_session_factory
from app.repositories.auth.users import get_user_by_id

MODULE_NAME = "profile"

mcp = MCPServer("zai-chat-profile")


@mcp.tool()
async def get_user_profile(user_id: str) -> dict[str, object]:
    """查询用户基础资料 (昵称, 头像, 账号状态)。

    Args:
        user_id: 用户 UUID, 由编排层从会话上下文注入。
    """
    try:
        uid = UUID(user_id)
    except (ValueError, AttributeError):
        return {"found": False, "error": "invalid_user_id"}
    async with async_session_factory() as session:
        user = await get_user_by_id(session, uid)
    if user is None:
        return {"found": False}
    return {
        "found": True,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "status": user.status,
    }


def create_app() -> Starlette:
    return mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False,
        ),
    )
