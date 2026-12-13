"""Composition root for the tool registry.

Each registered tool owns its downstream client; the registry is created
per generation run and closed after execution.
"""

from app.capabilities.tools.context7 import Context7Tool
from app.capabilities.tools.runtime import ToolRegistry
from app.core.config import Settings
from app.services.context7_factory import create_context7_client


def create_tool_registry(settings: Settings) -> ToolRegistry:
    return ToolRegistry([Context7Tool(create_context7_client(settings))])
