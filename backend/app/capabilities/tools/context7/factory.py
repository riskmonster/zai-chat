from typing import Any

from pydantic import SecretStr

from app.capabilities.tools.context7.client import Context7Client, HttpContext7Client
from app.capabilities.tools.registry import ToolConfig
from app.core.config import Settings


def _effective_settings(settings: Settings, config: ToolConfig | None) -> Settings:
    if config is None:
        return settings
    updates: dict[str, Any] = {}
    endpoint = config.values.get("endpoint")
    if isinstance(endpoint, str) and endpoint:
        updates["context7_mcp_url"] = endpoint
    api_key = config.values.get("api_key")
    if isinstance(api_key, str) and api_key:
        updates["context7_api_key"] = SecretStr(api_key)
    transport = config.values.get("transport")
    if transport in ("mcp_sdk", "legacy_http"):
        updates["context7_transport"] = transport
    if not updates:
        return settings
    return settings.model_copy(update=updates)


def create_context7_client(
    settings: Settings,
    config: ToolConfig | None = None,
) -> Context7Client:
    effective = _effective_settings(settings, config)
    if effective.context7_transport == "legacy_http":
        return HttpContext7Client(settings=effective)

    from app.capabilities.tools.context7.mcp_client import McpContext7Client

    return McpContext7Client(settings=effective)
