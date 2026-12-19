"""In-process MCP modules exposed to the tool orchestration chain.

Each module is a self-contained MCP server (official ``mcp`` SDK
``MCPServer``) mounted under ``/mcp/<name>`` on the FastAPI app. The generic
``kind: remote_mcp`` tool adapter in ``config/tools/**/*.yaml`` connects to these
endpoints, so a custom backend module only needs to:

1. live in ``app/capabilities/mcp_modules/<name>/`` with a ``create_app()``
   returning the Starlette app from ``MCPServer.streamable_http_app``;
2. be registered in :data:`MCP_MODULE_FACTORIES`;
3. be declared in ``config/tools/<domain>/<name>.yaml`` (``kind: remote_mcp``) and
   referenced from ``config/tools/rules.yaml``.
"""

from collections.abc import Callable

from starlette.applications import Starlette

from app.capabilities.mcp_modules import profile

MCPModuleFactory = Callable[[], Starlette]

MCP_MODULE_FACTORIES: dict[str, MCPModuleFactory] = {
    profile.MODULE_NAME: profile.create_app,
}


def build_mcp_apps() -> dict[str, Starlette]:
    """Instantiate every registered MCP module app (called once at startup)."""
    return {name: factory() for name, factory in MCP_MODULE_FACTORIES.items()}
