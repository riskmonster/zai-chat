"""Declarative tool routing runtime (rules + dispatcher facade)."""

from app.capabilities.tools.runtime.dispatcher import (
    PLACEHOLDER_PATTERN,
    DispatchResult,
    ToolRegistry,
    converge_tool_notes,
    dispatch_run_tools,
    resolve_args,
    resolve_template,
    tool_allowed,
)
from app.capabilities.tools.runtime.rules import (
    RouteConfigError,
    RouteTableCache,
    RouteTableSnapshot,
    compile_condition,
    compile_route_table,
    get_route_table,
    load_route_table,
)

__all__ = [
    "PLACEHOLDER_PATTERN",
    "DispatchResult",
    "RouteConfigError",
    "RouteTableCache",
    "RouteTableSnapshot",
    "ToolRegistry",
    "compile_condition",
    "compile_route_table",
    "converge_tool_notes",
    "dispatch_run_tools",
    "get_route_table",
    "load_route_table",
    "resolve_args",
    "resolve_template",
    "tool_allowed",
]
