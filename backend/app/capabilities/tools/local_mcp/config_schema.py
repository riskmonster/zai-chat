"""Schema validation for ``kind: local_mcp`` tool declarations.

A local MCP tool calls a tool exposed by an in-process module registered in
``app/capabilities/mcp_modules/`` over ``InMemoryTransport`` — no HTTP, no
endpoint, no auth. The ``tool_id`` namespace ``<module>.<tool>`` selects the
target; YAML only carries optional overrides (args mapping, result budget,
timeouts). Most module tools need no YAML at all.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.capabilities.tools.remote_mcp.config_schema import RemoteMcpResultSpec

LOCAL_MCP_KIND = "local_mcp"


class LocalMcpConfigError(ValueError):
    """Raised when a ``kind: local_mcp`` tool declaration is invalid."""


class LocalMcpSettings(BaseModel):
    """Validated view of ``ToolConfig.values`` for ``kind: local_mcp``."""

    model_config = ConfigDict(extra="allow")

    kind: str = LOCAL_MCP_KIND
    args_map: dict[str, str] = Field(default_factory=dict)
    result: RemoteMcpResultSpec = Field(
        default_factory=lambda: RemoteMcpResultSpec(max_chars=6000)
    )
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)


def parse_local_mcp_settings(values: dict[str, object], *, source: str) -> LocalMcpSettings:
    try:
        return LocalMcpSettings.model_validate(values)
    except Exception as error:
        raise LocalMcpConfigError(f"{source}: invalid local_mcp config: {error}") from error
