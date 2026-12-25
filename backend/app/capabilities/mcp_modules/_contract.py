"""Contract for in-process MCP modules under ``mcp_modules/``.

A module is any subpackage that exposes ``MODULE_NAME``, ``mcp`` and
``create_app``. ``build_module_registry`` scans the package directory and
registers every whitelisted module; adding a module requires no registry
edit. ``mcp`` is the single source of truth: the HTTP mount and the
in-process ``local_mcp`` tool channel both talk to the same server instance.
"""

import re
from typing import Protocol

from mcp.server.mcpserver import MCPServer
from starlette.applications import Starlette

MODULE_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,62}$")


class McpModuleContract(Protocol):
    MODULE_NAME: str
    mcp: MCPServer

    def create_app(self) -> Starlette: ...
