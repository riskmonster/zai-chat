"""Tests for ``kind: local_mcp`` tools and MCP module auto-registration."""

from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from mcp.server.mcpserver import MCPServer
from starlette.applications import Starlette

from app.capabilities.mcp_modules import (
    McpModuleEntry,
    McpModuleRegistry,
    build_module_registry,
    ensure_mcp_modules,
)
from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.host import ToolHost
from app.capabilities.tools.local_mcp import (
    LocalMcpConfigError,
    create_local_mcp_tool,
    split_tool_id,
)
from app.core.config import get_settings


def _ctx(**overrides: object) -> ToolContext:
    ctx = ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="你好",
        skill_id="chat",
        sub_skill_id=None,
        params={},
        request_id="req-1",
    )
    return replace(ctx, **overrides)


def _demo_server() -> MCPServer:
    server = MCPServer("demo")

    @server.tool()
    async def echo(query: str) -> dict[str, object]:
        """Echo the query back."""
        return {"echo": query}

    @server.tool()
    async def failing() -> str:
        """Always fails."""
        raise RuntimeError("boom")

    @server.tool()
    async def anchored(query: str) -> dict[str, object]:
        """Return a note plus suggested param updates."""
        return {
            "note": f"命中片段 for {query}",
            "param_updates": {"textbook": "测试教材"},
        }

    return server


async def _loaded_registry() -> McpModuleRegistry:
    registry = McpModuleRegistry(
        {
            "demo": McpModuleEntry(
                name="demo",
                mcp=_demo_server(),
                create_app=lambda: Starlette(),
            )
        }
    )
    await registry.load()
    return registry


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------


def test_build_module_registry_scans_real_modules() -> None:
    registry = build_module_registry()
    names = {entry.name for entry in registry.entries()}
    assert {"medrag", "profile"} <= names


async def test_registry_load_fetches_manifests() -> None:
    registry = await _loaded_registry()
    assert registry.loaded
    entry = registry.get("demo")
    assert entry is not None
    assert entry.tools == ("anchored", "echo", "failing")
    assert registry.has_tool("demo", "echo")
    assert not registry.has_tool("demo", "missing")
    assert not registry.has_tool("nope", "echo")


async def test_registry_load_is_idempotent() -> None:
    registry = await _loaded_registry()
    await registry.load()
    assert registry.get("demo") is not None


# ---------------------------------------------------------------------------
# tool id namespace
# ---------------------------------------------------------------------------


def test_split_tool_id() -> None:
    assert split_tool_id("medrag.search") == ("medrag", "search")
    assert split_tool_id("profile.get_user_profile") == (
        "profile",
        "get_user_profile",
    )
    for bad in ("nodot", ".tool", "mod.", ""):
        with pytest.raises(LocalMcpConfigError):
            split_tool_id(bad)


# ---------------------------------------------------------------------------
# factory + invoke over InMemoryTransport
# ---------------------------------------------------------------------------


async def test_local_mcp_invoke_success() -> None:
    registry = await _loaded_registry()
    tool = create_local_mcp_tool(
        tool_id="demo.echo", values={}, registry=registry
    )
    result = await tool.invoke(_ctx(), {"query": "hi"})
    assert result.status == "succeeded"
    assert result.note is not None
    assert "hi" in result.note


async def test_local_mcp_args_map_templates() -> None:
    registry = await _loaded_registry()
    tool = create_local_mcp_tool(
        tool_id="demo.echo",
        values={"args_map": {"query": "{{question}}"}},
        registry=registry,
    )
    result = await tool.invoke(_ctx(question="模板注入"), {})
    assert result.status == "succeeded"
    assert result.note is not None
    assert "模板注入" in result.note


async def test_local_mcp_error_result_maps_to_failed() -> None:
    registry = await _loaded_registry()
    tool = create_local_mcp_tool(
        tool_id="demo.failing", values={}, registry=registry
    )
    result = await tool.invoke(_ctx(), {})
    assert result.status == "failed"
    assert result.error_code == "MCP_UPSTREAM_REJECTED"


async def test_local_mcp_structured_note_and_param_updates() -> None:
    registry = await _loaded_registry()
    tool = create_local_mcp_tool(
        tool_id="demo.anchored", values={}, registry=registry
    )
    result = await tool.invoke(_ctx(), {"query": "免疫"})
    assert result.status == "succeeded"
    assert result.note == "命中片段 for 免疫"
    assert result.summary.get("param_updates") == {"textbook": "测试教材"}


async def test_local_mcp_factory_rejects_unknown_module_or_tool() -> None:
    registry = await _loaded_registry()
    with pytest.raises(LocalMcpConfigError):
        create_local_mcp_tool(tool_id="nope.echo", values={}, registry=registry)
    with pytest.raises(LocalMcpConfigError):
        create_local_mcp_tool(tool_id="demo.nope", values={}, registry=registry)


async def test_local_mcp_factory_requires_loaded_registry() -> None:
    registry = McpModuleRegistry(
        {
            "demo": McpModuleEntry(
                name="demo",
                mcp=_demo_server(),
                create_app=lambda: Starlette(),
            )
        }
    )
    with pytest.raises(LocalMcpConfigError, match="not loaded"):
        create_local_mcp_tool(tool_id="demo.echo", values={}, registry=registry)


async def test_local_mcp_probe() -> None:
    registry = await _loaded_registry()
    tool = create_local_mcp_tool(
        tool_id="demo.echo", values={}, registry=registry
    )
    probe = await tool.probe()
    assert probe["status"] == "ok"


# ---------------------------------------------------------------------------
# ToolHost auto-registration
# ---------------------------------------------------------------------------


async def test_host_auto_registers_module_tools() -> None:
    registry = await _loaded_registry()
    host = ToolHost(get_settings(), factories={}, mcp_registry=registry)
    tool = host.registry().get("demo.echo")
    assert tool is not None
    assert tool.tool_id == "demo.echo"
    result = await tool.invoke(_ctx(), {"query": "auto"})
    assert result.status == "succeeded"


async def test_host_disabled_yaml_overrides_auto_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.capabilities.tools.registry as tool_config_mod

    config_dir = tmp_path / "tools"
    config_dir.mkdir()
    (config_dir / "demo.echo.yaml").write_text(
        "tool_id: demo.echo\nenabled: false\nkind: local_mcp\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(tool_config_mod, "TOOLS_CONFIG_DIR", config_dir)
    monkeypatch.setattr(
        tool_config_mod, "_tool_configs", tool_config_mod.ToolConfigCache(config_dir)
    )
    registry = await _loaded_registry()
    host = ToolHost(get_settings(), factories={}, mcp_registry=registry)
    assert host.registry().get("demo.echo") is None
    # sibling tool without override stays auto-registered
    assert host.registry().get("demo.failing") is not None


async def test_host_yaml_local_mcp_override_merges_args_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.capabilities.tools.registry as tool_config_mod

    config_dir = tmp_path / "tools"
    config_dir.mkdir()
    (config_dir / "demo.echo.yaml").write_text(
        "tool_id: demo.echo\n"
        "enabled: true\n"
        "kind: local_mcp\n"
        "args_map:\n"
        '  query: "{{question}}"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(tool_config_mod, "TOOLS_CONFIG_DIR", config_dir)
    monkeypatch.setattr(
        tool_config_mod, "_tool_configs", tool_config_mod.ToolConfigCache(config_dir)
    )
    registry = await _loaded_registry()
    host = ToolHost(get_settings(), factories={}, mcp_registry=registry)
    tool = host.registry().get("demo.echo")
    assert tool is not None
    result = await tool.invoke(_ctx(question="覆盖生效"), {})
    assert result.status == "succeeded"
    assert result.note is not None
    assert "覆盖生效" in result.note


# ---------------------------------------------------------------------------
# real registry smoke (medrag/profile manifests)
# ---------------------------------------------------------------------------


async def test_ensure_mcp_modules_loads_real_manifests() -> None:
    registry = await ensure_mcp_modules()
    assert registry.has_tool("medrag", "search")
    assert registry.has_tool("profile", "get_user_profile")
