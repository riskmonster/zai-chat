"""In-process MCP module registry — the service catalog for custom backends.

Each module is a self-contained MCP server (official ``mcp`` SDK
``MCPServer``) living in ``app/capabilities/mcp_modules/<name>/`` and
exporting ``MODULE_NAME`` + ``mcp`` + ``create_app()`` (see ``_contract.py``).
:func:`build_module_registry` scans the directory once and produces
:class:`McpModuleEntry` records; ``await registry.load()`` then fetches each
server's ``tools/list`` manifest so the orchestration layer can auto-register
``<module>.<tool>`` tools without any YAML declaration.

Consumption channels (same ``mcp`` instance, no double implementation):

- HTTP: mounted at ``/mcp/<name>`` on the FastAPI app for remote workers and
  external MCP hosts (Bearer auth via ``MCP_INTERNAL_TOKEN`` middleware);
- in-process: ``local_mcp`` tools in ``capabilities/tools/`` resolve
  ``module.tool`` ids through this registry over ``InMemoryTransport``.

``MCP_MODULES`` env var acts as an allowlist (comma-separated names, ``*``
for all). Adding a module = new directory, zero registry edits.
"""

import importlib
import logging
import pkgutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from types import ModuleType

from mcp.server.mcpserver import MCPServer
from starlette.applications import Starlette

from app.capabilities.mcp_modules import _contract
from app.core.config import get_settings

logger = logging.getLogger(__name__)

McpModuleFactory = Callable[[], Starlette]


@dataclass(frozen=True, slots=True)
class McpModuleEntry:
    """One registered MCP module: server instance + HTTP factory + manifest."""

    name: str
    mcp: MCPServer
    create_app: McpModuleFactory
    tools: tuple[str, ...] = ()
    description: str = ""
    version: str = ""


class McpModuleRegistry:
    """Catalog of scanned MCP modules with lazy async manifest loading."""

    def __init__(self, entries: Mapping[str, McpModuleEntry]) -> None:
        self._entries = dict(entries)
        self._loaded = False

    @property
    def loaded(self) -> bool:
        return self._loaded

    def entries(self) -> tuple[McpModuleEntry, ...]:
        return tuple(self._entries.values())

    def get(self, name: str) -> McpModuleEntry | None:
        return self._entries.get(name)

    def has_tool(self, module: str, tool: str) -> bool:
        entry = self._entries.get(module)
        return entry is not None and tool in entry.tools

    async def load(self) -> None:
        """Fetch ``tools/list`` for every module; idempotent."""
        if self._loaded:
            return
        for name, entry in list(self._entries.items()):
            try:
                remote_tools = await entry.mcp.list_tools()
            except Exception:
                logger.exception("mcp module %s manifest fetch failed", name)
                raise
            tools = tuple(sorted(tool.name for tool in remote_tools))
            self._entries[name] = replace(
                entry,
                tools=tools,
                description=entry.mcp.description or entry.description,
                version=entry.mcp.version or entry.version,
            )
            logger.info("mcp module %s registered tools: %s", name, ", ".join(tools))
        self._loaded = True


def _allowed_modules() -> set[str] | None:
    raw = get_settings().mcp_modules.strip()
    if raw in ("", "*"):
        return None
    return {name.strip() for name in raw.split(",") if name.strip()}


def iter_module_names() -> list[str]:
    """Sorted subpackage names eligible for scanning (skips ``_*`` helpers)."""
    return sorted(
        info.name
        for info in pkgutil.iter_modules(__path__)
        if not info.name.startswith("_")
    )


def _load_module(name: str) -> tuple[str, ModuleType]:
    module = importlib.import_module(f"{__name__}.{name}")
    module_name = getattr(module, "MODULE_NAME", None)
    if not isinstance(module_name, str) or not _contract.MODULE_NAME_RE.match(
        module_name
    ):
        raise ValueError(f"mcp module {name}: invalid MODULE_NAME {module_name!r}")
    if module_name != name:
        raise ValueError(
            f"mcp module {name}: MODULE_NAME {module_name!r} must equal directory name"
        )
    mcp = getattr(module, "mcp", None)
    if not isinstance(mcp, MCPServer):
        raise ValueError(f"mcp module {name}: mcp is not an MCPServer instance")
    create_app = getattr(module, "create_app", None)
    if not callable(create_app):
        raise ValueError(f"mcp module {name}: create_app is not callable")
    return module_name, module


def build_module_registry() -> McpModuleRegistry:
    """Scan ``mcp_modules/`` and register every whitelisted module."""
    allowed = _allowed_modules()
    entries: dict[str, McpModuleEntry] = {}
    for name in iter_module_names():
        if allowed is not None and name not in allowed:
            logger.info("mcp module %s skipped by MCP_MODULES allowlist", name)
            continue
        module_name, module = _load_module(name)
        if module_name in entries:
            raise ValueError(f"duplicate mcp module name: {module_name}")
        entries[module_name] = McpModuleEntry(
            name=module_name,
            mcp=module.mcp,
            create_app=module.create_app,
        )
    return McpModuleRegistry(entries)


_registry: McpModuleRegistry | None = None


def get_mcp_registry() -> McpModuleRegistry:
    """Process-wide registry singleton (scan is cheap; modules import once)."""
    global _registry
    if _registry is None:
        _registry = build_module_registry()
    return _registry


async def ensure_mcp_modules() -> McpModuleRegistry:
    """Return the registry with manifests loaded (safe to call repeatedly)."""
    registry = get_mcp_registry()
    await registry.load()
    return registry


def build_mcp_apps() -> dict[str, Starlette]:
    """HTTP mount view of the registry: ``{module_name: starlette_app}``."""
    return {
        entry.name: entry.create_app() for entry in get_mcp_registry().entries()
    }
