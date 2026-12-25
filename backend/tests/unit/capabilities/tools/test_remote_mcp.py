"""Tests for the generic ``kind: remote_mcp`` tool adapter and MCP modules."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from mcp.client._memory import InMemoryTransport
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult

from app.capabilities.mcp_modules import build_mcp_apps
from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.registry import ToolConfig
from app.capabilities.tools.remote_mcp.client import (
    RemoteMcpClient,
    RemoteMcpError,
    RemoteMcpPayload,
)
from app.capabilities.tools.remote_mcp.config_schema import (
    RemoteMcpConfigError,
    parse_remote_mcp_settings,
)
from app.capabilities.tools.remote_mcp.factory import create_remote_mcp_tool
from app.capabilities.tools.remote_mcp.tool import RemoteMcpTool, normalize_note


def _ctx(**overrides: object) -> ToolContext:
    ctx = ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="我的昵称是什么",
        skill_id="chat",
        sub_skill_id=None,
        params={"customer_id": "c-1"},
        request_id="req-1",
    )
    return replace(ctx, **overrides)


def _settings(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "kind": "remote_mcp",
        "endpoint": "http://api:8000/mcp/demo/",
        "remote_tool": "demo_tool",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# config schema
# ---------------------------------------------------------------------------


def test_parse_settings_minimal() -> None:
    settings = parse_remote_mcp_settings(dict(_settings()), source="t")
    assert settings.remote_tool == "demo_tool"
    assert settings.result.max_chars == 4000


def test_parse_settings_rejects_bad_endpoint() -> None:
    with pytest.raises(RemoteMcpConfigError):
        parse_remote_mcp_settings(dict(_settings(endpoint="ftp://x")), source="t")
    with pytest.raises(RemoteMcpConfigError):
        parse_remote_mcp_settings(
            dict(_settings(endpoint="http://user:pw@api:8000/mcp")), source="t"
        )


def test_parse_settings_transport_security() -> None:
    # plain http to a public host is rejected under private_only
    with pytest.raises(RemoteMcpConfigError):
        parse_remote_mcp_settings(
            dict(_settings(endpoint="http://mcp.example.com/mcp")), source="t"
        )
    # https public host is fine
    settings = parse_remote_mcp_settings(
        dict(_settings(endpoint="https://mcp.example.com/mcp")), source="t"
    )
    assert settings.endpoint.startswith("https")
    # private http hostnames and loopback are fine
    for endpoint in ("http://api:8000/mcp/x/", "http://127.0.0.1:8000/mcp/x/"):
        parse_remote_mcp_settings(dict(_settings(endpoint=endpoint)), source="t")


def test_auth_headers() -> None:
    settings = parse_remote_mcp_settings(
        dict(
            _settings(
                auth={"type": "bearer", "token": "s3cret"},
            )
        ),
        source="t",
    )
    assert settings.auth.headers() == {"Authorization": "Bearer s3cret"}
    settings = parse_remote_mcp_settings(
        dict(
            _settings(
                auth={"type": "header", "header_name": "x-api-key", "header_value": "k"},
            )
        ),
        source="t",
    )
    assert settings.auth.headers() == {"x-api-key": "k"}


# ---------------------------------------------------------------------------
# argument mapping
# ---------------------------------------------------------------------------


def _tool(settings_dict: dict[str, object], client: RemoteMcpClient) -> RemoteMcpTool:
    settings = parse_remote_mcp_settings(settings_dict, source="t")
    return RemoteMcpTool(tool_id="demo.tool", client=client, settings=settings)


def testresolve_arguments_template_and_passthrough() -> None:
    client = RemoteMcpClient(endpoint="http://api:8000/mcp/x/", max_retries=0)
    tool = _tool(
        dict(
            _settings(
                args_map={
                    "user_id": "{{user_id}}",
                    "cid": "{{params.customer_id}}",
                    "query": "query",
                }
            )
        ),
        client,
    )
    ctx = _ctx()
    resolved = tool.resolve_arguments(ctx, {"query": "hello"})
    assert resolved == {
        "user_id": str(ctx.user_id),
        "cid": "c-1",
        "query": "hello",
    }


def testresolve_arguments_passthrough_without_map() -> None:
    client = RemoteMcpClient(endpoint="http://api:8000/mcp/x/", max_retries=0)
    tool = _tool(dict(_settings()), client)
    resolved = tool.resolve_arguments(_ctx(), {"a": 1, "b": "x"})
    assert resolved == {"a": 1, "b": "x"}


# ---------------------------------------------------------------------------
# result normalization
# ---------------------------------------------------------------------------


def testnormalize_note_prefers_structured() -> None:
    settings = parse_remote_mcp_settings(
        dict(_settings(result={"mode": "auto", "max_chars": 4000})), source="t"
    )
    payload = RemoteMcpPayload(
        text="plain text",
        structured={"nickname": "张三", "found": True},
    )
    note = normalize_note(payload, settings.result)
    assert note is not None
    data = json.loads(note)
    assert data["nickname"] == "张三"


def testnormalize_note_text_path() -> None:
    settings = parse_remote_mcp_settings(
        dict(
            _settings(result={"mode": "structured", "text_path": "data.summary", "max_chars": 4000})
        ),
        source="t",
    )
    payload = RemoteMcpPayload(
        text="",
        structured={"data": {"summary": "概要内容"}},
    )
    assert normalize_note(payload, settings.result) == "概要内容"


def testnormalize_note_text_mode_and_truncation() -> None:
    settings = parse_remote_mcp_settings(
        dict(_settings(result={"mode": "text", "max_chars": 100})), source="t"
    )
    payload = RemoteMcpPayload(text="x" * 500, structured={"a": 1})
    note = normalize_note(payload, settings.result)
    assert note is not None
    assert len(note) == 100


def testnormalize_note_empty_returns_none() -> None:
    settings = parse_remote_mcp_settings(dict(_settings()), source="t")
    assert normalize_note(RemoteMcpPayload(text="", structured=None), settings.result) is None


# ---------------------------------------------------------------------------
# client over in-memory transport
# ---------------------------------------------------------------------------


def _demo_server() -> MCPServer:
    server = MCPServer("demo")

    @server.tool()
    async def demo_tool(query: str) -> dict[str, object]:
        return {"echo": query}

    @server.tool()
    async def failing_tool() -> str:
        raise RuntimeError("boom")

    return server


def _client_for(server: MCPServer) -> RemoteMcpClient:
    return RemoteMcpClient(
        endpoint="memory://demo",
        max_retries=0,
        transport_factory=lambda: InMemoryTransport(server),
    )


async def test_client_call_tool_returns_structured() -> None:
    client = _client_for(_demo_server())
    payload = await client.call_tool("demo_tool", {"query": "hi"})
    assert payload.structured == {"echo": "hi"}
    names = await client.list_tool_names()
    assert "demo_tool" in names


async def test_client_error_result_maps_to_remote_error() -> None:
    client = _client_for(_demo_server())
    with pytest.raises(RemoteMcpError) as excinfo:
        await client.call_tool("failing_tool", {})
    assert excinfo.value.code == "MCP_UPSTREAM_REJECTED"


async def test_tool_invoke_success_and_failure() -> None:
    client = _client_for(_demo_server())
    settings = parse_remote_mcp_settings(
        dict(_settings(remote_tool="demo_tool", args_map={"query": "{{question}}"})),
        source="t",
    )
    tool = RemoteMcpTool(tool_id="demo.tool", client=client, settings=settings)
    result = await tool.invoke(_ctx(), {})
    assert result.status == "succeeded"
    assert result.note is not None
    assert "我的昵称是什么" in result.note

    failing = RemoteMcpTool(
        tool_id="demo.tool",
        client=_client_for(_demo_server()),
        settings=parse_remote_mcp_settings(dict(_settings(remote_tool="failing_tool")), source="t"),
    )
    result = await failing.invoke(_ctx(), {})
    assert result.status == "failed"
    assert result.error_code == "MCP_UPSTREAM_REJECTED"


async def test_tool_probe_reports_missing_remote_tool() -> None:
    client = _client_for(_demo_server())
    tool = _tool(dict(_settings(remote_tool="nope")), client)
    probe = await tool.probe()
    assert probe["status"] == "degraded"
    assert probe["code"] == "MCP_TOOL_MISSING"


# ---------------------------------------------------------------------------
# factory + host + modules
# ---------------------------------------------------------------------------


def test_factory_builds_tool_from_config() -> None:
    config = ToolConfig(
        tool_id="demo.remote",
        enabled=True,
        values=dict(_settings()),
    )
    tool = create_remote_mcp_tool(config)
    assert isinstance(tool, RemoteMcpTool)
    assert tool.tool_id == "demo.remote"
    assert tool.timeout_seconds == 45.0


def test_host_registry_includes_remote_mcp_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """kind=remote_mcp yaml declarations join the registry without a factory."""
    import app.capabilities.tools.registry as tool_config_mod
    from app.capabilities.tools.host import ToolHost
    from app.core.config import get_settings

    config_dir = tmp_path / "tools"
    config_dir.mkdir()
    (config_dir / "demo.yaml").write_text(
        "tool_id: demo.remote\n"
        "enabled: true\n"
        "kind: remote_mcp\n"
        'endpoint: "http://api:8000/mcp/demo/"\n'
        "remote_tool: demo_tool\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(tool_config_mod, "TOOLS_CONFIG_DIR", config_dir)
    monkeypatch.setattr(
        tool_config_mod, "_tool_configs", tool_config_mod.ToolConfigCache(config_dir)
    )
    host = ToolHost(get_settings(), factories={})
    registry = host.registry()
    tool = registry.get("demo.remote")
    assert tool is not None
    assert tool.tool_id == "demo.remote"


def test_mcp_modules_registry_builds_apps() -> None:
    from starlette.routing import Route

    apps = build_mcp_apps()
    assert "profile" in apps
    routes = {route.path for route in apps["profile"].routes if isinstance(route, Route)}
    assert "/" in routes


async def test_profile_module_tool_via_memory_transport() -> None:
    """The profile MCP server answers invalid ids without touching the DB."""
    from mcp import Client

    from app.capabilities.mcp_modules.profile.server import mcp as profile_mcp

    async with Client(InMemoryTransport(profile_mcp)) as client:
        result = await client.call_tool("get_user_profile", {"user_id": "not-a-uuid"})
    assert isinstance(result, CallToolResult)
    assert result.is_error is False
    assert result.structured_content == {"found": False, "error": "invalid_user_id"}
